"use client";

import { FC, useEffect, useState } from "react";
import {
  CheckCircle,
  AlertCircle,
  Loader2,
  Database,
  FileText,
  Settings,
  Play,
  X,
  Activity,
  FileCode,
  ChevronDown,
  ChevronUp,
  ExternalLink,
} from "lucide-react";
import {
  MigrationProgress as MigrationProgressType,
  MigrationStatus,
  MigrationStage,
  getMigrationStatus,
  cancelMigration,
} from "@/lib/api/migration";
import AirflowPanel from "./AirflowPanel";
import DBTPanel from "./DBTPanel";

interface MigrationProgressProps {
  migrationId: string;
  onCancel?: () => void;
  onComplete?: () => void;
  refreshInterval?: number; // milliseconds
  showPipelines?: boolean; // Show Airflow and DBT panels
}

const MigrationProgress: FC<MigrationProgressProps> = ({
  migrationId,
  onCancel,
  onComplete,
  refreshInterval = 2000, // 2 seconds default
  showPipelines = true,
}) => {
  const [progress, setProgress] = useState<MigrationProgressType | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedPanel, setExpandedPanel] = useState<"airflow" | "dbt" | null>(null);

  const fetchStatus = async () => {
    try {
      const status = await getMigrationStatus(migrationId);
      if (status.progress) {
        setProgress(status.progress);
      }
      setError(status.error || null);
      setIsLoading(false);

      // Call onComplete if migration is completed or failed
      if (
        status.status === MigrationStatus.COMPLETED ||
        status.status === MigrationStatus.FAILED ||
        status.status === MigrationStatus.CANCELLED
      ) {
        if (onComplete) {
          onComplete();
        }
      }
    } catch (err: any) {
      setError(err.message || "Failed to fetch migration status");
      setIsLoading(false);
    }
  };

  useEffect(() => {
    // Initial fetch
    fetchStatus();

    // Set up polling
    const interval = setInterval(() => {
      fetchStatus();
    }, refreshInterval);

    return () => clearInterval(interval);
  }, [migrationId, refreshInterval]);

  if (isLoading && !progress) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
      </div>
    );
  }

  if (error && !progress) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-red-600">
        <AlertCircle className="w-12 h-12 mb-4" />
        <p className="text-lg font-semibold">Error</p>
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  if (!progress) {
    return null;
  }

  const getStageIcon = (stage?: MigrationStage) => {
    switch (stage) {
      case MigrationStage.SCHEMA_ANALYSIS:
        return Database;
      case MigrationStage.PLAN_GENERATION:
        return FileText;
      case MigrationStage.SCHEMA_MIGRATION:
        return Settings;
      case MigrationStage.DATA_MIGRATION:
        return Play;
      case MigrationStage.DBT_TRANSFORMATION:
        return FileText;
      case MigrationStage.PROCEDURE_MIGRATION:
        return Settings;
      case MigrationStage.VALIDATION:
        return CheckCircle;
      default:
        return Loader2;
    }
  };

  const getStageLabel = (stage?: MigrationStage) => {
    switch (stage) {
      case MigrationStage.SCHEMA_ANALYSIS:
        return "Analyzing Schema";
      case MigrationStage.PLAN_GENERATION:
        return "Generating Plan";
      case MigrationStage.SCHEMA_MIGRATION:
        return "Migrating Schema";
      case MigrationStage.DATA_MIGRATION:
        return "Migrating Data";
      case MigrationStage.DBT_TRANSFORMATION:
        return "Running dbt Transformations";
      case MigrationStage.PROCEDURE_MIGRATION:
        return "Migrating Procedures";
      case MigrationStage.VALIDATION:
        return "Validating";
      default:
        return "Processing";
    }
  };

  const getStatusColor = (status: MigrationStatus) => {
    switch (status) {
      case MigrationStatus.COMPLETED:
        return "text-green-600";
      case MigrationStatus.FAILED:
        return "text-red-600";
      case MigrationStatus.CANCELLED:
        return "text-gray-600";
      case MigrationStatus.IN_PROGRESS:
        return "text-blue-600";
      default:
        return "text-gray-600";
    }
  };

  const StageIcon = getStageIcon(progress.stage);
  const isCompleted =
    progress.status === MigrationStatus.COMPLETED ||
    progress.status === MigrationStatus.FAILED ||
    progress.status === MigrationStatus.CANCELLED;

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Header */}
      <div className="border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">
              Migration Progress
            </h2>
            <p className="text-sm text-gray-500 mt-1">
              Migration ID: {migrationId.substring(0, 8)}...
            </p>
          </div>
          {!isCompleted && onCancel && (
            <button
              onClick={async () => {
                try {
                  await cancelMigration(migrationId);
                  onCancel();
                } catch (error: any) {
                  console.error("Failed to cancel migration:", error);
                  alert(`Failed to cancel migration: ${error.message || "Unknown error"}`);
                }
              }}
              className="px-3 py-1.5 text-sm text-red-600 border border-red-300 rounded-md hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500 flex items-center"
            >
              <X className="w-4 h-4 mr-1" />
              Cancel
            </button>
          )}
        </div>
      </div>

      {/* Progress Content */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        <div className="max-w-3xl mx-auto space-y-6">
          {/* Status Badge */}
          <div className="flex items-center justify-center">
            <div
              className={`px-4 py-2 rounded-full text-sm font-medium ${getStatusColor(
                progress.status
              )} bg-gray-50`}
            >
              {progress.status.replace("_", " ").toUpperCase()}
            </div>
          </div>

          {/* Current Stage */}
          {progress.stage && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <div className="flex items-center">
                <StageIcon className="w-6 h-6 text-blue-600 mr-3" />
                <div className="flex-1">
                  <h3 className="font-semibold text-blue-900">
                    {getStageLabel(progress.stage)}
                  </h3>
                  {progress.message && (
                    <p className="text-sm text-blue-700 mt-1">
                      {progress.message}
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Overall Progress */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-700">
                Overall Progress
              </span>
              <span className="text-sm text-gray-600">
                {Math.round(progress.progress * 100)}%
              </span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-3">
              <div
                className="bg-blue-600 h-3 rounded-full transition-all duration-300"
                style={{ width: `${progress.progress * 100}%` }}
              />
            </div>
          </div>

          {/* Table Progress */}
          {progress.tables_total > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3">
                Table Migration
              </h3>
              <div className="space-y-2">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-600">Tables Completed</span>
                  <span className="font-medium text-gray-900">
                    {progress.tables_completed} / {progress.tables_total}
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-green-600 h-2 rounded-full transition-all duration-300"
                    style={{
                      width: `${
                        (progress.tables_completed / progress.tables_total) *
                        100
                      }%`,
                    }}
                  />
                </div>
                {progress.current_table && (
                  <p className="text-sm text-gray-600 mt-2">
                    Current: <span className="font-medium">{progress.current_table}</span>
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Row Progress */}
          {progress.rows_total && progress.rows_total > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3">
                Data Migration
              </h3>
              <div className="space-y-2">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-600">Rows Migrated</span>
                  <span className="font-medium text-gray-900">
                    {progress.rows_migrated.toLocaleString()} /{" "}
                    {progress.rows_total.toLocaleString()}
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-purple-600 h-2 rounded-full transition-all duration-300"
                    style={{
                      width: `${
                        (progress.rows_migrated / progress.rows_total) * 100
                      }%`,
                    }}
                  />
                </div>
              </div>
            </div>
          )}

          {/* Sub-Agent Status */}
          {progress.sub_agent_status &&
            Object.keys(progress.sub_agent_status).length > 0 && (
              <div className="bg-gray-50 rounded-lg p-4">
                <h3 className="font-semibold text-gray-900 mb-3">
                  Sub-Agent Status
                </h3>
                <div className="space-y-2">
                  {Object.entries(progress.sub_agent_status).map(
                    ([agent, status]) => (
                      <div
                        key={agent}
                        className="flex items-center justify-between text-sm"
                      >
                        <span className="text-gray-600 capitalize">
                          {agent.replace(/_/g, " ")}
                        </span>
                        <span
                          className={`font-medium ${
                            status === "completed"
                              ? "text-green-600"
                              : status === "in_progress"
                              ? "text-blue-600"
                              : "text-gray-600"
                          }`}
                        >
                          {status.replace("_", " ")}
                        </span>
                      </div>
                    )
                  )}
                </div>
              </div>
            )}

          {/* Error Display */}
          {progress.error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <div className="flex items-start">
                <AlertCircle className="w-5 h-5 text-red-600 mr-3 mt-0.5" />
                <div className="flex-1">
                  <h3 className="font-semibold text-red-900 mb-1">Error</h3>
                  <p className="text-sm text-red-700">{progress.error}</p>
                </div>
              </div>
            </div>
          )}

          {/* Completion Message */}
          {progress.status === MigrationStatus.COMPLETED && (
            <div className="bg-green-50 border border-green-200 rounded-lg p-4">
              <div className="flex items-center">
                <CheckCircle className="w-6 h-6 text-green-600 mr-3" />
                <div>
                  <h3 className="font-semibold text-green-900">
                    Migration Completed Successfully!
                  </h3>
                  <p className="text-sm text-green-700 mt-1">
                    All data has been migrated to the target database.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Pipeline Management Panels */}
          {showPipelines && (
            <div className="space-y-4 mt-8 pt-6 border-t border-gray-200">
              <h3 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <Activity className="w-5 h-5" />
                Pipeline Management
              </h3>
              
              {/* Airflow Panel Toggle */}
              <div className="border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
                <button
                  onClick={() => setExpandedPanel(expandedPanel === "airflow" ? null : "airflow")}
                  className="w-full flex items-center justify-between p-4 bg-gradient-to-r from-orange-50 to-amber-50 dark:from-orange-900/20 dark:to-amber-900/20 hover:from-orange-100 hover:to-amber-100 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <div className="p-2 bg-orange-100 dark:bg-orange-900/40 rounded-lg">
                      <Activity className="w-5 h-5 text-orange-600 dark:text-orange-400" />
                    </div>
                    <div className="text-left">
                      <h4 className="font-semibold text-gray-900 dark:text-white">Apache Airflow</h4>
                      <p className="text-sm text-gray-500">View and manage pipeline orchestration</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <a
                      href="http://localhost:8085"
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="px-3 py-1 text-xs bg-orange-600 text-white rounded hover:bg-orange-700"
                    >
                      <ExternalLink className="w-3 h-3 inline mr-1" />
                      Open UI
                    </a>
                    {expandedPanel === "airflow" ? (
                      <ChevronUp className="w-5 h-5 text-gray-400" />
                    ) : (
                      <ChevronDown className="w-5 h-5 text-gray-400" />
                    )}
                  </div>
                </button>
                {expandedPanel === "airflow" && (
                  <div className="border-t border-gray-200 dark:border-gray-700">
                    <AirflowPanel migrationId={migrationId} />
                  </div>
                )}
              </div>

              {/* DBT Panel Toggle */}
              <div className="border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
                <button
                  onClick={() => setExpandedPanel(expandedPanel === "dbt" ? null : "dbt")}
                  className="w-full flex items-center justify-between p-4 bg-gradient-to-r from-purple-50 to-indigo-50 dark:from-purple-900/20 dark:to-indigo-900/20 hover:from-purple-100 hover:to-indigo-100 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <div className="p-2 bg-purple-100 dark:bg-purple-900/40 rounded-lg">
                      <FileCode className="w-5 h-5 text-purple-600 dark:text-purple-400" />
                    </div>
                    <div className="text-left">
                      <h4 className="font-semibold text-gray-900 dark:text-white">DBT (Data Build Tool)</h4>
                      <p className="text-sm text-gray-500">Manage models, run transformations, Git commits & approvals</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {expandedPanel === "dbt" ? (
                      <ChevronUp className="w-5 h-5 text-gray-400" />
                    ) : (
                      <ChevronDown className="w-5 h-5 text-gray-400" />
                    )}
                  </div>
                </button>
                {expandedPanel === "dbt" && (
                  <div className="border-t border-gray-200 dark:border-gray-700">
                    <DBTPanel migrationId={migrationId} />
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default MigrationProgress;
