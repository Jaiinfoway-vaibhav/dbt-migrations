import { FC, RefObject, useRef } from "react";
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
        }
    };

    // Smart chat can work even without sources (for general chat)
    // Allow input even if not connected - WebSocket will connect in background
    const isDisabled = isUploading || readOnly; // Removed !isConnected check - allow typing even if WebSocket not connected yet
    
    // Debug logging
    console.log(`[MessageInput] isDisabled=${isDisabled}, isUploading=${isUploading}, readOnly=${readOnly}, isConnected=${isConnected}`);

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

            <div className="relative group flex items-center">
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
                                className="p-1.5 md:p-2 rounded-lg md:rounded-xl transition-colors touch-manipulation shrink-0 hover:bg-gray-200 text-gray-500 hover:text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
                                title="Upload file"
                            >
                                <Plus className="w-3.5 h-3.5 md:w-4 md:h-4" />
                            </button>
                        </>
                    )}
                <textarea
                    ref={inputRef}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder={
                        isUploading
                            ? "Processing documents..."
                            : selectedAgentMetadata?.inputPlaceholder || "Ask anything..."
                    }
                    className="w-full bg-[#f8fafc] border border-gray-200 rounded-lg min-[375px]:rounded-xl md:rounded-2xl py-2 min-[375px]:py-2.5 md:py-3 pl-2.5 min-[375px]:pl-3 md:pl-4 pr-20 min-[375px]:pr-24 sm:pr-24 md:pr-32 text-xs min-[375px]:text-sm outline-none transition-all focus:bg-white focus:ring-2 md:focus:ring-4 focus:ring-purple-500/10 focus:border-purple-300 disabled:opacity-50 disabled:cursor-not-allowed resize-none"
                    disabled={isDisabled}
                    rows={1}
                    style={{
                        minHeight: "40px",
                        maxHeight: "200px",
                    }}
                />
                <div className="absolute right-1 min-[375px]:right-1.5 sm:right-2 md:right-3 top-1/2 -translate-y-1/2 flex items-center gap-0.5 min-[375px]:gap-1 sm:gap-1.5 md:gap-3">
                
                    {/* Microphone Button */}
                    <button
                        onClick={isRecording ? stopRecording : startRecording}
                        disabled={isDisabled}
                        className={`p-0.5 min-[375px]:p-1 sm:p-1.5 md:p-2 rounded-md min-[375px]:rounded-lg md:rounded-xl transition-colors touch-manipulation shrink-0 ${isRecording
                            ? "bg-red-100 hover:bg-red-200 text-red-600"
                            : "hover:bg-gray-200 text-gray-500 hover:text-gray-700"
                            } disabled:opacity-50 disabled:cursor-not-allowed`}
                        title={isRecording ? "Stop recording" : "Start voice input"}
                        aria-label={isRecording ? "Stop recording" : "Start voice input"}
                    >
                        {isRecording ? <MicOff className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 sm:w-3.5 sm:h-3.5 md:w-4 md:h-4" /> : <Mic className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 sm:w-3.5 sm:h-3.5 md:w-4 md:h-4" />}
                    </button>
                    {stats && (
                        <span className="hidden min-[400px]:inline text-[8px] min-[375px]:text-[9px] sm:text-[10px] md:text-[11px] text-gray-400 bg-white border border-gray-100 px-1 min-[375px]:px-1.5 md:px-2 py-0.5 rounded-full shadow-sm whitespace-nowrap">
                            {stats.total_chunks || 0} chunks
                        </span>
                    )}
                    <button
                        onClick={onSend}
                        disabled={!input.trim() || isQuerying || isDisabled}
                        className="w-5 h-5 min-[375px]:w-6 min-[375px]:h-6 sm:w-7 sm:h-7 md:w-8 md:h-8 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white rounded-full flex items-center justify-center transition-colors touch-manipulation shrink-0"
                        aria-label="Send message"
                    >
                        {isQuerying ? <Loader2 size={10} className="min-[375px]:w-3 min-[375px]:h-3 sm:w-3.5 sm:h-3.5 md:w-4 md:h-4 animate-spin" /> : <ArrowUpRight size={12} className="min-[375px]:w-3.5 min-[375px]:h-3.5 sm:w-4 sm:h-4 md:w-[18px] md:h-[18px]" />}
                    </button>
                </div>
            </div>
            <p className="text-[9px] min-[375px]:text-[10px] md:text-[11px] text-gray-400 text-center mt-1 min-[375px]:mt-1.5 md:mt-2 font-medium px-1.5 min-[375px]:px-2 line-clamp-1">
                Smart chat auto-detects when to search your knowledge base
            </p>
        </div>
    );
};
