import { createSlice, PayloadAction } from '@reduxjs/toolkit';
import { SelectedTool, SelectedSubagent } from '@/components/studio/AgentBuilderExplorer';

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string; // ISO string format for Redux serialization
  suggestedTools?: SelectedTool[];
  clarificationQuestions?: string[];
  needsClarification?: boolean;
  sources?: Array<{
    id: string;
    content_preview: string;
    score: number;
    metadata: Record<string, unknown>;
  }>;
  metadata?: Record<string, unknown>; // For storing suggested_followups, citations, etc.
}

export interface SuggestedAgentConfig {
  agent_name?: string;
  agent_description?: string;
  system_prompt?: string;
}

export interface SelectedAgentMetadata {
  inputPlaceholder?: string;
  conversationStarter?: string;
  enableCitations?: boolean;
  hasKnowledgeBase?: boolean;
  allowFileUploads?: boolean;
  allowedFileTypes?: string[];
}

export interface StudioAgentsState {
  selectedTools: SelectedTool[];
  selectedTool: SelectedTool | null;
  suggestedTools: SelectedTool[];
  selectedSubagents: SelectedSubagent[];
  // New: Agent-isolated message storage
  chatMessagesByAgent: {
    [agentId: string]: ChatMessage[];  // 'none' for no agent selected
  };
  // Deprecated: Keep for backward compatibility and migration
  chatMessages?: ChatMessage[];
  isProcessingChat: boolean;
  suggestedAgentConfig: SuggestedAgentConfig | null;
  selectedAgentId: string | null;
  selectedAgentMetadata: SelectedAgentMetadata | null;
  useStaleData: boolean; // Toggle for using stale data from knowledge base
}

const initialState: StudioAgentsState = {
  selectedTools: [],
  selectedTool: null,
  suggestedTools: [],
  selectedSubagents: [],
  chatMessagesByAgent: {},
  chatMessages: [], // Deprecated: kept for migration
  isProcessingChat: false,
  suggestedAgentConfig: null,
  selectedAgentId: null,
  selectedAgentMetadata: null,
  useStaleData: false, // Default to realtime data
};

