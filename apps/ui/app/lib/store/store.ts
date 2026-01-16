import { configureStore } from '@reduxjs/toolkit';
import userReducer from './slices/userSlice';
import studioLayoutReducer from './slices/studioLayoutSlice';
import studioModalsReducer from './slices/studioModalsSlice';
import studioDocumentsReducer from './slices/studioDocumentsSlice';
import studioAgentsReducer from './slices/studioAgentsSlice';
import studioSessionReducer from './slices/studioSessionSlice';
import studioToolsReducer from './slices/studioToolsSlice';
import agentBuilderReducer from './slices/agentBuilderSlice';

export const store = configureStore({
  reducer: {
    user: userReducer,
    studioLayout: studioLayoutReducer,
    studioModals: studioModalsReducer,
    studioDocuments: studioDocumentsReducer,
    studioAgents: studioAgentsReducer,
    studioSession: studioSessionReducer,
    studioTools: studioToolsReducer,
    agentBuilder: agentBuilderReducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        // Ignore these action types
        ignoredActions: [
          'user/setUser',
          'user/updateUser',
          'studioDocuments/addDocument',
          'studioDocuments/updateDocument',
          'studioAgents/addChatMessage',
          'studioAgents/setChatMessages',
          'studioSession/addConversationMessage',
          'studioSession/setConversationMessages',
          'agentBuilder/addMessage',
          'agentBuilder/setMessages',
        ],
        // Ignore these field paths in all actions
        ignoredActionPaths: ['payload.user', 'payload.meta', 'payload.uploadedAt'],
        // Ignore these paths in the state
        ignoredPaths: [
          'user.user',
          'studioDocuments.documents[].uploadedAt',
          // Timestamps are now ISO strings (serializable), so no need to ignore
        ],
      },
    }),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;

