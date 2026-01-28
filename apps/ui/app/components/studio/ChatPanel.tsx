import { FC, useState, useRef, useEffect, useMemo, useCallback } from "react";
import { useWebSocketContext } from "@/lib/websocket";
import { useAudioRecorder } from "@/lib/useAudioRecorder";
import { transcribeAudio } from "@/lib/api";
import { ChatHeader, EmptyState, MessageList, MessageInput, SharePanel } from "./chat";
import DatabaseConfigModal from "./DatabaseConfigModal";
import { AIContextCard } from "@/components/ai/AIContextCard";
import type { AIContext } from "@/lib/ai-features/types";
import { ActionHandlers } from "@/lib/ai-features/actionHandlers";
import { useAppSelector, useAppDispatch } from "@/lib/store/hooks";
import { 
    selectActiveSessionGlobalChat, 
    selectActiveSessionId, 
    selectChatMessagesForAgent,
    selectSelectedAgentId,
    selectUseStaleData,
    selectDocuments,
    selectIsUploading,
    selectCurrentSessionId,
    selectShareToken,
    selectIsSharedSession,
    selectUserConversationRole,
} from "@/lib/store/selectors/studioSelectors";
import { selectUserId } from "@/lib/store/selectors";
import { openModal } from "@/lib/store/slices/studioModalsSlice";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: string;
    sources?: Array<{
        id: string;
        content_preview: string;
        score: number;
        metadata: Record<string, unknown>;
    }>;
    metadata?: Record<string, unknown>;
}

interface RAGStats {
    total_chunks: number;
    status: string;
}

interface ChatPanelProps {
    messages?: Message[]; // For shared conversations only
    onSendMessage?: (message: string) => void;
    isQuerying?: boolean;
    stats?: RAGStats | null;
    useWebSocket?: boolean;
    readOnly?: boolean;
    selectedAgentId?: string; // Override Redux selectedAgentId if provided
    allowFileUpload?: boolean;
    allowedFileTypes?: string[];
    onFileSelect?: (file: File) => void;
    isConnected?: boolean;
    aiContext?: AIContext | null;
    onDismissAIContext?: () => void;
    isStudio?: boolean;
    userId?: string; // Override Redux userId if provided
    onSessionSelect?: (sessionId: string) => void;
    onNewSession?: () => void;
    onSessionDelete?: (sessionId: string) => Promise<void>;
    currentUserId?: string; // Override for message attribution
}

// Helper to check if session is UUID (shared conversation)
const isUUID = (id: string | null | undefined): boolean => {
    if (!id) return false;
    return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);
};

// Helper to check if WebSocket message should be shown for current agent context
const shouldShowWebSocketMessage = (wsAgentId: string | null, agentKey: string | null): boolean => {
    if (agentKey === 'none' || !agentKey) {
        return !wsAgentId || wsAgentId === 'chat-agent' || wsAgentId === 'none';
    }
    return wsAgentId === agentKey;
};

// Helper to convert WebSocket message to Message format
const convertWebSocketMessage = (wsMsg: any): Message => {
    const role = wsMsg.role === "system" ? "assistant" : (wsMsg.role as "user" | "assistant");
    return {
        id: wsMsg.id,
        role,
        content: wsMsg.content,
        timestamp: wsMsg.timestamp || new Date().toISOString(),
        sources: Array.isArray(wsMsg.metadata?.sources)
            ? wsMsg.metadata.sources
            : [],
        metadata: wsMsg.metadata || {},
    };
};

// Helper to sort messages chronologically
const sortMessages = (messages: Message[]): Message[] => {
    return [...messages].sort((a, b) => {
        const timeDiff = new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime();
        if (Math.abs(timeDiff) > 1) return timeDiff;
        if (a.role === "user" && b.role === "assistant") return -1;
        if (a.role === "assistant" && b.role === "user") return 1;
        if (a.id && b.id) return a.id.localeCompare(b.id);
        return timeDiff;
    });
};

