"use client";

import React, { createContext, useContext, useCallback, useState, useEffect } from "react";
import { useWebSocket } from "./useWebSocket";
import { WebSocketMessage, WebSocketStatus, WebSocketMessageType, WebSocketMessageRole } from "./types";
import { Message } from "@/lib/chat/types";
import ApprovalRequestModal from "@/components/studio/chat/ApprovalRequestModal";
import { useUser } from "@clerk/nextjs";
import { WEBSOCKET_URL, WEBSOCKET_HTTP_URL } from "../config/api-urls";

// Processing status for showing what the system is doing
interface ProcessingStatus {
  intent: "general_chat" | "knowledge_query" | "hybrid";
  description: string;
}

interface WebSocketContextValue {
  status: WebSocketStatus;
  error: string | null;
  sendMessage: (content: string, sessionId?: string, metadata?: { agent_id?: string; document_id?: string; use_stale_data?: boolean }) => boolean;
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
  clearMessages: VoidFunction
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
  const [processingStartTime, setProcessingStartTime] = useState<number | null>(null);
  const [pendingApproval, setPendingApproval] = useState<{
    approvalId: string;
    agentId: string;
    toolName: string;
    toolArguments: Record<string, any>;
    expiresAt: string;
    timeoutSeconds: number;
    metadata?: Record<string, any>;
  } | null>(null);
  const { user } = useUser();
  const currentUserId = user?.id || userId || "";

