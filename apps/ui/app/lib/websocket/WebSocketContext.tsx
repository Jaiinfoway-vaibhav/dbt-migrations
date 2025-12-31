"use client";

import React, { createContext, useContext, useCallback, useState, useEffect } from "react";
import { useWebSocket } from "./useWebSocket";
import { WebSocketMessage, WebSocketStatus, WebSocketMessageType, WebSocketMessageRole } from "./types";
import { Message } from "@/lib/chat/types";

// Processing status for showing what the system is doing
interface ProcessingStatus {
  intent: "general_chat" | "knowledge_query" | "hybrid";
  description: string;
}

interface WebSocketContextValue {
  status: WebSocketStatus;
  error: string | null;
  sendMessage: (content: string, sessionId?: string) => boolean;
  // Keep sendResearchMessage for backwards compatibility - now just calls sendMessage
  sendResearchMessage: (content: string, sessionId?: string, researchParams?: { top_k?: number; filters?: Record<string, unknown>; use_rag?: boolean }) => boolean;
  messages: Message[];
  isConnected: boolean;
  sessionId: string | null;
  setSessionId: (id: string | null) => void;
  // Processing status for UI feedback
  processingStatus: ProcessingStatus | null;
  // Add a message to the chat programmatically (e.g., for summaries after upload)
  addMessage: (message: Message) => void;
}

const WebSocketContext = createContext<WebSocketContextValue | undefined>(undefined);

interface WebSocketProviderProps {
  children: React.ReactNode;
  sessionId?: string | null;
  userId?: string | null;
  onSessionIdChange?: (id: string | null) => void;
}

