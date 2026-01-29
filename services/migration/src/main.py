"""Database Migration Service - FastAPI service for MySQL to PostgreSQL migrations."""

import asyncio
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4
from typing import Any
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Header, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .models import (
    StartMigrationRequest,
    MigrationResponse,
    MigrationStatus,
    MigrationStatusResponse,
    ApprovePlanRequest,
    MigrationProgress,
    MigrationStage,
)
from .migration_orchestrator import MigrationOrchestrator
from .airflow.airflow_client import AirflowClient
from .airflow.dag_generator import DAGGenerator
from .database_connectors import MCPDatabaseConnector

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Database Migration Service",
    description="MySQL to PostgreSQL migration service with MCP, dbt, and Airflow",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage for migrations (will be replaced with database in future)
_migrations: Dict[str, Dict] = {}

# In-memory storage for DBT run history
_dbt_run_history: Dict[str, List[Dict]] = {}

# Airflow integration (optional)
_airflow_client: Optional[AirflowClient] = None
_dag_generator = DAGGenerator()

def get_airflow_client() -> Optional[AirflowClient]:
    """Get or create Airflow client."""
    global _airflow_client
    if _airflow_client is None:
        # Note: Airflow webserver is exposed on port 8085 in docker-compose.airflow.yml
        airflow_url = os.getenv("AIRFLOW_WEBSERVER_URL", "http://localhost:8085")
        airflow_user = os.getenv("AIRFLOW_USERNAME", "admin")
        airflow_pass = os.getenv("AIRFLOW_PASSWORD", "admin")
        
        try:
            _airflow_client = AirflowClient(
                base_url=airflow_url,
                username=airflow_user,
                password=airflow_pass,
            )
            logger.info(f"✅ Airflow client initialized: {airflow_url}")
        except Exception as e:
            logger.warning(f"Failed to initialize Airflow client: {e}")
            _airflow_client = None
    
    return _airflow_client


def get_user_id(x_user_id: Optional[str] = Header(None)) -> Optional[str]:
    """Get user ID from header."""
    return x_user_id


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "migration"}


@app.post("/api/migrations/test-connection")
async def test_connection(
    connection: Dict[str, Any],
    db_type: str = Query(..., description="Database type: 'mysql' or 'postgresql'"),
):
    """Test database connection.
    
    Args:
        connection: Database connection info
        db_type: Database type ("mysql" or "postgresql")
    """
    try:
        connector = MCPDatabaseConnector()
        
        if db_type == "mysql":
            result = await connector.connect_mysql(
                host=connection.get("host"),
                port=connection.get("port", 3306),
                database=connection.get("database"),
                user=connection.get("user"),
                password=connection.get("password"),
            )
        elif db_type == "postgresql":
            result = await connector.connect_postgresql(
                host=connection.get("host"),
                port=connection.get("port", 5432),
                database=connection.get("database"),
                user=connection.get("user"),
                password=connection.get("password"),
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported database type: {db_type}"
            )
        
        await connector.close()
        
        if result.get("success"):
            return {"success": True}
        else:
            return {
                "success": False,
                "error": result.get("error", "Connection failed"),
            }
            
    except Exception as e:
        logger.exception(f"Connection test failed: {e}")
        return {
            "success": False,
            "error": str(e),
        }


@app.post("/api/migrations/start", response_model=MigrationResponse)
async def start_migration(
    request: StartMigrationRequest,
    user_id: Optional[str] = Depends(get_user_id),
):
    """Start a new migration.
    
    Creates a migration record and begins the planning phase.
    """
    migration_id = str(uuid4())
    
    logger.info(f"Starting migration {migration_id} from MySQL to PostgreSQL")
    logger.info(f"User: {user_id}, Interface: {request.interface}")
    
    # Create migration record
    migration = {
        "migration_id": migration_id,
        "status": MigrationStatus.PENDING,
        "source_db": request.source_db.dict(),
        "target_db": request.target_db.dict(),
        "include_procedures": request.include_procedures,
        "include_functions": request.include_functions,
        "include_triggers": request.include_triggers,
        "include_views": request.include_views,
        "tables": request.tables,
        "interface": request.interface,
        "user_id": user_id or request.user_id,
        "session_id": request.session_id,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "plan": None,
        "progress": None,
    }
    
    _migrations[migration_id] = migration
    
    # Start migration orchestrator as background task
    orchestrator = MigrationOrchestrator(
        user_id=user_id or request.user_id,
        session_id=request.session_id,
    )
    asyncio.create_task(orchestrator.start_migration(migration_id, request, _migrations))
    
    return MigrationResponse(
        migration_id=migration_id,
        status=MigrationStatus.PENDING,
        created_at=migration["created_at"],
        updated_at=migration["updated_at"],
    )