  // Get WebSocket URL from environment or use default
  const getWebSocketUrl = useCallback((sessionId: string | null) => {
    if (!sessionId) return null;
  
    const baseUrl = WEBSOCKET_URL;
  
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

  // Timeout detection - show helpful messages when processing takes too long
  useEffect(() => {
    if (!processingStatus || !processingStartTime) return;

    const checkTimeout = () => {
      const elapsed = Date.now() - processingStartTime;

      // After 15 seconds, show "still working" message
      if (elapsed > 15000 && elapsed < 16000) {
        setProcessingStatus({
          intent: processingStatus.intent,
          description: "Still working... This is taking longer than usual.",
        });
      }

      // After 30 seconds, show warning
      if (elapsed > 30000 && elapsed < 31000) {
        setProcessingStatus({
          intent: processingStatus.intent,
          description: "This is taking quite a while... The request might be complex or the server may be busy.",
        });
      }

      // After 5minutes, show timeout error
      if (elapsed > 60000 * 5) {
        setProcessingStatus(null);
        setProcessingStartTime(null);
        setMessages((prev) => [
          ...prev,
          {
            id: `timeout-${Date.now()}`,
            role: "assistant",
            content: "⏱️ **Request Timeout**\n\nThe request took too long to complete. This could be due to:\n- Complex query requiring extensive processing\n- Server load or temporary connectivity issues\n- Large document processing\n\nPlease try again, or simplify your request.",
            timestamp: new Date(),
            metadata: { error: true, timeout: true },
          },
        ]);
      }
    };

    const interval = setInterval(checkTimeout, 1000);
    return () => clearInterval(interval);
  }, [processingStatus, processingStartTime]);

  const handleMessage = useCallback((wsMessage: WebSocketMessage) => {
    // CRITICAL: Ignore notification messages - they should only be handled by NotificationCenter
    // Notification messages are sent to all user connections, but should not trigger any session changes
    if (wsMessage.type === WebSocketMessageType.NOTIFICATION) {
      console.log(`[WebSocketContext] Ignoring notification message - should be handled by NotificationCenter only`);
      return;
    }
    
    // Handle approval requests immediately - they're sent to the user, not a specific session
    if ((wsMessage.type as string) === "approval_request" && (wsMessage as any).approval_id) {
      const approvalMsg = wsMessage as any;
      console.log("[WebSocketContext] Received approval request:", approvalMsg);
      
      // Show modal with approval request (don't check session_id for approval requests)
      setPendingApproval({
        approvalId: approvalMsg.approval_id,
        agentId: approvalMsg.agent_id,
        toolName: approvalMsg.tool_name,
        toolArguments: approvalMsg.tool_arguments || {},
        expiresAt: approvalMsg.expires_at,
        timeoutSeconds: approvalMsg.timeout_seconds || 300,
        metadata: approvalMsg.metadata,
      });
      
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
    console.warn("wsMessage", wsMessage);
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
      setProcessingStartTime(null); // Clear timeout tracking
      setMessages((prev) => {
        const errorMessage: Message = {
          id: `error-${Date.now()}-${Math.random()}`,
          role: "assistant",
          content: `❌ **Error**\n\n${wsMessage.error || "An error occurred. Please try again."}`,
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
      setProcessingStartTime(null); // Clear timeout tracking
      setMessages((prev) => {
        // Check if message already exists to prevent duplicates
        const messageId = wsMessage.message_id || `msg-${Date.now()}`;
        
        // Improved duplicate detection: check by ID first, then by content + role + timestamp
        const exists = prev.some((msg) => {
          // Exact ID match
          if (msg.id === messageId) return true;
          // For user messages from other users, be more lenient - only check ID
          // This allows multiple users to send similar messages
          if (wsMessage.role === "user" && wsMessage.metadata?.user_id) {
            // Only check ID for user messages to avoid filtering out messages from different users
            return false;
          }
          // For assistant messages, check content + role + timestamp (within 1 second)
          if (msg.content === wsMessage.content && 
              msg.role === wsMessage.role && 
              wsMessage.timestamp) {
            const timeDiff = Math.abs(msg.timestamp.getTime() - new Date(wsMessage.timestamp).getTime());
            if (timeDiff < 1000) return true;
          }
          return false;
        });
        
        if (exists) {
          console.log(`[WebSocketContext] Duplicate message ignored: ${messageId}, role: ${wsMessage.role}`);
          return prev;
        }

        // Get the timestamp from WebSocket message
        let messageTimestamp = wsMessage.timestamp ? new Date(wsMessage.timestamp) : new Date();
        
        // CRITICAL: For assistant messages, ensure timestamp is after the most recent user message
        // This fixes the issue where AI response appears before the user's message
        if (wsMessage.role === "assistant") {
          const lastUserMessage = prev
            .filter(msg => msg.role === "user")
            .sort((a, b) => b.timestamp.getTime() - a.timestamp.getTime())[0];
          
          if (lastUserMessage) {
            // Ensure assistant message timestamp is at least 50ms after the last user message
            const minTimestamp = lastUserMessage.timestamp.getTime() + 50;
            if (messageTimestamp.getTime() < minTimestamp) {
              console.log(`[WebSocketContext] ⚠️ Adjusting assistant message timestamp from ${messageTimestamp.toISOString()} to ${new Date(minTimestamp).toISOString()} to maintain order`);
              messageTimestamp = new Date(minTimestamp);
            }
          }
        }

        const message: Message = {
          id: messageId,
          role: (wsMessage.role === WebSocketMessageRole.USER || wsMessage.role === WebSocketMessageRole.ASSISTANT || wsMessage.role === WebSocketMessageRole.SYSTEM)
            ? wsMessage.role
            : WebSocketMessageRole.ASSISTANT,
          content: wsMessage.content || "",
          timestamp: messageTimestamp,
          metadata: {
            ...wsMessage.metadata,
            messageType: wsMessage.type, // Track if it's a research or regular message
            user_id: wsMessage.metadata?.user_id, // Preserve user_id to identify sender
          },
        };
        
        console.log(`[WebSocketContext] ✅ Added ${wsMessage.role} message from ${wsMessage.metadata?.user_id || 'unknown'} at ${messageTimestamp.toISOString()}: ${message.content.substring(0, 50)}...`);
        
        // Add message and sort by timestamp to maintain chronological order
        // Use stable multi-key sorting to prevent message jumping when users chat simultaneously
        const updated = [...prev, message];
        updated.sort((a, b) => {
          // Primary: Timestamp (chronological order)
          const timeDiff = a.timestamp.getTime() - b.timestamp.getTime();
          
          // If timestamps differ significantly (>1ms), use timestamp
          if (Math.abs(timeDiff) > 1) {
            return timeDiff;
          }
          
          // Secondary: Role (user before assistant) for logical conversation flow
          if (a.role === "user" && b.role === "assistant") return -1;
          if (a.role === "assistant" && b.role === "user") return 1;
          
          // Tertiary: Message ID (lexicographic) for stable ordering when timestamps/roles are identical
          // This ensures consistent ordering when multiple users send messages simultaneously
          if (a.id && b.id) {
            return a.id.localeCompare(b.id);
          }
          
          // Fallback to timestamp if IDs are missing
          return timeDiff;
        });
        
        console.log(`[WebSocketContext] 📊 Messages after sort:`, updated.map(m => ({
          role: m.role,
          timestamp: m.timestamp.toISOString(),
          content: m.content.substring(0, 30)
        })));
        
        return updated;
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
    (content: string, targetSessionId?: string, metadata?: { agent_id?: string; document_id?: string; use_stale_data?: boolean }) => {
      const targetId = targetSessionId || sessionId;
      if (!targetId) {
        console.error("No session ID available");
        return false;
      }

      // Check if message was already sent (prevent duplicates)
      const messageId = `user-${Date.now()}-${Math.random()}`;
      // Use a timestamp slightly in the past to ensure AI response (which comes later)
      // will always have a timestamp after this user message
      const userMessageTimestamp = new Date(Date.now() - 100); // 100ms in the past
      const userMessage: Message = {
        id: messageId,
        role: "user",
        content,
        timestamp: userMessageTimestamp,
        metadata: {
          localMessage: true, // Mark as locally added message
          ...metadata, // Include agent_id, document_id, and use_stale_data if provided
        },
      };

      // Set processing status to show loading and track start time
      setProcessingStatus({
        intent: "general_chat",
        description: "Sending message...",
      });
      setProcessingStartTime(Date.now());

      // Add user message to local state immediately
      setMessages((prev) => {
        // Prevent duplicate messages
        const exists = prev.some((msg) => msg.id === messageId || (msg.content === content && msg.role === "user" && Date.now() - msg.timestamp.getTime() < 1000));
        if (exists) return prev;
        
        // Add message and sort by timestamp to maintain chronological order
        const updated = [...prev, userMessage];
        updated.sort((a, b) => {
          const timeDiff = a.timestamp.getTime() - b.timestamp.getTime();
          // Tie-breaker: user before assistant if timestamps are identical
          if (Math.abs(timeDiff) < 1) {
            if (a.role === "user" && b.role === "assistant") return -1;
            if (a.role === "assistant" && b.role === "user") return 1;
          }
          return timeDiff;
        });
        return updated;
      });

      // Send via WebSocket with metadata AND user_id
      const success = wsSendMessage({
        type: WebSocketMessageType.MESSAGE,
        content,
        session_id: targetId,
        user_id: currentUserId, // ✅ CRITICAL: Include user_id for MCP integrations
        message_id: messageId, // Include message_id so backend can use it
        metadata: metadata || {}, // Include metadata (agent_id, document_id, use_stale_data) if provided
      });

      return success;
    },
    [sessionId, wsSendMessage, currentUserId] // Added currentUserId to dependencies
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

  // Handle approval/rejection
  const handleApprove = useCallback(async (approvalId: string, reason?: string) => {
    try {
      const httpUrl = WEBSOCKET_HTTP_URL;
      const response = await fetch(`${httpUrl}/api/approvals/${approvalId}/approve`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": currentUserId,
        },
        body: JSON.stringify({ reason }),
      });
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(errorData.detail || `Failed to approve: ${response.statusText}`);
      }
      console.log(`[WebSocketContext] ✅ Approved action: ${approvalId}`);
    } catch (error) {
      console.error("[WebSocketContext] Failed to approve action:", error);
      throw error;
    }
  }, [currentUserId]);

  const handleReject = useCallback(async (approvalId: string, reason?: string) => {
    try {
      const httpUrl = WEBSOCKET_HTTP_URL;
      const response = await fetch(`${httpUrl}/api/approvals/${approvalId}/reject`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": currentUserId,
        },
        body: JSON.stringify({ reason }),
      });
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(errorData.detail || `Failed to reject: ${response.statusText}`);
      }
      console.log(`[WebSocketContext] ❌ Rejected action: ${approvalId}`);
    } catch (error) {
      console.error("[WebSocketContext] Failed to reject action:", error);
      throw error;
    }
  }, [currentUserId]);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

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
    clearMessages,
  };



  return (
    <WebSocketContext.Provider value={value}>
      {children}
      {/* Approval Request Modal */}
      {pendingApproval && (
        <ApprovalRequestModal
          approvalId={pendingApproval.approvalId}
          agentId={pendingApproval.agentId}
          toolName={pendingApproval.toolName}
          toolArguments={pendingApproval.toolArguments}
          expiresAt={pendingApproval.expiresAt}
          timeoutSeconds={pendingApproval.timeoutSeconds}
          metadata={pendingApproval.metadata}
          onApprove={handleApprove}
          onReject={handleReject}
          onClose={() => setPendingApproval(null)}
        />
      )}
    </WebSocketContext.Provider>
  );
}

export function useWebSocketContext() {
  const context = useContext(WebSocketContext);
  if (context === undefined) {
    throw new Error("useWebSocketContext must be used within a WebSocketProvider");
  }
  return context;
}

