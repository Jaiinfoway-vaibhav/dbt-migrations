"use client";

import { useEffect, useState, useRef, useCallback, useMemo } from "react";
import { useParams } from "next/navigation";
import { useUser } from "@clerk/nextjs";
import ChatPanel from "../../components/studio/ChatPanel";
import { Loader2 } from "lucide-react";
import { Message } from "../../lib/chat/types";
import { WEBSOCKET_HTTP_URL, WEBSOCKET_URL } from "@/lib/config/api-urls";

// Get API URL from environment
const getApiUrl = () => {
    return WEBSOCKET_HTTP_URL;
};

// Get WebSocket URL from environment
const getWebSocketUrl = (sessionId: string, userId?: string) => {
    // For public share, we can include user_id for message attribution (anonymous or real)
    const baseUrl = WEBSOCKET_URL.replace(/\/$/, ''); // Remove trailing slash if present
    const url = `${baseUrl}/ws/chat/${sessionId}`;
    if (userId) {
        return `${url}?user_id=${userId}`;
    }
    return url;
};

interface PublicConversation {
    id: string;
    session_id: string;
    title: string;
    is_public: boolean;
    messages: Array<{
        id: string;
        message_id?: string;
        role: "user" | "assistant";
        content: string;
        created_at: string;
        metadata?: any;
    }>;
}

