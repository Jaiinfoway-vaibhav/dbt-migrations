"""Pydantic models for migration service API requests and responses."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MigrationStatus(str, Enum):
    """Migration status states."""
    PENDING = "pending"
    PLANNING = "planning"
    PLAN_GENERATED = "plan_generated"
    PLAN_APPROVED = "plan_approved"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ROLLED_BACK = "rolled_back"


class MigrationStage(str, Enum):
    """Migration execution stages."""
    SCHEMA_ANALYSIS = "schema_analysis"
    PLAN_GENERATION = "plan_generation"
    SCHEMA_MIGRATION = "schema_migration"
    DATA_MIGRATION = "data_migration"
    DBT_TRANSFORMATION = "dbt_transformation"
    PROCEDURE_MIGRATION = "procedure_migration"
    VALIDATION = "validation"


class DatabaseConnection(BaseModel):
    """Database connection configuration."""
    host: str = Field(..., description="Database host")
    port: int = Field(..., description="Database port")
    database: str = Field(..., description="Database name")
    user: str = Field(..., description="Database user")
    password: str = Field(..., description="Database password")
    ssl_mode: Optional[str] = Field(None, description="SSL mode (optional)")
    extra_params: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Extra connection parameters")


class StartMigrationRequest(BaseModel):
    """Request to start a new migration."""
    source_db: DatabaseConnection = Field(..., description="Source database connection (MySQL)")
    target_db: DatabaseConnection = Field(..., description="Target database connection (PostgreSQL)")
    include_procedures: bool = Field(True, description="Include stored procedures in migration")
    include_functions: bool = Field(True, description="Include functions in migration")
    include_triggers: bool = Field(True, description="Include triggers in migration")
    include_views: bool = Field(True, description="Include views in migration")
    tables: Optional[List[str]] = Field(None, description="Specific tables to migrate (None = all tables)")
    interface: str = Field("wizard", description="Interface type: 'wizard' or 'agent'")
    user_id: Optional[str] = Field(None, description="User ID initiating the migration")
    session_id: Optional[str] = Field(None, description="Session ID for WebSocket updates")


class MigrationPlan(BaseModel):
    """Generated migration plan."""
    migration_id: str
    source_tables: List[str] = Field(default_factory=list)
    target_tables: List[str] = Field(default_factory=list)
    schema_mappings: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    procedures_to_migrate: List[str] = Field(default_factory=list)
    functions_to_migrate: List[str] = Field(default_factory=list)
    triggers_to_migrate: List[str] = Field(default_factory=list)
    views_to_migrate: List[str] = Field(default_factory=list)
    dbt_models: List[str] = Field(default_factory=list)
    estimated_time_minutes: Optional[int] = None
    estimated_rows: Optional[int] = None
    warnings: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MigrationProgress(BaseModel):
    """Migration progress update."""
    migration_id: str
    status: MigrationStatus
    stage: Optional[MigrationStage] = None
    progress: float = Field(0.0, ge=0.0, le=1.0, description="Progress percentage (0.0-1.0)")
    current_table: Optional[str] = None
    tables_completed: int = 0
    tables_total: int = 0
    rows_migrated: int = 0
    rows_total: Optional[int] = None
    message: Optional[str] = None
    error: Optional[str] = None
    sub_agent_status: Optional[Dict[str, str]] = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class MigrationResponse(BaseModel):
    """Migration response."""
    migration_id: str
    status: MigrationStatus
    plan: Optional[MigrationPlan] = None
    progress: Optional[MigrationProgress] = None
    created_at: datetime
    updated_at: datetime


class ApprovePlanRequest(BaseModel):
    """Request to approve a migration plan."""
    migration_id: str
    approved: bool = True
    modifications: Optional[Dict[str, Any]] = None


class MigrationStatusResponse(BaseModel):
    """Migration status response."""
    migration_id: str
    status: MigrationStatus
    plan: Optional[MigrationPlan] = None
    progress: Optional[MigrationProgress] = None
    error: Optional[str] = None
