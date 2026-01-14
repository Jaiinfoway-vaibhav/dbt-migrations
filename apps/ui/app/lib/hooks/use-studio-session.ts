import { useEffect } from 'react';
import { useUser } from '@clerk/nextjs';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import {
  selectCurrentSessionId,
  selectConversationMessages,
} from '@/lib/store/selectors/studioSelectors';
import {
  setConversationMessages,
  setIsLoadingConversation,
  setUserConversationRole,
} from '@/lib/store/slices/studioSessionSlice';
import { Message } from '@/lib/store/slices/studioSessionSlice';
import { WEBSOCKET_HTTP_URL } from "@/lib/config/api-urls";

export const useStudioSession = () => {
  const { user } = useUser();
  const dispatch = useAppDispatch();
  const currentSessionId = useAppSelector(selectCurrentSessionId);
  const conversationMessages = useAppSelector(selectConversationMessages);

  // Reset role when switching to a normal session (not UUID)
  useEffect(() => {
    if (!currentSessionId) return;

    const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(currentSessionId);
    if (!isUUID) {
      console.log(`[Session Reset] Normal session detected, resetting role`);
      dispatch(setUserConversationRole(null));
    }
  }, [dispatch, currentSessionId]);

  // Load session messages (works for both session-* and UUID session IDs)
  useEffect(() => {
    const loadSession = async () => {
      if (!currentSessionId) {
        dispatch(setConversationMessages([]));
        return;
      }

      console.log(`[loadSession] 🔄 Loading session: ${currentSessionId}`);
      dispatch(setIsLoadingConversation(true));
      dispatch(setConversationMessages([]));

      try {
        const headers: Record<string, string> = {
          "Content-Type": "application/json",
        };
        if (user?.id) {
          headers["X-User-Id"] = user.id;
        }
        
        const res = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${currentSessionId}?include_messages=true`, {
          headers,
        });

        console.log(`[loadSession] API response status: ${res.status}`);

        if (res.ok) {
          const data = await res.json();
          console.log(`[loadSession] ✅ Loaded session:`, {
            id: data.id,
            session_id: data.session_id,
            title: data.title,
            messageCount: data.messages?.length || 0,
          });

          const formattedMessages: Message[] = (data.messages || []).map((msg: any) => {
            const metadata = msg.metadata || {};
            const feedback = metadata.feedback || {};
            
            // Convert timestamp to ISO string (handle various formats)
            let timestampStr: string;
            if (msg.timestamp) {
              timestampStr = typeof msg.timestamp === 'string' 
                ? msg.timestamp 
                : new Date(msg.timestamp).toISOString();
            } else if (msg.created_at) {
              timestampStr = typeof msg.created_at === 'string'
                ? msg.created_at
                : new Date(msg.created_at).toISOString();
            } else {
              // Fallback to current time if no timestamp
              timestampStr = new Date().toISOString();
            }
            
            return {
              id: msg.id || msg.message_id,
              role: msg.role,
              content: msg.content,
              timestamp: timestampStr,
              metadata: metadata,
              feedback: feedback,
            };
          });

          dispatch(setConversationMessages(formattedMessages));

          // Set user role if available
          if (data.user_role) {
            dispatch(setUserConversationRole(data.user_role));
          }
        } else {
          console.warn(`[loadSession] Failed to load session: ${res.status}`);
          dispatch(setConversationMessages([]));
        }
      } catch (error) {
        console.error(`[loadSession] Error loading session:`, error);
        dispatch(setConversationMessages([]));
      } finally {
        dispatch(setIsLoadingConversation(false));
      }
    };

    loadSession();
  }, [dispatch, currentSessionId]);

  return {
    currentSessionId,
    conversationMessages,
  };
};

