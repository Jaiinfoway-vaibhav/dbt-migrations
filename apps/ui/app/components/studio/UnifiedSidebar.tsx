"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { StudioActions, StudioAction } from "./StudioActions";
import { ActionPanel } from "./ActionPanel";
import { ChunkingStrategy } from "@/lib/api/rag";

interface UnifiedSidebarProps {
  isCollapsed: boolean;
  onToggle: () => void;
  userId: string;
  // Source management props
  sources: Array<{ id: string; title: string; chunks: number; status: string }>;
  isUploading: boolean;
  uploadProgress: Array<{ filename: string; progress: number; status: string }>;
  onAddSource: () => void;
  onDeleteSource: (id: string) => void;
  onClearAll: () => void;
  onClearKnowledgeBase: () => void;
  stats?: any;
  // Mode props
  mode?: "sources" | "create-agent" | "agents" | "conversations";
  onModeChange?: (mode: "sources" | "create-agent" | "agents" | "conversations") => void;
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
  // Action selection
  selectedAction?: StudioAction;
  onActionSelect?: (action: StudioAction) => void;
  // Navigation callback - called when user navigates back to main grid
  onBackToMain?: () => void;
  // RAG settings props
  ragChunkingStrategy?: ChunkingStrategy;
  ragUseHybridSearch?: boolean;
  ragUseReranking?: boolean;
  onRagChunkingStrategyChange?: (strategy: ChunkingStrategy) => void;
  onRagHybridSearchChange?: (enabled: boolean) => void;
  onRagRerankingChange?: (enabled: boolean) => void;
  activeSessionId?: string;
  activeDocumentId?: string | null;
  // AI context integration
  onOpenInChat?: (feature: import("@/lib/ai-features/types").AIFeatureType, context: import("@/lib/ai-features/types").AIContext) => void;
  className?: string;
}