const ChatPanelInternal: FC<ChatPanelProps & { wsContext?: ReturnType<typeof useWebSocketContext> | null }> = ({
    onSendMessage,
    isQuerying: externalIsQuerying = false,
    stats,
    useWebSocket = true,
    wsContext = null,
    readOnly = false,
    selectedAgentId: propSelectedAgentId,
    allowFileUpload = false,
    allowedFileTypes = [],
    onFileSelect,
    isConnected: externalIsConnected,
    aiContext = null,
    onDismissAIContext,
    isStudio = false,
    userId: propUserId,
    onSessionSelect,
    onNewSession,
    onSessionDelete,
    currentUserId: propCurrentUserId,
    messages: externalMessages, // Messages prop from parent (e.g., share page)
}) => {
    const dispatch = useAppDispatch();
    const [input, setInput] = useState("");
    const [isTranscribing, setIsTranscribing] = useState(false);
    const [isDatabaseConfigOpen, setIsDatabaseConfigOpen] = useState(false);
    const [isSharePanelOpen, setIsSharePanelOpen] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);

    // Redux selectors
    const documents = useAppSelector(selectDocuments);
    const hasSources = documents.length > 0;
    const isUploading = useAppSelector(selectIsUploading);
    const reduxSessionId = useAppSelector(selectCurrentSessionId);
    const reduxSelectedAgentId = useAppSelector(selectSelectedAgentId);
    const reduxUserId = useAppSelector(selectUserId);
    const shareToken = useAppSelector(selectShareToken);
    const isShared = useAppSelector(selectIsSharedSession);
    const userRole = useAppSelector(selectUserConversationRole);
    const useStaleData = useAppSelector(selectUseStaleData);
    
    // Effective values (props override Redux)
    const effectiveSelectedAgentId = propSelectedAgentId || reduxSelectedAgentId;
    const effectiveUserId = propCurrentUserId || propUserId || reduxUserId;
    const sessionId = reduxSessionId;
    
    const globalChatMessages = useAppSelector(selectActiveSessionGlobalChat);
    const agentChatMessages = useAppSelector(selectChatMessagesForAgent(effectiveSelectedAgentId));
    
    // Handlers that dispatch Redux actions
    const handleUploadClick = () => {
        dispatch(openModal('showUploadModal'));
    };
    
    const handleShareClick = () => {
        dispatch(openModal('showShareModal'));
    };
    // Determine which messages to use
    const reduxMessages = effectiveSelectedAgentId ? agentChatMessages : globalChatMessages;
    
    // WebSocket state
    const shouldUseWebSocket = useWebSocket && wsContext !== null;
    const wsMessages = shouldUseWebSocket && wsContext ? wsContext.messages : [];
    const wsIsConnected = externalIsConnected !== undefined 
        ? externalIsConnected 
        : (shouldUseWebSocket && wsContext ? wsContext.isConnected : false);
    const wsProcessingStatus = shouldUseWebSocket && wsContext ? wsContext.processingStatus : null;
    const effectiveSessionId = shouldUseWebSocket && wsContext?.sessionId ? wsContext.sessionId : sessionId;
    const isUUIDConversation = isUUID(effectiveSessionId);

    // Determine if querying
    const wsIsQuerying = shouldUseWebSocket && wsContext
        ? wsContext.status === "connecting" ||
          wsProcessingStatus !== null ||
          (wsMessages.length > 0 &&
           wsMessages[wsMessages.length - 1]?.role === "user" &&
           !wsMessages.some((m, i) => 
               i > wsMessages.findIndex((msg) => msg.id === wsMessages[wsMessages.length - 1]?.id) &&
               m.role === "assistant"
           ))
        : false;
    const isQuerying = shouldUseWebSocket && wsContext ? wsIsQuerying : externalIsQuerying;

    // Select base messages: Redux for studio mode, external for shared conversations
    const baseMessages = useMemo(() => {
        // If external messages prop is provided (e.g., from share page), use those
        if (externalMessages && externalMessages.length > 0) {
            console.log(`[ChatPanel] Using ${externalMessages.length} external messages from prop`);
            return externalMessages;
        }
        // Otherwise, use Redux messages for studio sessions
        if (isStudio && !isUUIDConversation) {
            return reduxMessages;
        }
        return [];
    }, [externalMessages, isStudio, isUUIDConversation, reduxMessages]);

    // Merge base messages with WebSocket messages for real-time updates
    const messages = useMemo(() => {
        if (!shouldUseWebSocket || !wsContext || wsMessages.length === 0) {
            return sortMessages(baseMessages);
        }

        const messageMap = new Map<string, Message>();
        const agentKey = effectiveSelectedAgentId || 'none';
        
        // Add base messages first
        baseMessages.forEach((msg) => {
            messageMap.set(msg.id, msg);
        });

        // Merge WebSocket messages
        wsMessages.forEach((wsMsg) => {
            const wsAgentId = wsMsg.metadata?.agent_id || null;
            
            if (!shouldShowWebSocketMessage(wsAgentId as string, agentKey)) return;

            // For shared sessions, include user_id from metadata for attribution
            const wsUserId = wsMsg.metadata?.user_id || null;
            const requestingUserId = wsMsg.metadata?.requesting_user_id || null;

            if (messageMap.has(wsMsg.id)) {
                // Update existing message with WebSocket metadata
                const existing = messageMap.get(wsMsg.id)!;
                messageMap.set(wsMsg.id, {
                    ...existing,
                    metadata: {
                        ...(existing.metadata || {}),
                        ...(wsMsg.metadata || {}),
                        // Preserve user attribution for shared sessions
                        ...(isShared && wsUserId ? { user_id: wsUserId } : {}),
                        ...(isShared && requestingUserId ? { requesting_user_id: requestingUserId } : {}),
                    },
                    sources: Array.isArray(wsMsg.metadata?.sources)
                        ? wsMsg.metadata?.sources || []
                        : existing.sources || [],
                });
            } else {
                // Add new WebSocket message
                const convertedMsg = convertWebSocketMessage(wsMsg);
                // Add user attribution for shared sessions
                if (isShared) {
                    if (wsUserId) {
                        convertedMsg.metadata = {
                            ...(convertedMsg.metadata || {}),
                            user_id: wsUserId,
                        };
                    }
                    if (requestingUserId) {
                        convertedMsg.metadata = {
                            ...(convertedMsg.metadata || {}),
                            requesting_user_id: requestingUserId,
                        };
                    }
                }
                messageMap.set(wsMsg.id, convertedMsg);
            }
        });

        return sortMessages(Array.from(messageMap.values()));
    }, [baseMessages, wsMessages, shouldUseWebSocket, wsContext, effectiveSelectedAgentId]);

    // Audio recording
    const {
        isRecording,
        duration,
        error: audioError,
        startRecording,
        stopRecording,
        cancelRecording,
        formatDuration,
    } = useAudioRecorder({
        onTranscriptionComplete: async (audioBlob: Blob) => {
            if (audioBlob?.size > 0) {
                await handleTranscribeAudio(audioBlob);
            }
        },
    });

    // Handle audio transcription
    const handleTranscribeAudio = useCallback(async (audioBlob: Blob) => {
        if (!audioBlob?.size) return;

        setIsTranscribing(true);
        try {
            const transcribedText = await transcribeAudio(audioBlob);
            if (transcribedText?.trim()) {
                setInput((prev) => (prev ? `${prev} ${transcribedText}` : transcribedText));
            }
        } catch (error) {
            console.error("Transcription error:", error);
        } finally {
            setIsTranscribing(false);
        }
    }, []);

    // Scroll to bottom on new messages
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages.length]);

    // Handle sending message
    const handleSend = useCallback(() => {
        if (!input.trim() || isQuerying) return;

        const trimmedInput = input.trim();
        setInput("");

        if (shouldUseWebSocket && wsContext?.sessionId) {
            // Include user_id and use_stale_data in metadata for shared sessions
            const metadata: { agent_id?: string; user_id?: string; use_stale_data?: boolean } = {};
            if (selectedAgentId) {
                metadata.agent_id = selectedAgentId;
            }
            if (isShared && effectiveUserId) {
                metadata.user_id = effectiveUserId;
            }
            // Include use_stale_data from Redux state
            metadata.use_stale_data = useStaleData;
            wsContext.sendMessage(trimmedInput, wsContext.sessionId, metadata);
        } else if (onSendMessage) {
            onSendMessage(trimmedInput);
        }
    }, [input, isQuerying, shouldUseWebSocket, wsContext, effectiveSelectedAgentId, onSendMessage, useStaleData, isShared, effectiveUserId]);

    // Handle query click
    const handleQueryClick = useCallback((query: string) => {
        setInput(query);
        inputRef.current?.focus();
    }, []);

    // Handle AI context quick action
    const handleQuickAction = useCallback(async (action: any) => {
        const result = await ActionHandlers.executeAction(action, {
            onNavigate: (feature: string, params?: any) => {
                console.log("[ChatPanel] Navigate to:", feature, params);
            },
        });

        if (result.success && result.message) {
            console.log("[ChatPanel] Action result:", result.message);
        }
    }, []);

    // Handle suggestion click - send the message directly instead of just filling the input
    const handleSuggestionClick = useCallback((suggestion: string) => {
        const trimmed = suggestion.trim();
        if (!trimmed) return;

        if (shouldUseWebSocket && wsContext) {
            wsContext.sendMessage(trimmed, effectiveSessionId || undefined, effectiveSelectedAgentId ? { agent_id: effectiveSelectedAgentId, use_stale_data: useStaleData } : { use_stale_data: useStaleData });
            setInput("");
        } else if (onSendMessage) {
            onSendMessage(trimmed);
            setInput("");
        }
    }, [shouldUseWebSocket, wsContext, effectiveSessionId, effectiveSelectedAgentId, onSendMessage, useStaleData]);

    const showEmptyState = messages.length === 0;
    const isConnected = shouldUseWebSocket 
        ? (wsIsConnected || wsContext?.status === "connecting" || false)
        : true;

    return (
        <div className="flex-1 bg-white border border-gray-200 rounded-xl md:rounded-2xl flex flex-col transition-all duration-300 shadow-sm overflow-hidden">
            <ChatHeader
                stats={stats}
                isConnected={wsIsConnected}
                onShareClick={handleShareClick}
                onDatabaseConfigClick={() => setIsDatabaseConfigOpen(true)}
                readOnly={readOnly || (isShared && userRole === "viewer")}
                isStudio={isStudio}
                isShared={isShared}
                userRole={userRole}
                onSharePanelOpen={isShared && (userRole === "owner" || userRole === "editor") ? () => setIsSharePanelOpen(true) : undefined}
            />

            {effectiveSessionId && (
                <DatabaseConfigModal
                    isOpen={isDatabaseConfigOpen}
                    onClose={() => setIsDatabaseConfigOpen(false)}
                    sessionId={effectiveSessionId}
                    onConfigSaved={() => setIsDatabaseConfigOpen(false)}
                />
            )}

            {/* Share Panel - for shared sessions */}
            {isShared && effectiveSessionId && effectiveUserId && userRole && (
                <SharePanel
                    isOpen={isSharePanelOpen}
                    onClose={() => setIsSharePanelOpen(false)}
                    sessionId={effectiveSessionId}
                    userId={effectiveUserId}
                    userRole={userRole}
                    shareToken={shareToken}
                />
            )}

            <div className="flex-1 overflow-y-auto min-h-0">
                {aiContext && (
                    <div className="px-4 pt-4">
                        <AIContextCard
                            context={aiContext}
                            onQuickAction={handleQuickAction}
                            onSuggestionClick={handleSuggestionClick}
                            onDismiss={onDismissAIContext}
                        />
                    </div>
                )}

                {showEmptyState ? (
                    <EmptyState
                        hasSources={hasSources}
                        isUploading={isUploading || false}
                        onQueryClick={handleQueryClick}
                    />
                ) : (
                    <MessageList
                        messages={messages}
                        isQuerying={isQuerying}
                        processingStatus={wsProcessingStatus}
                        messagesEndRef={messagesEndRef}
                        sessionId={effectiveSessionId}
                        conversationId={isUUIDConversation ? effectiveSessionId : undefined}
                        onSuggestionClick={handleSuggestionClick}
                        isShared={isShared}
                        currentUserId={effectiveUserId}
                    />
                )}
            </div>

            <MessageInput
                allowFileUpload={allowFileUpload}
                allowedFileTypes={allowedFileTypes}
                onFileSelect={onFileSelect}
                input={input}
                setInput={setInput}
                onSend={handleSend}
                inputRef={inputRef}
                hasSources={hasSources}
                isUploading={isUploading || false}
                isQuerying={isQuerying}
                isConnected={isConnected}
                stats={stats}
                isRecording={isRecording}
                duration={duration}
                isTranscribing={isTranscribing}
                audioError={audioError}
                startRecording={startRecording}
                stopRecording={stopRecording}
                cancelRecording={cancelRecording}
                formatDuration={formatDuration}
                onTranscribeAudio={handleTranscribeAudio}
                readOnly={readOnly}
            />
        </div>
    );
};

const ChatPanel: FC<ChatPanelProps> = (props) => {
    const { useWebSocket = true } = props;
    const wsContextRaw = useWebSocketContext();
    const wsContext = useWebSocket ? wsContextRaw : null;

    return (
        <ChatPanelInternal 
            {...props} 
            wsContext={wsContext} 
        />
    );
};

export default ChatPanel;
