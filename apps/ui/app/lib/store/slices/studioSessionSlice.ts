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
  currentSessionId: string | null; // For WebSocket/URL management
  activeSessionId: string | null; // Currently active session for global chat display
  isInitialized: boolean;
  conversationMessages: Message[]; // Deprecated: kept for backward compatibility
  globalChats: {
    [sessionId: string]: Message[]; // Global chat messages per session
  };
  isLoadingConversation: boolean;
  userConversationRole: "owner" | "editor" | "viewer" | null;
  persistenceEnabled: boolean;
  // Shared session state
  shareToken: string | null; // Current share token if viewing shared session
  isSharedSession: boolean; // Whether current session is a shared session
  shareTokenForSession: { [sessionId: string]: string }; // Map of session IDs to their share tokens
  activeCollaborators: { [sessionId: string]: string[] }; // Map of session IDs to list of active user IDs
  messageUserMap: { [messageId: string]: string }; // Map of message IDs to user IDs for attribution
}

const initialState: StudioSessionState = {
  currentSessionId: null,
  activeSessionId: null,
  isInitialized: false,
  conversationMessages: [], // Deprecated: kept for backward compatibility
  globalChats: {},
  isLoadingConversation: false,
  userConversationRole: null,
  persistenceEnabled: false,
  // Shared session state
  shareToken: null,
  isSharedSession: false,
  shareTokenForSession: {},
  activeCollaborators: {},
  messageUserMap: {},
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
      state.activeSessionId = null;
      state.conversationMessages = [];
      state.globalChats = {};
      state.isLoadingConversation = false;
      state.userConversationRole = null;
      // Don't reset isInitialized or persistenceEnabled
    },
    // Session-based global chat management
    setActiveSessionId: (state, action: PayloadAction<string | null>) => {
      console.log(`[studioSessionSlice] 🔄 setActiveSessionId: ${state.activeSessionId} → ${action.payload}`);
      state.activeSessionId = action.payload;
      console.log(`[studioSessionSlice] ✅ activeSessionId updated to: ${state.activeSessionId}`);
    },
    setGlobalChatMessages: (state, action: PayloadAction<{ sessionId: string; messages: Message[] }>) => {
      const { sessionId, messages } = action.payload;
      console.log(`[studioSessionSlice] 📝 setGlobalChatMessages:`, {
        sessionId,
        messagesLength: messages.length,
        activeSessionId: state.activeSessionId,
        previousMessagesLength: state.globalChats[sessionId]?.length || 0,
      });
      state.globalChats[sessionId] = messages;
      console.log(`[studioSessionSlice] ✅ globalChats[${sessionId}] = ${messages.length} messages`);
      console.log(`[studioSessionSlice] 📋 All globalChats keys:`, Object.keys(state.globalChats));
      // Also update conversationMessages for backward compatibility if this is the active session
      if (state.activeSessionId === sessionId) {
        state.conversationMessages = messages;
        console.log(`[studioSessionSlice] ✅ Updated conversationMessages (backward compat) for active session`);
      }
    },
    addGlobalChatMessage: (state, action: PayloadAction<{ sessionId: string; message: Message }>) => {
      const { sessionId, message } = action.payload;
      if (!state.globalChats[sessionId]) {
        state.globalChats[sessionId] = [];
      }
      // Check if message already exists (by id)
      const exists = state.globalChats[sessionId].some(m => m.id === message.id);
      if (!exists) {
        state.globalChats[sessionId].push(message);
        // Sort by timestamp (ISO strings are sortable)
        state.globalChats[sessionId].sort((a, b) => 
          a.timestamp.localeCompare(b.timestamp)
        );
      }
      // Also update conversationMessages for backward compatibility if this is the active session
      if (state.activeSessionId === sessionId) {
        const existsInConversation = state.conversationMessages.some(m => m.id === message.id);
        if (!existsInConversation) {
          state.conversationMessages.push(message);
          state.conversationMessages.sort((a, b) => 
            a.timestamp.localeCompare(b.timestamp)
          );
        }
      }
    },
    updateGlobalChatMessage: (state, action: PayloadAction<{ sessionId: string; messageId: string; updates: Partial<Message> }>) => {
      const { sessionId, messageId, updates } = action.payload;
      if (state.globalChats[sessionId]) {
        const index = state.globalChats[sessionId].findIndex(m => m.id === messageId);
        if (index !== -1) {
          state.globalChats[sessionId][index] = { ...state.globalChats[sessionId][index], ...updates };
        }
      }
      // Also update conversationMessages for backward compatibility if this is the active session
      if (state.activeSessionId === sessionId) {
        const index = state.conversationMessages.findIndex(m => m.id === messageId);
        if (index !== -1) {
          state.conversationMessages[index] = { ...state.conversationMessages[index], ...updates };
        }
      }
    },
    removeGlobalChatMessage: (state, action: PayloadAction<{ sessionId: string; messageId: string }>) => {
      const { sessionId, messageId } = action.payload;
      if (state.globalChats[sessionId]) {
        state.globalChats[sessionId] = state.globalChats[sessionId].filter(m => m.id !== messageId);
      }
      // Also update conversationMessages for backward compatibility if this is the active session
      if (state.activeSessionId === sessionId) {
        state.conversationMessages = state.conversationMessages.filter(m => m.id !== messageId);
      }
    },
    clearGlobalChatMessages: (state, action: PayloadAction<string>) => {
      const sessionId = action.payload;
      if (state.globalChats[sessionId]) {
        delete state.globalChats[sessionId];
      }
      // Also clear conversationMessages if this is the active session
      if (state.activeSessionId === sessionId) {
        state.conversationMessages = [];
      }
    },
    removeSessionFromState: (state, action: PayloadAction<string>) => {
      const sessionId = action.payload;
      // Remove from globalChats
      if (state.globalChats[sessionId]) {
        delete state.globalChats[sessionId];
      }
      // If this was the active session, reset it
      if (state.activeSessionId === sessionId) {
        state.activeSessionId = null;
      }
      if (state.currentSessionId === sessionId) {
        state.currentSessionId = null;
      }
      // Clear conversationMessages if active session was cleared
      if (state.activeSessionId === null) {
        state.conversationMessages = [];
      }
      // Clean up shared session state
      if (state.shareTokenForSession[sessionId]) {
        delete state.shareTokenForSession[sessionId];
      }
      if (state.activeCollaborators[sessionId]) {
        delete state.activeCollaborators[sessionId];
      }
    },
    // Shared session management
    setShareToken: (state, action: PayloadAction<string | null>) => {
      state.shareToken = action.payload;
    },
    setIsSharedSession: (state, action: PayloadAction<boolean>) => {
      state.isSharedSession = action.payload;
    },
    setShareTokenForSession: (state, action: PayloadAction<{ sessionId: string; token: string }>) => {
      const { sessionId, token } = action.payload;
      state.shareTokenForSession[sessionId] = token;
    },
    setActiveCollaborators: (state, action: PayloadAction<{ sessionId: string; userIds: string[] }>) => {
      const { sessionId, userIds } = action.payload;
      state.activeCollaborators[sessionId] = userIds;
    },
    setMessageUser: (state, action: PayloadAction<{ messageId: string; userId: string }>) => {
      const { messageId, userId } = action.payload;
      state.messageUserMap[messageId] = userId;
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
  setActiveSessionId,
  setGlobalChatMessages,
  addGlobalChatMessage,
  updateGlobalChatMessage,
  removeGlobalChatMessage,
  clearGlobalChatMessages,
  removeSessionFromState,
  setShareToken,
  setIsSharedSession,
  setShareTokenForSession,
  setActiveCollaborators,
  setMessageUser,
} = studioSessionSlice.actions;

export default studioSessionSlice.reducer;

