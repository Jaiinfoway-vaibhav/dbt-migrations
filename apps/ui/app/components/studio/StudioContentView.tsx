"use client";

import React from "react";
import { StudioAction } from "./StudioActions";
import { ActionPanel } from "./ActionPanel";

interface StudioContentViewProps {
  action: StudioAction;
  userId: string;
  // Source management props
  sources: Array<{ id: string; title: string; chunks: number; status: string }>;
  isUploading: boolean;
  uploadProgress: Array<{ filename: string; progress: number; status: string }>;
  onUploadClick: () => void;
  onDeleteSource: (id: string) => void;
  onClearAll: () => void;
  onClearKnowledgeBase: () => void;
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

/**
 * Renders the main content area based on the selected Studio action.
 * This component determines the layout - whether to show chat + panel, full screen view, etc.
 */
export function StudioContentView({
  action,
  userId,
  sources,
  isUploading,
  uploadProgress,
  onUploadClick,
  onDeleteSource,
  onClearAll,
  onClearKnowledgeBase,
  stats,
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
  className = "",
}: StudioContentViewProps) {
  // For upload-source and document-history, show the content in a panel
  // For other actions, the chat and studio panel will show default behavior
  // This component is just for showing action-specific content in the center area

  return (
    <div className={`h-full w-full bg-white rounded-2xl shadow-sm border border-gray-200 overflow-hidden ${className}`}>
      <ActionPanel
        action={action}
        userId={userId}
        onUploadClick={onUploadClick}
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
      />
    </div>
  );
}
