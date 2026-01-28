"""dbt Integration - Generate and run dbt models for data transformations."""

import logging
import os
import subprocess
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def _check_dbt_available() -> bool:
    """Check if dbt is available in PATH."""
    return shutil.which("dbt") is not None


class DBTIntegration:
    """Integrates with dbt Core for data transformations."""
    
    def __init__(
        self,
        project_dir: Optional[str] = None,
        profiles_dir: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ):
        """Initialize dbt Integration.
        
        Args:
            project_dir: dbt project directory (default: temp directory)
            profiles_dir: dbt profiles directory (default: temp directory)
            user_id: User ID for operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        
        # Set up project directory
        if project_dir:
            self.project_dir = Path(project_dir)
        else:
            # Use temp directory for migrations
            self.project_dir = Path(tempfile.mkdtemp(prefix="dbt_migration_"))
        
        self.profiles_dir = profiles_dir or str(self.project_dir / "profiles")
        
        # Ensure directories exist
        self.project_dir.mkdir(parents=True, exist_ok=True)
        Path(self.profiles_dir).mkdir(parents=True, exist_ok=True)
        
        # dbt project structure
        self.models_dir = self.project_dir / "models"
        self.models_dir.mkdir(exist_ok=True)
        
        # Create staging and marts directories
        (self.models_dir / "staging").mkdir(exist_ok=True)
        (self.models_dir / "marts").mkdir(exist_ok=True)
    
    def generate_staging_model(
        self,
        table_name: str,
        source_schema: str,
        target_schema: str,
        column_mappings: Dict[str, Dict[str, Any]],
    ) -> str:
        """Generate a dbt staging model for a table.
        
        Args:
            table_name: Table name
            source_schema: Source schema name
            target_schema: Target schema name
            column_mappings: Column type mappings and transformations
            
        Returns:
            dbt model SQL content
        """
        # Generate column selections with type conversions
        column_selects = []
        
        for col_name, col_info in column_mappings.items():
            source_type = col_info.get("source_type", "").upper()
            target_type = col_info.get("target_type", "").upper()
            
            # Handle type conversions
            if source_type != target_type:
                # Add type casting
                if "INT" in source_type and "INTEGER" in target_type:
                    column_selects.append(f"CAST({col_name} AS INTEGER) AS {col_name}")
                elif "DATETIME" in source_type and "TIMESTAMP" in target_type:
                    column_selects.append(f"CAST({col_name} AS TIMESTAMP) AS {col_name}")
                elif "ENUM" in source_type:
                    # Convert ENUM to VARCHAR
                    column_selects.append(f"CAST({col_name} AS VARCHAR) AS {col_name}")
                else:
                    # Default: keep as is
                    column_selects.append(col_name)
            else:
                column_selects.append(col_name)
        
        columns_sql = ",\n    ".join(column_selects)
        
        model_sql = f"""-- dbt model: staging/{table_name}
{{{{ config(
    materialized='table',
    schema='{target_schema}',
    alias='stg_{table_name}'
) }}}}

SELECT
    {columns_sql}
FROM {{{{ source('source_schema', '{table_name}') }}}}
"""
        
        return model_sql
    
    def generate_marts_model(
        self,
        model_name: str,
        source_tables: List[str],
        transformations: Dict[str, Any],
    ) -> str:
        """Generate a dbt marts model with business logic.
        
        Args:
            model_name: Model name
            source_tables: List of source table names
            transformations: Transformation logic
            
        Returns:
            dbt model SQL content
        """
        # This is a template - actual implementation would parse transformations
        model_sql = f"""-- dbt model: marts/{model_name}
{{{{ config(
    materialized='table',
    schema='marts'
) }}}}

-- Business logic transformations
-- TODO: Add specific transformation logic based on requirements

SELECT
    *
FROM {{{{ ref('stg_{source_tables[0] if source_tables else "unknown"}') }}}}
"""
        
        return model_sql
    
    def create_dbt_project(self, project_name: str = "migration_project") -> bool:
        """Create a dbt project structure.
        
        Args:
            project_name: Project name
            
        Returns:
            True if successful
        """
        try:
            # Create dbt_project.yml
            project_yml = f"""name: '{project_name}'
version: '1.0.0'
config-version: 2

profile: 'migration_profile'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

target-path: "target"
clean-targets:
  - "target"
  - "dbt_packages"

models:
  {project_name}:
    staging:
      +materialized: table
    marts:
      +materialized: table
"""
            
            (self.project_dir / "dbt_project.yml").write_text(project_yml)
            
            # Create profiles.yml
            profiles_dir = Path(self.profiles_dir)
            profiles_dir.mkdir(parents=True, exist_ok=True)
            
            profiles_yml = """migration_profile:
  target: dev
  outputs:
    dev:
      type: postgres
      host: localhost
      user: postgres
      password: postgres
      port: 5432
      dbname: migration_target
      schema: public