export default function PublicChatPage() {
    const params = useParams();
    const token = params.token as string;
    const { user } = useUser();

    const [conversation, setConversation] = useState<PublicConversation | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [wsMessages, setWsMessages] = useState<Message[]>([]);
    const [wsConnected, setWsConnected] = useState(false);
    const [userRole, setUserRole] = useState<"owner" | "editor" | "viewer" | null>(null);
    const [anonymousUserId, setAnonymousUserId] = useState<string | null>(null);
    const wsRef = useRef<WebSocket | null>(null);
    const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
    const reconnectAttemptsRef = useRef(0);
    const maxReconnectAttempts = 5;
    
    // Generate anonymous user_id for anonymous users
    useEffect(() => {
        if (!user?.id && token) {
            // Generate or retrieve anonymous user_id from localStorage
            const storageKey = `anonymous_user_${token}`;
            let anonId = localStorage.getItem(storageKey);
            if (!anonId) {
                anonId = `anonymous_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
                localStorage.setItem(storageKey, anonId);
            }
            setAnonymousUserId(anonId);
            console.log(`[PublicShare] Generated anonymous user_id for token: ${anonId}`);
        } else {
            setAnonymousUserId(null);
        }
    }, [user?.id, token]);
    
    // Use effectiveUserId: real userId if authenticated, otherwise anonymousUserId
    const effectiveUserId = user?.id || anonymousUserId || undefined;

    // Connect to WebSocket for real-time updates
    const connectWebSocket = useCallback((sessionId: string, userId?: string) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
            return; // Already connected
        }

        try {
            const wsUrl = getWebSocketUrl(sessionId, userId);
            console.log(`[PublicShare] Connecting to WebSocket: ${wsUrl}${userId ? ` (user: ${userId})` : ' (anonymous)'}`);
            const ws = new WebSocket(wsUrl);
            wsRef.current = ws;

            ws.onopen = () => {
                console.log(`[PublicShare] ✅ WebSocket connected for session: ${sessionId}`);
                setWsConnected(true);
                reconnectAttemptsRef.current = 0;
            };

            ws.onmessage = (event) => {
                try {
                    const message = JSON.parse(event.data);
                    console.log(`[PublicShare] 📨 Received WebSocket message:`, {
                        type: message.type,
                        role: message.role,
                        session_id: message.session_id,
                        message_id: message.message_id,
                        content_preview: message.content?.substring(0, 50)
                    });

                    // Handle all message types that contain chat content
                    // Accept: "message", "research", "smart", or any message with role and content
                    const isChatMessage = 
                        (message.type === "message" || message.type === "research" || message.type === "smart") ||
                        (message.role && message.content && (message.role === "user" || message.role === "assistant"));
                    
                    if (isChatMessage) {
                        // Only add messages for this session
                        if (message.session_id === sessionId) {
                            setWsMessages((prev) => {
                                const messageId = message.message_id || message.id || `msg-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
                                // Parse timestamp - ensure it's a proper Date object
                                // For real-time WebSocket messages, we want to ensure they're always newer than existing messages
                                let messageTimestamp: Date;
                                if (message.timestamp) {
                                    messageTimestamp = new Date(message.timestamp);
                                    // Validate timestamp
                                    if (isNaN(messageTimestamp.getTime())) {
                                        console.warn(`[PublicShare] ⚠️ Invalid timestamp from WebSocket, using current time:`, message.timestamp);
                                        messageTimestamp = new Date();
                                    } else {
                                        // Ensure the timestamp is not in the past (shouldn't happen, but safety check)
                                        const now = new Date();
                                        if (messageTimestamp.getTime() < now.getTime() - 5000) { // More than 5 seconds in the past
                                            console.warn(`[PublicShare] ⚠️ Timestamp is more than 5s in the past, using current time:`, {
                                                received: messageTimestamp.toISOString(),
                                                now: now.toISOString()
                                            });
                                            messageTimestamp = new Date();
                                        }
                                    }
                                } else {
                                    // No timestamp - this is a new real-time message, use current time
                                    messageTimestamp = new Date();
                                }
                                
                                console.log(`[PublicShare] 🔍 Processing WebSocket message:`, {
                                    messageId,
                                    role: message.role,
                                    content: message.content?.substring(0, 30),
                                    timestamp: messageTimestamp.toISOString(),
                                    timestampMs: messageTimestamp.getTime(),
                                    rawTimestamp: message.timestamp,
                                    prevCount: prev.length,
                                    prevLastTimestamp: prev.length > 0 ? prev[prev.length - 1].timestamp.getTime() : null
                                });
                                
                                // Check if message already exists by ID
                                const existsById = prev.some((m) => m.id === messageId);
                                if (existsById) {
                                    console.log(`[PublicShare] ⚠️ Message ${messageId} already exists in wsMessages state, skipping`);
                                    return prev;
                                }
                                
                                // Also check by content + role + timestamp to avoid duplicates (but with a tighter window)
                                const existsByContent = prev.some(
                                    (m) => m.content === message.content && 
                                     m.role === message.role &&
                                     Math.abs(m.timestamp.getTime() - messageTimestamp.getTime()) < 2000 // 2 second window
                                );
                                if (existsByContent) {
                                    console.log(`[PublicShare] ⚠️ Message with same content already exists in wsMessages state, skipping`);
                                    return prev;
                                }

                                console.log(`[PublicShare] ✅ Adding new WebSocket message to state:`, {
                                    id: messageId,
                                    role: message.role,
                                    content: message.content?.substring(0, 50) || "(empty)",
                                    timestamp: messageTimestamp.toISOString(),
                                    session_id: message.session_id
                                });

                                const newMessage: Message = {
                                    id: messageId,
                                    role: message.role,
                                    content: message.content || "",
                                    timestamp: messageTimestamp,
                                    sources: Array.isArray(message.metadata?.sources) ? message.metadata.sources : [],
                                    metadata: message.metadata || {},
                                };
                                
                                const updated = [...prev, newMessage];
                                console.log(`[PublicShare] 📊 Updated wsMessages state: ${prev.length} -> ${updated.length} messages`);
                                console.log(`[PublicShare] 📋 All messages in updated state:`, updated.map(m => ({
                                    id: m.id,
                                    role: m.role,
                                    content: m.content.substring(0, 30),
                                    timestamp: m.timestamp.toISOString()
                                })));
                                return updated;
                            });
                        } else {
                            console.log(`[PublicShare] ⚠️ Message for different session: ${message.session_id} (expected: ${sessionId})`);
                        }
                    } else {
                        console.log(`[PublicShare] ℹ️ Ignoring non-chat message type: ${message.type}`);
                    }
                } catch (err) {
                    console.error(`[PublicShare] ❌ Error parsing WebSocket message:`, err, event.data);
                }
            };

            ws.onerror = (event) => {
                console.error(`[PublicShare] ❌ WebSocket error:`, event);
            };

            ws.onclose = (event) => {
                console.log(`[PublicShare] 🔌 WebSocket disconnected:`, {
                    code: event.code,
                    reason: event.reason,
                    wasClean: event.wasClean
                });
                setWsConnected(false);
                wsRef.current = null;

                // Attempt to reconnect only if it wasn't a clean close
                if (!event.wasClean && reconnectAttemptsRef.current < maxReconnectAttempts) {
                    reconnectAttemptsRef.current += 1;
                    reconnectTimeoutRef.current = setTimeout(() => {
                        console.log(`[PublicShare] 🔄 Reconnecting... (attempt ${reconnectAttemptsRef.current}/${maxReconnectAttempts})`);
                        connectWebSocket(sessionId);
                    }, 3000);
                } else if (reconnectAttemptsRef.current >= maxReconnectAttempts) {
                    console.warn(`[PublicShare] ⚠️ Max reconnection attempts (${maxReconnectAttempts}) reached`);
                }
            };
        } catch (err) {
            console.error(`[PublicShare] Failed to connect WebSocket:`, err);
        }
    }, []);

    useEffect(() => {
        if (!token) return;

        const fetchChat = async () => {
            try {
                const apiUrl = getApiUrl();
                const headers: Record<string, string> = {
                    "Content-Type": "application/json",
                };
                // Include user_id if available (authenticated or anonymous) for collaborator access
                if (effectiveUserId) {
                    headers["X-User-Id"] = effectiveUserId;
                }
                
                const res = await fetch(`${apiUrl}/api/sessions/public/${token}`, { headers });
                if (!res.ok) {
                    const errorText = await res.text();
                    console.error(`[PublicShare] Failed to fetch session: ${res.status} - ${errorText}`);
                    throw new Error("Chat not found or private");
                }
                const data = await res.json();
                console.log(`[PublicShare] Loaded session:`, data);
                console.log(`[PublicShare] Messages in response:`, data.messages?.length || 0, data.messages);
                
                // Ensure messages array exists
                const conversationData = {
                    ...data,
                    messages: data.messages || []
                };
                setConversation(conversationData);
                console.log(`[PublicShare] Set conversation state with ${conversationData.messages.length} messages`);
                
                // Set user role from response (defaults to "viewer" for public access)
                if (data.user_role) {
                    setUserRole(data.user_role);
                    console.log(`[PublicShare] User role: ${data.user_role}`);
                } else {
                    setUserRole("viewer"); // Default for public access
                }

                // Connect to WebSocket for real-time updates
                if (data.session_id) {
                    connectWebSocket(data.session_id, effectiveUserId);
                }
            } catch (err) {
                console.error(`[PublicShare] Error loading session:`, err);
                setError("Failed to load conversation. It may not exist or is no longer public.");
            } finally {
                setLoading(false);
            }
        };

        fetchChat();

        // Cleanup WebSocket on unmount
        return () => {
            if (reconnectTimeoutRef.current) {
                clearTimeout(reconnectTimeoutRef.current);
            }
            if (wsRef.current) {
                wsRef.current.close();
                wsRef.current = null;
            }
        };
    }, [token, connectWebSocket, effectiveUserId]);

    // Transform initial messages from API - MUST be called before any early returns (Rules of Hooks)
    const initialMessages: Message[] = useMemo(() => {
        if (!conversation || !conversation.messages) {
            console.log(`[PublicShare] ⚠️ No conversation or messages:`, { 
                hasConversation: !!conversation, 
                hasMessages: !!conversation?.messages,
                messagesLength: conversation?.messages?.length 
            });
            return [];
        }
        console.log(`[PublicShare] 🔄 Transforming ${conversation.messages.length} messages from API`);
        const transformed = conversation.messages.map((msg, index) => {
            const metadata = msg.metadata || {};
            const sources = Array.isArray(metadata.sources) ? metadata.sources : [];
            const messageId = msg.message_id || msg.id;
            const result = {
                id: messageId,
                role: msg.role,
                content: msg.content,
                timestamp: new Date(msg.created_at),
                sources: sources,
                metadata: metadata
            };
            console.log(`[PublicShare] Transformed message ${index + 1}:`, {
                id: result.id,
                role: result.role,
                contentPreview: result.content.substring(0, 30),
                timestamp: result.timestamp.toISOString()
            });
            return result;
        });
        console.log(`[PublicShare] ✅ Transformed ${transformed.length} messages`);
        return transformed;
    }, [conversation?.messages]);

    // Merge initial messages with WebSocket messages - MUST be called before any early returns (Rules of Hooks)
    const formattedMessages = useMemo(() => {
        if (!conversation) {
            return [];
        }
        
        console.log(`[PublicShare] 🔄 Recalculating formattedMessages:`, {
            initialMessagesCount: initialMessages.length,
            wsMessagesCount: wsMessages.length,
            conversationId: conversation.session_id
        });
        
        // Use a Map for deduplication - WebSocket messages take precedence (they're more recent)
        const messageMap = new Map<string, Message>();
        
        // Add all initial messages first (from database)
        initialMessages.forEach(msg => {
            messageMap.set(msg.id, msg);
        });
        console.log(`[PublicShare] 📥 Added ${initialMessages.length} initial messages to map`);
        
        // Add WebSocket messages (real-time updates) - these will overwrite initial messages with same ID
        // This ensures real-time updates are always shown, even if they're also in initialMessages
        let addedCount = 0;
        let overwrittenCount = 0;
        let skippedByContentCount = 0;
        
        wsMessages.forEach(wsMsg => {
            // Check if message already exists by ID
            const existingById = messageMap.get(wsMsg.id);
            if (existingById) {
                // Message exists - check if it's the same content (might be a duplicate WebSocket message)
                if (existingById.content === wsMsg.content && 
                    existingById.role === wsMsg.role &&
                    Math.abs(existingById.timestamp.getTime() - wsMsg.timestamp.getTime()) < 1000) {
                    // Same message, skip
                    console.log(`[PublicShare] ⚠️ WebSocket message already exists (same content), skipping:`, wsMsg.id);
                    skippedByContentCount++;
                    return;
                } else {
                    // Different content or timestamp - overwrite with WebSocket version (it's more recent)
                    console.log(`[PublicShare] 🔄 Overwriting existing message with WebSocket version:`, {
                        id: wsMsg.id,
                        oldContent: existingById.content.substring(0, 30),
                        newContent: wsMsg.content.substring(0, 30)
                    });
                    messageMap.set(wsMsg.id, wsMsg);
                    overwrittenCount++;
                    return;
                }
            }
            
            // Check if message exists by content+role+timestamp (to avoid duplicates from multiple WebSocket sends)
            const existsByContent = Array.from(messageMap.values()).some(
                (m) => m.content === wsMsg.content && 
                       m.role === wsMsg.role &&
                       Math.abs(m.timestamp.getTime() - wsMsg.timestamp.getTime()) < 500 // 500ms window
            );
            if (existsByContent) {
                console.log(`[PublicShare] ⚠️ WebSocket message already exists (by content within 500ms), skipping:`, {
                    id: wsMsg.id,
                    content: wsMsg.content.substring(0, 30)
                });
                skippedByContentCount++;
                return;
            }
            
            // New message - add it
            console.log(`[PublicShare] ✅ Adding new WebSocket message to map:`, {
                id: wsMsg.id,
                role: wsMsg.role,
                content: wsMsg.content.substring(0, 30),
                timestamp: wsMsg.timestamp.toISOString()
            });
            messageMap.set(wsMsg.id, wsMsg);
            addedCount++;
        });
        
        console.log(`[PublicShare] 📊 WebSocket message processing: ${addedCount} added, ${overwrittenCount} overwritten, ${skippedByContentCount} skipped by content`);
        
        // Convert to array and sort by timestamp with stable multi-key sort (oldest first, newest last)
        const allMessagesArray = Array.from(messageMap.values());
        
        // Log timestamps before sorting for debugging
        if (allMessagesArray.length > 0) {
            const timestamps = allMessagesArray.map(m => ({
                id: m.id,
                role: m.role,
                content: m.content.substring(0, 20),
                timestamp: m.timestamp.toISOString(),
                timestampMs: m.timestamp.getTime()
            })).sort((a, b) => a.timestampMs - b.timestampMs);
            console.log(`[PublicShare] 📊 Messages before sorting (${allMessagesArray.length} total, sorted by timestamp for display):`, timestamps);
        }
        
        const sorted = allMessagesArray.sort((a, b) => {
            const timeDiff = a.timestamp.getTime() - b.timestamp.getTime();
            
            // Primary: Timestamp (chronological order - oldest first, newest last)
            // timeDiff > 0 means a is newer than b, so a should come after b
            // timeDiff < 0 means a is older than b, so a should come before b
            if (Math.abs(timeDiff) > 1) {
                return timeDiff; // Return positive for newer, negative for older
            }
            
            // Secondary: Role (user before assistant) for logical conversation flow
            // If timestamps are identical, user messages should come before assistant responses
            if (a.role === "user" && b.role === "assistant") return -1;
            if (a.role === "assistant" && b.role === "user") return 1;
            
            // Tertiary: Message ID (lexicographic) for stable ordering when timestamps/roles are identical
            if (a.id && b.id) {
                return a.id.localeCompare(b.id);
            }
            
            return timeDiff;
        });
        
        // Log timestamps after sorting for debugging
        if (sorted.length > 0) {
            console.log(`[PublicShare] 📊 Messages after sorting (${sorted.length} total):`, 
                sorted.map(m => ({
                    id: m.id,
                    role: m.role,
                    content: m.content.substring(0, 20),
                    timestamp: m.timestamp.toISOString(),
                    timestampMs: m.timestamp.getTime()
                }))
            );
        }
        
        console.log(`[PublicShare] 📊 Final merged result: ${initialMessages.length} initial + ${wsMessages.length} WebSocket = ${sorted.length} total messages`);
        
        // Log first and last messages to verify order
        if (sorted.length > 0) {
            console.log(`[PublicShare] 📋 First message (should be oldest):`, {
                id: sorted[0].id,
                role: sorted[0].role,
                content: sorted[0].content.substring(0, 30),
                timestamp: sorted[0].timestamp.toISOString()
            });
            console.log(`[PublicShare] 📋 Last message (should be newest):`, {
                id: sorted[sorted.length - 1].id,
                role: sorted[sorted.length - 1].role,
                content: sorted[sorted.length - 1].content.substring(0, 30),
                timestamp: sorted[sorted.length - 1].timestamp.toISOString()
            });
        }
        
        return sorted;
    }, [initialMessages, wsMessages, conversation]);

    // Debug: Log when wsMessages changes
    useEffect(() => {
        console.log(`[PublicShare] 🔔 wsMessages state changed:`, {
            count: wsMessages.length,
            messages: wsMessages.map(m => ({
                id: m.id,
                role: m.role,
                content: m.content.substring(0, 30),
                timestamp: m.timestamp.toISOString()
            }))
        });
    }, [wsMessages]);

    // Debug: Log when formattedMessages changes
    useEffect(() => {
        console.log(`[PublicShare] 🔔 formattedMessages changed:`, {
            count: formattedMessages.length,
            firstMessage: formattedMessages[0] ? {
                id: formattedMessages[0].id,
                role: formattedMessages[0].role,
                content: formattedMessages[0].content.substring(0, 30)
            } : null,
            lastMessage: formattedMessages[formattedMessages.length - 1] ? {
                id: formattedMessages[formattedMessages.length - 1].id,
                role: formattedMessages[formattedMessages.length - 1].role,
                content: formattedMessages[formattedMessages.length - 1].content.substring(0, 30)
            } : null
        });
    }, [formattedMessages]);

    if (loading) {
        return (
            <div className="h-screen w-full flex items-center justify-center bg-gray-50">
                <Loader2 className="w-8 h-8 text-purple-600 animate-spin" />
            </div>
        );
    }

    if (error || !conversation) {
        return (
            <div className="h-screen w-full flex flex-col items-center justify-center bg-gray-50 p-4">
                <h1 className="text-2xl font-bold text-gray-800 mb-2">Unavailable</h1>
                <p className="text-gray-500">{error}</p>
            </div>
        );
    }

    return (
        <div className="h-screen w-full bg-gray-100 p-4 sm:p-8 flex flex-col">
            <div className="max-w-4xl w-full mx-auto flex-1 flex flex-col h-full bg-white rounded-2xl shadow-sm overflow-hidden border border-gray-200">
                {/* Header */}
                <div className="p-4 border-b border-gray-100 bg-white">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 bg-purple-100 rounded-full flex items-center justify-center text-purple-600 font-bold shrink-0">
                            P
                        </div>
                        <div>
                            <h1 className="font-semibold text-gray-900 line-clamp-1">{conversation.title || "Shared Conversation"}</h1>
                            <p className="text-xs text-gray-500">
                                {userRole === "viewer" 
                                    ? "Public Link View (Read Only)" 
                                    : userRole === "editor"
                                    ? "Collaborator Access"
                                    : "Public Link View"}
                            </p>
                        </div>
                    </div>
                </div>

                {/* Chat Panel - Read Only for viewers, editable for collaborators */}
                <ChatPanel
                    key={`public-chat-${conversation.session_id}-${formattedMessages.length}`} // Force re-render when messages change
                    hasSources={true} // Always show content
                    messages={formattedMessages}
                    readOnly={userRole === "viewer"} // Read-only for viewers, editable for editors/owners
                    useWebSocket={false} // Don't use WebSocket context, we handle it manually
                    sessionId={conversation.session_id}
                    isConnected={wsConnected} // Pass our WebSocket connection status
                />
            </div>

            <div className="text-center mt-4">
                <p className="text-xs text-gray-400">
                    Powered by Intellibooks Studio
                </p>
            </div>
        </div>
    );
}