@app.get("/api/migrations/{migration_id}", response_model=MigrationStatusResponse)
async def get_migration_status(migration_id: str):
    """Get migration status."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    migration = _migrations[migration_id]
    
    return MigrationStatusResponse(
        migration_id=migration_id,
        status=migration["status"],
        plan=migration.get("plan"),
        progress=migration.get("progress"),
        error=migration.get("error"),
    )


@app.post("/api/migrations/{migration_id}/approve")
async def approve_plan(
    migration_id: str,
    request: ApprovePlanRequest,
):
    """Approve a migration plan."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    migration = _migrations[migration_id]
    
    if migration["status"] != MigrationStatus.PLAN_GENERATED:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve plan in status: {migration['status']}"
        )
    
    if request.approved:
        migration["status"] = MigrationStatus.PLAN_APPROVED
        migration["updated_at"] = datetime.utcnow()
        
        # Note: Execution will continue automatically from the orchestrator
        # The orchestrator's start_migration method handles the full workflow
        # including execution after plan generation
        
        return {"status": "approved", "migration_id": migration_id}
    else:
        # Plan rejected, can regenerate
        migration["status"] = MigrationStatus.PENDING
        migration["updated_at"] = datetime.utcnow()
        return {"status": "rejected", "migration_id": migration_id}


@app.post("/api/migrations/{migration_id}/cancel")
async def cancel_migration(migration_id: str):
    """Cancel a running migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    migration = _migrations[migration_id]
    
    if migration["status"] in [MigrationStatus.COMPLETED, MigrationStatus.FAILED, MigrationStatus.CANCELLED]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel migration in status: {migration['status']}"
        )
    
    migration["status"] = MigrationStatus.CANCELLED
    migration["updated_at"] = datetime.utcnow()
    
    return {"status": "cancelled", "migration_id": migration_id}


@app.get("/api/migrations")
async def list_migrations(
    user_id: Optional[str] = Depends(get_user_id),
    limit: int = 50,
):
    """List migrations for a user."""
    user_migrations = [
        m for m in _migrations.values()
        if not user_id or m.get("user_id") == user_id
    ]
    
    # Sort by created_at descending
    user_migrations.sort(key=lambda x: x["created_at"], reverse=True)
    
    return {
        "migrations": [
            {
                "migration_id": m["migration_id"],
                "status": m["status"],
                "created_at": m["created_at"].isoformat(),
                "updated_at": m["updated_at"].isoformat(),
            }
            for m in user_migrations[:limit]
        ],
        "total": len(user_migrations),
    }


# ============================================
# Airflow Integration Endpoints
# ============================================

@app.post("/api/migrations/{migration_id}/create-airflow-dag")
async def create_airflow_dag(migration_id: str):
    """Create an Airflow DAG for a migration.
    
    Generates a DAG file and saves it to the Airflow DAGs directory.
    """
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    migration = _migrations[migration_id]
    
    # Generate DAG code
    dag_code = _dag_generator.generate_migration_dag(
        migration_id=migration_id,
        source_db=migration["source_db"],
        target_db=migration["target_db"],
        options={
            "include_procedures": migration.get("include_procedures", True),
            "include_functions": migration.get("include_functions", True),
            "include_triggers": migration.get("include_triggers", True),
            "include_views": migration.get("include_views", True),
            "tables": migration.get("tables"),
        },
    )
    
    # Save DAG to file
    dags_dir = os.getenv("AIRFLOW_DAGS_DIR", "/opt/airflow/dags")
    dag_file = _dag_generator.save_dag(dag_code, migration_id, dags_dir)
    
    return {
        "status": "created",
        "migration_id": migration_id,
        "dag_id": f"migration_{migration_id}",
        "dag_file": dag_file,
    }


@app.post("/api/migrations/{migration_id}/trigger-airflow-dag")
async def trigger_airflow_dag(migration_id: str):
    """Trigger an Airflow DAG for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    airflow_client = get_airflow_client()
    if not airflow_client:
        raise HTTPException(
            status_code=503,
            detail="Airflow is not configured or unavailable"
        )
    
    # Use the static DAG ID - migration_id is passed as configuration
    dag_id = "database_migration"
    
    # Get migration details for DAG configuration
    migration_data = _migrations[migration_id]
    
    try:
        # Unpause DAG first (DAGs are paused by default)
        try:
            airflow_client.unpause_dag(dag_id)
        except Exception as e:
            logger.warning(f"Could not unpause DAG (may already be unpaused): {e}")
        
        # Trigger DAG with migration configuration
        result = airflow_client.trigger_dag(
            dag_id=dag_id,
            conf={
                "migration_id": migration_id,
                "direction": migration_data.get("direction", "mysql_to_postgres"),
                "source_db": migration_data.get("source_db"),
                "target_db": migration_data.get("target_db"),
                "options": {
                    "include_procedures": migration_data.get("include_procedures", True),
                    "include_functions": migration_data.get("include_functions", True),
                    "include_triggers": migration_data.get("include_triggers", True),
                    "include_views": migration_data.get("include_views", True),
                    "tables": migration_data.get("tables"),
                },
            },
            run_id=f"migration_{migration_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
        )
        
        return {
            "success": True,
            "status": "triggered",
            "migration_id": migration_id,
            "dag_id": dag_id,
            "dag_run_id": result.get("dag_run_id"),
        }
        
    except Exception as e:
        logger.exception(f"Failed to trigger Airflow DAG: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to trigger DAG: {str(e)}"
        )


