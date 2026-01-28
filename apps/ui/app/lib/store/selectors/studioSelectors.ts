import { RootState } from '../store';

// Layout Selectors
export const selectIsMobile = (state: RootState) => state.studioLayout.isMobile;
export const selectIsTablet = (state: RootState) => state.studioLayout.isTablet;
export const selectShowMobileSidebar = (state: RootState) => state.studioLayout.showMobileSidebar;
export const selectShowMobileStudio = (state: RootState) => state.studioLayout.showMobileStudio;
export const selectIsSidebarCollapsed = (state: RootState) => state.studioLayout.isSidebarCollapsed;
export const selectIsStudioCollapsed = (state: RootState) => state.studioLayout.isStudioCollapsed;
export const selectSidebarWidth = (state: RootState) => state.studioLayout.sidebarWidth;
export const selectStudioWidth = (state: RootState) => state.studioLayout.studioWidth;
export const selectSidebarMode = (state: RootState) => state.studioLayout.sidebarMode;
export const selectSavedSourcesWidth = (state: RootState) => state.studioLayout.savedSourcesWidth;

// Modal Selectors
export const selectShowArchitecture = (state: RootState) => state.studioModals.showArchitecture;
export const selectShowFlashcards = (state: RootState) => state.studioModals.showFlashcards;
export const selectShowReport = (state: RootState) => state.studioModals.showReport;
export const selectShowQuiz = (state: RootState) => state.studioModals.showQuiz;
export const selectShowUploadModal = (state: RootState) => state.studioModals.showUploadModal;
export const selectShowAudio = (state: RootState) => state.studioModals.showAudio;
export const selectShowVideo = (state: RootState) => state.studioModals.showVideo;
export const selectShowInfographic = (state: RootState) => state.studioModals.showInfographic;
export const selectShowSlideDeck = (state: RootState) => state.studioModals.showSlideDeck;
export const selectShowShareModal = (state: RootState) => state.studioModals.showShareModal;
export const selectShowDailyBriefing = (state: RootState) => state.studioModals.showDailyBriefing;
export const selectShowMeetingsModal = (state: RootState) => state.studioModals.showMeetingsModal;
export const selectShowCustomization = (state: RootState) => state.studioModals.showCustomization;
export const selectShowMigrationModal = (state: RootState) => state.studioModals.showMigrationModal;
export const selectCustomizationType = (state: RootState) => state.studioModals.customizationType;
export const selectPendingGeneration = (state: RootState) => state.studioModals.pendingGeneration;
export const selectAudioConfig = (state: RootState) => state.studioModals.audioConfig;
export const selectVideoConfig = (state: RootState) => state.studioModals.videoConfig;
export const selectLiveTranscript = (state: RootState) => state.studioModals.liveTranscript;
export const selectArchitectureGraphData = (state: RootState) => state.studioModals.architectureGraphData;

// Document Selectors
export const selectDocuments = (state: RootState) => state.studioDocuments.documents;
export const selectUploadProgress = (state: RootState) => state.studioDocuments.uploadProgress;
export const selectNotebookTitle = (state: RootState) => state.studioDocuments.notebookTitle;
export const selectIsUploading = (state: RootState) => 
  state.studioDocuments.uploadProgress.some(p => p.status === "uploading" || p.status === "processing");

// Agent Selectors
export const selectSelectedTools = (state: RootState) => state.studioAgents.selectedTools;
export const selectSelectedTool = (state: RootState) => state.studioAgents.selectedTool;
export const selectSuggestedTools = (state: RootState) => state.studioAgents.suggestedTools;
export const selectSelectedSubagents = (state: RootState) => state.studioAgents.selectedSubagents;
export const selectIsProcessingChat = (state: RootState) => state.studioAgents.isProcessingChat;
export const selectSuggestedAgentConfig = (state: RootState) => state.studioAgents.suggestedAgentConfig;
export const selectSelectedAgentId = (state: RootState) => state.studioAgents.selectedAgentId;
export const selectUseStaleData = (state: RootState) => state.studioAgents.useStaleData;

// Message Selectors - Agent-Isolated
// Get messages for a specific agent (or 'none' if agentId is null)
export const selectChatMessagesForAgent = (agentId: string | null) => 
  (state: RootState) => {
    const agentKey = agentId || 'none';
    return state.studioAgents.chatMessagesByAgent[agentKey] || [];
  };

// Get messages for currently selected agent (or 'none' if no agent selected)
export const selectCurrentAgentChatMessages = (state: RootState) => {
  const agentId = state.studioAgents.selectedAgentId;
  const agentKey = agentId || 'none';
  return state.studioAgents.chatMessagesByAgent[agentKey] || [];
};

// Get all messages grouped by agent (for debugging/admin)
export const selectAllAgentMessages = (state: RootState) => {
  return state.studioAgents.chatMessagesByAgent;
};

// Deprecated: Updated to use new structure for backward compatibility
export const selectChatMessages = selectCurrentAgentChatMessages;

// Session Selectors
export const selectCurrentSessionId = (state: RootState) => state.studioSession.currentSessionId;
export const selectActiveSessionId = (state: RootState) => state.studioSession.activeSessionId;
export const selectIsInitialized = (state: RootState) => state.studioSession.isInitialized;
export const selectConversationMessages = (state: RootState) => state.studioSession.conversationMessages;
export const selectIsLoadingConversation = (state: RootState) => state.studioSession.isLoadingConversation;
export const selectUserConversationRole = (state: RootState) => state.studioSession.userConversationRole;
export const selectPersistenceEnabled = (state: RootState) => state.studioSession.persistenceEnabled;

// Global Chat Selectors - Session-based
export const selectGlobalChats = (state: RootState) => state.studioSession.globalChats;

// Get global chat messages for a specific session
export const selectGlobalChatForSession = (sessionId: string | null) => 
  (state: RootState) => {
    if (!sessionId) return [];
    return state.studioSession.globalChats[sessionId] || [];
  };

// Get active session's global chat messages (primary selector for display)
export const selectActiveSessionGlobalChat = (state: RootState) => {
  const { activeSessionId, globalChats } = state.studioSession;
  if (!activeSessionId) {
    return [];
  }
  return globalChats[activeSessionId] || [];
};

// Shared Session Selectors
export const selectShareToken = (state: RootState) => state.studioSession.shareToken;
export const selectIsSharedSession = (state: RootState) => state.studioSession.isSharedSession;
export const selectShareTokenForSession = (sessionId: string) => 
  (state: RootState) => state.studioSession.shareTokenForSession[sessionId] || null;
export const selectActiveCollaborators = (sessionId: string) =>
  (state: RootState) => state.studioSession.activeCollaborators[sessionId] || [];
export const selectMessageUser = (messageId: string) =>
  (state: RootState) => state.studioSession.messageUserMap[messageId] || null;

