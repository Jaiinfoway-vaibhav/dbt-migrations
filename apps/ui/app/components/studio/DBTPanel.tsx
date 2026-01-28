"use client";

import { FC, useState, useEffect, useCallback } from "react";
import {
  Play,
  CheckCircle,
  XCircle,
  Loader2,
  GitBranch,
  GitCommit,
  GitPullRequest,
  FileCode,
  FolderTree,
  RefreshCw,
  TestTube,
  BookOpen,
  ExternalLink,
  ChevronDown,
  ChevronRight,
  AlertTriangle,
  Clock,
  Plus,
  Send,
} from "lucide-react";
import {
  DBTProject,
  DBTModel,
  DBTRunResult,
  DBTGitCommit,
  DBTPullRequest,
  DBTRunHistoryItem,
  getDBTProject,
  runDBTModels,
  runDBTTests,
  generateDBTDocs,
  getDBTGitStatus,
  commitDBTChanges,
  createDBTPullRequest,
  getDBTCommitHistory,
  getDBTPullRequestStatus,
  getDBTRunHistory,
} from "@/lib/api/migration";

interface DBTPanelProps {
  migrationId: string;
  onClose?: () => void;
}

const DBTPanel: FC<DBTPanelProps> = ({ migrationId, onClose }) => {
  const [project, setProject] = useState<DBTProject | null>(null);
  const [gitStatus, setGitStatus] = useState<{
    branch: string;
    status: "clean" | "modified" | "uncommitted";
    modified_files: string[];
    untracked_files: string[];
  } | null>(null);
  const [commitHistory, setCommitHistory] = useState<DBTGitCommit[]>([]);
  const [pullRequest, setPullRequest] = useState<DBTPullRequest | null>(null);
  const [runResult, setRunResult] = useState<DBTRunResult | null>(null);
  const [runHistory, setRunHistory] = useState<DBTRunHistoryItem[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [isTesting, setIsTesting] = useState(false);
  const [isCommitting, setIsCommitting] = useState(false);
  const [isCreatingPR, setIsCreatingPR] = useState(false);

  const [expandedModels, setExpandedModels] = useState<Set<string>>(new Set());
  const [activeTab, setActiveTab] = useState<"models" | "git" | "runs">("models");
  const [commitMessage, setCommitMessage] = useState("");
  const [prTitle, setPrTitle] = useState("");
  const [prDescription, setPrDescription] = useState("");
  const [showCommitForm, setShowCommitForm] = useState(false);
  const [showPRForm, setShowPRForm] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    try {
      const [projectRes, gitRes, commitsRes, prRes, historyRes] = await Promise.all([
        getDBTProject(migrationId),
        getDBTGitStatus(migrationId),
        getDBTCommitHistory(migrationId),
        getDBTPullRequestStatus(migrationId),
        getDBTRunHistory(migrationId),
      ]);
      setProject(projectRes);
      setGitStatus(gitRes);
      setCommitHistory(commitsRes);
      setPullRequest(prRes);
      setRunHistory(historyRes);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to fetch DBT data");
    } finally {
      setIsLoading(false);
    }
  }, [migrationId]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleRunModels = async (models?: string[]) => {
    setIsRunning(true);
    setError(null);
    try {
      const result = await runDBTModels(migrationId, { models });
      setRunResult(result);
      if (!result.success) {
        setError(result.error || "DBT run failed");
      }
      await fetchData();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsRunning(false);
    }
  };

  const handleRunTests = async () => {
    setIsTesting(true);
    setError(null);
    try {
      const result = await runDBTTests(migrationId);
      setRunResult(result);
      if (!result.success) {
        setError(result.error || "DBT tests failed");
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsTesting(false);
    }
  };

  const handleCommit = async () => {
    if (!commitMessage.trim()) return;
    setIsCommitting(true);
    try {
      const commit = await commitDBTChanges(migrationId, commitMessage);
      if (commit) {
        setCommitMessage("");
        setShowCommitForm(false);
        await fetchData();
      } else {
        setError("Failed to commit changes");
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsCommitting(false);
    }
  };

  const handleCreatePR = async () => {
    if (!prTitle.trim()) return;
    setIsCreatingPR(true);
    try {
      const pr = await createDBTPullRequest(migrationId, prTitle, prDescription);
      if (pr) {
        setPrTitle("");
        setPrDescription("");
        setShowPRForm(false);
        setPullRequest(pr);
      } else {
        setError("Failed to create pull request");
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsCreatingPR(false);
    }
  };

  const toggleModelExpanded = (modelName: string) => {
    const newExpanded = new Set(expandedModels);
    if (newExpanded.has(modelName)) {
      newExpanded.delete(modelName);
    } else {
      newExpanded.add(modelName);
    }
    setExpandedModels(newExpanded);
  };

  const getMaterializedIcon = (type: string) => {
    switch (type) {
      case "table":
        return "T";
      case "view":
        return "V";
      case "incremental":
        return "I";
      case "ephemeral":
        return "E";
      default:
        return "?";
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-6 h-6 animate-spin text-purple-500" />
        <span className="ml-2 text-gray-600 dark:text-gray-400">Loading DBT project...</span>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-700 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700 bg-gradient-to-r from-purple-50 to-indigo-50 dark:from-purple-900/20 dark:to-indigo-900/20">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-purple-100 dark:bg-purple-900/40 rounded-lg">
            <FileCode className="w-5 h-5 text-purple-600 dark:text-purple-400" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 dark:text-white">DBT (Data Build Tool)</h3>
            <p className="text-sm text-gray-500 dark:text-gray-400">
              {project?.project_name || "Data Transformations"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {gitStatus && (
            <span className={`px-2 py-1 rounded text-xs font-medium ${
              gitStatus.status === "clean"
                ? "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400"
                : "bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400"
            }`}>
              <GitBranch className="w-3 h-3 inline mr-1" />
              {gitStatus.branch}
            </span>
          )}
          <button
            onClick={fetchData}
            className="p-2 rounded-lg bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="mx-4 mt-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-red-500" />
          <span className="text-sm text-red-700 dark:text-red-400">{error}</span>
          <button onClick={() => setError(null)} className="ml-auto text-red-500 hover:text-red-700">×</button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-gray-200 dark:border-gray-700">
        {[
          { id: "models", label: "Models", icon: FolderTree },
          { id: "git", label: "Git & Approval", icon: GitBranch },
          { id: "runs", label: "Run History", icon: Clock },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeTab === tab.id
                ? "border-purple-500 text-purple-600 dark:text-purple-400"
                : "border-transparent text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
            }`}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      <div className="p-4">
        {/* Models Tab */}
        {activeTab === "models" && (
          <div className="space-y-4">
            {/* Quick Actions */}
            <div className="flex items-center gap-2 flex-wrap">
              <button
                onClick={() => handleRunModels()}
                disabled={isRunning}
                className="flex items-center gap-2 px-3 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 text-sm"
              >
                {isRunning ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                Run All Models
              </button>
              <button
                onClick={handleRunTests}
                disabled={isTesting}
                className="flex items-center gap-2 px-3 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 text-sm"
              >
                {isTesting ? <Loader2 className="w-4 h-4 animate-spin" /> : <TestTube className="w-4 h-4" />}
                Run Tests
              </button>
              <button
                onClick={() => generateDBTDocs(migrationId)}
                className="flex items-center gap-2 px-3 py-2 bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 text-sm"
              >
                <BookOpen className="w-4 h-4" />
                Generate Docs
              </button>
            </div>

            {/* Run Result */}
            {runResult && (
              <div className={`p-3 rounded-lg border ${
                runResult.success
                  ? "bg-green-50 border-green-200 dark:bg-green-900/20 dark:border-green-800"
                  : "bg-red-50 border-red-200 dark:bg-red-900/20 dark:border-red-800"
              }`}>
                <div className="flex items-center gap-2 mb-2">
                  {runResult.success ? (
                    <CheckCircle className="w-4 h-4 text-green-500" />
                  ) : (
                    <XCircle className="w-4 h-4 text-red-500" />
                  )}
                  <span className="font-medium text-sm">
                    {runResult.success ? "Run Successful" : "Run Failed"}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs">
                  <div>Models Run: {runResult.models_run}</div>
                  <div className="text-green-600">Success: {runResult.models_success}</div>
                  <div className="text-red-600">Failed: {runResult.models_failed}</div>
                </div>
                {runResult.test_results && (
                  <div className="grid grid-cols-3 gap-2 text-xs mt-2 pt-2 border-t border-gray-200 dark:border-gray-700">
                    <div className="text-green-600">Tests Passed: {runResult.test_results.passed}</div>
                    <div className="text-red-600">Tests Failed: {runResult.test_results.failed}</div>
                    <div className="text-yellow-600">Warnings: {runResult.test_results.warnings}</div>
                  </div>
                )}
              </div>
            )}

            {/* Models List */}
            <div className="space-y-2">
              <h4 className="text-sm font-medium text-gray-900 dark:text-white">
                Models ({project?.models?.length || 0})
              </h4>
              {project?.models?.length ? (
                <div className="space-y-1 max-h-80 overflow-y-auto">
                  {project.models.map((model: DBTModel) => (
                    <div
                      key={model.name}
                      className="border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden"
                    >
                      <button
                        onClick={() => toggleModelExpanded(model.name)}
                        className="w-full flex items-center justify-between p-3 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
                      >
                        <div className="flex items-center gap-3">
                          {expandedModels.has(model.name) ? (
                            <ChevronDown className="w-4 h-4 text-gray-400" />
                          ) : (
                            <ChevronRight className="w-4 h-4 text-gray-400" />
                          )}
                          <span className="w-6 h-6 rounded bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400 text-xs font-bold flex items-center justify-center">
                            {getMaterializedIcon(model.materialized)}
                          </span>
                          <span className="text-sm font-medium text-gray-900 dark:text-white">
                            {model.name}
                          </span>
                        </div>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleRunModels([model.name]);
                          }}
                          className="p-1 rounded hover:bg-purple-100 dark:hover:bg-purple-900/40 text-purple-600"
                          title="Run this model"
                        >
                          <Play className="w-4 h-4" />
                        </button>
                      </button>
                      {expandedModels.has(model.name) && (
                        <div className="px-4 pb-3 pt-1 bg-gray-50 dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700">
                          <p className="text-xs text-gray-600 dark:text-gray-400 mb-2">
                            {model.description || "No description"}
                          </p>
                          <div className="flex items-center gap-2 text-xs">
                            <span className="px-2 py-0.5 bg-gray-200 dark:bg-gray-700 rounded">
                              {model.materialized}
                            </span>
                            <span className="text-gray-500">{model.path}</span>
                          </div>
                          {model.columns && model.columns.length > 0 && (
                            <div className="mt-2">
                              <p className="text-xs font-medium text-gray-500 mb-1">Columns:</p>
                              <div className="flex flex-wrap gap-1">
                                {model.columns.slice(0, 5).map((col) => (
                                  <span key={col.name} className="px-2 py-0.5 bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 rounded text-xs">
                                    {col.name}
                                  </span>
                                ))}
                                {model.columns.length > 5 && (
                                  <span className="text-xs text-gray-500">+{model.columns.length - 5} more</span>
                                )}
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500 dark:text-gray-400">
                  <FileCode className="w-8 h-8 mx-auto mb-2 opacity-50" />
                  <p>No models found</p>
                  <p className="text-xs">Run the migration to generate DBT models</p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Git Tab */}
        {activeTab === "git" && (
          <div className="space-y-4">
            {/* Git Status */}
            {gitStatus && (
              <div className="p-3 bg-gray-50 dark:bg-gray-800 rounded-lg">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <GitBranch className="w-4 h-4 text-gray-500" />
                    <span className="font-medium text-sm text-gray-900 dark:text-white">
                      {gitStatus.branch}
                    </span>
                  </div>
                  <span className={`px-2 py-0.5 rounded text-xs ${
                    gitStatus.status === "clean"
                      ? "bg-green-100 text-green-700"
                      : "bg-yellow-100 text-yellow-700"
                  }`}>
                    {gitStatus.status === "clean" ? "Clean" : "Changes pending"}
                  </span>
                </div>
                {(gitStatus.modified_files.length > 0 || gitStatus.untracked_files.length > 0) && (
                  <div className="space-y-2">
                    {gitStatus.modified_files.length > 0 && (
                      <div>
                        <p className="text-xs text-yellow-600 font-medium mb-1">Modified:</p>
                        <div className="flex flex-wrap gap-1">
                          {gitStatus.modified_files.map((file) => (
                            <span key={file} className="px-2 py-0.5 bg-yellow-100 text-yellow-700 rounded text-xs">
                              {file}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                    {gitStatus.untracked_files.length > 0 && (
                      <div>
                        <p className="text-xs text-green-600 font-medium mb-1">New files:</p>
                        <div className="flex flex-wrap gap-1">
                          {gitStatus.untracked_files.map((file) => (
                            <span key={file} className="px-2 py-0.5 bg-green-100 text-green-700 rounded text-xs">
                              {file}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Commit Form */}
            {showCommitForm ? (
              <div className="p-3 border border-gray-200 dark:border-gray-700 rounded-lg space-y-3">
                <h4 className="text-sm font-medium flex items-center gap-2">
                  <GitCommit className="w-4 h-4" />
                  Commit Changes
                </h4>
                <textarea
                  value={commitMessage}
                  onChange={(e) => setCommitMessage(e.target.value)}
                  placeholder="Commit message..."
                  className="w-full p-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm dark:bg-gray-800"
                  rows={3}
                />
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleCommit}
                    disabled={isCommitting || !commitMessage.trim()}
                    className="flex items-center gap-2 px-3 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 text-sm"
                  >
                    {isCommitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <GitCommit className="w-4 h-4" />}
                    Commit
                  </button>
                  <button
                    onClick={() => setShowCommitForm(false)}
                    className="px-3 py-2 text-gray-600 hover:text-gray-800 text-sm"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <button
                onClick={() => setShowCommitForm(true)}
                disabled={gitStatus?.status === "clean"}
                className="flex items-center gap-2 px-3 py-2 bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 disabled:opacity-50 text-sm"
              >
                <GitCommit className="w-4 h-4" />
                Commit Changes
              </button>
            )}

            {/* Pull Request */}
            {pullRequest ? (
              <div className="p-3 border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20 rounded-lg">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <GitPullRequest className="w-4 h-4 text-blue-600" />
                    <span className="font-medium text-sm text-gray-900 dark:text-white">
                      #{pullRequest.number} {pullRequest.title}
                    </span>
                  </div>
                  <span className={`px-2 py-0.5 rounded text-xs ${
                    pullRequest.state === "open"
                      ? "bg-green-100 text-green-700"
                      : pullRequest.state === "merged"
                      ? "bg-purple-100 text-purple-700"
                      : "bg-gray-100 text-gray-700"
                  }`}>
                    {pullRequest.state}
                  </span>
                </div>
                <a
                  href={pullRequest.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-1 text-xs text-blue-600 hover:underline"
                >
                  View on GitHub <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            ) : showPRForm ? (
              <div className="p-3 border border-gray-200 dark:border-gray-700 rounded-lg space-y-3">
                <h4 className="text-sm font-medium flex items-center gap-2">
                  <GitPullRequest className="w-4 h-4" />
                  Create Pull Request for Approval
                </h4>
                <input
                  value={prTitle}
                  onChange={(e) => setPrTitle(e.target.value)}
                  placeholder="PR Title..."
                  className="w-full p-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm dark:bg-gray-800"
                />
                <textarea
                  value={prDescription}
                  onChange={(e) => setPrDescription(e.target.value)}
                  placeholder="Description (optional)..."
                  className="w-full p-2 border border-gray-200 dark:border-gray-700 rounded-lg text-sm dark:bg-gray-800"
                  rows={3}
                />
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleCreatePR}
                    disabled={isCreatingPR || !prTitle.trim()}
                    className="flex items-center gap-2 px-3 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 text-sm"
                  >
                    {isCreatingPR ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                    Create PR
                  </button>
                  <button
                    onClick={() => setShowPRForm(false)}
                    className="px-3 py-2 text-gray-600 hover:text-gray-800 text-sm"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <button
                onClick={() => setShowPRForm(true)}
                className="flex items-center gap-2 px-3 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm"
              >
                <GitPullRequest className="w-4 h-4" />
                Create Pull Request for Approval
              </button>
            )}

            {/* Commit History */}
            {commitHistory.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-gray-900 dark:text-white">Recent Commits</h4>
                <div className="space-y-1 max-h-48 overflow-y-auto">
                  {commitHistory.map((commit) => (
                    <div
                      key={commit.sha}
                      className="p-2 bg-gray-50 dark:bg-gray-800 rounded flex items-start gap-2"
                    >
                      <GitCommit className="w-4 h-4 text-gray-400 mt-0.5 flex-shrink-0" />
                      <div className="min-w-0 flex-1">
                        <p className="text-sm text-gray-900 dark:text-white truncate">{commit.message}</p>
                        <p className="text-xs text-gray-500">
                          {commit.author} • {new Date(commit.date).toLocaleDateString()}
                        </p>
                      </div>
                      <span className="text-xs font-mono text-gray-400">{commit.sha.slice(0, 7)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Runs Tab */}
        {activeTab === "runs" && (
          <div className="space-y-4">
            {runHistory.length > 0 ? (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-gray-900 dark:text-white">
                  Run History ({runHistory.length})
                </h4>
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {runHistory.map((run) => (
                    <div
                      key={run.run_id}
                      className={`p-3 rounded-lg border ${
                        run.success
                          ? "bg-green-50 border-green-200 dark:bg-green-900/20 dark:border-green-800"
                          : "bg-red-50 border-red-200 dark:bg-red-900/20 dark:border-red-800"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          {run.success ? (
                            <CheckCircle className="w-4 h-4 text-green-500" />
                          ) : (
                            <XCircle className="w-4 h-4 text-red-500" />
                          )}
                          <span className="font-medium text-sm capitalize">
                            {run.type} - {run.success ? "Success" : "Failed"}
                          </span>
                        </div>
                        <span className="text-xs text-gray-500">
                          {new Date(run.started_at).toLocaleString()}
                        </span>
                      </div>
                      <div className="grid grid-cols-4 gap-2 text-xs">
                        <div>Models: {run.models_run}</div>
                        <div className="text-green-600">Success: {run.models_success}</div>
                        <div className="text-red-600">Failed: {run.models_failed}</div>
                        <div className="text-gray-500">
                          Duration: {run.duration_seconds.toFixed(1)}s
                        </div>
                      </div>
                      {run.error && (
                        <div className="mt-2 p-2 bg-red-100 dark:bg-red-900/30 rounded text-xs text-red-700 dark:text-red-400">
                          {run.error}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500 dark:text-gray-400">
                <Clock className="w-8 h-8 mx-auto mb-2 opacity-50" />
                <p>Run history will appear here</p>
                <p className="text-xs">Run DBT models to see execution history</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default DBTPanel;
