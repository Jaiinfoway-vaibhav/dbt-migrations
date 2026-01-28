/**
 * API client for Migration service.
 * Handles all interactions with the database migration workflow.
 */

import axios, { AxiosInstance } from "axios";
import { MIGRATION_SERVICE_URL } from "../config/api-urls";

// Create axios instance for Migration API
export const migrationClient: AxiosInstance = axios.create({
  baseURL: MIGRATION_SERVICE_URL,
  timeout: 300000, // 5 minutes for migration operations
  headers: {
    "Content-Type": "application/json",
  },
});

// Types matching the backend models
export enum MigrationStatus {
  PENDING = "pending",
  PLANNING = "planning",
  PLAN_GENERATED = "plan_generated",
  PLAN_APPROVED = "plan_approved",
  IN_PROGRESS = "in_progress",
  COMPLETED = "completed",
  FAILED = "failed",
  CANCELLED = "cancelled",
  ROLLED_BACK = "rolled_back",
}

export enum MigrationStage {
  SCHEMA_ANALYSIS = "schema_analysis",
  PLAN_GENERATION = "plan_generation",
  SCHEMA_MIGRATION = "schema_migration",
  DATA_MIGRATION = "data_migration",
  DBT_TRANSFORMATION = "dbt_transformation",
  PROCEDURE_MIGRATION = "procedure_migration",
  VALIDATION = "validation",
}

export interface DatabaseConnection {
  host: string;
  port: number;
  database: string;
  user: string;
  password: string;
  ssl_mode?: string;
  extra_params?: Record<string, any>;
}

export interface StartMigrationRequest {
  source_db: DatabaseConnection;
  target_db: DatabaseConnection;
  include_procedures?: boolean;
  include_functions?: boolean;
  include_triggers?: boolean;
  include_views?: boolean;
  tables?: string[] | null;
  interface?: string;
  user_id?: string;
  session_id?: string;
  // Bi-directional migration support
  direction?: "mysql_to_postgres" | "postgres_to_mysql";
  // Pipeline options
  use_dbt?: boolean;
  use_airflow?: boolean;
}

export interface MigrationPlan {
  migration_id: string;
  source_tables: string[];
  target_tables: string[];
  schema_mappings: Record<string, Record<string, any>>;
  procedures_to_migrate: string[];
  functions_to_migrate: string[];
  triggers_to_migrate: string[];
  views_to_migrate: string[];
  dbt_models: string[];
  estimated_time_minutes?: number;
  estimated_rows?: number;
  warnings: string[];
  created_at: string;
}

export interface MigrationProgress {
  migration_id: string;
  status: MigrationStatus;
  stage?: MigrationStage;
  progress: number; // 0.0-1.0
  current_table?: string;
  tables_completed: number;
  tables_total: number;
  rows_migrated: number;
  rows_total?: number;
  message?: string;
  error?: string;
  sub_agent_status?: Record<string, string>;
  updated_at: string;
}

export interface MigrationResponse {
  migration_id: string;
  status: MigrationStatus;
  plan?: MigrationPlan;
  progress?: MigrationProgress;
  created_at: string;
  updated_at: string;
}

export interface MigrationStatusResponse {
  migration_id: string;
  status: MigrationStatus;
  plan?: MigrationPlan;
  progress?: MigrationProgress;
  error?: string;
}

export interface ApprovePlanRequest {
  migration_id: string;
  approved: boolean;
  modifications?: Record<string, any>;
}

export interface MigrationListItem {
  migration_id: string;
  status: MigrationStatus;
  created_at: string;
  updated_at: string;
}

export interface ListMigrationsResponse {
  migrations: MigrationListItem[];
  total: number;
}

/**
 * Start a new migration
 */
export async function startMigration(
  request: StartMigrationRequest,
  userId?: string
): Promise<MigrationResponse> {
  const response = await migrationClient.post<MigrationResponse>(
    "/api/migrations/start",
    request,
    {
      headers: userId ? { "X-User-Id": userId } : {},
    }
  );
  return response.data;
}

/**
 * Get migration status
 */
export async function getMigrationStatus(
  migrationId: string
): Promise<MigrationStatusResponse> {
  const response = await migrationClient.get<MigrationStatusResponse>(
    `/api/migrations/${migrationId}`
  );
  return response.data;
}

/**
 * Approve a migration plan
 */
export async function approvePlan(
  migrationId: string,
  approved: boolean = true,
  modifications?: Record<string, any>
): Promise<{ status: string; migration_id: string }> {
  const response = await migrationClient.post(
    `/api/migrations/${migrationId}/approve`,
    {
      migration_id: migrationId,
      approved,
      modifications,
    } as ApprovePlanRequest
  );
  return response.data;
}

/**
 * Cancel a running migration
 */