export function UnifiedSidebar({
  isCollapsed,
  onToggle,
  userId,
  sources,
  isUploading,
  uploadProgress,
  onAddSource,
  onDeleteSource,
  onClearAll,
  onClearKnowledgeBase,
  stats,
  mode,
  onModeChange,
  selectedTools,
  onToolsChange,
  selectedTool,
  onToolSelect,
  suggestedTools,
  selectedSubagents,
  onSubagentsChange,
  onAgentCreated,
  selectedAgentId,
  onAgentSelect,
  onAgentEdit,
  onAgentDelete,
  selectedAction: controlledSelectedAction,
  onActionSelect: controlledOnActionSelect,
  ragChunkingStrategy,
  ragUseHybridSearch,
  ragUseReranking,
  onRagChunkingStrategyChange,
  onRagHybridSearchChange,
  onRagRerankingChange,
  activeSessionId,
  activeDocumentId,
  onOpenInChat,
  onBackToMain,
  className = "",
}: UnifiedSidebarProps) {
  // Track whether we're showing the action grid or a specific action panel
  const [showActionGrid, setShowActionGrid] = useState(true);

  // Use controlled state if provided, otherwise use internal state
  const [internalSelectedAction, setInternalSelectedAction] = useState<StudioAction | null>(null);
  const selectedAction = controlledSelectedAction ?? internalSelectedAction;

  // Get human-readable action title
  const getActionTitle = (action: StudioAction | null): string => {
    const titles: Record<StudioAction, string> = {
      "document-history": "Documents",
      "upload-source": "Upload Source",
      "create-agent": "Create Agent",
      "my-agents": "My Agents",
      "rag-settings": "RAG Settings",
      "ai-day-planner": "AI Day Planner",
      "ai-meeting-assistant": "AI Meeting Assistant",
      "ai-calendar-brain": "AI Calendar Brain",
      "ai-email-concierge": "AI Email Concierge",
      "ai-task-commander": "AI Task Commander",
      "ai-knowledge-navigator": "AI Knowledge Navigator",
      "intelligence": "Intelligence",
    };
    return action ? titles[action] || "Actions" : "Actions";
  };

  const setSelectedAction = (action: StudioAction) => {
    console.log("[UnifiedSidebar] Action selected:", action);
    
    // For "document-history" action, directly call onActionSelect and skip ActionPanel
    // This is a side panel that should open directly, not through ActionPanel
    if (action === "document-history") {
      if (controlledOnActionSelect) {
        controlledOnActionSelect(action);
      }
      return; // Don't show ActionPanel for documents - it's a side panel
    }
    
    // For other actions, show ActionPanel
    setShowActionGrid(false); // Navigate to action panel
    if (controlledOnActionSelect) {
      controlledOnActionSelect(action);
    } else {
      setInternalSelectedAction(action);
    }
  };

  const handleBackToGrid = () => {
    console.log("[UnifiedSidebar] Navigating back to action grid");
    setShowActionGrid(true);
    // Reset the internal action state
    setInternalSelectedAction(null);
    // Notify parent to reset action state
    onBackToMain?.();
  };

  if (isCollapsed) {
    return (
      <div className={`h-full bg-white rounded-2xl shadow-sm border border-gray-200 flex flex-col items-center py-4 ${className}`}>
        <button
          onClick={onToggle}
          className="p-2 hover:bg-gray-100 rounded-lg transition-colors mb-4"
        >
          <ChevronRight className="text-gray-600" size={20} />
        </button>
      </div>
    );
  }

  return (
    <div className={`h-full w-full bg-white rounded-2xl shadow-sm border border-gray-200 flex flex-col overflow-hidden ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 shrink-0">
        <div className="flex items-center gap-2 flex-1 min-w-0">
          {!showActionGrid ? (
            <>
              <button
                onClick={handleBackToGrid}
                className="flex items-center gap-1 px-2 py-1.5 text-sm font-medium text-gray-500 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                title="Back to all actions"
              >
                <ChevronLeft size={18} />
                <span className="hidden sm:inline">Back</span>
              </button>
              <div className="h-5 w-px bg-gray-200 mx-1" />
              <h2 className="text-base font-semibold text-gray-900 truncate">{getActionTitle(selectedAction)}</h2>
            </>
          ) : (
            <h2 className="text-lg font-bold text-gray-900">Actions</h2>
          )}
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-hidden flex flex-col">
        {showActionGrid ? (
          /* Show Action Grid */          
            <div className="flex-1 overflow-y-auto p-4">
              <StudioActions
                selectedAction={selectedAction || "upload-source"}
                onActionSelect={setSelectedAction}
                className="!border-0 !py-0"
              />
            </div>
        ) : (
          /* Show Selected Action Panel */
          <div className="flex-1 overflow-y-auto px-4 pb-4">
            {selectedAction && (
              <ActionPanel
                action={selectedAction}
                userId={userId}
                onUploadClick={onAddSource}
                sources={sources}
                isUploading={isUploading}
                uploadProgress={uploadProgress}
                onDeleteSource={onDeleteSource}
                onClearAll={onClearAll}
                onClearKnowledgeBase={onClearKnowledgeBase}
                stats={stats}
                selectedTools={selectedTools}
                onToolsChange={onToolsChange}
                selectedTool={selectedTool}
                onToolSelect={onToolSelect}
                suggestedTools={suggestedTools}
                selectedSubagents={selectedSubagents}
                onSubagentsChange={onSubagentsChange}
                onAgentCreated={onAgentCreated}
                selectedAgentId={selectedAgentId}
                onAgentSelect={onAgentSelect}
                onAgentEdit={onAgentEdit}
                onAgentDelete={onAgentDelete}
                ragChunkingStrategy={ragChunkingStrategy}
                ragUseHybridSearch={ragUseHybridSearch}
                ragUseReranking={ragUseReranking}
                onRagChunkingStrategyChange={onRagChunkingStrategyChange}
                onRagHybridSearchChange={onRagHybridSearchChange}
                onRagRerankingChange={onRagRerankingChange}
                activeSessionId={activeSessionId}
                activeDocumentId={activeDocumentId}
                onOpenInChat={onOpenInChat}
              />
            )}
          </div>
        )}
      </div>
    </div>
  );
}
