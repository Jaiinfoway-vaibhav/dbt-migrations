"use client";

import React from "react";
import { StudioAction } from "./StudioActions";
import { AIAssistant } from "../intelligence/AIAssistant";
import { IntelligentMyDay } from "../intelligence/IntelligentMyDay";
import { KnowledgeGraph } from "../intelligence/KnowledgeGraph";
import { ActionableMyDay } from "../intelligence/ActionableMyDay";
import AgentBuilderExplorer from "./AgentBuilderExplorer";
import AgentListPanel from "./AgentListPanel";
import DocumentHistoryPanel from "./DocumentHistoryPanel";
import { RAGSettings, RAGMetricsDisplay } from "./RAGSettings";
import { ChunkingStrategy } from "@/lib/api/rag";
import { motion } from "framer-motion";
import {
  Calendar,
  Mail,
  CheckSquare,
  Network,
  BarChart3,
  Video,
  Sparkles,
  Bot,
  Users,
  Trash2,
  Upload,
  FolderOpen,
  AlertCircle,
  Info,
  CheckCircle,
  Loader2,
  MessageSquare,
  XCircle,
  Eye,
  Settings2,
  Plug,
  Database,
} from "lucide-react";
import MCPConnectionManager from "./MCPConnectionManager";
import { useAIOrchestrator } from "@/lib/ai-features/useAIOrchestrator";
import type { AIFeatureType } from "@/lib/ai-features/types";
import { useUser } from '@clerk/nextjs';
import { RAG_SERVICE_URL } from "@/lib/config/api-urls";
import { useAppDispatch } from "@/lib/store/hooks";
import { openModal } from "@/lib/store/slices/studioModalsSlice";

interface ActionPanelProps {
  action: StudioAction;
  userId: string;
  onUploadClick?: () => void;
  sources?: Array<{ id: string; title: string; chunks: number; status: string }>;
  isUploading?: boolean;
  uploadProgress?: Array<{ filename: string; progress: number; status: string }>;
  onDeleteSource?: (id: string) => void;
  onClearAll?: () => void;
  onClearKnowledgeBase?: () => void;
  stats?: any;
  // Document selection for mind map
  activeDocumentId?: string | null;
  onDocumentSelect?: (documentId: string, filename: string) => void;
  // Agent props
  selectedTools?: any[];
  onToolsChange?: (tools: any[]) => void;
  selectedTool?: any;
  onToolSelect?: (tool: any) => void;
  suggestedTools?: any[];
  selectedSubagents?: any[];
  onSubagentsChange?: (subagents: any[]) => void;
  onAgentCreated?: (agentId: string) => void;
  selectedAgentId?: string | null;
  onAgentSelect?: (agentId: string) => void;
  onAgentEdit?: (agentId: string) => void;
  onAgentDelete?: (agentId: string) => void;
  // RAG settings props
  ragChunkingStrategy?: ChunkingStrategy;
  ragUseHybridSearch?: boolean;
  ragUseReranking?: boolean;
  onRagChunkingStrategyChange?: (strategy: ChunkingStrategy) => void;
  onRagHybridSearchChange?: (enabled: boolean) => void;
  onRagRerankingChange?: (enabled: boolean) => void;
  activeSessionId?: string;
  // AI context integration
  onOpenInChat?: (feature: AIFeatureType, context: import("@/lib/ai-features/types").AIContext) => void;
  className?: string;
}

/**
 * Inline Document History Component
 * Shows user's documents directly in the left panel without a separate modal
 */
