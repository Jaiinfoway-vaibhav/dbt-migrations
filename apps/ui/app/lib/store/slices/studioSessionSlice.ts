import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string; // ISO string for Redux serialization
  metadata?: any;
  feedback?: any;
}

export interface StudioSessionState {
  currentSessionId: string | null;
  isInitialized: boolean;
  conversationMessages: Message[];
  isLoadingConversation: boolean;
  userConversationRole: "owner" | "editor" | "viewer" | null;
  persistenceEnabled: boolean;
}

const initialState: StudioSessionState = {
  currentSessionId: null,
  isInitialized: false,
  conversationMessages: [],
  isLoadingConversation: false,
  userConversationRole: null,
  persistenceEnabled: false,
};

const studioSessionSlice = createSlice({
  name: 'studioSession',
  initialState,
  reducers: {
    setCurrentSessionId: (state, action: PayloadAction<string | null>) => {
      state.currentSessionId = action.payload;
    },
    setIsInitialized: (state, action: PayloadAction<boolean>) => {
      state.isInitialized = action.payload;
    },
    setConversationMessages: (state, action: PayloadAction<Message[]>) => {
      state.conversationMessages = action.payload;
    },
    addConversationMessage: (state, action: PayloadAction<Message>) => {
      // Check if message already exists (by id)
      const exists = state.conversationMessages.some(m => m.id === action.payload.id);
      if (!exists) {
        state.conversationMessages.push(action.payload);
        // Sort by timestamp (ISO strings are sortable)
        state.conversationMessages.sort((a, b) => 
          a.timestamp.localeCompare(b.timestamp)
        );
      }
    },
    updateConversationMessage: (state, action: PayloadAction<{ id: string; updates: Partial<Message> }>) => {
      const index = state.conversationMessages.findIndex(m => m.id === action.payload.id);
      if (index !== -1) {
        state.conversationMessages[index] = { ...state.conversationMessages[index], ...action.payload.updates };
      }
    },
    removeConversationMessage: (state, action: PayloadAction<string>) => {
      state.conversationMessages = state.conversationMessages.filter(m => m.id !== action.payload);
    },
    clearConversationMessages: (state) => {
      state.conversationMessages = [];
    },
    setIsLoadingConversation: (state, action: PayloadAction<boolean>) => {
      state.isLoadingConversation = action.payload;
    },
    setUserConversationRole: (state, action: PayloadAction<"owner" | "editor" | "viewer" | null>) => {
      state.userConversationRole = action.payload;
    },
    setPersistenceEnabled: (state, action: PayloadAction<boolean>) => {
      state.persistenceEnabled = action.payload;
    },
    resetSession: (state) => {
      state.currentSessionId = null;
      state.conversationMessages = [];
      state.isLoadingConversation = false;
      state.userConversationRole = null;
      // Don't reset isInitialized or persistenceEnabled
    },
  },
});

export const {
  setCurrentSessionId,
  setIsInitialized,
  setConversationMessages,
  addConversationMessage,
  updateConversationMessage,
  removeConversationMessage,
  clearConversationMessages,
  setIsLoadingConversation,
  setUserConversationRole,
  setPersistenceEnabled,
  resetSession,
} = studioSessionSlice.actions;

export default studioSessionSlice.reducer;

