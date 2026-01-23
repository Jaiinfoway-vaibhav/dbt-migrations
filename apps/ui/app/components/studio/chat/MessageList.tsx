import React, { FC, RefObject, useEffect, useState } from "react";
import { Copy, ThumbsUp, ThumbsDown, Clock, Loader2, Sparkles, Database, MessageCircle, Code, Table2, ChevronDown, ChevronUp, Plug, Check, FileText } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import "highlight.js/styles/github-dark.css";
import { useAppSelector } from "@/lib/store/hooks";
import { selectUserId } from "@/lib/store/selectors";
import ApprovalRequest from "./ApprovalRequest";
import { FollowupSuggestions } from "./FollowupSuggestions";
import { WEBSOCKET_HTTP_URL } from "@/lib/config/api-urls";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: string; // ISO string format for Redux serialization
    sources?: Array<{
        id: string;
        content_preview: string;
        score: number;
        metadata: Record<string, unknown>;
    }>;
    metadata?: Record<string, unknown>;
    feedback?: Record<string, "like" | "dislike">;  // {user_id: "like" | "dislike"}
    approvalRequest?: {
        approval_id: string;
        agent_id: string;
        tool_name: string;
        tool_arguments: Record<string, any>;
        expires_at: string;
        timeout_seconds: number;
        metadata?: Record<string, any>;
    };
}

// Processing status from smart handler
interface ProcessingStatus {
    intent: "general_chat" | "knowledge_query" | "hybrid" | "analytics_query";
    description: string;
}

interface MessageListProps {
    messages: Message[];
    isQuerying: boolean;
    processingStatus?: ProcessingStatus | null;
    messagesEndRef: RefObject<HTMLDivElement | null>;
    conversationId?: string;  // Deprecated: use sessionId instead
    sessionId?: string;  // Session ID for API calls (can be session-* or UUID)
    onSuggestionClick?: (suggestion: string) => void;  // Handler for suggestion clicks
    isShared?: boolean;  // Whether this is a shared session
    currentUserId?: string;  // Current user's ID for attribution
}

// Get icon and color based on intent/message type
const getMessageIcon = (metadata?: Record<string, unknown>): React.ReactNode => {
    const intent = metadata?.detected_intent as string;
    const ragUsed = metadata?.rag_used as boolean;

    if (intent === "analytics_query") {
        return <Table2 className="w-4 h-4 text-white" />;
    } else if (ragUsed || intent === "knowledge_query") {
        return <Database className="w-4 h-4 text-white" />;
    } else if (intent === "hybrid") {
        return <Sparkles className="w-4 h-4 text-white" />;
    } else {
        return <MessageCircle className="w-4 h-4 text-white" />;
    }
};

// Get loading icon and text based on processing status
const getLoadingInfo = (processingStatus?: ProcessingStatus | null): { icon: React.ReactNode; text: string; color: string } => {
    if (!processingStatus) {
        return {
            icon: <Sparkles className="w-4 h-4 text-white" />,
            text: "Thinking...",
            color: "from-purple-500 to-purple-600",
        };
    }

    switch (processingStatus.intent) {
        case "analytics_query":
            return {
                icon: <Table2 className="w-4 h-4 text-white" />,
                text: processingStatus.description || "Querying database...",
                color: "from-green-500 to-green-600",
            };
        case "knowledge_query":
            return {
                icon: <Database className="w-4 h-4 text-white" />,
                text: processingStatus.description || "Searching knowledge base...",
                color: "from-blue-500 to-blue-600",
            };
        case "hybrid":
            return {
                icon: <Sparkles className="w-4 h-4 text-white" />,
                text: processingStatus.description || "Analyzing query and searching knowledge...",
                color: "from-purple-500 to-pink-500",
            };
        case "general_chat":
        default:
            return {
                icon: <MessageCircle className="w-4 h-4 text-white" />,
                text: processingStatus.description || "Thinking...",
                color: "from-purple-500 to-purple-600",
            };
    }
};