@app.get("/api/migrations/{migration_id}/airflow-status")
async def get_airflow_status(migration_id: str):
    """Get Airflow DAG run status for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    airflow_client = get_airflow_client()
    if not airflow_client:
        raise HTTPException(
            status_code=503,
            detail="Airflow is not configured or unavailable"
        )
    
    # Use the static DAG ID
    dag_id = "database_migration"
    
    try:
        # Get DAG runs and filter by migration_id in run_id
        dag_runs = airflow_client.list_dag_runs(dag_id, limit=20)
        
        # Find runs for this specific migration (run_id contains migration_id)
        migration_runs = [
            run for run in dag_runs 
            if migration_id in run.get("dag_run_id", "")
        ]
        
        if not migration_runs:
            return {
                "status": "no_runs",
                "migration_id": migration_id,
                "dag_id": dag_id,
            }
        
        latest_run = migration_runs[0]
        
        return {
            "status": "found",
            "migration_id": migration_id,
            "dag_id": dag_id,
            "dag_run": {
                "dag_run_id": latest_run.get("dag_run_id"),
                "state": latest_run.get("state"),
                "start_date": latest_run.get("start_date"),
                "end_date": latest_run.get("end_date"),
            },
        }
        
    except Exception as e:
        logger.exception(f"Failed to get Airflow status: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get Airflow status: {str(e)}"
        )


# ============================================
# DBT Integration Endpoints
# ============================================

@app.get("/api/migrations/{migration_id}/dbt/project")
async def get_dbt_project(migration_id: str):
    """Get DBT project details for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    # Use persistent DBT project directory
    migration_data = _migrations[migration_id]
    dbt_project_dir = migration_data.get("dbt_project_dir")
    
    if not dbt_project_dir:
        base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
        dbt_project_dir = base_dir / f"migration_{migration_id.replace('-', '_')}"
    else:
        dbt_project_dir = Path(dbt_project_dir)
    
    if not dbt_project_dir.exists():
        return None
    
    # Get models from the project
    models = []
    models_dir = dbt_project_dir / "models"
    if models_dir.exists():
        for model_file in models_dir.rglob("*.sql"):
            model_name = model_file.stem
            models.append({
                "name": model_name,
                "path": str(model_file.relative_to(dbt_project_dir)),
                "materialized": "table" if "staging" in str(model_file) else "view",
            })
    
    return {
        "project_name": f"migration_{migration_id}",
        "migration_id": migration_id,
        "models": models,
        "git_branch": "main",
        "git_status": "clean",
    }


