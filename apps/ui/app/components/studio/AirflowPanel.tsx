"use client";

import { FC, useState, useEffect, useCallback } from "react";
import {
  Play,
  Pause,
  RefreshCw,
  CheckCircle,
  XCircle,
  Clock,
  Loader2,
  ExternalLink,
  ChevronDown,
  ChevronRight,
  Activity,
  GitBranch,
  Calendar,
  AlertTriangle,
} from "lucide-react";
import {
  AirflowStatusResponse,
  AirflowTaskInstance,
  getAirflowStatus,
  triggerAirflowDAG,
  listAirflowDAGs,
  AirflowDAGListResponse,
} from "@/lib/api/migration";

interface AirflowPanelProps {
  migrationId: string;
  onClose?: () => void;
  airflowUrl?: string;
}

const AirflowPanel: FC<AirflowPanelProps> = ({
  migrationId,
  onClose,
  airflowUrl = "http://localhost:8085",
}) => {
  const [status, setStatus] = useState<AirflowStatusResponse | null>(null);
  const [dagList, setDagList] = useState<AirflowDAGListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isTriggering, setIsTriggering] = useState(false);
  const [expandedTasks, setExpandedTasks] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);

  // Use the static DAG ID - migration_id is passed as a parameter when triggering
  const dagId = "database_migration";

  const fetchStatus = useCallback(async () => {
    try {
      const [statusRes, dagsRes] = await Promise.all([
        getAirflowStatus(migrationId),
        listAirflowDAGs(),
      ]);
      setStatus(statusRes);
      setDagList(dagsRes);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to fetch Airflow status");
    } finally {
      setIsLoading(false);
    }
  }, [migrationId]);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  // Auto-refresh when DAG is running
  useEffect(() => {
    if (!autoRefresh) return;
    if (status?.dag_run?.state === "running" || status?.dag_run?.state === "queued") {
      const interval = setInterval(fetchStatus, 5000);
      return () => clearInterval(interval);
    }
  }, [status?.dag_run?.state, autoRefresh, fetchStatus]);

  const handleTriggerDAG = async () => {
    setIsTriggering(true);
    try {
      const result = await triggerAirflowDAG(migrationId);
      if (result.success) {
        await fetchStatus();
      } else {
        setError(result.error || "Failed to trigger DAG");
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsTriggering(false);
    }
  };

  const toggleTaskExpanded = (taskId: string) => {
    const newExpanded = new Set(expandedTasks);
    if (newExpanded.has(taskId)) {
      newExpanded.delete(taskId);
    } else {
      newExpanded.add(taskId);
    }
    setExpandedTasks(newExpanded);
  };

  const getStateIcon = (state: string) => {
    switch (state) {
      case "success":
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case "failed":
        return <XCircle className="w-4 h-4 text-red-500" />;
      case "running":
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />;
      case "queued":
        return <Clock className="w-4 h-4 text-yellow-500" />;
      default:
        return <Clock className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStateBadgeClass = (state: string) => {
    switch (state) {
      case "success":
        return "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400";
      case "failed":
        return "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400";
      case "running":
        return "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400";
      case "queued":
        return "bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400";
      default:
        return "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-400";
    }
  };

  const formatDuration = (startDate?: string, endDate?: string) => {
    if (!startDate) return "-";
    const start = new Date(startDate);
    const end = endDate ? new Date(endDate) : new Date();
    const diff = Math.floor((end.getTime() - start.getTime()) / 1000);
    if (diff < 60) return `${diff}s`;
    if (diff < 3600) return `${Math.floor(diff / 60)}m ${diff % 60}s`;
    return `${Math.floor(diff / 3600)}h ${Math.floor((diff % 3600) / 60)}m`;
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
        <span className="ml-2 text-gray-600 dark:text-gray-400">Loading Airflow status...</span>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-700 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700 bg-gradient-to-r from-orange-50 to-amber-50 dark:from-orange-900/20 dark:to-amber-900/20">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-orange-100 dark:bg-orange-900/40 rounded-lg">
            <Activity className="w-5 h-5 text-orange-600 dark:text-orange-400" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 dark:text-white">Apache Airflow</h3>
            <p className="text-sm text-gray-500 dark:text-gray-400">Pipeline Orchestration</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setAutoRefresh(!autoRefresh)}
            className={`p-2 rounded-lg transition-colors ${
              autoRefresh
                ? "bg-blue-100 text-blue-600 dark:bg-blue-900/40 dark:text-blue-400"
                : "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400"
            }`}
            title={autoRefresh ? "Auto-refresh ON" : "Auto-refresh OFF"}
          >
            <RefreshCw className={`w-4 h-4 ${autoRefresh ? "animate-spin" : ""}`} />
          </button>
          <a
            href={`${airflowUrl}/dags/${dagId}/graph`}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1 px-3 py-2 text-sm bg-orange-600 text-white rounded-lg hover:bg-orange-700 transition-colors"
          >
            <ExternalLink className="w-4 h-4" />
            Open Airflow UI
          </a>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="mx-4 mt-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-red-500" />
          <span className="text-sm text-red-700 dark:text-red-400">{error}</span>
        </div>
      )}

      {/* DAG Info */}
      <div className="p-4 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <GitBranch className="w-5 h-5 text-gray-400" />
            <div>
              <p className="text-sm font-medium text-gray-900 dark:text-white">{dagId}</p>
              <p className="text-xs text-gray-500">DAG ID (migration: {migrationId.slice(0, 8)}...)</p>
            </div>
          </div>
          {status?.dag_run ? (
            <span className={`px-3 py-1 rounded-full text-xs font-medium ${getStateBadgeClass(status.dag_run.state)}`}>
              {status.dag_run.state.toUpperCase()}
            </span>
          ) : (
            <span className="px-3 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400">
              NOT STARTED
            </span>
          )}
        </div>

        {/* DAG Run Details */}
        {status?.dag_run && (
          <div className="grid grid-cols-2 gap-4 p-3 bg-gray-50 dark:bg-gray-800 rounded-lg">
            <div>
              <p className="text-xs text-gray-500 dark:text-gray-400">Run ID</p>
              <p className="text-sm font-mono text-gray-900 dark:text-white truncate">
                {status.dag_run.dag_run_id}
              </p>
            </div>
            <div>
              <p className="text-xs text-gray-500 dark:text-gray-400">Duration</p>
              <p className="text-sm font-medium text-gray-900 dark:text-white">
                {formatDuration(status.dag_run.start_date, status.dag_run.end_date)}
              </p>
            </div>
            <div>
              <p className="text-xs text-gray-500 dark:text-gray-400">Started</p>
              <p className="text-sm text-gray-900 dark:text-white">
                {status.dag_run.start_date
                  ? new Date(status.dag_run.start_date).toLocaleString()
                  : "-"}
              </p>
            </div>
            <div>
              <p className="text-xs text-gray-500 dark:text-gray-400">Ended</p>
              <p className="text-sm text-gray-900 dark:text-white">
                {status.dag_run.end_date
                  ? new Date(status.dag_run.end_date).toLocaleString()
                  : status.dag_run.state === "running" ? "Running..." : "-"}
              </p>
            </div>
          </div>
        )}

        {/* Task Instances */}
        {status?.task_instances && status.task_instances.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-gray-900 dark:text-white flex items-center gap-2">
              <Calendar className="w-4 h-4" />
              Task Instances ({status.task_instances.length})
            </h4>
            <div className="space-y-1 max-h-64 overflow-y-auto">
              {status.task_instances.map((task: AirflowTaskInstance) => (
                <div
                  key={task.task_id}
                  className="border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden"
                >
                  <button
                    onClick={() => toggleTaskExpanded(task.task_id)}
                    className="w-full flex items-center justify-between p-3 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      {expandedTasks.has(task.task_id) ? (
                        <ChevronDown className="w-4 h-4 text-gray-400" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-gray-400" />
                      )}
                      {getStateIcon(task.state)}
                      <span className="text-sm font-medium text-gray-900 dark:text-white">
                        {task.task_id}
                      </span>
                    </div>
                    <span className={`px-2 py-0.5 rounded text-xs ${getStateBadgeClass(task.state)}`}>
                      {task.state}
                    </span>
                  </button>
                  {expandedTasks.has(task.task_id) && (
                    <div className="px-4 pb-3 pt-1 bg-gray-50 dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700">
                      <div className="grid grid-cols-3 gap-2 text-xs">
                        <div>
                          <span className="text-gray-500">Start:</span>
                          <span className="ml-1 text-gray-900 dark:text-white">
                            {task.start_date ? new Date(task.start_date).toLocaleTimeString() : "-"}
                          </span>
                        </div>
                        <div>
                          <span className="text-gray-500">Duration:</span>
                          <span className="ml-1 text-gray-900 dark:text-white">
                            {task.duration ? `${task.duration.toFixed(1)}s` : "-"}
                          </span>
                        </div>
                        <div>
                          <span className="text-gray-500">Try:</span>
                          <span className="ml-1 text-gray-900 dark:text-white">
                            {task.try_number || 1}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-3 pt-4 border-t border-gray-200 dark:border-gray-700">
          <button
            onClick={handleTriggerDAG}
            disabled={isTriggering || status?.dag_run?.state === "running"}
            className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isTriggering ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Play className="w-4 h-4" />
            )}
            {status?.dag_run ? "Trigger New Run" : "Start Pipeline"}
          </button>
          <button
            onClick={fetchStatus}
            className="flex items-center gap-2 px-4 py-2 bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>
    </div>
  );
};

export default AirflowPanel;
