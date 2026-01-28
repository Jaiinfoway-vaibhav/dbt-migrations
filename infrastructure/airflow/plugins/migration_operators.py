"""Custom Airflow Operators for Database Migration.

These operators wrap migration service functionality for use in Airflow DAGs.
"""

import logging
from typing import Any, Dict, Optional

from airflow.models import BaseOperator
from airflow.utils.decorators import apply_defaults
from airflow.exceptions import AirflowException

logger = logging.getLogger(__name__)


class SchemaAnalysisOperator(BaseOperator):
    """Operator for analyzing database schemas."""
    
    @apply_defaults
    def __init__(
        self,
        migration_id: str,
        source_db: Dict[str, Any],
        target_db: Dict[str, Any],
        *args,
        **kwargs,
    ):
        """Initialize Schema Analysis Operator.
        
        Args:
            migration_id: Migration ID
            source_db: Source database connection info
            target_db: Target database connection info
        """
        super().__init__(*args, **kwargs)
        self.migration_id = migration_id
        self.source_db = source_db
        self.target_db = target_db
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute schema analysis.
        
        Args:
            context: Airflow context
            
        Returns:
            Analysis results
        """
        import requests
        from airflow.models import Variable
        
        migration_service_url = Variable.get(
            "MIGRATION_SERVICE_URL", default_var="http://localhost:8008"
        )
        
        url = f"{migration_service_url}/api/migrations/{self.migration_id}/analyze-schema"
        
        payload = {
            "source_db": self.source_db,
            "target_db": self.target_db,
        }
        
        try:
            response = requests.post(url, json=payload, timeout=300)
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Schema analysis completed for migration {self.migration_id}")
            return result
            
        except Exception as e:
            logger.error(f"Schema analysis failed: {e}")
            raise AirflowException(f"Schema analysis failed: {e}")


class DataMigrationOperator(BaseOperator):
    """Operator for migrating data."""
    
    @apply_defaults
    def __init__(
        self,
        migration_id: str,
        tables: Optional[list] = None,
        batch_size: int = 1000,
        *args,
        **kwargs,
    ):
        """Initialize Data Migration Operator.
        
        Args:
            migration_id: Migration ID
            tables: Optional list of tables to migrate
            batch_size: Batch size for data migration
        """
        super().__init__(*args, **kwargs)
        self.migration_id = migration_id
        self.tables = tables
        self.batch_size = batch_size
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute data migration.
        
        Args:
            context: Airflow context
            
        Returns:
            Migration results
        """
        import requests
        from airflow.models import Variable
        
        migration_service_url = Variable.get(
            "MIGRATION_SERVICE_URL", default_var="http://localhost:8008"
        )
        
        url = f"{migration_service_url}/api/migrations/{self.migration_id}/migrate-data"
        
        payload = {
            "tables": self.tables,
            "batch_size": self.batch_size,
        }
        
        try:
            response = requests.post(url, json=payload, timeout=3600)
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Data migration completed for migration {self.migration_id}")
            return result
            
        except Exception as e:
            logger.error(f"Data migration failed: {e}")
            raise AirflowException(f"Data migration failed: {e}")


