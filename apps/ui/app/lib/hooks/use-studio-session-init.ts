import { useEffect } from 'react';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import { selectCurrentSessionId, selectIsInitialized } from '@/lib/store/selectors/studioSelectors';
import { setCurrentSessionId, setIsInitialized } from '@/lib/store/slices/studioSessionSlice';
import { listSessions, createSession, generateSessionId } from '@/lib/api/sessions';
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
              alert(`You don't have access to this session.`);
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
          dispatch(setCurrentSessionId(latestSession.session_id));
        } else {
          const newSessionId = generateSessionId();
          dispatch(setCurrentSessionId(newSessionId));
          await createSession("New Notebook", newSessionId, userId);
        }
      } catch (error) {
        console.error("Failed to initialize session:", error);
        const newSessionId = generateSessionId();
        dispatch(setCurrentSessionId(newSessionId));
      }

      dispatch(setIsInitialized(true));
    };

    initSession();
  }, [dispatch, isLoaded, isSignedIn, userId, isInitialized]);

  return isInitialized;
};