export async function cancelMigration(
  migrationId: string
): Promise<{ status: string; migration_id: string }> {
  const response = await migrationClient.post(
    `/api/migrations/${migrationId}/cancel`
  );
  return response.data;
}

/**
 * List migrations for a user
 */
export async function listMigrations(
  userId?: string,
  limit: number = 50
): Promise<ListMigrationsResponse> {
  const response = await migrationClient.get<ListMigrationsResponse>(
    "/api/migrations",
    {
      params: { limit },
      headers: userId ? { "X-User-Id": userId } : {},
    }
  );
  return response.data;
}

/**
 * Test database connection
 */
export async function testConnection(
  connection: DatabaseConnection,
  dbType: "mysql" | "postgresql"
): Promise<{ success: boolean; error?: string }> {
  try {
    const response = await migrationClient.post<{ success: boolean; error?: string }>(
      "/api/migrations/test-connection",
      connection,
      {
        params: { db_type: dbType },
      }
    );
    return response.data;
  } catch (error: any) {
    return {
      success: false,
      error: error.response?.data?.error || error.message || "Connection test failed",
    };
  }
}

// ============================================
// Airflow Integration APIs
// ============================================

export interface AirflowDAGRun {
  dag_run_id: string;
  dag_id: string;
  state: "queued" | "running" | "success" | "failed";
  execution_date: string;
  start_date?: string;
  end_date?: string;
  conf?: Record<string, any>;
}

export interface AirflowTaskInstance {
  task_id: string;
  state: string;
  start_date?: string;
  end_date?: string;
  duration?: number;
  try_number?: number;
}

export interface AirflowStatusResponse {
  dag_id: string;
  dag_run?: AirflowDAGRun;
  task_instances?: AirflowTaskInstance[];
  error?: string;
}

export interface AirflowDAGListResponse {
  dags: {
    dag_id: string;
    description?: string;
    is_paused: boolean;
    is_active: boolean;
    tags?: string[];
  }[];
  total_entries: number;
}

/**
 * Create Airflow DAG for a migration
 */
export async function createAirflowDAG(
  migrationId: string
): Promise<{ success: boolean; dag_id: string; error?: string }> {
  try {
    const response = await migrationClient.post(
      `/api/migrations/${migrationId}/create-airflow-dag`
    );
    return response.data;
  } catch (error: any) {
    return {
      success: false,
      dag_id: "",
      error: error.response?.data?.error || error.message,
    };
  }
}

/**
 * Trigger Airflow DAG for a migration
 */
export async function triggerAirflowDAG(
  migrationId: string,
  conf?: Record<string, any>
): Promise<{ success: boolean; dag_run_id?: string; error?: string }> {
  try {
    const response = await migrationClient.post(
      `/api/migrations/${migrationId}/trigger-airflow-dag`,
      { conf }
    );
    return response.data;
  } catch (error: any) {
    return {
      success: false,
      error: error.response?.data?.error || error.message,
    };
  }
}

/**
 * Get Airflow DAG status for a migration
 */
export async function getAirflowStatus(
  migrationId: string
): Promise<AirflowStatusResponse> {
  const response = await migrationClient.get<AirflowStatusResponse>(
    `/api/migrations/${migrationId}/airflow-status`
  );
  return response.data;
}

/**
 * List all Airflow DAGs
 */
export async function listAirflowDAGs(): Promise<AirflowDAGListResponse> {
  try {
    const response = await migrationClient.get<AirflowDAGListResponse>(
      "/api/airflow/dags"
    );
    return response.data;
  } catch (error: any) {
    return { dags: [], total_entries: 0 };
  }
}

// ============================================
// DBT Integration APIs
// ============================================

export interface DBTModel {
  name: string;
  path: string;
  materialized: "table" | "view" | "incremental" | "ephemeral";
  description?: string;
  columns?: { name: string; description?: string; tests?: string[] }[];
}

export interface DBTProject {
  project_name: string;
  migration_id: string;
  models: DBTModel[];
  git_branch?: string;
  git_status?: "clean" | "modified" | "uncommitted";
  last_run?: string;
  last_run_status?: "success" | "failed" | "running";
}

export interface DBTRunResult {
  success: boolean;
  models_run: number;
  models_success: number;
  models_failed: number;
  test_results?: {
    passed: number;
    failed: number;
    warnings: number;
  };
  logs?: string;
  error?: string;
}

export interface DBTGitCommit {
  sha: string;
  message: string;
  author: string;
  date: string;
  files_changed: string[];
}

export interface DBTPullRequest {
  number: number;
  title: string;
  state: "open" | "closed" | "merged";
  url: string;
  created_at: string;
  updated_at: string;
}

/**
 * Get DBT project for a migration
 */