class ProcedureMigrationOperator(BaseOperator):
    """Operator for migrating procedures, functions, triggers, and views."""
    
    @apply_defaults
    def __init__(
        self,
        migration_id: str,
        include_procedures: bool = True,
        include_functions: bool = True,
        include_triggers: bool = True,
        include_views: bool = True,
        *args,
        **kwargs,
    ):
        """Initialize Procedure Migration Operator.
        
        Args:
            migration_id: Migration ID
            include_procedures: Whether to migrate procedures
            include_functions: Whether to migrate functions
            include_triggers: Whether to migrate triggers
            include_views: Whether to migrate views
        """
        super().__init__(*args, **kwargs)
        self.migration_id = migration_id
        self.include_procedures = include_procedures
        self.include_functions = include_functions
        self.include_triggers = include_triggers
        self.include_views = include_views
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute procedure migration.
        
        Args:
            context: Airflow context
            
        Returns:
            Migration results
        """
        import requests
        from airflow.models import Variable
        
        migration_service_url = Variable.get(
            "MIGRATION_SERVICE_URL", default_var="http://localhost:8008"
        )
        
        url = f"{migration_service_url}/api/migrations/{self.migration_id}/migrate-procedures"
        
        payload = {
            "include_procedures": self.include_procedures,
            "include_functions": self.include_functions,
            "include_triggers": self.include_triggers,
            "include_views": self.include_views,
        }
        
        try:
            response = requests.post(url, json=payload, timeout=1800)
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Procedure migration completed for migration {self.migration_id}")
            return result
            
        except Exception as e:
            logger.error(f"Procedure migration failed: {e}")
            raise AirflowException(f"Procedure migration failed: {e}")


class DBTTransformOperator(BaseOperator):
    """Operator for running dbt transformations."""
    
    @apply_defaults
    def __init__(
        self,
        migration_id: str,
        models: Optional[list] = None,
        full_refresh: bool = False,
        *args,
        **kwargs,
    ):
        """Initialize dbt Transform Operator.
        
        Args:
            migration_id: Migration ID
            models: Optional list of models to run
            full_refresh: Whether to do full refresh
        """
        super().__init__(*args, **kwargs)
        self.migration_id = migration_id
        self.models = models
        self.full_refresh = full_refresh
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute dbt transformations.
        
        Args:
            context: Airflow context
            
        Returns:
            dbt execution results
        """
        import subprocess
        import os
        from pathlib import Path
        
        dbt_project_dir = Path(f"/opt/airflow/dags/dbt_projects/{self.migration_id}")
        
        if not dbt_project_dir.exists():
            raise AirflowException(f"dbt project not found: {dbt_project_dir}")
        
        os.chdir(dbt_project_dir)
        
        cmd = ["dbt", "run"]
        
        if self.models:
            cmd.extend(["--select"] + self.models)
        
        if self.full_refresh:
            cmd.append("--full-refresh")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600,
            )
            
            if result.returncode != 0:
                raise AirflowException(f"dbt run failed: {result.stderr}")
            
            logger.info(f"dbt transformations completed for migration {self.migration_id}")
            return {
                "success": True,
                "stdout": result.stdout,
            }
            
        except subprocess.TimeoutExpired:
            raise AirflowException("dbt run timed out")
        except Exception as e:
            logger.error(f"dbt transformation failed: {e}")
            raise AirflowException(f"dbt transformation failed: {e}")


class DataValidationOperator(BaseOperator):
    """Operator for validating migrated data."""
    
    @apply_defaults
    def __init__(
        self,
        migration_id: str,
        tables: Optional[list] = None,
        *args,
        **kwargs,
    ):
        """Initialize Data Validation Operator.
        
        Args:
            migration_id: Migration ID
            tables: Optional list of tables to validate
        """
        super().__init__(*args, **kwargs)
        self.migration_id = migration_id
        self.tables = tables
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute data validation.
        
        Args:
            context: Airflow context
            
        Returns:
            Validation results
        """
        import requests
        from airflow.models import Variable
        
        migration_service_url = Variable.get(
            "MIGRATION_SERVICE_URL", default_var="http://localhost:8008"
        )
        
        url = f"{migration_service_url}/api/migrations/{self.migration_id}/validate"
        
        payload = {
            "tables": self.tables,
        }
        
        try:
            response = requests.post(url, json=payload, timeout=600)
            response.raise_for_status()
            result = response.json()
            
            # Check validation results
            summary = result.get("summary", {})
            if summary.get("failed", 0) > 0:
                raise AirflowException(
                    f"Validation failed for {summary['failed']} tables"
                )
            
            logger.info(f"Data validation completed for migration {self.migration_id}")
            return result
            
        except Exception as e:
            logger.error(f"Data validation failed: {e}")
            raise AirflowException(f"Data validation failed: {e}")
