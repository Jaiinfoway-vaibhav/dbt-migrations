import { createSlice, PayloadAction } from '@reduxjs/toolkit';
import { SelectedTool } from '@/components/studio/AgentBuilderExplorer';

export interface AgentBuilderMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string; // ISO string format for Redux serialization
  suggestedTools?: SelectedTool[];
  clarificationQuestions?: string[];
  needsClarification?: boolean;
  metadata?: Record<string, unknown>;
}

export interface AgentBuilderState {
  messages: AgentBuilderMessage[];
  isProcessing: boolean;
}

const initialState: AgentBuilderState = {
  messages: [],
  isProcessing: false,
};

const agentBuilderSlice = createSlice({
  name: 'agentBuilder',
  initialState,
  reducers: {
    addMessage: (state, action: PayloadAction<AgentBuilderMessage>) => {
      state.messages.push(action.payload);
    },
    setMessages: (state, action: PayloadAction<AgentBuilderMessage[]>) => {
      state.messages = action.payload;
    },
    clearMessages: (state) => {
      state.messages = [];
    },
    setIsProcessing: (state, action: PayloadAction<boolean>) => {
      state.isProcessing = action.payload;
    },
    reset: (state) => {
      state.messages = [];
      state.isProcessing = false;
    },
  },
});

export const {
  addMessage,
  setMessages,
  clearMessages,
  setIsProcessing,
  reset,
} = agentBuilderSlice.actions;

export default agentBuilderSlice.reducer;