export async function getDBTProject(
  migrationId: string
): Promise<DBTProject | null> {
  try {
    const response = await migrationClient.get<DBTProject>(
      `/api/migrations/${migrationId}/dbt/project`
    );
    return response.data;
  } catch (error: any) {
    return null;
  }
}

/**
 * Run DBT models for a migration
 */
export async function runDBTModels(
  migrationId: string,
  options?: {
    models?: string[];
    full_refresh?: boolean;
  }
): Promise<DBTRunResult> {
  try {
    const response = await migrationClient.post<DBTRunResult>(
      `/api/migrations/${migrationId}/dbt/run`,
      options || {}
    );
    return response.data;
  } catch (error: any) {
    return {
      success: false,
      models_run: 0,
      models_success: 0,
      models_failed: 0,
      error: error.response?.data?.error || error.message,
    };
  }
}

/**
 * Run DBT tests for a migration
 */
export async function runDBTTests(
  migrationId: string
): Promise<DBTRunResult> {
  try {
    const response = await migrationClient.post<DBTRunResult>(
      `/api/migrations/${migrationId}/dbt/test`
    );
    return response.data;
  } catch (error: any) {
    return {
      success: false,
      models_run: 0,
      models_success: 0,
      models_failed: 0,
      error: error.response?.data?.error || error.message,
    };
  }
}

/**
 * Generate DBT documentation
 */
export async function generateDBTDocs(
  migrationId: string
): Promise<{ success: boolean; docs_url?: string; error?: string }> {
  try {
    const response = await migrationClient.post(
      `/api/migrations/${migrationId}/dbt/docs`
    );
    return response.data;
  } catch (error: any) {
    return {
      success: false,
      error: error.response?.data?.error || error.message,
    };
  }
}

// ============================================
// DBT Git Integration APIs
// ============================================

/**
 * Get Git status for a DBT project
 */
export async function getDBTGitStatus(
  migrationId: string
): Promise<{
  branch: string;
  status: "clean" | "modified" | "uncommitted";
  modified_files: string[];
  untracked_files: string[];
}> {
  try {
    const response = await migrationClient.get(
      `/api/migrations/${migrationId}/dbt/git/status`
    );
    return response.data;
  } catch (error: any) {
    return {
      branch: "main",
      status: "clean",
      modified_files: [],
      untracked_files: [],
    };
  }
}

/**
 * Commit DBT changes to Git
 */
export async function commitDBTChanges(
  migrationId: string,
  message: string,
  files?: string[]
): Promise<DBTGitCommit | null> {
  try {
    const response = await migrationClient.post<DBTGitCommit>(
      `/api/migrations/${migrationId}/dbt/git/commit`,
      { message, files }
    );
    return response.data;
  } catch (error: any) {
    return null;
  }
}

/**
 * Create pull request for DBT changes
 */
export async function createDBTPullRequest(
  migrationId: string,
  title: string,
  description?: string
): Promise<DBTPullRequest | null> {
  try {
    const response = await migrationClient.post<DBTPullRequest>(
      `/api/migrations/${migrationId}/dbt/git/pull-request`,
      { title, description }
    );
    return response.data;
  } catch (error: any) {
    return null;
  }
}

/**
 * Get pull request status
 */
export async function getDBTPullRequestStatus(
  migrationId: string
): Promise<DBTPullRequest | null> {
  try {
    const response = await migrationClient.get<DBTPullRequest>(
      `/api/migrations/${migrationId}/dbt/git/pull-request`
    );
    return response.data;
  } catch (error: any) {
    return null;
  }
}

/**
 * Get Git commit history for DBT project
 */
export async function getDBTCommitHistory(
  migrationId: string,
  limit: number = 10
): Promise<DBTGitCommit[]> {
  try {
    const response = await migrationClient.get<{ commits: DBTGitCommit[] }>(
      `/api/migrations/${migrationId}/dbt/git/commits`,
      { params: { limit } }
    );
    return response.data.commits;
  } catch (error: any) {
    return [];
  }
}

// ============================================
// DBT Run History APIs
// ============================================

export interface DBTRunHistoryItem {
  run_id: string;
  type: "run" | "test" | "docs";
  success: boolean;
  models_run: number;
  models_success: number;
  models_failed: number;
  started_at: string;
  finished_at: string;
  duration_seconds: number;
  logs?: string;
  error?: string;
}

/**
 * Get DBT run history for a migration
 */
export async function getDBTRunHistory(
  migrationId: string
): Promise<DBTRunHistoryItem[]> {
  try {
    const response = await migrationClient.get<{ history: DBTRunHistoryItem[] }>(
      `/api/migrations/${migrationId}/dbt/run-history`
    );
    return response.data.history || [];
  } catch (error: any) {
    return [];
  }
}