@app.post("/api/migrations/{migration_id}/dbt/run")
async def run_dbt_models(migration_id: str, options: Dict[str, Any] = None):
    """Run DBT models for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    run_id = str(uuid4())[:8]
    started_at = datetime.utcnow()
    
    try:
        from .dbt_integration import DBTIntegration
        
        # Get the DBT project directory from migration data or use default location
        migration_data = _migrations[migration_id]
        project_dir = migration_data.get("dbt_project_dir")
        
        if not project_dir:
            # Fallback to default location
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_dir = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        dbt_integration = DBTIntegration(
            project_dir=str(project_dir),
            migration_id=migration_id,
        )
        
        options = options or {}
        result = await dbt_integration.run_dbt_models(
            models=options.get("models"),
            full_refresh=options.get("full_refresh", False),
        )
        
        finished_at = datetime.utcnow()
        run_result = {
            "run_id": run_id,
            "type": "run",
            "success": result.get("success", False),
            "models_run": result.get("models_run", 0),
            "models_success": result.get("models_success", 0),
            "models_failed": result.get("models_failed", 0),
            "logs": result.get("logs"),
            "error": result.get("error"),
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
            "duration_seconds": (finished_at - started_at).total_seconds(),
        }
        
        # Store in run history
        if migration_id not in _dbt_run_history:
            _dbt_run_history[migration_id] = []
        _dbt_run_history[migration_id].insert(0, run_result)
        
        return run_result
    except Exception as e:
        logger.exception(f"Failed to run DBT models: {e}")
        finished_at = datetime.utcnow()
        error_result = {
            "run_id": run_id,
            "type": "run",
            "success": False,
            "models_run": 0,
            "models_success": 0,
            "models_failed": 0,
            "error": str(e),
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
            "duration_seconds": (finished_at - started_at).total_seconds(),
        }
        
        # Store failed run in history
        if migration_id not in _dbt_run_history:
            _dbt_run_history[migration_id] = []
        _dbt_run_history[migration_id].insert(0, error_result)
        
        return error_result


@app.post("/api/migrations/{migration_id}/dbt/test")
async def run_dbt_tests(migration_id: str):
    """Run DBT tests for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    try:
        from .dbt_integration import DBTIntegration
        
        # Get the DBT project directory from migration data or use default location
        migration_data = _migrations[migration_id]
        project_dir = migration_data.get("dbt_project_dir")
        
        if not project_dir:
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_dir = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        dbt_integration = DBTIntegration(
            project_dir=str(project_dir),
            migration_id=migration_id,
        )
        
        result = await dbt_integration.run_dbt_tests()
        
        return {
            "success": result.get("success", False),
            "models_run": 0,
            "models_success": 0,
            "models_failed": 0,
            "test_results": result.get("test_results"),
            "error": result.get("error"),
        }
    except Exception as e:
        logger.exception(f"Failed to run DBT tests: {e}")
        return {
            "success": False,
            "models_run": 0,
            "models_success": 0,
            "models_failed": 0,
            "error": str(e),
        }


@app.post("/api/migrations/{migration_id}/dbt/docs")
async def generate_dbt_docs(migration_id: str):
    """Generate DBT documentation for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    try:
        from .dbt_integration import DBTIntegration
        
        # Get the DBT project directory from migration data or use default location
        migration_data = _migrations[migration_id]
        project_dir = migration_data.get("dbt_project_dir")
        
        if not project_dir:
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_dir = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        dbt_integration = DBTIntegration(
            project_dir=str(project_dir),
            migration_id=migration_id,
        )
        
        result = await dbt_integration.generate_docs()
        
        return {
            "success": result.get("success", False),
            "docs_url": result.get("docs_url"),
            "error": result.get("error"),
        }
    except Exception as e:
        logger.exception(f"Failed to generate DBT docs: {e}")
        return {
            "success": False,
            "error": str(e),
        }


@app.get("/api/migrations/{migration_id}/dbt/run-history")
async def get_dbt_run_history(migration_id: str, limit: int = 20):
    """Get DBT run history for a migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    history = _dbt_run_history.get(migration_id, [])
    
    return {
        "runs": history[:limit],
        "total": len(history),
    }


