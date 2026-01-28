"""DBT MCP Server - Integration with DBT for data transformations.

This server provides tools for managing DBT projects, running models,
testing, documentation, and Git integration for version control.
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .base import BaseMCPServer, create_tool_schema

logger = logging.getLogger(__name__)


class DBTMCPServer(BaseMCPServer):
    """MCP Server for DBT (Data Build Tool) integration."""

    name = "dbt-mcp"
    description = "DBT integration for data transformations, model management, and version control"
    version = "1.0.0"

    def __init__(self):
        super().__init__()
        # Default DBT paths
        self.dbt_projects_dir = os.getenv(
            "DBT_PROJECT_DIR", 
            "/opt/airflow/dags/dbt_projects"
        )
        self.dbt_profiles_dir = os.getenv(
            "DBT_PROFILES_DIR",
            "/opt/airflow/dags/dbt_profiles"
        )
        self.templates_dir = os.path.join(self.dbt_projects_dir, "templates")

    @property
    def tools(self) -> list[dict[str, Any]]:
        """Return list of DBT tools."""
        return [
            create_tool_schema(
                name="create_dbt_project",
                description="Create a new DBT project for a migration. Sets up the project structure with models, macros, and configuration.",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                    "migration_id": {"type": "string", "description": "Migration ID to associate with this project"},
                    "target_type": {
                        "type": "string",
                        "description": "Target database type",
                        "enum": ["postgres", "mysql", "bigquery"]
                    },
                    "target_host": {"type": "string", "description": "Target database host"},
                    "target_port": {"type": "integer", "description": "Target database port"},
                    "target_database": {"type": "string", "description": "Target database name"},
                    "target_schema": {"type": "string", "description": "Target schema name"},
                    "target_user": {"type": "string", "description": "Target database user"},
                    "target_password": {"type": "string", "description": "Target database password"},
                },
                required=["user_id", "project_name", "migration_id", "target_type"]
            ),
            create_tool_schema(
                name="list_dbt_projects",
                description="List all DBT projects available in the system",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                },
                required=["user_id"]
            ),
            create_tool_schema(
                name="list_dbt_models",
                description="List all models in a DBT project",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                },
                required=["user_id", "project_name"]
            ),
            create_tool_schema(
                name="create_dbt_model",
                description="Create a new DBT model (SQL file) in a project",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                    "model_name": {"type": "string", "description": "Name of the model (without .sql extension)"},
                    "model_type": {
                        "type": "string",
                        "description": "Type of model",
                        "enum": ["staging", "intermediate", "marts"]
                    },
                    "sql_content": {"type": "string", "description": "SQL content for the model"},
                    "description": {"type": "string", "description": "Description of the model"},
                },
                required=["user_id", "project_name", "model_name", "model_type", "sql_content"]
            ),
            create_tool_schema(
                name="run_dbt_model",
                description="Run a specific DBT model or all models in a project",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                    "model_name": {"type": "string", "description": "Specific model to run (optional, runs all if not specified)"},
                    "full_refresh": {"type": "boolean", "description": "Whether to do a full refresh", "default": False},
                    "target": {"type": "string", "description": "Target environment (dev/prod)", "default": "dev"},
                },
                required=["user_id", "project_name"]
            ),
            create_tool_schema(
                name="test_dbt_model",
                description="Run DBT tests on models",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                    "model_name": {"type": "string", "description": "Specific model to test (optional, tests all if not specified)"},
                },
                required=["user_id", "project_name"]
            ),
            create_tool_schema(
                name="compile_dbt",
                description="Compile DBT models without executing them. Useful for validating SQL syntax.",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                    "model_name": {"type": "string", "description": "Specific model to compile (optional)"},
                },
                required=["user_id", "project_name"]
            ),
            create_tool_schema(
                name="generate_dbt_docs",
                description="Generate DBT documentation for a project",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                },
                required=["user_id", "project_name"]
            ),
            create_tool_schema(
                name="get_dbt_model_lineage",
                description="Get the lineage (dependencies) of a DBT model",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                    "model_name": {"type": "string", "description": "Name of the model"},
                },
                required=["user_id", "project_name", "model_name"]
            ),
            create_tool_schema(
                name="get_dbt_run_results",
                description="Get the results of the last DBT run",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                },
                required=["user_id", "project_name"]
            ),
            create_tool_schema(
                name="validate_dbt_project",
                description="Validate a DBT project configuration and connections",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "project_name": {"type": "string", "description": "Name of the DBT project"},
                },
                required=["user_id", "project_name"]
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "create_dbt_project": self._create_project,
            "list_dbt_projects": self._list_projects,
            "list_dbt_models": self._list_models,
            "create_dbt_model": self._create_model,
            "run_dbt_model": self._run_model,
            "test_dbt_model": self._test_model,
            "compile_dbt": self._compile,
            "generate_dbt_docs": self._generate_docs,
            "get_dbt_model_lineage": self._get_lineage,
            "get_dbt_run_results": self._get_run_results,
            "validate_dbt_project": self._validate_project,
        }

        handler = handlers.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}

        try:
            return await handler(**arguments)
        except Exception as e:
            logger.exception(f"Error executing {tool_name}: {e}")
            return {"error": str(e)}

    def _get_project_path(self, project_name: str) -> Path:
        """Get the path to a DBT project."""
        return Path(self.dbt_projects_dir) / "migrations" / project_name

    def _check_dbt_available(self) -> bool:
        """Check if dbt is available in PATH."""
        return shutil.which("dbt") is not None

    async def _create_project(
        self,
        user_id: str,
        project_name: str,
        migration_id: str,
        target_type: str,
        target_host: str = "localhost",
        target_port: int = None,
        target_database: str = "migration_target",
        target_schema: str = "public",
        target_user: str = None,
        target_password: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """Create a new DBT project."""
        project_path = self._get_project_path(project_name)
        
        # Set default ports
        if target_port is None:
            target_port = {"postgres": 5432, "mysql": 3306, "bigquery": None}.get(target_type, 5432)

        try:
            # Create project directory
            project_path.mkdir(parents=True, exist_ok=True)

            # Create directory structure
            (project_path / "models" / "staging").mkdir(parents=True, exist_ok=True)
            (project_path / "models" / "intermediate").mkdir(parents=True, exist_ok=True)
            (project_path / "models" / "marts").mkdir(parents=True, exist_ok=True)
            (project_path / "macros").mkdir(exist_ok=True)
            (project_path / "tests").mkdir(exist_ok=True)
            (project_path / "seeds").mkdir(exist_ok=True)
            (project_path / "snapshots").mkdir(exist_ok=True)
            (project_path / "analyses").mkdir(exist_ok=True)
            (project_path / "docs").mkdir(exist_ok=True)
            (project_path / "profiles").mkdir(exist_ok=True)

            # Create dbt_project.yml
            dbt_project_yml = f"""name: '{project_name}'
