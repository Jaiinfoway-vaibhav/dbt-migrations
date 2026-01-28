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
