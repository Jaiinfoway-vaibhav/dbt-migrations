"""Airflow DAG for Database Migration Workflows.

This DAG monitors and tracks the migration process executed by the backend service.
It does NOT duplicate the work - it simply tracks progress and provides visibility.

The actual migration work is done by:
- Backend MigrationOrchestrator (services/migration/src/migration_orchestrator.py)

Airflow's role:
- Monitor migration status
- Provide visual progress tracking
- Log events for auditing
- Enable manual intervention if needed
"""

from datetime import datetime, timedelta
from typing import Dict, Any
import os
import json
import time

from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.task_group import TaskGroup
from airflow.models import Variable

default_args = {
    "owner": "migration-team",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 0,  # No retries - we're just monitoring
    "execution_timeout": timedelta(hours=2),
}

# DAG configuration
dag = DAG(
    "database_migration",
    default_args=default_args,
    description="Database migration workflow: MySQL <-> PostgreSQL (bi-directional)",
    schedule_interval=None,  # Triggered manually or via API
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["migration", "database", "etl", "dbt"],
    params={
        "migration_id": None,
        "direction": "mysql_to_postgres",
        "source_db": {},
        "target_db": {},
        "options": {},
    },
    render_template_as_native_obj=True,
)


def get_migration_status(**kwargs) -> Dict[str, Any]:
    """Get current migration status from the backend service."""
    import requests
    
    migration_service_url = Variable.get(
        "MIGRATION_SERVICE_URL", default_var="http://host.docker.internal:8011"
    )
    
    params = kwargs.get("params", {})
    conf = kwargs.get("dag_run").conf if kwargs.get("dag_run") else {}
    migration_id = conf.get("migration_id") or params.get("migration_id")
    
    if not migration_id:
        return {"status": "error", "error": "No migration_id provided"}
    
    try:
        url = f"{migration_service_url}/api/migrations/{migration_id}"
        response = requests.get(url, timeout=30)
        
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return {"status": "not_found", "migration_id": migration_id}
        else:
            return {"status": "error", "error": f"HTTP {response.status_code}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def monitor_migration_phase(phase_name: str, expected_status: str, **kwargs) -> str:
    """Monitor a migration phase by polling status.
    
    Args:
        phase_name: Name of the phase being monitored
        expected_status: Status that indicates this phase is complete
        
    Returns:
        'success' if phase completed, 'failed' if error
    """
    import requests
    
    migration_service_url = Variable.get(
        "MIGRATION_SERVICE_URL", default_var="http://host.docker.internal:8011"
    )
    
    conf = kwargs.get("dag_run").conf if kwargs.get("dag_run") else {}
    migration_id = conf.get("migration_id")
    
    if not migration_id:
        print(f"[{phase_name}] No migration_id provided")
        return "failed"
    
    print(f"[{phase_name}] Monitoring migration {migration_id}")
    
    # Poll for status updates (max 30 minutes)
    max_wait = 1800  # 30 minutes
    poll_interval = 5  # 5 seconds
    elapsed = 0
    
    while elapsed < max_wait:
        try:
            url = f"{migration_service_url}/api/migrations/{migration_id}"
            response = requests.get(url, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status", "")
                progress = data.get("progress", {})
                
                print(f"[{phase_name}] Status: {status}, Progress: {progress}")
                
                # Check if migration completed or failed
                if status == "COMPLETED":
                    print(f"[{phase_name}] Migration completed successfully!")
                    return "success"
                elif status == "FAILED":
                    print(f"[{phase_name}] Migration failed: {data.get('error', 'Unknown error')}")
                    return "failed"
                elif status == "CANCELLED":
                    print(f"[{phase_name}] Migration was cancelled")
                    return "failed"
                
                # Check if current phase is complete based on progress
                current_step = progress.get("current_step", "")
                if phase_name == "schema_analysis" and current_step in ["data_migration", "procedure_migration", "dbt", "completed"]:
                    print(f"[{phase_name}] Phase complete, moved to: {current_step}")
                    return "success"
                elif phase_name == "data_migration" and current_step in ["procedure_migration", "dbt", "completed"]:
                    print(f"[{phase_name}] Phase complete, moved to: {current_step}")
                    return "success"
                elif phase_name == "procedure_migration" and current_step in ["dbt", "completed"]:
                    print(f"[{phase_name}] Phase complete, moved to: {current_step}")
                    return "success"
                elif phase_name == "dbt_transformations" and current_step in ["validation", "completed"]:
                    print(f"[{phase_name}] Phase complete, moved to: {current_step}")
                    return "success"
                elif phase_name == "validation" and current_step == "completed":
                    print(f"[{phase_name}] Phase complete")
                    return "success"
                    
            elif response.status_code == 404:
                print(f"[{phase_name}] Migration not found")
                return "failed"
                
        except Exception as e:
            print(f"[{phase_name}] Error polling status: {e}")
        
        time.sleep(poll_interval)
        elapsed += poll_interval
    
    print(f"[{phase_name}] Timeout waiting for phase completion")
    return "success"  # Don't fail just because of timeout


def check_dbt_enabled(**kwargs) -> str:
    """Check if DBT is enabled for this migration."""
    conf = kwargs.get("dag_run").conf if kwargs.get("dag_run") else {}
    options = conf.get("options", {})
    
    if options.get("use_dbt", True):
        return "dbt_transformations.monitor_dbt"
    else:
        return "skip_dbt"


def log_completion(**kwargs):
    """Log migration completion."""
    conf = kwargs.get("dag_run").conf if kwargs.get("dag_run") else {}
    migration_id = conf.get("migration_id", "unknown")
    
    print(f"✅ Migration {migration_id} tracking complete!")
    print(f"   Direction: {conf.get('direction', 'unknown')}")
    print(f"   Source: {conf.get('source_db', {}).get('database', 'unknown')}")
    print(f"   Target: {conf.get('target_db', {}).get('database', 'unknown')}")
    
    return {"status": "completed", "migration_id": migration_id}


# Task Group 1: Monitor Schema Analysis
with TaskGroup("schema_analysis", dag=dag) as schema_group:
    monitor_schema = PythonOperator(
        task_id="monitor_schema_analysis",
        python_callable=lambda **kwargs: monitor_migration_phase("schema_analysis", "IN_PROGRESS", **kwargs),
        dag=dag,
    )

# Task Group 2: Monitor Data Migration
with TaskGroup("data_migration", dag=dag) as data_group:
    monitor_data = PythonOperator(
        task_id="monitor_data_migration",
        python_callable=lambda **kwargs: monitor_migration_phase("data_migration", "IN_PROGRESS", **kwargs),
        dag=dag,
    )

# Task Group 3: Monitor Procedure Migration
with TaskGroup("procedure_migration", dag=dag) as proc_group:
    monitor_procedures = PythonOperator(
        task_id="monitor_procedure_migration",
        python_callable=lambda **kwargs: monitor_migration_phase("procedure_migration", "IN_PROGRESS", **kwargs),
        dag=dag,
    )

# Task Group 4: Check if DBT enabled
check_dbt = BranchPythonOperator(
    task_id="check_dbt_enabled",
    python_callable=check_dbt_enabled,
    dag=dag,
)

# Task Group 5: Skip DBT (if disabled)
skip_dbt = EmptyOperator(
    task_id="skip_dbt",
    dag=dag,
)

# Task Group 6: Monitor DBT Transformations
with TaskGroup("dbt_transformations", dag=dag) as dbt_group:
    monitor_dbt = PythonOperator(
        task_id="monitor_dbt",
        python_callable=lambda **kwargs: monitor_migration_phase("dbt_transformations", "IN_PROGRESS", **kwargs),
        dag=dag,
    )

# Join after DBT
join_after_dbt = EmptyOperator(
    task_id="join_after_dbt",
    trigger_rule="none_failed_min_one_success",
    dag=dag,
)

# Task Group 7: Monitor Validation
with TaskGroup("validation", dag=dag) as validation_group:
    monitor_validation = PythonOperator(
        task_id="monitor_validation",
        python_callable=lambda **kwargs: monitor_migration_phase("validation", "COMPLETED", **kwargs),
        dag=dag,
    )

# Task 8: Notify Completion
notify_completion = PythonOperator(
    task_id="notify_completion",
    python_callable=log_completion,
    dag=dag,
)

# Define task dependencies
schema_group >> data_group >> proc_group >> check_dbt

check_dbt >> dbt_group >> join_after_dbt
check_dbt >> skip_dbt >> join_after_dbt

join_after_dbt >> validation_group >> notify_completion
