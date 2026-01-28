import { FC, RefObject, useRef, useEffect, useCallback } from "react";
import { Mic, MicOff, Square, X, ArrowUpRight, Loader2, Plus } from "lucide-react";
import { useAppSelector } from "@/lib/store/hooks";
import type { RootState } from "@/lib/store/store";

interface MessageInputProps {
    input: string;
    setInput: (value: string) => void;
    onSend: () => void;
    inputRef: RefObject<HTMLTextAreaElement | null>;
    hasSources: boolean;
    isUploading: boolean;
    isQuerying: boolean;
    isConnected?: boolean;
    stats?: { total_chunks: number; status: string } | null;
    // Audio recording
    isRecording: boolean;
    duration: number;
    isTranscribing: boolean;
    audioError: string | null;
    startRecording: () => void;
    stopRecording: () => Promise<Blob | void>;
    cancelRecording: () => void;
    formatDuration: (seconds: number) => string;
    onTranscribeAudio: (audioBlob: Blob) => Promise<void>;
    readOnly?: boolean;
    allowFileUpload?: boolean;
    allowedFileTypes?: string[];
    onFileSelect?: (file: File) => void;
}

export const MessageInput: FC<MessageInputProps> = ({
    input,
    setInput,
    onSend,
    inputRef,
    isUploading,
    isQuerying,
    isConnected = true,
    stats,
    isRecording,
    duration,
    isTranscribing,
    audioError,
    startRecording,
    stopRecording,
    cancelRecording,
    formatDuration,
    onTranscribeAudio,
    readOnly = false,
    allowFileUpload = false,
    allowedFileTypes = [],
    onFileSelect,
}) => {
    const fileInputRef = useRef<HTMLInputElement>(null);

    // Get agent-specific placeholder from Redux
    const selectedAgentMetadata = useAppSelector((state: RootState) => state.studioAgents.selectedAgentMetadata);

    // Auto-resize textarea as user types
    const autoResize = useCallback(() => {
        const textarea = inputRef.current;
        if (textarea) {
            // Reset height to auto to get the correct scrollHeight
            textarea.style.height = 'auto';
            // Set new height based on content, capped at max
            const newHeight = Math.min(textarea.scrollHeight, 200);
            textarea.style.height = `${Math.max(newHeight, 52)}px`; // Minimum 52px for comfortable typing
        }
    }, [inputRef]);

    // Auto-resize on input change
    useEffect(() => {
        autoResize();
    }, [input, autoResize]);

    // Focus the input on mount
    useEffect(() => {
        if (inputRef.current && !isUploading && !readOnly) {
            inputRef.current.focus();
        }
    }, [inputRef, isUploading, readOnly]);

    const handleFileClick = () => {
        if (allowFileUpload && fileInputRef.current) {
            fileInputRef.current.click();
        }
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (file && onFileSelect) {
            // Validate file type
            const fileExtension = file.name.split('.').pop()?.toLowerCase();
            if (allowedFileTypes.length > 0 && fileExtension && !allowedFileTypes.includes(fileExtension)) {
                alert(`File type "${fileExtension}" is not allowed. Allowed types: ${allowedFileTypes.join(', ')}`);
                return;
            }
            onFileSelect(file);
        }
        // Reset input
        if (fileInputRef.current) {
            fileInputRef.current.value = '';
        }
    };

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            onSend();
            // Reset height after sending
            if (inputRef.current) {
                inputRef.current.style.height = '52px';
            }
        }
    };

    const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
        setInput(e.target.value);
    };

    // Smart chat can work even without sources (for general chat)
    // Allow input even if not connected - WebSocket will connect in background
    const isDisabled = isUploading || readOnly; // Removed !isConnected check - allow typing even if WebSocket not connected yet

    return (
        <div className="p-3 md:p-4 bg-white shrink-0 border-t border-gray-100">
            {/* Recording Indicator */}
            {isRecording && (
                <div className="mb-3 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 sm:gap-0 bg-red-50 border border-red-200 rounded-lg md:rounded-xl px-3 md:px-4 py-2.5 md:py-3">
                    <div className="flex items-center gap-2 md:gap-3 min-w-0 flex-1">
                        <div className="w-2.5 h-2.5 md:w-3 md:h-3 bg-red-500 rounded-full animate-pulse shrink-0" />
                        <div className="min-w-0 flex-1">
                            <span className="text-xs md:text-sm font-medium text-red-700 block truncate">
                                Recording... {formatDuration(duration)}
                            </span>
                            <p className="text-[10px] md:text-xs text-gray-500 line-clamp-1">
                                {isTranscribing
                                    ? "Transcribing audio..."
                                    : "Audio will be transcribed when stopped"}
                            </p>
                        </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0 w-full sm:w-auto justify-end">
                        <button
                            onClick={cancelRecording}
                            disabled={isTranscribing}
                            className="p-1.5 hover:bg-red-100 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg transition-colors touch-manipulation"
                            title="Cancel recording"
                        >
                            <X className="w-3.5 h-3.5 md:w-4 md:h-4 text-red-600" />
                        </button>
                        <button
                            onClick={async () => {
                                const blob = await stopRecording();
                                if (blob) {
                                    await onTranscribeAudio(blob);
                                }
                            }}
                            disabled={isTranscribing}
                            className="flex items-center gap-1.5 px-2.5 md:px-3 py-1.5 bg-red-600 hover:bg-red-700 disabled:bg-red-400 disabled:cursor-not-allowed text-white text-xs md:text-sm font-medium rounded-lg transition-colors touch-manipulation"
                        >
                            <Square className="w-3 h-3 shrink-0" />
                            <span className="whitespace-nowrap">{isTranscribing ? "Transcribing..." : "Stop"}</span>
                        </button>
                    </div>
                </div>
            )}

            {/* Transcription Status */}
            {isTranscribing && !isRecording && (
                <div className="mb-3 flex items-center gap-2 bg-blue-50 border border-blue-200 rounded-lg md:rounded-xl px-3 md:px-4 py-2">
                    <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse shrink-0" />
                    <span className="text-xs md:text-sm text-blue-700 truncate">Transcribing audio...</span>
                </div>
            )}

            {/* Audio Error */}
            {audioError && (
                <div className="mb-3 px-3 md:px-4 py-2 bg-amber-50 border border-amber-200 rounded-lg md:rounded-xl">
                    <p className="text-xs md:text-sm text-amber-700 break-words">{audioError}</p>
                </div>
            )}

            {/* Main Input Container */}
            <div className="relative group">
                <div className="flex items-end gap-2">
                    {/* File Upload Button */}
                    {allowFileUpload && (
                        <>
                            <input
                                ref={fileInputRef}
                                type="file"
                                accept={allowedFileTypes.length > 0 ? allowedFileTypes.map(t => `.${t}`).join(',') : undefined}
                                onChange={handleFileChange}
                                className="hidden"
                            />
                            <button
                                onClick={handleFileClick}
                                disabled={isDisabled}
                                className="p-2 md:p-2.5 rounded-xl transition-all touch-manipulation shrink-0 bg-gray-100 hover:bg-gray-200 text-gray-500 hover:text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed mb-0.5"
                                title="Upload file"
                            >
                                <Plus className="w-4 h-4 md:w-5 md:h-5" />
                            </button>
                        </>
                    )}
                    
                    {/* Textarea Container */}
                    <div className="flex-1 relative flex items-center">
                        <textarea
                            ref={inputRef}
                            value={input}
                            onChange={handleInputChange}
                            onKeyDown={handleKeyDown}
                            placeholder={
                                isUploading
                                    ? "Processing documents..."
                                    : selectedAgentMetadata?.inputPlaceholder || "Ask anything... (Shift+Enter for new line)"
                            }
                            className="w-full bg-gray-50 border border-gray-200 rounded-xl md:rounded-2xl py-3 md:py-3.5 pl-4 md:pl-5 pr-24 md:pr-32 text-sm md:text-base outline-none transition-all focus:bg-white focus:ring-2 focus:ring-purple-500/20 focus:border-purple-400 focus:shadow-lg focus:shadow-purple-500/5 disabled:opacity-50 disabled:cursor-not-allowed resize-none leading-relaxed [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]"
                            disabled={isDisabled}
                            rows={1}
                            style={{
                                minHeight: "52px",
                                maxHeight: "200px",
                                overflowY: "auto",
                            }}
                        />
                        
                        {/* Action Buttons - Positioned inside textarea area */}
                        <div className="absolute right-2 md:right-3 top-1/2 -translate-y-1/2 flex items-center gap-1.5 md:gap-x-2">
                            {/* Microphone Button */}
                            <button
                                onClick={isRecording ? stopRecording : startRecording}
                                disabled={isDisabled}
                                className={`p-1.5 md:p-2 rounded-lg md:rounded-xl transition-all touch-manipulation shrink-0 ${
                                    isRecording
                                        ? "bg-red-100 hover:bg-red-200 text-red-600 shadow-sm"
                                        : "hover:bg-gray-200 text-gray-400 hover:text-gray-600"
                                } disabled:opacity-50 disabled:cursor-not-allowed`}
                                title={isRecording ? "Stop recording" : "Start voice input"}
                                aria-label={isRecording ? "Stop recording" : "Start voice input"}
                            >
                                {isRecording ? (
                                    <MicOff className="w-4 h-4 md:w-5 md:h-5" />
                                ) : (
                                    <Mic className="w-4 h-4 md:w-5 md:h-5" />
                                )}
                            </button>
                            
                            {/* Send Button */}
                            <button
                                onClick={() => {
                                    onSend();
                                    if (inputRef.current) {
                                        inputRef.current.style.height = '52px';
                                    }
                                }}
                                disabled={!input.trim() || isQuerying || isDisabled}
                                className="w-8 h-8 md:w-9 md:h-9 bg-gradient-to-br from-purple-600 to-purple-700 hover:from-purple-700 hover:to-purple-800 disabled:from-gray-300 disabled:to-gray-300 disabled:cursor-not-allowed text-white rounded-xl flex items-center justify-center transition-all touch-manipulation shrink-0 shadow-sm hover:shadow-md disabled:shadow-none"
                                aria-label="Send message"
                            >
                                {isQuerying ? (
                                    <Loader2 className="w-4 h-4 md:w-5 md:h-5 animate-spin" />
                                ) : (
                                    <ArrowUpRight className="w-4 h-4 md:w-5 md:h-5" />
                                )}
                            </button>
                        </div>
                    </div>
                </div>
            </div>
            
            {/* Footer Info */}
            <div className="flex items-center justify-center gap-3 mt-2 md:mt-2.5">
                {stats && (
                    <span className="text-[10px] md:text-xs text-gray-400 bg-gray-50 border border-gray-100 px-2 py-0.5 rounded-full">
                        {stats.total_chunks || 0} chunks indexed
                    </span>
                )}
                <p className="text-[10px] md:text-xs text-gray-400 font-medium">
                    <span className="hidden sm:inline">Smart chat auto-detects when to search your knowledge base • </span>
                    <kbd className="px-1.5 py-0.5 bg-gray-100 rounded text-[9px] md:text-[10px] text-gray-500 font-mono">Enter</kbd>
                    <span className="text-gray-300 mx-1">to send</span>
                    <kbd className="px-1.5 py-0.5 bg-gray-100 rounded text-[9px] md:text-[10px] text-gray-500 font-mono">Shift+Enter</kbd>
                    <span className="text-gray-300 mx-1">for new line</span>
                </p>
            </div>
        </div>
    );
};
