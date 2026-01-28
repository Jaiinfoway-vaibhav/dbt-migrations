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

# Airflow integration (optional)
_airflow_client: Optional[AirflowClient] = None
_dag_generator = DAGGenerator()

def get_airflow_client() -> Optional[AirflowClient]:
    """Get or create Airflow client."""
    global _airflow_client
    if _airflow_client is None:
        airflow_url = os.getenv("AIRFLOW_WEBSERVER_URL", "http://localhost:8080")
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
    
    dag_id = f"migration_{migration_id}"
    
    try:
        # Trigger DAG
        result = airflow_client.trigger_dag(
            dag_id=dag_id,
            conf={
                "migration_id": migration_id,
            },
            run_id=f"migration_{migration_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
        )
        
        return {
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
    
    dag_id = f"migration_{migration_id}"
    
    try:
        # Get latest DAG run
        dag_runs = airflow_client.list_dag_runs(dag_id, limit=1)
        
        if not dag_runs:
            return {
                "status": "no_runs",
                "migration_id": migration_id,
                "dag_id": dag_id,
            }
        
        latest_run = dag_runs[0]
        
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


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("MIGRATION_SERVICE_PORT", "8011"))
    uvicorn.run(app, host="0.0.0.0", port=port)