# ============================================
# DBT Git Integration Endpoints
# ============================================

@app.get("/api/migrations/{migration_id}/dbt/git/status")
async def get_dbt_git_status(migration_id: str):
    """Get Git status for a DBT project."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    try:
        from .dbt_git_integration import DBTGitIntegration
        
        # Use persistent DBT project directory
        migration_data = _migrations[migration_id]
        project_path = migration_data.get("dbt_project_dir")
        
        if not project_path:
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_path = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        if not Path(project_path).exists():
            return {
                "branch": "main",
                "status": "clean",
                "modified_files": [],
                "untracked_files": [],
            }
        
        git_integration = DBTGitIntegration(str(project_path))
        status = git_integration.get_status()
        
        return {
            "branch": status.get("branch", "main"),
            "status": "modified" if status.get("modified_files") or status.get("untracked_files") else "clean",
            "modified_files": status.get("modified_files", []),
            "untracked_files": status.get("untracked_files", []),
        }
    except Exception as e:
        logger.exception(f"Failed to get Git status: {e}")
        return {
            "branch": "main",
            "status": "clean",
            "modified_files": [],
            "untracked_files": [],
        }


@app.post("/api/migrations/{migration_id}/dbt/git/commit")
async def commit_dbt_changes(migration_id: str, request: Dict[str, Any]):
    """Commit DBT changes to Git."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    try:
        from .dbt_git_integration import DBTGitIntegration
        
        # Use persistent DBT project directory
        migration_data = _migrations[migration_id]
        project_path = migration_data.get("dbt_project_dir")
        
        if not project_path:
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_path = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        if not Path(project_path).exists():
            raise HTTPException(status_code=404, detail="DBT project not found")
        
        git_integration = DBTGitIntegration(str(project_path))
        
        # Initialize repository if needed
        git_integration.init_repository()
        
        message = request.get("message", f"DBT changes for migration {migration_id}")
        files = request.get("files")
        
        result = git_integration.commit_changes(
            message=message,
            files=files,
        )
        
        if not result.get("success"):
            return {
                "sha": "",
                "message": message,
                "author": "Migration Service",
                "date": datetime.utcnow().isoformat(),
                "files_changed": [],
                "error": result.get("error", "No changes to commit"),
            }
        
        return {
            "sha": result.get("commit_hash", ""),
            "message": message,
            "author": "Migration Service",
            "date": datetime.utcnow().isoformat(),
            "files_changed": [],
        }
    except Exception as e:
        logger.exception(f"Failed to commit changes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/migrations/{migration_id}/dbt/git/pull-request")
async def create_dbt_pull_request(migration_id: str, request: Dict[str, Any]):
    """Create a pull request for DBT changes."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    try:
        from .dbt_git_integration import DBTGitIntegration
        
        # Use persistent DBT project directory
        migration_data = _migrations[migration_id]
        project_path = migration_data.get("dbt_project_dir")
        
        if not project_path:
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_path = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        if not Path(project_path).exists():
            raise HTTPException(status_code=404, detail="DBT project not found")
        
        # Check GitHub configuration
        github_token = os.getenv("GITHUB_TOKEN")
        github_owner = os.getenv("GITHUB_REPO_OWNER")
        github_repo = os.getenv("GITHUB_REPO_NAME")
        
        logger.info(f"GitHub config: token={'set' if github_token else 'NOT SET'}, owner={github_owner}, repo={github_repo}")
        
        if not github_token:
            raise HTTPException(status_code=400, detail="GITHUB_TOKEN environment variable is not set")
        if not github_owner or not github_repo:
            raise HTTPException(status_code=400, detail="GITHUB_REPO_OWNER and GITHUB_REPO_NAME must be set")
        
        git_integration = DBTGitIntegration(
            project_path=str(project_path),
            github_token=github_token,
            repo_owner=github_owner,
            repo_name=github_repo,
        )
        
        title = request.get("title", f"DBT changes for migration {migration_id}")
        description = request.get("description", "")
        
        # Initialize repository if needed
        init_result = git_integration.init_repository()
        logger.info(f"Repository init result: {init_result}")
        
        # Create a branch for this migration
        branch_name = f"migration/{migration_id}"
        branch_result = git_integration.create_branch(branch_name)
        logger.info(f"Branch creation result: {branch_result}")
        
        if not branch_result.get("success"):
            raise HTTPException(status_code=500, detail=f"Failed to create branch: {branch_result.get('error')}")
        
        # Commit any uncommitted changes
        status = git_integration.get_status()
        if status.get("has_changes"):
            logger.info(f"Committing uncommitted changes: {status.get('modified_files')}, {status.get('untracked_files')}")
            commit_result = git_integration.commit_changes(f"DBT changes for migration {migration_id}")
            logger.info(f"Commit result: {commit_result}")
        
        # Push the branch
        push_result = git_integration.push_branch(branch_name)
        logger.info(f"Push result: {push_result}")
        
        if not push_result.get("success"):
            error_msg = push_result.get("error", "Unknown push error")
            logger.error(f"Failed to push branch: {error_msg}")
            raise HTTPException(status_code=500, detail=f"Failed to push branch: {error_msg}")
        
        # Create PR via GitHub API
        pr_body = description or f"""## Migration PR

