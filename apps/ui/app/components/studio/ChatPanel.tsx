import { FC, useState, useRef, useEffect } from "react";
import { useWebSocketContext } from "@/lib/websocket";
import { useAudioRecorder } from "@/lib/useAudioRecorder";
import { transcribeAudio } from "@/lib/api";
import { ChatHeader, EmptyState, MessageList, MessageInput } from "./chat";
import DatabaseConfigModal from "./DatabaseConfigModal";
import { AIContextCard } from "@/components/ai/AIContextCard";
import type { AIContext } from "@/lib/ai-features/types";
import { ActionHandlers } from "@/lib/ai-features/actionHandlers";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: Date;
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
    hasSources: boolean;
    onUploadClick?: () => void;
    isUploading?: boolean;
    messages?: Message[];
    onSendMessage?: (message: string) => void;
    onShareClick?: () => void;
    isQuerying?: boolean;
    stats?: RAGStats | null;
    useWebSocket?: boolean;
    sessionId?: string;
    readOnly?: boolean;
    selectedAgentId?: string;
    allowFileUpload?: boolean;
    allowedFileTypes?: string[];
    onFileSelect?: (file: File) => void;
    isConnected?: boolean; // Allow external connection status override (for public share)
    aiContext?: AIContext | null; // AI feature context for smart suggestions
    onDismissAIContext?: () => void; // Callback to dismiss AI context
}

