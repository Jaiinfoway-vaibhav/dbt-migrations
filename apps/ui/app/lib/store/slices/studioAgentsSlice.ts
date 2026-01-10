import { createSlice, PayloadAction } from '@reduxjs/toolkit';
import { SelectedTool, SelectedSubagent } from '@/components/studio/AgentBuilderExplorer';

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
  suggestedTools?: SelectedTool[];
  clarificationQuestions?: string[];
  needsClarification?: boolean;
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
  chatMessages: ChatMessage[];
  isProcessingChat: boolean;
  suggestedAgentConfig: SuggestedAgentConfig | null;
  selectedAgentId: string | null;
  selectedAgentMetadata: SelectedAgentMetadata | null;
}

const initialState: StudioAgentsState = {
  selectedTools: [],
  selectedTool: null,
  suggestedTools: [],
  selectedSubagents: [],
  chatMessages: [],
  isProcessingChat: false,
  suggestedAgentConfig: null,
  selectedAgentId: null,
  selectedAgentMetadata: null,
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
    addChatMessage: (state, action: PayloadAction<ChatMessage>) => {
      state.chatMessages.push(action.payload);
    },
    setChatMessages: (state, action: PayloadAction<ChatMessage[]>) => {
      state.chatMessages = action.payload;
    },
    clearChatMessages: (state) => {
      state.chatMessages = [];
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
    resetAgentBuilder: (state) => {
      state.selectedTools = [];
      state.selectedTool = null;
      state.suggestedTools = [];
      state.selectedSubagents = [];
      state.chatMessages = [];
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
  addChatMessage,
  setChatMessages,
  clearChatMessages,
  setIsProcessingChat,
  setSuggestedAgentConfig,
  setSelectedAgentId,
  setSelectedAgentMetadata,
  resetAgentBuilder,
} = studioAgentsSlice.actions;

export default studioAgentsSlice.reducer;