// Badge component for showing what action was taken
const ActionBadge: FC<{ metadata?: Record<string, unknown> }> = ({ metadata }) => {
    const intent = metadata?.detected_intent as string;
    const ragUsed = metadata?.rag_used as boolean;
    const mcpUsed = metadata?.mcp_used as boolean;
    const mcpTools = metadata?.mcp_tools as string[] | undefined;
    const sourcesCount = metadata?.sources_count as number;
    const rowCount = metadata?.row_count as number;

    if (!intent && !ragUsed && !mcpUsed) return null;

    // MCP takes priority if integration tools were used
    if (mcpUsed) {
        // Get a friendly name for the integration
        const toolName = mcpTools?.[0] || "";
        let integrationName = "Integration";
        if (toolName.includes("gmail")) integrationName = "Gmail";
        else if (toolName.includes("github")) integrationName = "GitHub";
        else if (toolName.includes("zoho")) integrationName = "Zoho";

        return (
            <div className="flex items-center gap-1 text-[10px] md:text-xs text-orange-600 bg-orange-50 px-1.5 md:px-2 py-0.5 md:py-1 rounded-full max-w-fit">
                <Plug className="w-2.5 h-2.5 md:w-3 md:h-3 shrink-0" />
                <span className="truncate">MCP: {integrationName}</span>
            </div>
        );
    }

    if (intent === "analytics_query") {
        return (
            <div className="flex items-center gap-1 text-[10px] md:text-xs text-green-600 bg-green-50 px-1.5 md:px-2 py-0.5 md:py-1 rounded-full max-w-fit">
                <Table2 className="w-2.5 h-2.5 md:w-3 md:h-3 shrink-0" />
                <span className="truncate">Analytics{rowCount !== undefined ? ` (${rowCount})` : ""}</span>
            </div>
        );
    } else if (ragUsed || intent === "knowledge_query") {
        return (
            <div className="flex items-center gap-1 text-[10px] md:text-xs text-blue-600 bg-blue-50 px-1.5 md:px-2 py-0.5 md:py-1 rounded-full max-w-fit">
                <Database className="w-2.5 h-2.5 md:w-3 md:h-3 shrink-0" />
                <span className="truncate">Knowledge{sourcesCount ? ` (${sourcesCount})` : ""}</span>
            </div>
        );
    } else if (intent === "hybrid") {
        return (
            <div className="flex items-center gap-1 text-[10px] md:text-xs text-purple-600 bg-purple-50 px-1.5 md:px-2 py-0.5 md:py-1 rounded-full max-w-fit">
                <Sparkles className="w-2.5 h-2.5 md:w-3 md:h-3 shrink-0" />
                <span className="truncate">Smart</span>
            </div>
        );
    }

    return null;
};

// Markdown Renderer Component - isolated to avoid type issues
const MarkdownRenderer : React.FC<{ content: string; isUserMessage: boolean }> = ({ content, isUserMessage }) => {
    const components: any = {
        code: ({ className, children, ...props }: any) => {
            const match = /language-(\w+)/.exec(className || '');
            const isInline = !match && !String(children).includes('\n');
            return !isInline ? (
                <pre className={`${isUserMessage ? 'bg-gray-800' : 'bg-gray-900'} text-gray-100 rounded-lg p-4 overflow-x-auto my-2`}>
                    <code className={className} {...props}>
                        {children}
                    </code>
                </pre>
            ) : (
                <code className={`${isUserMessage ? 'text-purple-200 bg-purple-900/30' : 'text-purple-600 bg-purple-50'} px-1 py-0.5 rounded text-xs`} {...props}>
                    {children}
                </code>
            );
        },
        a: ({ ...props }: any) => (
            <a
                className={isUserMessage ? "text-purple-200 hover:underline" : "text-purple-600 hover:underline"}
                target="_blank"
                rel="noopener noreferrer"
                {...props}
            />
        ),
        h1: ({ ...props }: any) => (
            <h1 className={`text-lg font-semibold ${isUserMessage ? 'text-white' : 'text-gray-900'} mt-4 mb-2`} {...props} />
        ),
        h2: ({ ...props }: any) => (
            <h2 className={`text-base font-semibold ${isUserMessage ? 'text-white' : 'text-gray-900'} mt-3 mb-2`} {...props} />
        ),
        h3: ({ ...props }: any) => (
            <h3 className={`text-sm font-semibold ${isUserMessage ? 'text-white' : 'text-gray-900'} mt-2 mb-1`} {...props} />
        ),
        ul: ({ ...props }: any) => (
            <ul className="list-disc pl-5 my-2" {...props} />
        ),
        ol: ({ ...props }: any) => (
            <ol className="list-decimal pl-5 my-2" {...props} />
        ),
        blockquote: ({ ...props }: any) => (
            <blockquote className={`border-l-4 ${isUserMessage ? 'border-purple-300 text-purple-100' : 'border-gray-300 text-gray-600'} pl-4 italic my-2`} {...props} />
        ),
    };

    return (
        <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            rehypePlugins={[rehypeHighlight]}
            components={components}
        >
            {content}
        </ReactMarkdown>
    );
};

