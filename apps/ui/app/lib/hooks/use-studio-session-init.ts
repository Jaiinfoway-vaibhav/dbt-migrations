import { useEffect } from 'react';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import { selectCurrentSessionId, selectIsInitialized } from '@/lib/store/selectors/studioSelectors';
import { 
  setCurrentSessionId, 
  setIsInitialized, 
  setActiveSessionId,
  setGlobalChatMessages 
} from '@/lib/store/slices/studioSessionSlice';
import { listSessions, createNewSession, getGlobalChatMessages } from '@/lib/api/sessions';
import ports from '@/../../../packages/core/ports.json';

export const useStudioSessionInit = (userId: string | null, isLoaded: boolean, isSignedIn: boolean) => {
  const dispatch = useAppDispatch();
  const currentSessionId = useAppSelector(selectCurrentSessionId);
  const isInitialized = useAppSelector(selectIsInitialized);

  // Monitor URL params for sessionId changes
  useEffect(() => {
    if (!isLoaded || !isSignedIn || !userId) return;

    let lastSessionId: string | null = null;

    const checkUrlParams = () => {
      const urlParams = new URLSearchParams(window.location.search);
      const sessionId = urlParams.get('sessionId') || urlParams.get('conversationId');

      if (sessionId && sessionId !== lastSessionId) {
        lastSessionId = sessionId;
        console.log(`[Studio] 🔄 URL sessionId detected: ${sessionId}`);
        const loadFromUrl = async () => {
          try {
            console.log(`[Studio] 🔍 Checking access for session from URL: ${sessionId}, userId: ${userId}`);
            const accessCheck = await fetch(`http://localhost:${ports.services.websocket}/api/sessions/${sessionId}`, {
              headers: { "X-User-Id": userId }
            });
            if (accessCheck.ok) {
              const sessionData = await accessCheck.json();
              console.log(`[Studio] ✅ Access granted, loading session from URL: ${sessionId}`);
              dispatch(setCurrentSessionId(sessionId));
            } else {
              const errorText = await accessCheck.text();
              console.warn(`[Studio] ❌ Access denied for session ${sessionId}: ${accessCheck.status} - ${errorText}`);
            }
          } catch (err) {
            console.error(`[Studio] ❌ Error checking session access:`, err);
          }
        };
        loadFromUrl();
      } else if (!sessionId && lastSessionId) {
        lastSessionId = null;
        console.log(`[Studio] SessionId removed from URL, resetting session`);
      }
    };

    checkUrlParams();

    const interval = setInterval(() => {
      if (window.location.pathname === '/studio') {
        checkUrlParams();
      }
    }, 300);

    window.addEventListener('popstate', checkUrlParams);

    const originalPushState = history.pushState;
    history.pushState = function(...args) {
      originalPushState.apply(history, args);
      setTimeout(checkUrlParams, 100);
    };

    return () => {
      clearInterval(interval);
      window.removeEventListener('popstate', checkUrlParams);
      history.pushState = originalPushState;
    };
  }, [dispatch, isLoaded, isSignedIn, userId]);

  // Initialize session from database or generate new one
  useEffect(() => {
    const initSession = async () => {
      if (!isLoaded || !isSignedIn || !userId || isInitialized) return;

      try {
        const urlParams = new URLSearchParams(window.location.search);
        const sessionId = urlParams.get('sessionId') || urlParams.get('conversationId');

        console.log(`[Studio] Initializing session. URL sessionId: ${sessionId}`);

        if (sessionId) {
          try {
            console.log(`[Studio] 🔍 Checking access for session: ${sessionId}, userId: ${userId}`);
            const accessCheck = await fetch(`http://localhost:${ports.services.websocket}/api/sessions/${sessionId}`, {
              headers: { "X-User-Id": userId }
            });
            if (accessCheck.ok) {
              console.log(`[Studio] ✅ Access granted, loading session: ${sessionId}`);
              dispatch(setCurrentSessionId(sessionId));
              dispatch(setIsInitialized(true));
              return;
            } else {
              const errorText = await accessCheck.text();
              console.warn(`[Studio] ❌ Access denied: ${accessCheck.status} - ${errorText}`);
              console.warn(`[Studio] Session: ${sessionId}, User: ${userId}`);

              // If it's a 404, the session doesn't exist - continue to load user's sessions
              if (accessCheck.status === 404) {
                console.log(`[Studio] Session ${sessionId} not found, will load user's sessions instead...`);
                // Fall through to load user's sessions below
              } else {
                // For 403 (permission denied), show error
                alert(`You don't have access to this session. Loading your own sessions instead.`);
              }
              // Don't return here - let it fall through to load user's sessions
            }
          } catch (err) {
            console.error(`[Studio] ❌ Error checking access:`, err);
            alert(`Failed to load session. Please try again.`);
          }
        }

        console.log("[Studio] No conversationId in URL - loading user's own sessions");
        const response = await listSessions(userId);

        if (response.sessions.length > 0) {
          const latestSession = response.sessions[0];
          const sessionId = latestSession.session_id;
          
          // Set both currentSessionId (for WebSocket) and activeSessionId (for global chat)
          dispatch(setCurrentSessionId(sessionId));
          dispatch(setActiveSessionId(sessionId));
          
          // Load global chat messages for latest session
          try {
            const messages = await getGlobalChatMessages(sessionId, 100);
            // Convert API messages to Redux format
            const reduxMessages = messages.map(msg => ({
              id: msg.message_id,
              role: msg.role as "user" | "assistant",
              content: msg.content,
              timestamp: msg.created_at || new Date().toISOString(),
              metadata: {
                sources: msg.sources,
                intent: msg.intent,
                rag_used: msg.rag_used,
                processing_time_ms: msg.processing_time_ms,
              },
            }));
            dispatch(setGlobalChatMessages({ sessionId, messages: reduxMessages }));
            console.log(`[Studio] ✅ Loaded ${reduxMessages.length} global chat messages for latest session`);
          } catch (error) {
            console.error(`[Studio] Failed to load global chat messages:`, error);
            // Continue anyway - messages might not exist yet
          }
        } else {
          // No sessions exist - create new one (backend generates session_id)
          const newSession = await createNewSession(userId, "New Notebook");
          const newSessionId = newSession.session_id;
          dispatch(setCurrentSessionId(newSessionId));
          dispatch(setActiveSessionId(newSessionId));
          // Initialize empty array for new session
          dispatch(setGlobalChatMessages({ sessionId: newSessionId, messages: [] }));
        }
      } catch (error) {
        console.error("Failed to initialize session:", error);
        // Fallback: create new session (backend generates session_id)
        try {
          const newSession = await createNewSession(userId || "anonymous", "New Notebook");
          const newSessionId = newSession.session_id;
          dispatch(setCurrentSessionId(newSessionId));
          dispatch(setActiveSessionId(newSessionId));
          dispatch(setGlobalChatMessages({ sessionId: newSessionId, messages: [] }));
        } catch (createError) {
          console.error("Failed to create fallback session:", createError);
        }
      }

      dispatch(setIsInitialized(true));
    };

    initSession();
  }, [dispatch, isLoaded, isSignedIn, userId, isInitialized]);

  return isInitialized;
};