// Internal component that uses WebSocket context
const ChatPanelInternal: FC<ChatPanelProps & { wsContext?: ReturnType<typeof useWebSocketContext> | null }> = ({
    hasSources,
    isUploading,
    messages: externalMessages = [],
    onSendMessage,
    onShareClick,
    isQuerying: externalIsQuerying = false,
    stats,
    useWebSocket = true,
    wsContext = null,
    readOnly = false,
    sessionId,
    selectedAgentId,
    allowFileUpload = false,
    allowedFileTypes = [],
    onFileSelect,
    isConnected: externalIsConnected,
    aiContext = null,
    onDismissAIContext,
}) => {
    const [input, setInput] = useState("");
    const [isTranscribing, setIsTranscribing] = useState(false);
    const [isDatabaseConfigOpen, setIsDatabaseConfigOpen] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);

    // Only use WebSocket if explicitly enabled and context is available
    const shouldUseWebSocket = useWebSocket && wsContext !== null;
    const wsMessages = shouldUseWebSocket && wsContext ? wsContext.messages : [];
    // Use external isConnected if provided (for public share), otherwise use WebSocket context
    const wsIsConnected = externalIsConnected !== undefined 
        ? externalIsConnected 
        : (shouldUseWebSocket && wsContext ? wsContext.isConnected : false);
    const wsProcessingStatus = shouldUseWebSocket && wsContext ? wsContext.processingStatus : null;
    // Use WebSocket sessionId if available, otherwise fall back to prop
    const effectiveSessionId = shouldUseWebSocket && wsContext?.sessionId ? wsContext.sessionId : sessionId;
    const wsIsQuerying =
        shouldUseWebSocket && wsContext
            ? wsContext.status === "connecting" ||
            wsProcessingStatus !== null ||
            (wsMessages.length > 0 &&
                wsMessages[wsMessages.length - 1]?.role === "user" &&
                !wsMessages.some(
                    (m, i) =>
                        i >
                        wsMessages.findIndex(
                            (msg) => msg.id === wsMessages[wsMessages.length - 1]?.id
                        ) &&
                        m.role === "assistant"
                ))
            : false;

    // Use external messages if provided (for shared conversations and loaded sessions), otherwise use WebSocket messages
    // External messages take precedence when provided (they're already merged with WebSocket messages)
    // For UUID conversations (shared), externalMessages is always provided (even if empty array)
    // For regular sessions with loaded messages, also use external messages to ensure persistence
    const isUUIDConversation = effectiveSessionId && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(effectiveSessionId);
    
    let messages: Message[];
    if (externalMessages.length > 0) {
        // External messages provided (from database or shared conversation)
        // ALWAYS use external messages when provided, regardless of session type
        // This ensures messages loaded from database are displayed correctly
        console.log(`[ChatPanel] ✅ Using ${externalMessages.length} external messages (loaded from database)`);
        messages = externalMessages;
    } else if (isUUIDConversation && externalMessages.length === 0) {
        // UUID conversation but no external messages yet (still loading)
        console.log(`[ChatPanel] UUID conversation, waiting for external messages (currently empty)`);
        messages = externalMessages; // Use empty array while loading
    } else if (shouldUseWebSocket && wsContext) {
        // No external messages provided, use WebSocket messages for regular sessions
        console.log(`[ChatPanel] Using ${wsMessages.length} WebSocket messages (no external messages)`);
        messages = wsMessages
            .filter((msg) => msg.role === "user" || msg.role === "assistant")
            .map((msg) => ({
                id: msg.id,
                role: msg.role as "user" | "assistant",
                content: msg.content,
                timestamp: msg.timestamp,
                sources: Array.isArray(msg.metadata?.sources)
                    ? (msg.metadata!.sources as Array<{
                        id: string;
                        content_preview: string;
                        score: number;
                        metadata: Record<string, unknown>;
                    }>)
                    : [],
                metadata: msg.metadata || {},
            }))
            // Sort by timestamp to ensure chronological order
            // Use stable multi-key sorting to prevent message jumping when users chat simultaneously
            .sort((a, b) => {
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
                if (a.id && b.id) {
                    return a.id.localeCompare(b.id);
                }
                
                // Fallback to timestamp if IDs are missing
                return timeDiff;
            });
    } else {
        // Fallback: use empty external messages
        console.log(`[ChatPanel] Using empty external messages (fallback)`);
        messages = externalMessages;
    }

    const isQuerying = shouldUseWebSocket && wsContext ? wsIsQuerying : externalIsQuerying;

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
            if (audioBlob && audioBlob.size > 0) {
                await handleTranscribeAudio(audioBlob);
            }
        },
    });

    // Handle sending audio to backend for transcription
    const handleTranscribeAudio = async (audioBlobToTranscribe: Blob) => {
        if (!audioBlobToTranscribe || audioBlobToTranscribe.size === 0) {
            console.warn("No audio blob provided for transcription");
            return;
        }

        setIsTranscribing(true);
        try {
            const transcribedText = await transcribeAudio(audioBlobToTranscribe);
            if (transcribedText && transcribedText.trim()) {
                setInput((prev) => (prev ? `${prev} ${transcribedText}` : transcribedText));
            }
        } catch (error) {
            console.error("Transcription error:", error);
            // Don't set error message in input field - just log it
            // The error will be shown via audioError state from useAudioRecorder
        } finally {
            setIsTranscribing(false);
        }
    };

    // Scroll to bottom on new messages
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages]);

    // Auto-resize textarea
    useEffect(() => {
        if (inputRef.current) {
            // Reset height to auto to get accurate scrollHeight
            const textarea = inputRef.current;
            textarea.style.height = "auto";
            
            // Only set height if scrollHeight is valid and greater than 0
            const scrollHeight = textarea.scrollHeight;
            if (scrollHeight > 0) {
                const minHeight = 48; // Minimum height for one row
                const maxHeight = 200; // Maximum height
                const _newHeight = Math.max(minHeight, Math.min(scrollHeight, maxHeight));
                // textarea.style.height = `${_newHeight}px`;
            } else {
                // Fallback to minimum height if scrollHeight is invalid
                textarea.style.height = "48px";
            }
        }
    }, [input]);

    const handleSend = () => {
        if (!input.trim() || isQuerying) return;

        const trimmedInput = input.trim();
        setInput("");

        if (shouldUseWebSocket && wsContext) {
            const sessionId = wsContext.sessionId || undefined;
            if (sessionId) {
                // Include agent_id in metadata if an agent is selected
                const metadata = selectedAgentId ? { agent_id: selectedAgentId } : undefined;
                wsContext.sendMessage(trimmedInput, sessionId, metadata);
            }
        } else if (onSendMessage) {
            onSendMessage(trimmedInput);
        }
    };

    const handleQueryClick = (query: string) => {
        setInput(query);
        inputRef.current?.focus();
    };

    const showEmptyState = messages.length === 0;

    return (
        <div className="flex-1 bg-white border border-gray-200 rounded-xl md:rounded-2xl flex flex-col transition-all duration-300 shadow-sm overflow-hidden">
            <ChatHeader
                stats={stats}
                isConnected={wsIsConnected}
                onShareClick={onShareClick}
                onDatabaseConfigClick={() => setIsDatabaseConfigOpen(true)}
                readOnly={readOnly}
            />

            {/* Database Configuration Modal */}
            {effectiveSessionId && (
                <DatabaseConfigModal
                    isOpen={isDatabaseConfigOpen}
                    onClose={() => setIsDatabaseConfigOpen(false)}
                    sessionId={effectiveSessionId}
                    onConfigSaved={() => {
                        setIsDatabaseConfigOpen(false);
                    }}
                />
            )}

            <div className="flex-1 overflow-y-auto min-h-0">
                {/* AI Context Card */}
                {aiContext && (
                    <div className="px-4 pt-4">
                        <AIContextCard
                            context={aiContext}
                            onQuickAction={async (action) => {
                                console.log("[ChatPanel] Quick action clicked:", action);

                                // Execute action handler
                                const result = await ActionHandlers.executeAction(action, {
                                    onNavigate: (feature: string, params?: any) => {
                                        console.log("[ChatPanel] Navigate to:", feature, params);
                                        // TODO: Implement navigation logic
                                    },
                                });

                                // Show result in chat if successful
                                if (result.success && result.message) {
                                    console.log("[ChatPanel] Action result:", result.message);
                                    // Could optionally inject result as system message
                                }
                            }}
                            onSuggestionClick={(suggestion) => {
                                setInput(suggestion);
                                inputRef.current?.focus();
                            }}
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
                        conversationId={isUUIDConversation ? effectiveSessionId : undefined}  // Keep for backward compatibility
                        onSuggestionClick={(suggestion: string) => {
                            // Populate input box with suggestion so user can review/edit before sending
                            setInput(suggestion);
                            inputRef.current?.focus();
                        }}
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
                isConnected={
                    shouldUseWebSocket 
                        ? (wsIsConnected || wsContext?.status === "connecting" || false) // Allow input even while connecting
                        : true // Always allow for non-WebSocket mode
                }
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

// Main component - always call hook (React requirement)
const ChatPanel: FC<ChatPanelProps> = (props) => {
    const { useWebSocket = true, selectedAgentId } = props;
    // Always call the hook unconditionally (required by React rules)
    const wsContextRaw = useWebSocketContext();

    // Only use WebSocket if explicitly enabled
    const wsContext = useWebSocket ? wsContextRaw : null;

    return <ChatPanelInternal {...props} selectedAgentId={selectedAgentId} wsContext={wsContext} sessionId={props.sessionId} />;
};

export default ChatPanel;