// SQL Query Display Component
const SQLQueryDisplay: React.FC<{ sql: string }> = ({ sql }) => {
    const [isExpanded, setIsExpanded] = useState(false);

    if (!sql) return null;

    return (
        <div className="mt-3 pt-3 border-t border-gray-200">
            <button
                onClick={() => setIsExpanded(!isExpanded)}
                className="flex items-center gap-2 text-xs font-medium text-gray-600 hover:text-gray-900 mb-2"
            >
                <Code className="w-3 h-3" />
                <span>SQL Query</span>
                {isExpanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
            {isExpanded && (
                <pre className="bg-gray-900 text-gray-100 rounded-lg p-4 overflow-x-auto text-xs font-mono">
                    <code>{sql}</code>
                </pre>
            )}
        </div>
    );
};

// Query Results Display Component
const QueryResultsDisplay: FC<{ results: any }> = ({ results }) => {
    const [isExpanded, setIsExpanded] = useState(false);

    if (!results || !results.rows || results.rows.length === 0) return null;

    const columns = results.columns || [];
    const rows = results.rows || [];
    const rowCount = results.row_count || rows.length;
    const executionTime = results.execution_time_ms;

    return (
        <div className="mt-3 pt-3 border-t border-gray-200">
            <button
                onClick={() => setIsExpanded(!isExpanded)}
                className="flex items-center gap-2 text-xs font-medium text-gray-600 hover:text-gray-900 mb-2"
            >
                <Table2 className="w-3 h-3" />
                <span>Query Results ({rowCount} rows{executionTime ? `, ${executionTime.toFixed(0)}ms` : ""})</span>
                {isExpanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
            {isExpanded && (
                <div className="overflow-x-auto">
                    <table className="min-w-full text-xs border border-gray-200 rounded-lg">
                        <thead className="bg-gray-50">
                            <tr>
                                {columns.map((col: string, i: number) => (
                                    <th key={i} className="px-3 py-2 text-left font-semibold text-gray-700 border-b border-gray-200">
                                        {col}
                                    </th>
                                ))}
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-200">
                            {rows.slice(0, 100).map((row: any, i: number) => (
                                <tr key={i} className="hover:bg-gray-50">
                                    {columns.map((col: string, j: number) => (
                                        <td key={j} className="px-3 py-2 text-gray-700 border-b border-gray-100">
                                            {row[col] !== null && row[col] !== undefined
                                                ? String(row[col])
                                                : <span className="text-gray-400">null</span>}
                                        </td>
                                    ))}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                    {rows.length > 100 && (
                        <p className="text-xs text-gray-500 mt-2">
                            Showing first 100 of {rows.length} rows
                        </p>
                    )}
                </div>
            )}
        </div>
    );
};

export const MessageList: FC<MessageListProps> = ({
    messages,
    isQuerying,
    processingStatus,
    messagesEndRef,
    conversationId,  // Deprecated, kept for backward compatibility
    sessionId,  // Use sessionId if provided, fallback to conversationId
    onSuggestionClick,
    isShared = false,
    currentUserId: propCurrentUserId,
}): React.ReactElement => {
    // Use sessionId if provided, otherwise fallback to conversationId for backward compatibility
    const effectiveSessionId = sessionId || conversationId;
    // Use Redux for user state - ensures each user has their own isolated UI
    const reduxUserId = useAppSelector(selectUserId) || "";
    const currentUserId = propCurrentUserId || reduxUserId;
    const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);
    const [localFeedback, setLocalFeedback] = useState<Record<string, Record<string, "like" | "dislike">>>({});

    // Initialize local feedback state from messages
    useEffect(() => {
        const feedbackMap: Record<string, Record<string, "like" | "dislike">> = {};
        messages.forEach((msg) => {
            if (msg.feedback) {
                // Store feedback under both the message ID and any database_id in metadata
                feedbackMap[msg.id] = msg.feedback;
                if (msg.metadata?.database_id) {
                    feedbackMap[msg.metadata.database_id as string] = msg.feedback;
                }
            }
        });
        setLocalFeedback(feedbackMap);
    }, [messages]);

    const handleCopy = async (messageId: string, content: string) => {
        try {
            await navigator.clipboard.writeText(content);
            setCopiedMessageId(messageId);
            setTimeout(() => setCopiedMessageId(null), 2000);
        } catch (err) {
            console.error("Failed to copy:", err);
        }
    };

    // Helper to get the database UUID for a message (if it exists)
    const getMessageDatabaseId = (messageId: string): string | null => {
        // Check if it's already a UUID
        const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
        if (uuidRegex.test(messageId)) {
            return messageId;
        }
        
        // Try to find a message with this ID and check if it has a database_id in metadata
        const message = messages.find((m) => m.id === messageId);
        if (message?.metadata?.database_id) {
            return message.metadata.database_id as string;
        }
        
        // Check if the message itself has a UUID ID (from WebSocket with UUID message_id)
        if (message && uuidRegex.test(message.id)) {
            return message.id;
        }
        
        return null;
    };

    const getMessageFeedback = (messageId: string): "like" | "dislike" | null => {
        // Try to find feedback from local state first
        const local = localFeedback[messageId];
        if (local && local[currentUserId]) {
            return local[currentUserId];
        }
        
        // Then try to find from message's feedback property
        const message = messages.find((m) => m.id === messageId);
        if (message?.feedback && message.feedback[currentUserId]) {
            return message.feedback[currentUserId];
        }
        
        return null;
    };

    const handleFeedback = async (messageId: string, feedbackType: "like" | "dislike" | "none") => {
        console.log("[MessageList] handleFeedback called:", { messageId, feedbackType, sessionId: effectiveSessionId, currentUserId });
        
        if (!currentUserId) {
            console.warn("Cannot update feedback: missing userId", { currentUserId });
            alert("Please sign in to provide feedback.");
            return;
        }

        // Get the database UUID for this message
        const databaseMessageId = getMessageDatabaseId(messageId);
        if (!databaseMessageId) {
            console.warn("Message does not have a database ID yet:", messageId);
            alert("This message cannot receive feedback yet. The message needs to be saved to the database first.");
            return;
        }
        
        // Check if we have a session ID (required for feedback)
        if (!effectiveSessionId) {
            console.warn("No sessionId available. Feedback requires a session ID.");
            alert("Feedback is not available for this conversation. Please ensure you have an active session.");
            return;
        }
        
        console.log("[MessageList] Using database message ID:", databaseMessageId, "for frontend message ID:", messageId, "sessionId:", effectiveSessionId);

        // Optimistically update UI (use both frontend messageId and database messageId for lookup)
        setLocalFeedback((prev) => {
            const newFeedback = { ...prev };
            const idsToUpdate = [messageId, databaseMessageId].filter(Boolean);
            idsToUpdate.forEach(id => {
                if (!newFeedback[id]) {
                    newFeedback[id] = {};
                }
                if (feedbackType === "none") {
                    delete newFeedback[id][currentUserId];
                } else {
                    // If clicking the same button, toggle it off
                    if (newFeedback[id][currentUserId] === feedbackType) {
                        delete newFeedback[id][currentUserId];
                        feedbackType = "none";
                    } else {
                        newFeedback[id][currentUserId] = feedbackType;
                    }
                }
            });
            return newFeedback;
        });

        try {
            const httpUrl = WEBSOCKET_HTTP_URL;
            // Use sessions API instead of conversations API
            const url = `${httpUrl}/api/sessions/${effectiveSessionId}/messages/${databaseMessageId}/feedback`;
            console.log("[MessageList] Calling feedback API:", url);
            
            const response = await fetch(url, {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    "X-User-Id": currentUserId,
                },
                body: JSON.stringify({ feedback_type: feedbackType }),
            });

            console.log("[MessageList] Feedback API response:", response.status, response.statusText);

            if (!response.ok) {
                const errorText = await response.text();
                console.error("[MessageList] Feedback API error:", errorText);
                throw new Error(`Failed to update feedback: ${response.status} ${response.statusText} - ${errorText}`);
            }

            const data = await response.json();
            console.log("[MessageList] Feedback API success:", data);
            // Update local feedback with server response (update both IDs)
            setLocalFeedback((prev) => {
                const updated = { ...prev };
                updated[messageId] = data.feedback || {};
                updated[databaseMessageId] = data.feedback || {};
                return updated;
            });
        } catch (error) {
            console.error("[MessageList] Failed to update feedback:", error);
            // Revert optimistic update on error
            setLocalFeedback((prev) => {
                const newFeedback = { ...prev };
                [messageId, databaseMessageId].forEach(id => {
                    if (newFeedback[id]) {
                        delete newFeedback[id][currentUserId];
                    }
                });
                return newFeedback;
            });
            alert(`Failed to update feedback: ${error instanceof Error ? error.message : 'Unknown error'}`);
        }
    };

    // Get user display name helper (simplified - can be enhanced with user service lookup)
    const getUserDisplayName = (userId: string): string => {
        // Check if it's an anonymous user
        if (userId.startsWith("anonymous_") || userId === "anonymous") {
            return `Anonymous User ${userId.substring(userId.length - 6)}`;
        }
        // Extract name from user_id if it's an email
        if (userId.includes("@")) {
            return userId.split("@")[0];
        }
        // For user_ prefixed IDs, show as "User [name]"
        if (userId.startsWith("user_")) {
            const namePart = userId.replace("user_", "");
            return namePart ? `User ${namePart}` : "Anonymous User";
        }
        // Otherwise use first part of user_id or show as Anonymous
        const namePart = userId.split("_").pop() || userId.substring(0, 8);
        return namePart || "Anonymous User";
    };

    return (
        <div className="p-3 md:p-6 space-y-4 md:space-y-6">
            {messages.map((message) => {
                // Get user attribution for shared sessions
                const messageUserId = message.metadata?.user_id as string | undefined;
                const requestingUserId = message.metadata?.requesting_user_id as string | undefined;
                const isFromOtherUser = isShared && messageUserId && messageUserId !== currentUserId;
                const isRespondingToOtherUser = isShared && requestingUserId && requestingUserId !== currentUserId;
                
                const contentClassName: string = message.role === "user"
                    ? "text-sm leading-relaxed prose prose-sm max-w-none prose-invert prose-headings:text-white prose-p:text-white prose-p:my-2 prose-a:text-purple-200 prose-a:no-underline hover:prose-a:underline prose-strong:text-white prose-strong:font-semibold prose-code:text-purple-200 prose-code:bg-purple-900/30 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-xs prose-pre:bg-gray-800 prose-pre:text-gray-100 prose-pre:rounded-lg prose-pre:p-4 prose-pre:overflow-x-auto prose-ul:list-disc prose-ul:pl-5 prose-ol:list-decimal prose-ol:pl-5 prose-li:my-1 prose-blockquote:border-l-4 prose-blockquote:border-purple-300 prose-blockquote:pl-4 prose-blockquote:italic prose-hr:border-purple-300"
                    : "text-sm leading-relaxed prose prose-sm max-w-none prose-headings:font-semibold prose-headings:text-gray-900 prose-p:text-gray-700 prose-p:my-2 prose-a:text-purple-600 prose-a:no-underline hover:prose-a:underline prose-strong:text-gray-900 prose-strong:font-semibold prose-code:text-purple-600 prose-code:bg-purple-50 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-xs prose-pre:bg-gray-900 prose-pre:text-gray-100 prose-pre:rounded-lg prose-pre:p-4 prose-pre:overflow-x-auto prose-ul:list-disc prose-ul:pl-5 prose-ol:list-decimal prose-ol:pl-5 prose-li:my-1 prose-blockquote:border-l-4 prose-blockquote:border-gray-300 prose-blockquote:pl-4 prose-blockquote:italic prose-hr:border-gray-200";
                
                const messageElement: React.ReactElement = (
                    <div
                        key={message.id}
                        className={`${message.role === "user" ? "flex justify-end" : ""} ${isFromOtherUser ? "mb-2" : ""}`}
                    >
                        {/* User attribution badge for messages from other users */}
                        {isFromOtherUser && message.role === "user" && (
                            <div className="flex items-center gap-1.5 mb-1 mr-2 justify-end">
                                <div className="w-5 h-5 bg-blue-100 rounded-full flex items-center justify-center text-xs font-medium text-blue-700 shrink-0">
                                    {getUserDisplayName(messageUserId).charAt(0).toUpperCase()}
                                </div>
                                <span className="text-xs text-gray-500">{getUserDisplayName(messageUserId)}</span>
                            </div>
                        )}
                        
                        <div
                            className={`${
                                message.role === "user"
                                    ? `${isFromOtherUser ? "bg-blue-50 border border-blue-200 text-gray-900" : "bg-purple-600 text-white"} rounded-xl md:rounded-2xl rounded-br-md px-3 md:px-4 py-2.5 md:py-3 max-w-[85%] md:max-w-[80%] break-words`
                                    : "flex gap-2 md:gap-4 min-w-0"
                            }`}
                        >
                            {message.role === "assistant" && (
                                <div className="w-7 h-7 md:w-8 md:h-8 bg-gradient-to-br from-purple-500 to-purple-600 rounded-lg flex items-center justify-center shrink-0">
                                    {getMessageIcon(message.metadata)}
                                </div>
                            )}
                            <div className={message.role === "user" ? "min-w-0 break-words" : "flex-1 min-w-0"}>
                            {message.role === "assistant" && (
                                <div className="mb-2 flex items-center gap-2 flex-wrap">
                                    <ActionBadge metadata={message.metadata} />
                                    {/* Show "Responding to [User]" for AI messages in shared sessions */}
                                    {isRespondingToOtherUser && requestingUserId && (
                                        <div className="flex items-center gap-1 text-[10px] md:text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded-full">
                                            <span>Responding to</span>
                                            <span className="font-medium text-gray-700">{getUserDisplayName(requestingUserId)}</span>
                                        </div>
                                    )}
                                </div>
                            )}

                                {/* Render ApprovalRequest if present */}
                                {message.approvalRequest ? (
                                    <ApprovalRequest
                                        approvalId={message.approvalRequest.approval_id}
                                        agentId={message.approvalRequest.agent_id}
                                        toolName={message.approvalRequest.tool_name}
                                        toolArguments={message.approvalRequest.tool_arguments}
                                        expiresAt={message.approvalRequest.expires_at}
                                        timeoutSeconds={message.approvalRequest.timeout_seconds}
                                        metadata={message.approvalRequest.metadata}
                                        onApprove={async (approvalId, reason) => {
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
                                                    throw new Error(`Failed to approve: ${response.statusText}`);
                                                }
                                                console.log(`[MessageList] Approved action: ${approvalId}`);
                                            } catch (error) {
                                                console.error("[MessageList] Failed to approve action:", error);
                                                alert(`Failed to approve action: ${error instanceof Error ? error.message : 'Unknown error'}`);
                                            }
                                        }}
                                        onReject={async (approvalId, reason) => {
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
                                                    throw new Error(`Failed to reject: ${response.statusText}`);
                                                }
                                                console.log(`[MessageList] Rejected action: ${approvalId}`);
                                            } catch (error) {
                                                console.error("[MessageList] Failed to reject action:", error);
                                                alert(`Failed to reject action: ${error instanceof Error ? error.message : 'Unknown error'}`);
                                            }
                                        }}
                                    />
                                ) : (
                                    <>
                                        <div className={contentClassName}>
                                            <MarkdownRenderer content={message.content} isUserMessage={message.role === "user"} />
                                        </div>

                                        {message.metadata?.sql ? (
                                            <SQLQueryDisplay sql={String(message.metadata.sql)} />
                                        ) : null}

                                        {message.metadata?.results ? (
                                            <QueryResultsDisplay results={message.metadata.results as Record<string, unknown>} />
                                        ) : null}

                                        {/* Follow-up Suggestions */}
                                        {message.role === "assistant" && message.metadata?.suggested_followups && Array.isArray(message.metadata.suggested_followups) && message.metadata.suggested_followups.length > 0 && (
                                            <FollowupSuggestions
                                                suggestions={message.metadata.suggested_followups as string[]}
                                                onSuggestionClick={onSuggestionClick || (() => {})}
                                            />
                                        )}

                                        {((message.sources && Array.isArray(message.sources) && message.sources.length > 0) ||
                                  (message.metadata?.sources && Array.isArray(message.metadata.sources) && message.metadata.sources.length > 0) ||
                                  (message.metadata?.citations && Array.isArray(message.metadata.citations) && message.metadata.citations.length > 0)) && (
                                    <div className="mt-3 pt-3 border-t border-gray-200">
                                        <div className="flex items-center gap-2 mb-2">
                                            <FileText size={14} className="text-indigo-600" />
                                            <p className="text-xs font-medium text-gray-500 truncate">
                                                {message.metadata?.citations ? "Justification & Sources" : "Sources"} 
                                                {message.metadata?.citations 
                                                    ? ` (${message.metadata.citations.length})`
                                                    : ` (${(message.sources || message.metadata?.sources || []).length})`
                                                }
                                            </p>
                                        </div>
                                        
                                        {/* Show citations/justifications if available */}
                                        {message.metadata?.citations && Array.isArray(message.metadata.citations) && message.metadata.citations.length > 0 && (() => {
                                            // Group citations by type
                                            const reasoningCitations = message.metadata.citations.filter((c: any) => c.type === "reasoning");
                                            const toolCitations = message.metadata.citations.filter((c: any) => c.type === "tool_call" || c.tool);
                                            const otherCitations = message.metadata.citations.filter((c: any) => 
                                                c.type !== "reasoning" && c.type !== "tool_call" && !c.tool
                                            );
                                            
                                            return (
                                                <div className="space-y-2 mb-3">
                                                    {/* Consolidated Reasoning Block */}
                                                    {reasoningCitations.length > 0 && (
                                                        <div className="p-2 md:p-3 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-100">
                                                            <div className="flex items-start gap-2">
                                                                <div className="flex-1">
                                                                    <p className="text-xs font-semibold text-indigo-700 mb-1">
                                                                        Reasoning
                                                                    </p>
                                                                    {/* If we have multiple reasoning citations, combine them; otherwise show the single one */}
                                                                    {reasoningCitations.length === 1 ? (
                                                                        // Single consolidated reasoning (from backend)
                                                                        <div className="text-xs text-gray-700 whitespace-pre-line">
                                                                            {reasoningCitations[0].content || reasoningCitations[0].purpose || "Agent reasoning process"}
                                                                        </div>
                                                                    ) : (
                                                                        // Multiple reasoning citations (fallback case - should be rare now)
                                                                        <div className="text-xs text-gray-700 space-y-1">
                                                                            {reasoningCitations.map((citation: any, idx: number) => {
                                                                                const content = citation.content || citation.purpose || "Agent reasoning process";
                                                                                return (
                                                                                    <div key={idx} className="flex items-start gap-1">
                                                                                        <span className="text-indigo-400">•</span>
                                                                                        <span>{content}</span>
                                                                                    </div>
                                                                                );
                                                                            })}
                                                                        </div>
                                                                    )}
                                                                </div>
                                                            </div>
                                                        </div>
                                                    )}
                                                    
                                                    {/* Tool Calls - Grouped together */}
                                                    {toolCitations.length > 0 && (
                                                        <div className="p-2 md:p-3 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-100">
                                                            <div className="flex items-start gap-2">
                                                                <div className="flex-1">
                                                                    <p className="text-xs font-semibold text-indigo-700 mb-2">
                                                                        Tools Used ({toolCitations.length})
                                                                    </p>
                                                                    <div className="space-y-2">
                                                                        {toolCitations.map((citation: any, i: number) => (
                                                                            <div key={i} className="pl-2 border-l-2 border-indigo-200">
                                                                                <p className="text-xs font-medium text-indigo-600 mb-1">
                                                                                    {citation.tool || citation.subagent || "Tool"}
                                                                                </p>
                                                                                <p className="text-xs text-gray-700 mb-1">
                                                                                    {citation.purpose || "Information used"}
                                                                                </p>
                                                                                {citation.arguments && Object.keys(citation.arguments).length > 0 && (
                                                                                    <p className="text-xs text-gray-600 mt-1 italic">
                                                                                        Arguments: {JSON.stringify(citation.arguments).slice(0, 100)}
                                                                                        {JSON.stringify(citation.arguments).length > 100 ? "..." : ""}
                                                                                    </p>
                                                                                )}
                                                                                {citation.sql && (
                                                                                    <p className="text-xs text-gray-600 mt-1 font-mono">
                                                                                        SQL: {citation.sql}
                                                                                    </p>
                                                                                )}
                                                                                {citation.rows_returned !== undefined && (
                                                                                    <p className="text-xs text-indigo-600 mt-1">
                                                                                        Rows returned: {citation.rows_returned}
                                                                                    </p>
                                                                                )}
                                                                                {citation.sources && Array.isArray(citation.sources) && citation.sources.length > 0 && (
                                                                                    <div className="mt-2 space-y-1">
                                                                                        {citation.sources.slice(0, 2).map((source: any, j: number) => (
                                                                                            <div key={j} className="pl-2 border-l-2 border-purple-200">
                                                                                                <p className="text-xs text-gray-600 line-clamp-1">
                                                                                                    {source.content_preview || source.preview || source.content || "Source"}
                                                                                                </p>
                                                                                                {source.score !== undefined && (
                                                                                                    <p className="text-xs text-indigo-500">
                                                                                                        Relevance: {(source.score * 100).toFixed(0)}%
                                                                                                    </p>
                                                                                                )}
                                                                                            </div>
                                                                                        ))}
                                                                                    </div>
                                                                                )}
                                                                            </div>
                                                                        ))}
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    )}
                                                    
                                                    {/* Other citations (if any) */}
                                                    {otherCitations.length > 0 && (
                                                        <div className="space-y-2">
                                                            {otherCitations.map((citation: any, i: number) => (
                                                                <div key={i} className="p-2 md:p-3 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-100">
                                                                    <div className="flex items-start gap-2">
                                                                        <div className="flex-1">
                                                                            <p className="text-xs font-semibold text-indigo-700 mb-1">
                                                                                Citation
                                                                            </p>
                                                                            <p className="text-xs text-gray-700 mb-1">
                                                                                {citation.purpose || citation.content || "Information used"}
                                                                            </p>
                                                                        </div>
                                                                    </div>
                                                                </div>
                                                            ))}
                                                        </div>
                                                    )}
                                                </div>
                                            );
                                        })()}
                                        
                                        {/* Show sources if available (fallback or additional) */}
                                        {(message.sources || message.metadata?.sources) && 
                                         Array.isArray(message.sources || message.metadata?.sources) && 
                                         (message.sources || message.metadata?.sources).length > 0 && (
                                            <div className="space-y-2">
                                                {(message.sources || message.metadata?.sources || []).slice(0, 3).map((source: any, i: number) => (
                                                    <div key={i} className="p-2 md:p-3 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-100">
                                                        <p className="text-xs text-gray-700 line-clamp-2 break-words">
                                                            {source.content_preview || source.preview || source.content || "Source"}
                                                        </p>
                                                        {(source.score !== undefined || source.relevance !== undefined) && (
                                                            <p className="text-xs text-indigo-600 mt-1 truncate font-medium">
                                                                Relevance: {((source.score || source.relevance || 0) * 100).toFixed(0)}%
                                                            </p>
                                                        )}
                                                        {source.transcript_id && (
                                                            <p className="text-xs text-gray-500 mt-1 truncate">
                                                                {source.transcript_id}
                                                            </p>
                                                        )}
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </div>
                                        )}
                                    </>
                                )}

                                {/* Action buttons for assistant messages */}
                                {message.role === "assistant" && !message.approvalRequest && (
                                    <div className="flex items-center gap-2 md:gap-4 pt-3 mt-3 border-t border-gray-100 flex-wrap">
                                        <button
                                            onClick={() => handleCopy(message.id, message.content)}
                                            className={`p-1.5 rounded-lg transition-colors touch-manipulation shrink-0 ${
                                                copiedMessageId === message.id
                                                    ? "bg-green-100 text-green-600"
                                                    : "text-gray-400 hover:bg-gray-100"
                                            }`}
                                            title={copiedMessageId === message.id ? "Copied!" : "Copy message"}
                                        >
                                            {copiedMessageId === message.id ? (
                                                <Check size={12} className="md:w-[14px] md:h-[14px]" />
                                            ) : (
                                                <Copy size={12} className="md:w-[14px] md:h-[14px]" />
                                            )}
                                        </button>
                                        <button
                                            onClick={() => {
                                                const currentFeedback = getMessageFeedback(message.id);
                                                handleFeedback(message.id, currentFeedback === "like" ? "none" : "like");
                                            }}
                                            className={`p-1.5 rounded-lg transition-colors touch-manipulation shrink-0 ${
                                                getMessageFeedback(message.id) === "like"
                                                    ? "bg-blue-100 text-blue-600"
                                                    : "text-gray-400 hover:bg-gray-100"
                                            }`}
                                            title="Like this message"
                                        >
                                            <ThumbsUp size={12} className="md:w-[14px] md:h-[14px]" />
                                        </button>
                                        <button
                                            onClick={() => {
                                                const currentFeedback = getMessageFeedback(message.id);
                                                handleFeedback(message.id, currentFeedback === "dislike" ? "none" : "dislike");
                                            }}
                                            className={`p-1.5 rounded-lg transition-colors touch-manipulation shrink-0 ${
                                                getMessageFeedback(message.id) === "dislike"
                                                    ? "bg-red-100 text-red-600"
                                                    : "text-gray-400 hover:bg-gray-100"
                                            }`}
                                            title="Dislike this message"
                                        >
                                            <ThumbsDown size={12} className="md:w-[14px] md:h-[14px]" />
                                        </button>
                                        <div className="flex items-center gap-1 ml-auto text-[10px] md:text-xs text-gray-400 shrink-0">
                                            <Clock className="w-3 h-3" />
                                            <span className="whitespace-nowrap">{new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                );
                return messageElement;
            })}

            {/* Smart Loading indicator */}
            {isQuerying && (
                <div className="flex gap-2 md:gap-4 min-w-0">
                    {(() => {
                        const loadingInfo = getLoadingInfo(processingStatus);
                        return (
                            <>
                                <div className={`w-7 h-7 md:w-8 md:h-8 bg-gradient-to-br ${loadingInfo.color} rounded-lg flex items-center justify-center shrink-0`}>
                                    {loadingInfo.icon}
                                </div>
                                <div className="flex items-center gap-2 min-w-0 flex-1">
                                    <Loader2 className="w-3.5 h-3.5 md:w-4 md:h-4 text-purple-500 animate-spin shrink-0" />
                                    <span className="text-xs md:text-sm text-gray-500 truncate">{loadingInfo.text}</span>
                                </div>
                            </>
                        );
                    })()}
                </div>
            )}

            <div ref={messagesEndRef} />
        </div>
    );
};