This PR contains DBT model changes for migration `{migration_id}`.

### Changes
- DBT models for data transformation
- Schema definitions
- Tests and validations

### Checklist
- [ ] Models reviewed
- [ ] Tests pass
- [ ] Documentation updated
"""
        
        result = await git_integration.create_pull_request(
            title=title,
            body=pr_body,
            head_branch=branch_name,
            base_branch="main",
        )
        
        if result.get("success"):
            return {
                "number": result.get("pr_number", 0),
                "title": title,
                "state": "open",
                "url": result.get("pr_url", ""),
                "created_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat(),
            }
        else:
            raise HTTPException(status_code=500, detail=result.get("error", "Failed to create PR"))
    except Exception as e:
        logger.exception(f"Failed to create pull request: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/migrations/{migration_id}/dbt/git/pull-request")
async def get_dbt_pull_request_status(migration_id: str):
    """Get pull request status for a DBT migration."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    # This would typically check GitHub API for PR status
    # For now, return null if no PR exists
    return None


@app.get("/api/migrations/{migration_id}/dbt/git/commits")
async def get_dbt_commit_history(migration_id: str, limit: int = 10):
    """Get Git commit history for a DBT project."""
    if migration_id not in _migrations:
        raise HTTPException(status_code=404, detail="Migration not found")
    
    try:
        from .dbt_git_integration import DBTGitIntegration
        
        # Use persistent DBT project directory
        migration_data = _migrations[migration_id]
        project_path = migration_data.get("dbt_project_dir")
        
        if not project_path:
            base_dir = Path(os.getenv("DBT_PROJECTS_DIR", "./dbt_projects"))
            project_path = base_dir / f"migration_{migration_id.replace('-', '_')}"
        
        if not Path(project_path).exists():
            return {"commits": []}
        
        git_integration = DBTGitIntegration(str(project_path))
        commits = git_integration.get_commit_history(limit=limit)
        
        return {"commits": commits}
    except Exception as e:
        logger.exception(f"Failed to get commit history: {e}")
        return {"commits": []}


# ============================================
# Airflow DAG List Endpoint
# ============================================

@app.get("/api/airflow/dags")
async def list_airflow_dags():
    """List all Airflow DAGs."""
    airflow_client = get_airflow_client()
    if not airflow_client:
        return {"dags": [], "total_entries": 0}
    
    try:
        dags = airflow_client.list_dags()
        return {
            "dags": [
                {
                    "dag_id": dag.get("dag_id"),
                    "description": dag.get("description"),
                    "is_paused": dag.get("is_paused", True),
                    "is_active": dag.get("is_active", False),
                    "tags": dag.get("tags", []),
                }
                for dag in dags
            ],
            "total_entries": len(dags),
        }
    except Exception as e:
        logger.exception(f"Failed to list DAGs: {e}")
        return {"dags": [], "total_entries": 0}


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("MIGRATION_SERVICE_PORT", "8011"))
    uvicorn.run(app, host="0.0.0.0", port=port)