"""
            
            (profiles_dir / "profiles.yml").write_text(profiles_yml)
            
            logger.info(f"✅ Created dbt project: {project_name}")
            return True
            
        except Exception as e:
            logger.exception(f"Error creating dbt project: {e}")
            return False
    
    def save_model(self, model_name: str, model_sql: str, model_type: str = "staging") -> bool:
        """Save a dbt model to file.
        
        Args:
            model_name: Model name
            model_sql: Model SQL content
            model_type: Model type ('staging' or 'marts')
            
        Returns:
            True if successful
        """
        try:
            model_dir = self.models_dir / model_type
            model_file = model_dir / f"{model_name}.sql"
            model_file.write_text(model_sql)
            
            logger.info(f"✅ Saved dbt model: {model_type}/{model_name}")
            return True
            
        except Exception as e:
            logger.exception(f"Error saving dbt model: {e}")
            return False
    
    async def run_dbt_models(
        self,
        models: Optional[List[str]] = None,
        full_refresh: bool = False,
    ) -> Dict[str, Any]:
        """Run dbt models.
        
        Args:
            models: Optional list of specific models to run (None = all)
            full_refresh: Whether to do a full refresh
            
        Returns:
            Execution result
        """
        # Check if dbt is available
        if not _check_dbt_available():
            logger.warning("⚠️ dbt is not installed or not in PATH. Skipping dbt transformations.")
            logger.warning("   Install with: pip install dbt-core dbt-postgres")
            return {
                "success": False,
                "error": "dbt is not installed. Install with: pip install dbt-core dbt-postgres",
                "skipped": True,
            }
        
        try:
            # Change to project directory
            original_dir = os.getcwd()
            os.chdir(self.project_dir)
            
            try:
                # Build dbt command
                cmd = ["dbt", "run"]
                
                if models:
                    cmd.extend(["--select"] + models)
                
                if full_refresh:
                    cmd.append("--full-refresh")
                
                # Set profiles directory
                env = os.environ.copy()
                env["DBT_PROFILES_DIR"] = self.profiles_dir
                
                # Run dbt
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=300,  # 5 minute timeout
                )
                
                success = result.returncode == 0
                
                return {
                    "success": success,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "returncode": result.returncode,
                }
                
            finally:
                os.chdir(original_dir)
                
        except FileNotFoundError:
            logger.warning("⚠️ dbt command not found. Skipping dbt transformations.")
            logger.warning("   Install with: pip install dbt-core dbt-postgres")
            return {
                "success": False,
                "error": "dbt command not found. Install with: pip install dbt-core dbt-postgres",
                "skipped": True,
            }
        except subprocess.TimeoutExpired:
            logger.error("dbt run timed out")
            return {
                "success": False,
                "error": "dbt run timed out",
            }
        except Exception as e:
            logger.exception(f"Error running dbt models: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    async def test_dbt_models(
        self,
        models: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Run dbt tests.
        
        Args:
            models: Optional list of specific models to test (None = all)
            
        Returns:
            Test results
        """
        # Check if dbt is available
        if not _check_dbt_available():
            logger.warning("⚠️ dbt is not installed or not in PATH. Skipping dbt tests.")
            return {
                "success": False,
                "error": "dbt is not installed. Install with: pip install dbt-core dbt-postgres",
                "skipped": True,
            }
        
        try:
            original_dir = os.getcwd()
            os.chdir(self.project_dir)
            
            try:
                cmd = ["dbt", "test"]
                
                if models:
                    cmd.extend(["--select"] + models)
                
                env = os.environ.copy()
                env["DBT_PROFILES_DIR"] = self.profiles_dir
                
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=300,
                )
                
                success = result.returncode == 0
                
                return {
                    "success": success,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "returncode": result.returncode,
                }
                
            finally:
                os.chdir(original_dir)
                
        except FileNotFoundError:
            logger.warning("⚠️ dbt command not found. Skipping dbt tests.")
            return {
                "success": False,
                "error": "dbt command not found. Install with: pip install dbt-core dbt-postgres",
                "skipped": True,
            }
        except Exception as e:
            logger.exception(f"Error testing dbt models: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def cleanup(self):
        """Clean up temporary files."""
        try:
            import shutil
            if self.project_dir.exists() and "dbt_migration_" in str(self.project_dir):
                shutil.rmtree(self.project_dir)
                logger.info(f"✅ Cleaned up dbt project directory: {self.project_dir}")
        except Exception as e:
            logger.warning(f"Failed to cleanup dbt project: {e}")