version: '1.0.0'
config-version: 2

profile: '{project_name}_profile'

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
      +materialized: view
      +schema: staging
    intermediate:
      +materialized: ephemeral
    marts:
      +materialized: table
      +schema: marts

vars:
  migration_id: '{migration_id}'
  source_schema: 'source'
  target_schema: '{target_schema}'
"""
            (project_path / "dbt_project.yml").write_text(dbt_project_yml)

            # Create profiles.yml
            if target_type == "postgres":
                profiles_yml = f"""{project_name}_profile:
  target: dev
  outputs:
    dev:
      type: postgres
      host: {target_host}
      port: {target_port}
      user: {target_user or 'postgres'}
      password: {target_password or 'postgres'}
      dbname: {target_database}
      schema: {target_schema}
      threads: 4
"""
            elif target_type == "mysql":
                profiles_yml = f"""{project_name}_profile:
  target: dev
  outputs:
    dev:
      type: mysql
      host: {target_host}
      port: {target_port}
      user: {target_user or 'root'}
      password: {target_password or 'root'}
      schema: {target_database}
      threads: 4
      charset: utf8mb4
"""
            else:
                profiles_yml = f"""{project_name}_profile:
  target: dev
  outputs:
    dev:
      type: {target_type}
      # Configure additional settings as needed
"""

            (project_path / "profiles" / "profiles.yml").write_text(profiles_yml)

            # Copy macros from templates if available
            templates_macros = Path(self.templates_dir) / "macros"
            if templates_macros.exists():
                for macro_file in templates_macros.glob("*.sql"):
                    shutil.copy(macro_file, project_path / "macros")

            # Create schema.yml
            schema_yml = """version: 2

sources:
  - name: source_db
    description: "Source database for migration"
    tables: []

