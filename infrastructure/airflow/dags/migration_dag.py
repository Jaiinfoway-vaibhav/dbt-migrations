"""Airflow DAG for Database Migration Workflows.

This DAG orchestrates the complete database migration process including:
- Schema analysis
- Data migration
- Procedure/function/trigger/view migration
- dbt transformations
- Data validation
"""

from datetime import datetime, timedelta
from typing import Dict, Any

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.utils.task_group import TaskGroup

# Import custom operators (will be created)
try:
    from airflow_plugins.migration_operators import (
        SchemaAnalysisOperator,
        DataMigrationOperator,
        ProcedureMigrationOperator,
        DBTTransformOperator,
        DataValidationOperator,
    )
except ImportError:
    # Fallback if plugins not available
    SchemaAnalysisOperator = None
    DataMigrationOperator = None
    ProcedureMigrationOperator = None
    DBTTransformOperator = None
    DataValidationOperator = None

default_args = {
    "owner": "migration-team",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=2),
}

# DAG configuration
dag = DAG(
    "database_migration",
    default_args=default_args,
    description="Database migration workflow: MySQL to PostgreSQL",
    schedule_interval=None,  # Triggered manually or via API
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["migration", "database", "etl"],
    params={
        "migration_id": None,
        "source_db": {
            "host": "localhost",
            "port": 3306,
            "database": "source_db",
            "user": "root",
            "password": "password",
        },
        "target_db": {
            "host": "localhost",
            "port": 5432,
            "database": "target_db",
            "user": "postgres",
            "password": "password",
        },
        "options": {
            "include_procedures": True,
            "include_functions": True,
            "include_triggers": True,
            "include_views": True,
            "tables": None,  # None = all tables
        },
    },
)


def call_migration_api(task_name: str, endpoint: str, **kwargs) -> Dict[str, Any]:
    """Call migration service API endpoint.
    
    Args:
        task_name: Task name for logging
        endpoint: API endpoint path
        **kwargs: Airflow context
        
    Returns:
        API response
    """
    import requests
    from airflow.models import Variable
    
    migration_service_url = Variable.get(
        "MIGRATION_SERVICE_URL", default_var="http://localhost:8008"
    )
    
    migration_id = kwargs.get("params", {}).get("migration_id")
    if not migration_id:
        raise ValueError("migration_id parameter is required")
    
    url = f"{migration_service_url}/api/migrations/{migration_id}/{endpoint}"
    
    response = requests.post(url, json=kwargs.get("params", {}))
    response.raise_for_status()
    
    return response.json()


# Task 1: Schema Analysis
with TaskGroup("schema_analysis", dag=dag) as schema_group:
    analyze_schema = PythonOperator(
        task_id="analyze_source_schema",
        python_callable=lambda **kwargs: call_migration_api(
            "analyze_schema", "analyze-schema", **kwargs
        ),
        dag=dag,
    )

# Task 2: Data Migration
with TaskGroup("data_migration", dag=dag) as data_group:
    migrate_data = PythonOperator(
        task_id="migrate_tables",
        python_callable=lambda **kwargs: call_migration_api(
            "migrate_data", "migrate-data", **kwargs
        ),
        dag=dag,
    )

# Task 3: Procedure/Function/Trigger/View Migration
with TaskGroup("procedure_migration", dag=dag) as proc_group:
    migrate_procedures = PythonOperator(
        task_id="migrate_procedures",
        python_callable=lambda **kwargs: call_migration_api(
            "migrate_procedures", "migrate-procedures", **kwargs
        ),
        dag=dag,
    )
    
    migrate_functions = PythonOperator(
        task_id="migrate_functions",
        python_callable=lambda **kwargs: call_migration_api(
            "migrate_functions", "migrate-functions", **kwargs
        ),
        dag=dag,
    )
    
    migrate_triggers = PythonOperator(
        task_id="migrate_triggers",
        python_callable=lambda **kwargs: call_migration_api(
            "migrate_triggers", "migrate-triggers", **kwargs
        ),
        dag=dag,
    )
    
    migrate_views = PythonOperator(
        task_id="migrate_views",
        python_callable=lambda **kwargs: call_migration_api(
            "migrate_views", "migrate-views", **kwargs
        ),
        dag=dag,
    )

# Task 4: dbt Transformations
with TaskGroup("dbt_transformations", dag=dag) as dbt_group:
    run_dbt_models = BashOperator(
        task_id="run_dbt_models",
        bash_command="""
        cd /opt/airflow/dags/dbt_projects/{{ params.migration_id }} && \
        dbt run --profiles-dir ./profiles
        """,
        dag=dag,
    )
    
    test_dbt_models = BashOperator(
        task_id="test_dbt_models",
        bash_command="""
        cd /opt/airflow/dags/dbt_projects/{{ params.migration_id }} && \
        dbt test --profiles-dir ./profiles
        """,
        dag=dag,
    )
    
    run_dbt_models >> test_dbt_models

# Task 5: Data Validation
with TaskGroup("validation", dag=dag) as validation_group:
    validate_data = PythonOperator(
        task_id="validate_migration",
        python_callable=lambda **kwargs: call_migration_api(
            "validate_data", "validate", **kwargs
        ),
        dag=dag,
    )

# Define task dependencies
schema_group >> data_group >> proc_group >> dbt_group >> validation_group