export function WebSocketProvider({
  children,
  sessionId: initialSessionId,
  userId,
  onSessionIdChange,
}: WebSocketProviderProps) {
  const [sessionId, setSessionIdState] = useState<string | null>(initialSessionId || null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [processingStatus, setProcessingStatus] = useState<ProcessingStatus | null>(null);

  // Get WebSocket URL from environment or use default
  const getWebSocketUrl = useCallback((sessionId: string | null) => {
    if (!sessionId) return null;
  
    const baseUrl =
      process.env.NEXT_PUBLIC_WEBSOCKET_URL ?? "ws://localhost:8004";
  
    const url = new URL(`/ws/chat/${sessionId}`, baseUrl);
  
    if (userId) {
      url.searchParams.set("user_id", userId);
    }
  
    return url.toString();
  }, [userId]);

  const wsUrl = sessionId ? getWebSocketUrl(sessionId) : null;
  
  // Log WebSocket URL changes for debugging
  useEffect(() => {
    if (wsUrl) {
      console.log(`[WebSocketContext] WebSocket URL: ${wsUrl}, sessionId: ${sessionId}, userId: ${userId}`);
    } else {
      console.log(`[WebSocketContext] No WebSocket URL (sessionId: ${sessionId})`);
    }
  }, [wsUrl, sessionId, userId]);

  const handleMessage = useCallback((wsMessage: WebSocketMessage) => {
    // CRITICAL: Ignore notification messages - they should only be handled by NotificationCenter
    // Notification messages are sent to all user connections, but should not trigger any session changes
    if (wsMessage.type === WebSocketMessageType.NOTIFICATION) {
      console.log(`[WebSocketContext] Ignoring notification message - should be handled by NotificationCenter only`);
      return;
    }
    
    if (!wsMessage.session_id) return;
    
    // IMPORTANT: Only handle messages for the CURRENT session
    // DO NOT auto-switch sessions based on WebSocket messages
    // Sessions should only change when user explicitly clicks a notification
    if (wsMessage.session_id !== sessionId) {
      console.log(`[WebSocketContext] Ignoring message from different session: ${wsMessage.session_id} (current: ${sessionId})`);
      return;
    }

    // Handle status updates (shows what the system is doing)
    if (wsMessage.type === WebSocketMessageType.STATUS) {
      setProcessingStatus({
        intent: (wsMessage.intent as ProcessingStatus["intent"]) || "general_chat",
        description: wsMessage.description || "Processing...",
      });
      return;
    }

    // Handle system messages
    if (wsMessage.type === WebSocketMessageType.SYSTEM) {
      setMessages((prev) => {
        // Check if this system message already exists to prevent duplicates
        const exists = prev.some(
          (msg) =>
            msg.metadata?.system &&
            msg.metadata?.event === wsMessage.event &&
            msg.content === (wsMessage.content || wsMessage.event)
        );
        if (exists) return prev;

        const systemMessage: Message = {
          id: `system-${Date.now()}-${Math.random()}`,
          role: "assistant",
          content: wsMessage.content || wsMessage.event || "System notification",
          timestamp: wsMessage.timestamp ? new Date(wsMessage.timestamp) : new Date(),
          metadata: { system: true, event: wsMessage.event },
        };
        return [...prev, systemMessage];
      });
      return;
    }

    // Handle error messages
    if (wsMessage.type === WebSocketMessageType.ERROR) {
      setProcessingStatus(null); // Clear processing status
      setMessages((prev) => {
        const errorMessage: Message = {
          id: `error-${Date.now()}-${Math.random()}`,
          role: "assistant",
          content: wsMessage.error || "An error occurred",
          timestamp: new Date(),
          metadata: { error: true, code: wsMessage.code },
        };
        return [...prev, errorMessage];
      });
      return;
    }

    // Handle regular chat messages and research messages
    if ((wsMessage.type === WebSocketMessageType.MESSAGE || wsMessage.type === WebSocketMessageType.RESEARCH) && wsMessage.content) {
      setProcessingStatus(null); // Clear processing status when response arrives
      setMessages((prev) => {
        // Check if message already exists to prevent duplicates
        const messageId = wsMessage.message_id || `msg-${Date.now()}`;
        const exists = prev.some((msg) => msg.id === messageId);
        if (exists) return prev;

        const message: Message = {
          id: messageId,
          role: (wsMessage.role === WebSocketMessageRole.USER || wsMessage.role === WebSocketMessageRole.ASSISTANT || wsMessage.role === WebSocketMessageRole.SYSTEM)
            ? wsMessage.role
            : WebSocketMessageRole.ASSISTANT,
          content: wsMessage.content || "",
          timestamp: wsMessage.timestamp ? new Date(wsMessage.timestamp) : new Date(),
          metadata: {
            ...wsMessage.metadata,
            messageType: wsMessage.type, // Track if it's a research or regular message
          },
        };
        return [...prev, message];
      });
    }
  }, [sessionId]);

  const { status, error, sendMessage: wsSendMessage } = useWebSocket({
    url: wsUrl || "",
    onMessage: handleMessage,
    onConnect: () => {
      console.log("WebSocket connected to session:", sessionId);
    },
    onDisconnect: () => {
      console.log("WebSocket disconnected from session:", sessionId);
    },
    onError: (err) => {
      // Only log errors if not during initial connection attempt
      // WebSocket events don't serialize well, so we provide useful context
      console.warn("WebSocket connection issue:", {
        url: wsUrl,
        sessionId,
        readyState: err instanceof Event && (err.target as WebSocket)?.readyState
      });
    },
    reconnectInterval: 3000,
    maxReconnectAttempts: 5,
  });

  const sendMessage = useCallback(
    (content: string, targetSessionId?: string) => {
      const targetId = targetSessionId || sessionId;
      if (!targetId) {
        console.error("No session ID available");
        return false;
      }

      // Check if message was already sent (prevent duplicates)
      const messageId = `user-${Date.now()}-${Math.random()}`;
      const userMessage: Message = {
        id: messageId,
        role: "user",
        content,
        timestamp: new Date(),
      };

      // Add user message to local state immediately
      setMessages((prev) => {
        // Prevent duplicate messages
        const exists = prev.some((msg) => msg.id === messageId || (msg.content === content && msg.role === "user" && Date.now() - msg.timestamp.getTime() < 1000));
        if (exists) return prev;
        return [...prev, userMessage];
      });

      // Send via WebSocket
      const success = wsSendMessage({
        type: WebSocketMessageType.MESSAGE,
        content,
        session_id: targetId,
      });

      return success;
    },
    [sessionId, wsSendMessage]
  );

  // sendResearchMessage now just calls sendMessage for backwards compatibility
  // The smart handler on the backend auto-detects intent
  const sendResearchMessage = useCallback(
    (content: string, targetSessionId?: string, _researchParams?: { top_k?: number; filters?: Record<string, unknown>; use_rag?: boolean }) => {
      // Just delegate to sendMessage - smart handler will detect intent
      return sendMessage(content, targetSessionId);
    },
    [sendMessage]
  );

  const setSessionId = useCallback(
    (id: string | null) => {
      setSessionIdState(id);
      onSessionIdChange?.(id);
      // Clear messages when session changes
      if (id !== sessionId) {
        setMessages([]);
      }
    },
    [sessionId, onSessionIdChange]
  );

  // Add a message to the chat programmatically (e.g., for document summaries)
  const addMessage = useCallback((message: Message) => {
    setMessages((prev) => {
      // Prevent duplicates
      const exists = prev.some((msg) => msg.id === message.id);
      if (exists) return prev;
      return [...prev, message];
    });
  }, []);

  // Update sessionId when initialSessionId prop changes (e.g., when opening a shared conversation)
  useEffect(() => {
    if (initialSessionId && initialSessionId !== sessionId) {
      console.log(`[WebSocketContext] Updating sessionId from prop: ${initialSessionId}`);
      queueMicrotask(() => {
        setSessionIdState(initialSessionId);
      });
    }
  }, [initialSessionId]);

  // Initialize session ID if not provided
  useEffect(() => {
    if (!sessionId && !initialSessionId) {
      // Generate a new session ID
      const newSessionId = `session-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
      setTimeout(() => {
        setSessionId(newSessionId);
      }, 0);
    }
  }, [sessionId, initialSessionId, setSessionId]);

  const value: WebSocketContextValue = {
    status,
    error,
    sendMessage,
    sendResearchMessage,
    messages,
    isConnected: status === "connected",
    sessionId,
    setSessionId,
    processingStatus,
    addMessage,
  };

  return <WebSocketContext.Provider value={value}>{children}</WebSocketContext.Provider>;
}

export function useWebSocketContext() {
  const context = useContext(WebSocketContext);
  if (context === undefined) {
    throw new Error("useWebSocketContext must be used within a WebSocketProvider");
  }
  return context;
}