models: []
"""
            (project_path / "models" / "schema.yml").write_text(schema_yml)

            logger.info(f"Created DBT project: {project_name} at {project_path}")

            return {
                "success": True,
                "project_name": project_name,
                "project_path": str(project_path),
                "migration_id": migration_id,
                "target_type": target_type,
                "message": f"DBT project '{project_name}' created successfully"
            }

        except Exception as e:
            logger.exception(f"Error creating DBT project: {e}")
            return {"error": str(e)}

    async def _list_projects(self, user_id: str, **kwargs) -> dict[str, Any]:
        """List all DBT projects."""
        migrations_dir = Path(self.dbt_projects_dir) / "migrations"
        
        if not migrations_dir.exists():
            return {"projects": [], "count": 0}

        projects = []
        for project_dir in migrations_dir.iterdir():
            if project_dir.is_dir() and (project_dir / "dbt_project.yml").exists():
                # Get project metadata
                try:
                    import yaml
                    with open(project_dir / "dbt_project.yml") as f:
                        config = yaml.safe_load(f)
                    projects.append({
                        "name": project_dir.name,
                        "path": str(project_dir),
                        "version": config.get("version", "1.0.0"),
                        "profile": config.get("profile", "default"),
                    })
                except Exception:
                    projects.append({
                        "name": project_dir.name,
                        "path": str(project_dir),
                    })

        return {"projects": projects, "count": len(projects)}

    async def _list_models(self, user_id: str, project_name: str, **kwargs) -> dict[str, Any]:
        """List all models in a project."""
        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        models = []
        models_dir = project_path / "models"
        
        for model_file in models_dir.rglob("*.sql"):
            relative_path = model_file.relative_to(models_dir)
            model_type = relative_path.parts[0] if len(relative_path.parts) > 1 else "root"
            
            models.append({
                "name": model_file.stem,
                "path": str(relative_path),
                "type": model_type,
                "full_path": str(model_file),
            })

        return {"models": models, "count": len(models), "project": project_name}

    async def _create_model(
        self,
        user_id: str,
        project_name: str,
        model_name: str,
        model_type: str,
        sql_content: str,
        description: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """Create a new DBT model."""
        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        model_dir = project_path / "models" / model_type
        model_dir.mkdir(parents=True, exist_ok=True)

        model_file = model_dir / f"{model_name}.sql"

        # Add description comment if provided
        if description:
            sql_content = f"-- {description}\n\n{sql_content}"

        model_file.write_text(sql_content)

        logger.info(f"Created DBT model: {model_name} in {project_name}/{model_type}")

        return {
            "success": True,
            "model_name": model_name,
            "model_type": model_type,
            "path": str(model_file),
            "message": f"Model '{model_name}' created successfully"
        }

    async def _run_model(
        self,
        user_id: str,
        project_name: str,
        model_name: str = None,
        full_refresh: bool = False,
        target: str = "dev",
        **kwargs
    ) -> dict[str, Any]:
        """Run DBT models."""
        if not self._check_dbt_available():
            return {"error": "DBT is not installed or not in PATH"}

        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        cmd = ["dbt", "run", "--target", target]
        
        if model_name:
            cmd.extend(["--select", model_name])
        
        if full_refresh:
            cmd.append("--full-refresh")

        try:
            env = os.environ.copy()
            env["DBT_PROFILES_DIR"] = str(project_path / "profiles")

            result = subprocess.run(
                cmd,
                cwd=str(project_path),
                capture_output=True,
                text=True,
                env=env,
                timeout=600,
            )

            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
                "command": " ".join(cmd),
            }

        except subprocess.TimeoutExpired:
            return {"error": "DBT run timed out after 10 minutes"}
        except Exception as e:
            return {"error": str(e)}

    async def _test_model(
        self,
        user_id: str,
        project_name: str,
        model_name: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """Run DBT tests."""
        if not self._check_dbt_available():
            return {"error": "DBT is not installed or not in PATH"}

        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        cmd = ["dbt", "test"]
        
        if model_name:
            cmd.extend(["--select", model_name])

        try:
            env = os.environ.copy()
            env["DBT_PROFILES_DIR"] = str(project_path / "profiles")

            result = subprocess.run(
                cmd,
                cwd=str(project_path),
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )

            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
            }

        except subprocess.TimeoutExpired:
            return {"error": "DBT test timed out"}
        except Exception as e:
            return {"error": str(e)}

    async def _compile(
        self,
        user_id: str,
        project_name: str,
        model_name: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """Compile DBT models."""
        if not self._check_dbt_available():
            return {"error": "DBT is not installed or not in PATH"}

        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        cmd = ["dbt", "compile"]
        
        if model_name:
            cmd.extend(["--select", model_name])

        try:
            env = os.environ.copy()
            env["DBT_PROFILES_DIR"] = str(project_path / "profiles")

            result = subprocess.run(
                cmd,
                cwd=str(project_path),
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )

            # Get compiled SQL if available
            compiled_sql = None
            if model_name and result.returncode == 0:
                compiled_path = project_path / "target" / "compiled" / project_name / "models"
                for sql_file in compiled_path.rglob(f"{model_name}.sql"):
                    compiled_sql = sql_file.read_text()
                    break

            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "compiled_sql": compiled_sql,
            }

        except Exception as e:
            return {"error": str(e)}

    async def _generate_docs(
        self,
        user_id: str,
        project_name: str,
        **kwargs
    ) -> dict[str, Any]:
        """Generate DBT documentation."""
        if not self._check_dbt_available():
            return {"error": "DBT is not installed or not in PATH"}

        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        try:
            env = os.environ.copy()
            env["DBT_PROFILES_DIR"] = str(project_path / "profiles")

            # Generate docs
            result = subprocess.run(
                ["dbt", "docs", "generate"],
                cwd=str(project_path),
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )

            if result.returncode != 0:
                return {
                    "success": False,
                    "error": result.stderr,
                }

            docs_path = project_path / "target"
            
            return {
                "success": True,
                "docs_path": str(docs_path),
                "message": "Documentation generated successfully. Run 'dbt docs serve' to view.",
            }

        except Exception as e:
            return {"error": str(e)}

    async def _get_lineage(
        self,
        user_id: str,
        project_name: str,
        model_name: str,
        **kwargs
    ) -> dict[str, Any]:
        """Get model lineage/dependencies."""
        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        # Parse manifest.json if it exists
        manifest_path = project_path / "target" / "manifest.json"
        
        if not manifest_path.exists():
            return {"error": "Manifest not found. Run 'dbt compile' first."}

        try:
            with open(manifest_path) as f:
                manifest = json.load(f)

            # Find the model
            model_key = None
            for key in manifest.get("nodes", {}):
                if key.endswith(f".{model_name}"):
                    model_key = key
                    break

            if not model_key:
                return {"error": f"Model '{model_name}' not found in manifest"}

            node = manifest["nodes"][model_key]
            
            return {
                "model": model_name,
                "depends_on": node.get("depends_on", {}),
                "refs": node.get("refs", []),
                "sources": node.get("sources", []),
                "description": node.get("description", ""),
                "columns": node.get("columns", {}),
            }

        except Exception as e:
            return {"error": str(e)}

    async def _get_run_results(
        self,
        user_id: str,
        project_name: str,
        **kwargs
    ) -> dict[str, Any]:
        """Get last run results."""
        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        run_results_path = project_path / "target" / "run_results.json"
        
        if not run_results_path.exists():
            return {"error": "No run results found. Run 'dbt run' first."}

        try:
            with open(run_results_path) as f:
                results = json.load(f)

            summary = {
                "elapsed_time": results.get("elapsed_time"),
                "generated_at": results.get("metadata", {}).get("generated_at"),
                "total": len(results.get("results", [])),
                "success": sum(1 for r in results.get("results", []) if r.get("status") == "success"),
                "error": sum(1 for r in results.get("results", []) if r.get("status") == "error"),
                "skipped": sum(1 for r in results.get("results", []) if r.get("status") == "skipped"),
            }

            return {
                "summary": summary,
                "results": results.get("results", []),
            }

        except Exception as e:
            return {"error": str(e)}

    async def _validate_project(
        self,
        user_id: str,
        project_name: str,
        **kwargs
    ) -> dict[str, Any]:
        """Validate DBT project configuration."""
        if not self._check_dbt_available():
            return {"error": "DBT is not installed or not in PATH"}

        project_path = self._get_project_path(project_name)
        
        if not project_path.exists():
            return {"error": f"Project '{project_name}' not found"}

        try:
            env = os.environ.copy()
            env["DBT_PROFILES_DIR"] = str(project_path / "profiles")

            # Run dbt debug
            result = subprocess.run(
                ["dbt", "debug"],
                cwd=str(project_path),
                capture_output=True,
                text=True,
                env=env,
                timeout=60,
            )

            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "valid": "All checks passed" in result.stdout,
            }

        except Exception as e:
            return {"error": str(e)}


# Create server instance
server = DBTMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("DBT_MCP_PORT", "8031"))
    uvicorn.run(app, host="0.0.0.0", port=port)