const studioAgentsSlice = createSlice({
  name: 'studioAgents',
  initialState,
  reducers: {
    setSelectedTools: (state, action: PayloadAction<SelectedTool[]>) => {
      state.selectedTools = action.payload;
    },
    addSelectedTool: (state, action: PayloadAction<SelectedTool>) => {
      // Check if tool already exists
      const exists = state.selectedTools.some(
        t => t.server === action.payload.server && t.toolName === action.payload.toolName
      );
      if (!exists) {
        state.selectedTools.push(action.payload);
      }
    },
    removeSelectedTool: (state, action: PayloadAction<{ server: string; toolName: string }>) => {
      state.selectedTools = state.selectedTools.filter(
        t => !(t.server === action.payload.server && t.toolName === action.payload.toolName)
      );
    },
    setSelectedTool: (state, action: PayloadAction<SelectedTool | null>) => {
      state.selectedTool = action.payload;
    },
    setSuggestedTools: (state, action: PayloadAction<SelectedTool[]>) => {
      state.suggestedTools = action.payload;
    },
    setSelectedSubagents: (state, action: PayloadAction<SelectedSubagent[]>) => {
      state.selectedSubagents = action.payload;
    },
    addSelectedSubagent: (state, action: PayloadAction<SelectedSubagent>) => {
      const exists = state.selectedSubagents.some(sa => sa.id === action.payload.id);
      if (!exists) {
        state.selectedSubagents.push(action.payload);
      }
    },
    removeSelectedSubagent: (state, action: PayloadAction<string>) => {
      state.selectedSubagents = state.selectedSubagents.filter(sa => sa.id !== action.payload);
    },
    // Deprecated: Use addChatMessageForAgent instead
    addChatMessage: (state, action: PayloadAction<ChatMessage>) => {
      // Migrate to new structure if old messages exist
      if (state.chatMessages && state.chatMessages.length > 0 && !state.chatMessagesByAgent['none']) {
        state.chatMessagesByAgent['none'] = [...state.chatMessages];
      }
      // Add to 'none' bucket (no agent selected)
      if (!state.chatMessagesByAgent['none']) {
        state.chatMessagesByAgent['none'] = [];
      }
      state.chatMessagesByAgent['none'].push(action.payload);
      // Also update deprecated field for backward compatibility
      if (!state.chatMessages) {
        state.chatMessages = [];
      }
      state.chatMessages.push(action.payload);
    },
    // Deprecated: Use setChatMessagesForAgent instead
    setChatMessages: (state, action: PayloadAction<ChatMessage[]>) => {
      // Set messages for 'none' bucket (no agent selected)
      state.chatMessagesByAgent['none'] = action.payload;
      // Also update deprecated field for backward compatibility
      state.chatMessages = action.payload;
    },
    // Deprecated: Use clearChatMessagesForAgent instead
    clearChatMessages: (state) => {
      state.chatMessagesByAgent['none'] = [];
      // Also update deprecated field for backward compatibility
      if (state.chatMessages) {
        state.chatMessages = [];
      }
    },
    // New: Agent-specific message actions
    addChatMessageForAgent: (state, action: PayloadAction<{ agentId: string | null; message: ChatMessage }>) => {
      const agentKey = action.payload.agentId || 'none';
      if (!state.chatMessagesByAgent[agentKey]) {
        state.chatMessagesByAgent[agentKey] = [];
      }
      
      // Ensure timestamp is always a valid ISO string (safety check)
      const message = {
        ...action.payload.message,
        timestamp: (() => {
          const ts = action.payload.message.timestamp;
          if (typeof ts === 'string' && ts.trim() !== '') {
            // Validate it's a valid date string
            const date = new Date(ts);
            return isNaN(date.getTime()) ? new Date().toISOString() : ts;
          } else if (ts instanceof Date) {
            return isNaN(ts.getTime()) ? new Date().toISOString() : ts.toISOString();
          } else {
            // Invalid timestamp - use current time
            return new Date().toISOString();
          }
        })(),
      };
      
      state.chatMessagesByAgent[agentKey].push(message);
      
      // If this is for 'none' and deprecated field exists, keep it in sync
      if (agentKey === 'none' && state.chatMessages) {
        state.chatMessages.push(message);
      }
    },
    setChatMessagesForAgent: (state, action: PayloadAction<{ agentId: string | null; messages: ChatMessage[] }>) => {
      const agentKey = action.payload.agentId || 'none';
      
      // Ensure all timestamps are valid ISO strings (safety check)
      const messages = action.payload.messages.map(msg => ({
        ...msg,
        timestamp: (() => {
          const ts = msg.timestamp;
          if (typeof ts === 'string' && ts.trim() !== '') {
            // Validate it's a valid date string
            const date = new Date(ts);
            return isNaN(date.getTime()) ? new Date().toISOString() : ts;
          } else if (ts instanceof Date) {
            return isNaN(ts.getTime()) ? new Date().toISOString() : ts.toISOString();
          } else {
            // Invalid timestamp - use current time
            return new Date().toISOString();
          }
        })(),
      }));
      
      state.chatMessagesByAgent[agentKey] = messages;
      
      // If this is for 'none' and deprecated field exists, keep it in sync
      if (agentKey === 'none' && state.chatMessages !== undefined) {
        state.chatMessages = messages;
      }
    },
    clearChatMessagesForAgent: (state, action: PayloadAction<string | null>) => {
      const agentKey = action.payload || 'none';
      state.chatMessagesByAgent[agentKey] = [];
      
      // If this is for 'none' and deprecated field exists, clear it too
      if (agentKey === 'none' && state.chatMessages) {
        state.chatMessages = [];
      }
    },
    loadChatMessagesForAgent: (state, action: PayloadAction<{ agentId: string | null; messages: ChatMessage[] }>) => {
      // Same as setChatMessagesForAgent, but with explicit naming for API loading
      const agentKey = action.payload.agentId || 'none';
      
      // Ensure all timestamps are valid ISO strings (safety check)
      const messages = action.payload.messages.map(msg => ({
        ...msg,
        timestamp: (() => {
          const ts = msg.timestamp;
          if (typeof ts === 'string' && ts.trim() !== '') {
            // Validate it's a valid date string
            const date = new Date(ts);
            return isNaN(date.getTime()) ? new Date().toISOString() : ts;
          } else if (ts instanceof Date) {
            return isNaN(ts.getTime()) ? new Date().toISOString() : ts.toISOString();
          } else {
            // Invalid timestamp - use current time
            return new Date().toISOString();
          }
        })(),
      }));
      
      state.chatMessagesByAgent[agentKey] = messages;
      
      // If this is for 'none' and deprecated field exists, keep it in sync
      if (agentKey === 'none' && state.chatMessages !== undefined) {
        state.chatMessages = messages;
      }
    },
    setIsProcessingChat: (state, action: PayloadAction<boolean>) => {
      state.isProcessingChat = action.payload;
    },
    setSuggestedAgentConfig: (state, action: PayloadAction<SuggestedAgentConfig | null>) => {
      state.suggestedAgentConfig = action.payload;
    },
    setSelectedAgentId: (state, action: PayloadAction<string | null>) => {
      state.selectedAgentId = action.payload;
      // Clear metadata when deselecting agent
      if (action.payload === null) {
        state.selectedAgentMetadata = null;
      }
    },
    setSelectedAgentMetadata: (state, action: PayloadAction<SelectedAgentMetadata | null>) => {
      state.selectedAgentMetadata = action.payload;
    },
    setUseStaleData: (state, action: PayloadAction<boolean>) => {
      state.useStaleData = action.payload;
    },
    resetAgentBuilder: (state) => {
      state.selectedTools = [];
      state.selectedTool = null;
      state.suggestedTools = [];
      state.selectedSubagents = [];
      // Clear only 'none' messages, preserve agent-specific messages
      state.chatMessagesByAgent['none'] = [];
      if (state.chatMessages) {
        state.chatMessages = [];
      }
      state.isProcessingChat = false;
      state.suggestedAgentConfig = null;
      // Don't reset selectedAgentId as it might be needed across sessions
    },
  },
});

export const {
  setSelectedTools,
  addSelectedTool,
  removeSelectedTool,
  setSelectedTool,
  setSuggestedTools,
  setSelectedSubagents,
  addSelectedSubagent,
  removeSelectedSubagent,
  // Deprecated actions (kept for backward compatibility)
  addChatMessage,
  setChatMessages,
  clearChatMessages,
  // New agent-specific actions
  addChatMessageForAgent,
  setChatMessagesForAgent,
  clearChatMessagesForAgent,
  loadChatMessagesForAgent,
  setIsProcessingChat,
  setSuggestedAgentConfig,
  setSelectedAgentId,
  setSelectedAgentMetadata,
  setUseStaleData,
  resetAgentBuilder,
} = studioAgentsSlice.actions;

export default studioAgentsSlice.reducer;

