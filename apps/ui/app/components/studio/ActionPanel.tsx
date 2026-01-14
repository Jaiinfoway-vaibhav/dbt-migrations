"use client";

import React from "react";
import { StudioAction } from "./StudioActions";
import { AIAssistant } from "../intelligence/AIAssistant";
import { IntelligentMyDay } from "../intelligence/IntelligentMyDay";
import { KnowledgeGraph } from "../intelligence/KnowledgeGraph";
import { ActionableMyDay } from "../intelligence/ActionableMyDay";
import AgentBuilderExplorer from "./AgentBuilderExplorer";
import AgentListPanel from "./AgentListPanel";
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
} from "lucide-react";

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
  className?: string;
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
  stats,
  selectedTools = [],
  onToolsChange,
  selectedTool,
  onToolSelect,
  suggestedTools = [],
  selectedSubagents = [],
  onSubagentsChange,
  onAgentCreated,
  selectedAgentId = null,
  onAgentSelect,
  onAgentEdit,
  onAgentDelete,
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
          <div className="space-y-4 h-full flex flex-col bg-gradient-to-b from-amber-50/50 to-white p-4 rounded-lg">
            {/* Header */}
            <div className="shrink-0">
              <h3 className="text-lg font-bold text-gray-900">Document History</h3>
              <p className="text-xs text-gray-500 mt-0.5">{sources.length} documents processed</p>
            </div>

            {/* Documents List */}
            <div className="flex-1 overflow-y-auto min-h-0">
              {sources.length === 0 ? (
                <div className="text-center py-12 text-gray-500">
                  <FolderOpen className="w-16 h-16 mx-auto mb-4 text-gray-300" />
                  <p className="text-sm font-medium mb-2">No documents yet</p>
                  <p className="text-xs mb-4">Upload documents to see them here</p>
                  <button
                    onClick={onUploadClick}
                    className="px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors"
                  >
                    Upload Document
                  </button>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {sources.map((source) => (
                    <div
                      key={source.id}
                      className="p-3.5 bg-gradient-to-r from-white to-gray-50 border border-gray-200 rounded-lg hover:border-amber-300 hover:shadow-md transition-all group"
                    >
                      <div className="flex items-start gap-2 mb-3">
                        <FolderOpen className="w-4 h-4 text-amber-600 mt-0.5 shrink-0" />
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
                      </div>

                      <div className="flex gap-2">
                        <button
                          onClick={() => {
                            alert(`To view the mind map for "${source.title}":\n\n1. Open the Studio Panel (right side)\n2. Click "Mind Map" button\n3. Explore entities and relationships`);
                          }}
                          className="flex-1 px-3 py-1.5 text-xs bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors flex items-center justify-center gap-1.5 font-medium"
                        >
                          <Network size={14} />
                          Mind Map
                        </button>
                        <button
                          onClick={() => onDeleteSource?.(source.id)}
                          className="px-3 py-1.5 text-xs text-red-600 hover:bg-red-50 rounded-md transition-colors flex items-center gap-1"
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

      case "ai-day-planner":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-purple-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Sparkles className="w-5 h-5 text-purple-600" />
              <h3 className="text-base font-bold text-gray-900">Plan My Day</h3>
            </div>
            <p className="text-sm text-gray-600">
              AI-powered daily planning and task prioritization.
            </p>
            <div className="bg-gradient-to-r from-purple-50 to-pink-50 p-4 rounded-lg border border-purple-200">
              <p className="text-xs text-gray-700 mb-3">Quick Actions:</p>
              <div className="space-y-2">
                <button className="w-full px-3 py-2 bg-white hover:bg-purple-50 text-left text-sm border border-purple-200 rounded-lg transition-colors">
                  📅 View Today's Schedule
                </button>
                <button className="w-full px-3 py-2 bg-white hover:bg-purple-50 text-left text-sm border border-purple-200 rounded-lg transition-colors">
                  ✅ Get Task Priorities
                </button>
                <button className="w-full px-3 py-2 bg-white hover:bg-purple-50 text-left text-sm border border-purple-200 rounded-lg transition-colors">
                  💡 AI Suggestions
                </button>
              </div>
            </div>
          </div>
        );

      case "ai-meeting-assistant":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-green-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Video className="w-5 h-5 text-green-600" />
              <h3 className="text-base font-bold text-gray-900">Schedule Meeting</h3>
            </div>
            <p className="text-sm text-gray-600">
              Find optimal meeting times and schedule with participants.
            </p>
            <div className="bg-green-50 p-4 rounded-lg border border-green-200">
              <p className="text-xs text-gray-700 mb-2">
                Use chat to schedule meetings with natural language.
              </p>
              <div className="text-xs text-gray-600 space-y-1 mt-3">
                <p>Try: "Schedule a meeting with John next week"</p>
                <p>Or: "Find time for a 30min call tomorrow"</p>
              </div>
            </div>
          </div>
        );

      case "ai-calendar-brain":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-orange-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Calendar className="w-5 h-5 text-orange-600" />
              <h3 className="text-base font-bold text-gray-900">Calendar</h3>
            </div>
            <p className="text-sm text-gray-600">
              View upcoming events and manage your schedule.
            </p>
            <div className="bg-orange-50 p-4 rounded-lg border border-orange-200">
              <p className="text-xs text-gray-700 mb-2">
                Calendar integration coming soon. Use chat to query your schedule.
              </p>
              <div className="text-xs text-gray-600 space-y-1 mt-3">
                <p>Try: "What's on my calendar today?"</p>
                <p>Or: "Show me next week's meetings"</p>
              </div>
            </div>
          </div>
        );

      case "ai-email-concierge":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-pink-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Mail className="w-5 h-5 text-pink-600" />
              <h3 className="text-base font-bold text-gray-900">Email Summary</h3>
            </div>
            <p className="text-sm text-gray-600">
              Get AI-generated summaries of your emails and important messages.
            </p>
            <div className="bg-pink-50 p-4 rounded-lg border border-pink-200">
              <p className="text-xs text-gray-700 mb-2">
                Email integration coming soon. Use chat to query your emails.
              </p>
              <div className="text-xs text-gray-600 space-y-1 mt-3">
                <p>Try: "Summarize unread emails"</p>
                <p>Or: "What did Sarah say about the project?"</p>
              </div>
            </div>
          </div>
        );

      case "ai-task-commander":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-indigo-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <CheckSquare className="w-5 h-5 text-indigo-600" />
              <h3 className="text-base font-bold text-gray-900">Task Priority</h3>
            </div>
            <p className="text-sm text-gray-600">
              AI-powered task prioritization based on deadlines and importance.
            </p>
            <div className="bg-indigo-50 p-4 rounded-lg border border-indigo-200">
              <p className="text-xs text-gray-700 mb-2">
                Task management coming soon. Use chat for task queries.
              </p>
              <div className="text-xs text-gray-600 space-y-1 mt-3">
                <p>Try: "What should I focus on today?"</p>
                <p>Or: "Show my high priority tasks"</p>
              </div>
            </div>
          </div>
        );

      case "ai-knowledge-navigator":
        return (
          <div className="space-y-3 h-full bg-gradient-to-b from-teal-50/50 to-white p-4 rounded-lg">
            <div className="flex items-center gap-2 pb-2 border-b border-gray-200">
              <Network className="w-5 h-5 text-teal-600" />
              <h3 className="text-base font-bold text-gray-900">Knowledge Graph</h3>
            </div>
            <p className="text-sm text-gray-600">
              Visualize connections between documents, entities, and concepts.
            </p>
            <div className="bg-teal-50 p-4 rounded-lg border border-teal-200">
              <p className="text-xs text-gray-700 mb-3">
                View the knowledge graph in the Studio Panel (right side) by clicking the "Mind Map" button.
              </p>
              <button
                onClick={() => alert("Open the Studio Panel on the right and click 'Mind Map' to view your knowledge graph!")}
                className="w-full px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium rounded-lg transition-colors"
              >
                Open Knowledge Graph →
              </button>
            </div>
          </div>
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