function InlineDocumentHistory({
  userId,
  onUploadClick,
  activeDocumentId,
  onDocumentSelect
}: {
  userId: string;
  onUploadClick?: () => void;
  activeDocumentId?: string | null;
  onDocumentSelect?: (documentId: string, filename: string) => void;
}) {
  const { user } = useUser();
  const [documents, setDocuments] = React.useState<any[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [deletingIds, setDeletingIds] = React.useState<Set<string>>(new Set());
  const [isClearing, setIsClearing] = React.useState(false);

  const fetchDocuments = React.useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const params = new URLSearchParams();
      if (user?.id) {
        params.append('user_id', user.id);
      }

      const url = `${RAG_SERVICE_URL}/api/rag/documents?${params.toString()}`;
      const response = await fetch(url);

      if (!response.ok) {
        throw new Error('Failed to fetch documents');
      }

      const data = await response.json();
      setDocuments(data.documents || []);
    } catch (err) {
      console.error('Error fetching documents:', err);
      setError('Failed to load documents');
    } finally {
      setLoading(false);
    }
  }, [user?.id]);

  React.useEffect(() => {
    fetchDocuments();
    // Auto-refresh every 5 seconds
    const interval = setInterval(fetchDocuments, 5000);
    return () => clearInterval(interval);
  }, [fetchDocuments]);

  const handleDelete = async (documentId: string) => {
    if (!confirm('Delete this document from knowledge base?')) return;

    setDeletingIds(prev => new Set(prev).add(documentId));
    try {
      const response = await fetch(`${RAG_SERVICE_URL}/api/rag/documents/${documentId}`, {
        method: 'DELETE',
      });
      if (!response.ok) throw new Error('Failed to delete');
      await fetchDocuments();
    } catch (err) {
      console.error('Error deleting document:', err);
      alert('Failed to delete document');
    } finally {
      setDeletingIds(prev => {
        const next = new Set(prev);
        next.delete(documentId);
        return next;
      });
    }
  };

  const formatDate = (dateString: string) => {
    return new Intl.DateTimeFormat('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    }).format(new Date(dateString));
  };

  const handleClearAll = async () => {
    if (!user?.id) return;

    const totalChunks = documents.reduce((sum, doc) => sum + (doc.chunks_count || 0), 0);
    const message = `⚠️ WARNING: This will permanently delete ALL ${documents.length} documents (${totalChunks} chunks) from your knowledge base.\n\nThis action cannot be undone. Continue?`;

    if (!confirm(message)) return;

    setIsClearing(true);
    try {
      const response = await fetch(`${RAG_SERVICE_URL}/api/rag/clear?user_id=${user.id}&force=true`, {
        method: 'DELETE'
      });

      if (!response.ok) {
        throw new Error('Failed to clear knowledge base');
      }

      await fetchDocuments();
    } catch (err) {
      console.error('Error clearing knowledge base:', err);
      alert('Failed to clear knowledge base. Please try again.');
    } finally {
      setIsClearing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="w-8 h-8 text-blue-600 animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 text-center text-red-600">
        <AlertCircle className="w-8 h-8 mx-auto mb-2" />
        <p>{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4 h-full flex flex-col p-4">
      {/* Header with Upload Button */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-gray-900">Documents</h3>
          <p className="text-xs text-gray-500 mt-0.5">
            {documents.length} {documents.length === 1 ? 'document' : 'documents'} in knowledge base
          </p>
        </div>
        {onUploadClick && (
          <button
            onClick={onUploadClick}
            className="flex items-center gap-2 px-3 py-1.5 bg-purple-600 hover:bg-purple-700 text-white text-sm font-medium rounded-lg transition-colors"
          >
            <Upload size={14} />
            Upload
          </button>
        )}
      </div>

      {/* Documents List */}
      <div className="flex-1 overflow-y-auto min-h-0">
        {documents.length === 0 ? (
          <div className="text-center py-12 text-gray-500">
            <FolderOpen className="w-16 h-16 mx-auto mb-4 text-gray-300" />
            <p className="text-sm font-medium mb-2">No documents yet</p>
            <p className="text-xs">Upload documents to build your knowledge base</p>
          </div>
        ) : (
          <div className="space-y-2">
            {documents.map((doc) => {
              const isActive = activeDocumentId === doc.document_id;
              return (
                <div
                  key={doc.document_id}
                  onClick={() => onDocumentSelect?.(doc.document_id, doc.filename)}
                  className={`p-3 border rounded-lg transition-all group cursor-pointer ${
                    isActive
                      ? 'bg-purple-50 border-purple-500 shadow-sm'
                      : 'bg-white border-gray-200 hover:border-blue-400 hover:shadow-sm'
                  }`}
                >
                  <div className="flex items-start gap-2">
                    {isActive && (
                      <Eye size={16} className="text-purple-600 mt-0.5 flex-shrink-0" />
                    )}
                    <div className="flex-1 min-w-0">
                      <p className={`text-sm font-semibold truncate ${
                        isActive ? 'text-purple-900' : 'text-gray-900'
                      }`}>
                        {doc.filename}
                      </p>
                      <div className="flex items-center gap-2 mt-1 flex-wrap">
                        <span className="text-xs text-gray-500">{doc.chunks_count || 0} chunks</span>
                        <span className="text-xs text-gray-400">•</span>
                        <span className={`text-xs font-medium ${
                          doc.status === 'ready' ? 'text-green-600' :
                          doc.status === 'processing' ? 'text-yellow-600' : 'text-red-600'
                        }`}>
                          {doc.status}
                        </span>
                        {doc.created_at && (
                          <>
                            <span className="text-xs text-gray-400">•</span>
                            <span className="text-xs text-gray-500">{formatDate(doc.created_at)}</span>
                          </>
                        )}
                      </div>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(doc.document_id);
                      }}
                      disabled={deletingIds.has(doc.document_id)}
                      className="p-1.5 text-red-600 hover:bg-red-50 rounded opacity-0 group-hover:opacity-100 transition-all disabled:opacity-50"
                      title="Delete"
                    >
                      {deletingIds.has(doc.document_id) ? (
                        <Loader2 size={14} className="animate-spin" />
                      ) : (
                        <Trash2 size={14} />
                      )}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Footer with Clear All Button */}
      {documents.length > 0 && (
        <div className="pt-3 border-t border-gray-200">
          <button
            onClick={handleClearAll}
            disabled={isClearing}
            className="w-full flex items-center justify-center gap-2 px-4 py-2 bg-red-50 hover:bg-red-100 text-red-700 text-sm font-medium rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isClearing ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                Clearing...
              </>
            ) : (
              <>
                <Trash2 size={14} />
                Clear All Knowledge Base
              </>
            )}
          </button>
        </div>
      )}
    </div>
  );
}

/**
 * AI Feature Panel Component
 * Renders AI-powered insights for a specific feature
 */
interface AIFeaturePanelProps {
  feature: AIFeatureType;
  userId: string;
  color: string;
  icon: React.ElementType;
  title: string;
  onOpenInChat?: (feature: AIFeatureType, context: import("@/lib/ai-features/types").AIContext) => void;
}

function AIFeaturePanel({
  feature,
  userId,
  color,
  icon: Icon,
  title,
  onOpenInChat,
}: AIFeaturePanelProps) {
  const { prompt, isLoading, isError, error } = useAIOrchestrator({
    userId,
    feature,
    enabled: true,
  });

  if (isLoading) {
    return (
      <div className={`space-y-3 h-full bg-gradient-to-b from-${color}-50/50 to-white p-4 rounded-lg flex items-center justify-center`}>
        <div className="text-center">
          <Loader2 className="w-8 h-8 mx-auto mb-3 text-gray-400 animate-spin" />
          <p className="text-sm text-gray-600">Loading insights...</p>
        </div>
      </div>
    );
  }

  if (isError) {
    return (
      <div className={`space-y-3 h-full bg-gradient-to-b from-red-50/50 to-white p-4 rounded-lg`}>
        <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
          <XCircle className="w-5 h-5 text-red-600" />
          <h3 className="text-base font-bold text-gray-900">Error</h3>
        </div>
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm text-red-800">{error?.message || "Failed to load AI insights"}</p>
        </div>
      </div>
    );
  }

  if (!prompt) {
    return (
      <div className={`space-y-3 h-full bg-gradient-to-b from-gray-50/50 to-white p-4 rounded-lg flex items-center justify-center`}>
        <div className="text-center">
          <Icon className="w-12 h-12 mx-auto mb-3 text-gray-400" />
          <p className="text-sm text-gray-600">No data available</p>
        </div>
      </div>
    );
  }

  const getInsightIcon = (type: string) => {
    switch (type) {
      case "warning":
        return <AlertCircle className="w-4 h-4 text-amber-600" />;
      case "error":
        return <XCircle className="w-4 h-4 text-red-600" />;
      case "success":
        return <CheckCircle className="w-4 h-4 text-green-600" />;
      default:
        return <Info className="w-4 h-4 text-blue-600" />;
    }
  };

  const getInsightBg = (type: string) => {
    switch (type) {
      case "warning":
        return "bg-amber-50 border-amber-200";
      case "error":
        return "bg-red-50 border-red-200";
      case "success":
        return "bg-green-50 border-green-200";
      default:
        return "bg-blue-50 border-blue-200";
    }
  };

  return (
    <div className={`space-y-4 h-full bg-gradient-to-b from-${color}-50/50 to-white p-4 rounded-lg flex flex-col`}>
      {/* Header */}
      <div className="shrink-0">
        <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
          <Icon className={`w-5 h-5 text-${color}-600`} />
          <h3 className="text-base font-bold text-gray-900">{title}</h3>
        </div>

        {/* Greeting */}
        <div className="mt-3 p-3 bg-white rounded-lg border border-gray-200">
          <p className="text-sm font-medium text-gray-900">{prompt.greeting}</p>
          {prompt.analysis && (
            <p className="text-xs text-gray-600 mt-2">{prompt.analysis}</p>
          )}
        </div>
      </div>

      {/* Insights */}
      {prompt.insights.length > 0 && (
        <div className="shrink-0 space-y-2">
          <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wide">Insights</h4>
          {prompt.insights.map((insight) => (
            <div
              key={insight.id}
              className={`p-3 rounded-lg border ${getInsightBg(insight.type)}`}
            >
              <div className="flex items-start gap-2">
                {getInsightIcon(insight.type)}
                <p className="text-xs text-gray-800 flex-1">{insight.message}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Quick Actions */}
      {prompt.quickActions.length > 0 && (
        <div className="shrink-0 space-y-2">
          <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wide">Quick Actions</h4>
          <div className="space-y-2">
            {prompt.quickActions.map((action) => (
              <button
                key={action.id}
                className={`w-full px-3 py-2 text-left text-sm rounded-lg transition-colors ${
                  action.variant === "primary"
                    ? `bg-${color}-600 hover:bg-${color}-700 text-white font-medium`
                    : action.variant === "secondary"
                    ? `bg-white hover:bg-${color}-50 border border-${color}-200 text-gray-900`
                    : `bg-white hover:bg-gray-50 border border-gray-200 text-gray-700`
                }`}
                onClick={() => console.log("Action clicked:", action.action)}
              >
                {action.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Open in Chat Button */}
      <div className="mt-auto pt-4 border-t border-gray-200 shrink-0">
        <button
          onClick={() => {
            if (onOpenInChat) {
              const context: import("@/lib/ai-features/types").AIContext = {
                feature,
                prompt,
                activityData: { emails: [], tasks: [], meetings: [], messages: [], documents: [], stats: { unreadEmails: 0, urgentEmails: 0, totalTasks: 0, urgentTasks: 0, upcomingMeetings: 0, todaysMeetings: 0, unreadMessages: 0, recentDocuments: 0 }, timestamp: Date.now() },
                timestamp: Date.now(),
              };
              onOpenInChat(feature, context);
            }
          }}
          className={`w-full px-4 py-2.5 bg-${color}-600 hover:bg-${color}-700 text-white text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2`}
        >
          <MessageSquare className="w-4 h-4" />
          Open in Chat
        </button>

        {/* Suggestions */}
        {prompt.suggestions.length > 0 && (
          <div className="mt-3">
            <p className="text-xs text-gray-500 mb-2">Try asking:</p>
            <div className="space-y-1">
              {prompt.suggestions.slice(0, 3).map((suggestion, idx) => (
                <p key={idx} className="text-xs text-gray-600 italic">
                  "{suggestion}"
                </p>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function ActionPanel({
  action,
  userId,
  onUploadClick,
  sources = [],
  isUploading = false,
  uploadProgress = [],
  onDeleteSource,
  onClearAll,
  onClearKnowledgeBase,
  ragChunkingStrategy = "semantic",
  ragUseHybridSearch = true,
  ragUseReranking = true,
  onRagChunkingStrategyChange,
  onRagHybridSearchChange,
  onRagRerankingChange,
  activeSessionId,
  activeDocumentId,
  onOpenInChat,
  className = "",
}: ActionPanelProps) {
  console.log("[ActionPanel] ===== RENDERING =====");
  console.log("[ActionPanel] Current action:", action);
  console.log("[ActionPanel] Sources count:", sources.length);
  console.log("[ActionPanel] User ID:", userId);

  // Render content based on selected action
  const renderActionContent = () => {
    switch (action) {
      case "document-history":
        return (
          <InlineDocumentHistory
            userId={userId}
            onUploadClick={onUploadClick}
            // activeDocumentId={activeDocumentId}
            // onDocumentSelect={onDocumentSelect}
          />
        );

      case "rag-settings":
        return (
          <div className="space-y-4 h-full bg-gradient-to-b from-indigo-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Settings2 className="w-5 h-5 text-indigo-600" />
              <h3 className="text-base font-bold text-gray-900">RAG Settings</h3>
            </div>
            <p className="text-sm text-gray-600">
              Configure how documents are processed, how search works, and evaluate quality.
            </p>
            <RAGSettings
              chunkingStrategy={ragChunkingStrategy}
              useHybridSearch={ragUseHybridSearch}
              useReranking={ragUseReranking}
              onChunkingStrategyChange={onRagChunkingStrategyChange || (() => {})}
              onHybridSearchChange={onRagHybridSearchChange || (() => {})}
              onRerankingChange={onRagRerankingChange || (() => {})}
              sessionId={activeSessionId}
              documentId={activeDocumentId || undefined}
            />
          </div>
        );

      case "upload-source":
        return (
          <div className="space-y-4 h-full flex flex-col bg-gradient-to-b from-blue-50/50 to-white p-4 rounded-lg">
            {/* Header with Upload Button */}
            <div className="flex items-center justify-between shrink-0">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Sources</h3>
                <p className="text-xs text-gray-500 mt-0.5">{sources.length} documents uploaded</p>
              </div>
              <button
                onClick={onUploadClick}
                disabled={isUploading}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                <Upload size={16} />
                Upload
              </button>
            </div>

            {/* Upload Progress */}
            {uploadProgress.length > 0 && (
              <div className="space-y-2 shrink-0">
                {uploadProgress.map((progress, idx) => (
                  <div
                    key={idx}
                    className="p-3 bg-blue-50 border border-blue-200 rounded-lg"
                  >
                    <p className="text-sm font-medium text-gray-900 mb-2 truncate">
                      {progress.filename}
                    </p>
                    <div className="w-full bg-blue-200 rounded-full h-1.5">
                      <div
                        className="bg-blue-600 h-1.5 rounded-full transition-all"
                        style={{ width: `${progress.progress}%` }}
                      />
                    </div>
                    <p className="text-xs text-gray-600 mt-1">{progress.status}</p>
                  </div>
                ))}
              </div>
            )}

            {/* Sources List */}
            <div className="flex-1 overflow-y-auto min-h-0">
              {sources.length === 0 ? (
                <div className="text-center py-12 text-gray-500">
                  <Upload className="w-16 h-16 mx-auto mb-4 text-gray-300" />
                  <p className="text-sm font-medium mb-2">No sources yet</p>
                  <p className="text-xs mb-4">Upload documents to start using RAG</p>
                  <button
                    onClick={onUploadClick}
                    className="px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors"
                  >
                    Upload First Document
                  </button>
                </div>
              ) : (
                <div className="space-y-2">
                  {sources.map((source) => (
                    <div
                      key={source.id}
                      className="p-3 bg-white border border-gray-200 rounded-lg hover:border-blue-400 hover:shadow-sm transition-all group"
                    >
                      <div className="flex items-start gap-2">
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-semibold text-gray-900 truncate">
                            {source.title}
                          </p>
                          <div className="flex items-center gap-2 mt-1">
                            <span className="text-xs text-gray-500">{source.chunks} chunks</span>
                            <span className="text-xs text-gray-400">•</span>
                            <span className={`text-xs font-medium ${
                              source.status === 'ready' ? 'text-green-600' :
                              source.status === 'processing' ? 'text-yellow-600' : 'text-red-600'
                            }`}>
                              {source.status}
                            </span>
                          </div>
                        </div>
                        <button
                          onClick={() => onDeleteSource?.(source.id)}
                          className="p-1.5 text-red-600 hover:bg-red-50 rounded opacity-0 group-hover:opacity-100 transition-all"
                          title="Delete"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Action Buttons */}
            {sources.length > 0 && (
              <div className="pt-3 border-t border-gray-200 space-y-2 shrink-0">
                <button
                  onClick={onClearKnowledgeBase}
                  className="w-full px-4 py-2 text-sm text-orange-600 hover:bg-orange-50 rounded-lg transition-colors font-medium"
                >
                  Clear Knowledge Base
                </button>
                <button
                  onClick={onClearAll}
                  className="w-full px-4 py-2 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors font-medium"
                >
                  Clear All Sources
                </button>
              </div>
            )}
          </div>
        );

      case "create-agent":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-violet-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Bot className="w-5 h-5 text-violet-600" />
              <h3 className="text-base font-bold text-gray-900">Create Agent</h3>
            </div>
            <p className="text-sm text-gray-600">
              Build custom AI agents with specialized tools and capabilities.
            </p>
            <div className="bg-gradient-to-r from-violet-50 to-purple-50 p-4 rounded-lg border border-violet-200">
              <p className="text-xs text-gray-700 mb-2">
                Agent builder will open in the main chat area when you start creating an agent.
              </p>
              <button
                onClick={() => alert("Agent builder coming soon! Use the chat to interact with agents.")}
                className="w-full px-4 py-2 bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium rounded-lg transition-colors"
              >
                Start Building Agent
              </button>
            </div>
          </div>
        );

      case "my-agents":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-slate-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Users className="w-5 h-5 text-slate-600" />
              <h3 className="text-base font-bold text-gray-900">My Agents</h3>
            </div>
            <p className="text-sm text-gray-600">
              View and manage your custom AI agents.
            </p>
            <div className="text-center py-8 text-gray-500">
              <Users className="w-12 h-12 mx-auto mb-3 text-gray-400" />
              <p className="text-sm">No agents created yet</p>
              <p className="text-xs mt-1">Create your first agent to get started</p>
            </div>
          </div>
        );

      case "integrations":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-emerald-50/50 to-white p-4 rounded-lg overflow-auto">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Plug className="w-5 h-5 text-emerald-600" />
              <h3 className="text-base font-bold text-gray-900">Integrations</h3>
            </div>
            <p className="text-sm text-gray-600">
              Connect MCP servers, OAuth services, and drag tools into your agents.
            </p>
            <MCPConnectionManager
              onToolsChange={onToolsChange}
              selectedTools={selectedTools?.map(t => ({
                name: t.name || t.id,
                description: t.description || "",
                server: t.server || "custom",
              }))}
            />
          </div>
        );

      case "database-migration":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-cyan-50/50 to-white p-4 rounded-lg overflow-auto">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Database className="w-5 h-5 text-cyan-600" />
              <h3 className="text-base font-bold text-gray-900">Database Migration</h3>
            </div>
            <p className="text-sm text-gray-600 mb-4">
              Migrate your MySQL database to PostgreSQL with AI-powered assistance. The agent will help you through the process.
            </p>
            <div className="bg-white p-6 rounded-lg border border-gray-200">
              <p className="text-sm text-gray-700 mb-4">
                Click the button below to open the migration wizard and start migrating your database.
              </p>
              <OpenMigrationButton />
            </div>
          </div>
        );

      case "ai-day-planner":
        return (
          <AIFeaturePanel
            feature="ai-day-planner"
            userId={userId}
            color="purple"
            icon={Sparkles}
            title="AI Day Planner"
            onOpenInChat={onOpenInChat}
          />
        );

      case "ai-meeting-assistant":
        return (
          <AIFeaturePanel
            feature="ai-meeting-assistant"
            userId={userId}
            color="green"
            icon={Video}
            title="AI Meeting Assistant"
            onOpenInChat={onOpenInChat}
          />
        );

      case "ai-calendar-brain":
        return (
          <AIFeaturePanel
            feature="ai-calendar-brain"
            userId={userId}
            color="orange"
            icon={Calendar}
            title="AI Calendar Brain"
            onOpenInChat={onOpenInChat}
          />
        );

      case "ai-email-concierge":
        return (
          <AIFeaturePanel
            feature="ai-email-concierge"
            userId={userId}
            color="pink"
            icon={Mail}
            title="AI Email Concierge"
            onOpenInChat={onOpenInChat}
          />
        );

      case "ai-task-commander":
        return (
          <AIFeaturePanel
            feature="ai-task-commander"
            userId={userId}
            color="indigo"
            icon={CheckSquare}
            title="AI Task Commander"
            onOpenInChat={onOpenInChat}
          />
        );

      case "ai-knowledge-navigator":
        return (
          <AIFeaturePanel
            feature="ai-knowledge-navigator"
            userId={userId}
            color="teal"
            icon={Network}
            title="AI Knowledge Navigator"
            onOpenInChat={onOpenInChat}
          />
        );

      case "intelligence":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-cyan-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <BarChart3 className="w-5 h-5 text-cyan-600" />
              <h3 className="text-base font-bold text-gray-900">Intelligence</h3>
            </div>
            <p className="text-sm text-gray-600">
              Analytics dashboard showing your productivity insights and activity patterns.
            </p>
            <div className="bg-cyan-50 p-4 rounded-lg border border-cyan-200">
              <p className="text-xs text-gray-700 mb-3">
                Full dashboard coming soon. Key metrics available in chat.
              </p>
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-gray-600">Activities</span>
                  <span className="font-semibold text-gray-900">0</span>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-gray-600">Documents</span>
                  <span className="font-semibold text-gray-900">{sources.length}</span>
                </div>
              </div>
            </div>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <motion.div
      key={action}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.2 }}
      className={`h-full ${className}`}
    >
      {renderActionContent()}
    </motion.div>
  );
}
