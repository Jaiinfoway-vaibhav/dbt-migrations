import { FC, useState, useEffect, useRef } from "react";
import * as Icons from "lucide-react";
import {
    ChevronDown,
    PanelLeftClose,
    PanelLeft,
    FileText,
    Plus,
    Trash2,
    Loader2,
    CheckCircle,
    AlertCircle,
    Database,
    X,
    BookOpen,
    Upload,
    AlertTriangle,
    ServerCrash,
    Bot,
    MessageSquare,
    Clock
} from "lucide-react";
import AgentListPanel from "./AgentListPanel";
import EditAgentModal from "./EditAgentModal";
import AgentBuilderExplorer, { SelectedTool, SelectedSubagent } from "./AgentBuilderExplorer";
import { WEBSOCKET_HTTP_URL } from "@/lib/config/api-urls";
import AgentBuilderChat from "./AgentBuilderChat";

interface UploadProgress {
    filename: string;
    progress: number;
    status: "uploading" | "processing" | "done" | "error";
    error?: string;
    chunks?: number;
}

interface RAGStats {
    total_chunks: number;
    status: string;
}

interface Source {
    id: string;
    title: string;
    chunks?: number;
    status?: string;
}

type SidebarMode = "sources" | "create-agent" | "agents" | "conversations";

interface Conversation {
    id: string;
    title: string | null;
    created_at: string;
    updated_at: string;
    messages?: Array<{ id: string; role: string; content: string; created_at: string }>;
}

interface SidebarProps {
    isCollapsed: boolean;
    onToggle: () => void;
    sources: Source[];
    isUploading?: boolean;
    onAddSource?: () => void;
    uploadProgress?: UploadProgress[];
    onDeleteSource?: (id: string) => void;
    onClearAll?: () => void;
    onClearKnowledgeBase?: () => Promise<void>;
    stats?: RAGStats | null;
    mode?: SidebarMode;
    onModeChange?: (mode: SidebarMode) => void;
    userId?: string;
    onAgentCreated?: (agentId: string) => void;
    onAgentSelect?: (agentId: string) => void;
    // Agent builder props
    selectedTools?: SelectedTool[];
    onToolsChange?: (tools: SelectedTool[]) => void;
    selectedTool?: SelectedTool | null;
    onToolSelect?: (tool: SelectedTool | null) => void;
    suggestedTools?: SelectedTool[];
    chatMessages?: Array<{
        id: string;
        role: "user" | "assistant";
        content: string;
        timestamp: string; // ISO string format for Redux serialization
        suggestedTools?: SelectedTool[];
    }>;
    onSendChatMessage?: (message: string) => void;
    isProcessingChat?: boolean;
    selectedSubagents?: SelectedSubagent[];
    onSubagentsChange?: (subagents: SelectedSubagent[]) => void;
    onConversationSelect?: (conversationId: string) => void;
    onNewChat?: () => void;
    refreshTrigger?: number;
}

const Sidebar: FC<SidebarProps> = ({
    isCollapsed,
    onToggle,
    sources,
    isUploading,
    onAddSource,
    uploadProgress = [],
    onDeleteSource,
    onClearAll,
    onClearKnowledgeBase,
    stats,
    mode = "sources",
    onModeChange,
    userId,
    onAgentSelect,
    selectedTools = [],
    onToolsChange,
    selectedTool,
    onToolSelect,
    suggestedTools = [],
    chatMessages = [],
    onSendChatMessage,
    isProcessingChat = false,
    selectedSubagents = [],
    onSubagentsChange,
    onConversationSelect,
    onNewChat,
    refreshTrigger = 0,
}) => {
    const [showClearKBConfirm, setShowClearKBConfirm] = useState(false);
    const [isClearingKB, setIsClearingKB] = useState(false);
    const [showModeDropdown, setShowModeDropdown] = useState(false);
    const [isLoadingConversations, setIsLoadingConversations] = useState(false);
    const [conversations, setConversations] = useState<Conversation[]>([]);
    const [editingAgentId, setEditingAgentId] = useState<string | null>(null);
    const dropdownRef = useRef<HTMLDivElement>(null);

    // Close dropdown when clicking outside
    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
                setShowModeDropdown(false);
            }
        };

        if (showModeDropdown) {
            document.addEventListener("mousedown", handleClickOutside);
            return () => document.removeEventListener("mousedown", handleClickOutside);
        }
    }, [showModeDropdown]);

    // Fetch conversations when in conversations mode
    useEffect(() => {
        const fetchConversations = async () => {
            if (mode !== "conversations" || !userId) return;

            setIsLoadingConversations(true);
            try {
                const response = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/`, {
                    headers: { "X-User-Id": userId }
                });

                if (response.ok) {
                    const data = await response.json();
                    const sessionList = data.sessions || (Array.isArray(data) ? data : []);
                    console.log(`[Sidebar] Loaded ${sessionList.length} conversations`);

                    // Sort by updated_at descending (most recent first)
                    const sorted = sessionList.map((s: any) => ({
                        ...s,
                        id: s.session_id || s.id,
                        // Ensure we have messages array if expected, or handle missing messages
                        messages: s.messages || [],
                    })).sort((a: any, b: any) => {
                        const aTime = new Date(a.updated_at || a.created_at).getTime();
                        const bTime = new Date(b.updated_at || b.created_at).getTime();
                        return bTime - aTime;
                    });
                    setConversations(sorted);
                } else {
                    console.error(`[Sidebar] Failed to load conversations: ${response.status}`);
                }
            } catch (error) {
                console.error("[Sidebar] Error loading conversations:", error);
            } finally {
                setIsLoadingConversations(false);
            }
        };

        fetchConversations();
    }, [mode, userId, refreshTrigger]);

    const handleClearKnowledgeBase = async () => {
        if (!onClearKnowledgeBase) return;
        setIsClearingKB(true);
        try {
            await onClearKnowledgeBase();
            setShowClearKBConfirm(false);
        } catch (error) {
            console.error("Failed to clear knowledge base:", error);
        } finally {
            setIsClearingKB(false);
        }
    };
    if (isCollapsed) {
        return (
            <div className="w-12 bg-white border border-gray-200 rounded-2xl flex flex-col items-center py-4 gap-4 transition-all duration-300 shadow-sm">
                <button onClick={onToggle} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg">
                    <PanelLeft size={20} />
                </button>
                {mode === "sources" && (
                    <button onClick={onAddSource} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg">
                        <Plus size={20} />
                    </button>
                )}
                {(mode === "create-agent" || mode === "agents") && (
                    <div className="p-2">
                        <Bot size={20} className={mode === "create-agent" ? "text-indigo-500" : "text-blue-500"} />
                    </div>
                )}
                {stats && stats.total_chunks > 0 && (
                    <div className="flex flex-col items-center gap-1">
                        <Database size={16} className="text-purple-500" />
                        <span className="text-[10px] text-gray-400">{stats.total_chunks}</span>
                    </div>
                )}
            </div>
        );
    }

    return (
        <div className="w-full h-full bg-white border border-gray-200 rounded-xl md:rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
            {/* Header */}
            <div className="flex items-center justify-between p-3 md:p-4 border-b border-gray-100 shrink-0 gap-2">
                <div className="flex items-center gap-2 flex-1 min-w-0">
                    {/* Mobile close button - only visible on mobile */}
                    <button
                        onClick={() => {
                            // Switch back to sources mode instead of just closing
                            if (mode && mode !== "sources" && onModeChange) {
                                onModeChange("sources");
                            } else {
                                onToggle();
                            }
                        }}
                        className="md:hidden p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                        aria-label="Close sidebar"
                    >
                        <X size={18} />
                    </button>
                    {/* Mode Selector Dropdown */}
                    <div className="relative flex-1" ref={dropdownRef}>
                        <button
                            onClick={() => setShowModeDropdown(!showModeDropdown)}
                            className="flex items-center gap-2 px-3 py-1.5 rounded-lg hover:bg-gray-50 transition-colors group w-full"
                        >
                            {mode === "sources" ? (
                                <>
                                    <BookOpen size={16} className="text-purple-600 shrink-0" />
                                    <span className="font-semibold text-gray-700 truncate text-sm">Sources</span>
                                </>
                            ) : mode === "create-agent" ? (
                                <>
                                    <Bot size={16} className="text-indigo-600 shrink-0" />
                                    <span className="font-semibold text-gray-700 truncate text-sm">Create Agent</span>
                                </>
                            ) : mode === "conversations" ? (
                                <>
                                    <MessageSquare size={16} className="text-green-600 shrink-0" />
                                    <span className="font-semibold text-gray-700 truncate text-sm">Chats</span>
                                </>
                            ) : (
                                <>
                                    <Bot size={16} className="text-blue-600 shrink-0" />
                                    <span className="font-semibold text-gray-700 truncate text-sm">Agents</span>
                                </>
                            )}
                            <ChevronDown
                                size={14}
                                className={`text-gray-400 ml-auto shrink-0 transition-transform ${showModeDropdown ? 'rotate-180' : ''}`}
                            />
                        </button>

                        {/* Dropdown Menu */}
                        {showModeDropdown && (
                            <div className="absolute top-full left-0 right-0 mt-1 bg-white border border-gray-200 rounded-xl shadow-lg z-[100] overflow-hidden">
                                <button
                                    onClick={() => {
                                        onModeChange?.("sources");
                                        setShowModeDropdown(false);
                                    }}
                                    className={`w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 text-left hover:bg-gray-50 transition-colors touch-manipulation ${mode === "sources" ? "bg-purple-50" : ""
                                        }`}
                                >
                                    <div className={`p-1 md:p-1.5 rounded-lg shrink-0 ${mode === "sources" ? "bg-purple-100" : "bg-gray-100"}`}>
                                        <BookOpen size={14} className={`md:w-4 md:h-4 ${mode === "sources" ? "text-purple-600" : "text-gray-600"}`} />
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="font-medium text-xs md:text-sm text-gray-900 truncate">Sources</div>
                                        <div className="text-[10px] md:text-xs text-gray-500 line-clamp-1">Upload and manage documents</div>
                                    </div>
                                    {mode === "sources" && (
                                        <CheckCircle size={14} className="md:w-4 md:h-4 text-purple-600 shrink-0" />
                                    )}
                                </button>
                                <button
                                    onClick={() => {
                                        console.log("on mode change Creating agent", onModeChange);
                                        onModeChange?.("create-agent");
                                        setShowModeDropdown(false);
                                    }}
                                    className={`w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 text-left hover:bg-gray-50 transition-colors border-t border-gray-100 touch-manipulation ${mode === "create-agent" ? "bg-indigo-50" : ""
                                        }`}
                                >
                                    <div className={`p-1 md:p-1.5 rounded-lg shrink-0 ${mode === "create-agent" ? "bg-indigo-100" : "bg-gray-100"}`}>
                                        <Bot size={14} className={`md:w-4 md:h-4 ${mode === "create-agent" ? "text-indigo-600" : "text-gray-600"}`} />
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="font-medium text-xs md:text-sm text-gray-900 truncate">Create Agent</div>
                                        <div className="text-[10px] md:text-xs text-gray-500 line-clamp-1">Build custom AI agents</div>
                                    </div>
                                    {mode === "create-agent" && (
                                        <CheckCircle size={14} className="md:w-4 md:h-4 text-indigo-600 shrink-0" />
                                    )}
                                </button>
                                <button
                                    onClick={() => {
                                        onModeChange?.("agents");
                                        setShowModeDropdown(false);
                                    }}
                                    className={`w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 text-left hover:bg-gray-50 transition-colors border-t border-gray-100 touch-manipulation ${mode === "agents" ? "bg-blue-50" : ""
                                        }`}
                                >
                                    <div className={`p-1 md:p-1.5 rounded-lg shrink-0 ${mode === "agents" ? "bg-blue-100" : "bg-gray-100"}`}>
                                        <Bot size={14} className={`md:w-4 md:h-4 ${mode === "agents" ? "text-blue-600" : "text-gray-600"}`} />
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="font-medium text-xs md:text-sm text-gray-900 truncate">My Agents</div>
                                        <div className="text-[10px] md:text-xs text-gray-500 line-clamp-1">View and execute your agents</div>
                                    </div>
                                    {mode === "agents" && (
                                        <CheckCircle size={14} className="md:w-4 md:h-4 text-blue-600 shrink-0" />
                                    )}
                                </button>
                                <button
                                    onClick={() => {
                                        onModeChange?.("conversations");
                                        setShowModeDropdown(false);
                                    }}
                                    className={`w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 text-left hover:bg-gray-50 transition-colors border-t border-gray-100 touch-manipulation ${mode === "conversations" ? "bg-green-50" : ""
                                        }`}
                                >
                                    <div className={`p-1 md:p-1.5 rounded-lg shrink-0 ${mode === "conversations" ? "bg-green-100" : "bg-gray-100"}`}>
                                        <MessageSquare size={14} className={`md:w-4 md:h-4 ${mode === "conversations" ? "text-green-600" : "text-gray-600"}`} />
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="font-medium text-xs md:text-sm text-gray-900 truncate">All Chats</div>
                                        <div className="text-[10px] md:text-xs text-gray-500 line-clamp-1">View all saved conversations</div>
                                    </div>
                                    {mode === "conversations" && (
                                        <CheckCircle size={14} className="md:w-4 md:h-4 text-green-600 shrink-0" />
                                    )}
                                </button>
                            </div>
                        )}
                    </div>

                    {mode === "sources" && stats && (
                        <span className="text-xs text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full flex items-center gap-1 shrink-0">
                            <Database size={12} />
                            {stats.total_chunks}
                        </span>
                    )}

                    {mode === "conversations" && (
                        <button
                            onClick={onNewChat}
                            className="p-1.5 text-green-600 bg-green-50 hover:bg-green-100 rounded-lg transition-colors shrink-0"
                            title="New Chat"
                        >
                            <Plus size={18} />
                        </button>
                    )}
                </div>
                <button onClick={onToggle} className="hidden md:flex p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0 ml-2">
                    <PanelLeftClose size={18} />
                </button>
            </div>

            <div className="flex-1 flex flex-col min-h-0">
                {/* Render content based on mode */}
                {mode === "create-agent" ? (
                    <div className="flex-1 flex overflow-hidden">
                        {/* Explorer - 35% width */}
                        <div className="w-[35%] border-r border-gray-200 flex flex-col overflow-hidden">
                            <AgentBuilderExplorer
                                selectedTools={selectedTools}
                                onToolsChange={onToolsChange || (() => { })}
                                selectedTool={selectedTool}
                                onToolSelect={onToolSelect}
                                suggestedTools={suggestedTools}
                                selectedSubagents={selectedSubagents}
                                onSubagentsChange={onSubagentsChange}
                            />
                        </div>
                        {/* Chat - 65% width */}
                        <div className="flex-1 flex flex-col overflow-hidden">
                            <AgentBuilderChat
                                messages={chatMessages}
                                onSendMessage={onSendChatMessage || (() => { })}
                                isProcessing={isProcessingChat}
                                onToolSuggestion={onToolsChange}
                            />
                        </div>
                    </div>
                ) : mode === "agents" ? (
                    <>
                        <AgentListPanel
                            onAgentSelect={(agentId) => {
                                console.log("Agent selected:", agentId);
                                onAgentSelect?.(agentId);
                            }}
                            onAgentExecute={(agentId, result) => {
                                console.log("Agent executed:", agentId, result);
                            }}
                            onAgentEdit={(agentId) => {
                                setEditingAgentId(agentId);
                            }}
                        />
                        {editingAgentId && (
                            <EditAgentModal
                                agentId={editingAgentId}
                                isOpen={!!editingAgentId}
                                onClose={() => setEditingAgentId(null)}
                                onSuccess={() => {
                                    setEditingAgentId(null);
                                }}
                            />
                        )}
                    </>
                ) : mode === "conversations" ? (
                    <div className="flex-1 overflow-y-auto p-3 md:p-4">
                        {isLoadingConversations ? (
                            <div className="flex items-center justify-center py-8">
                                <Loader2 className="w-6 h-6 text-gray-400 animate-spin" />
                            </div>
                        ) : conversations.length === 0 ? (
                            <div className="flex flex-col items-center justify-center py-8 text-center">
                                <MessageSquare className="w-12 h-12 text-gray-300 mb-3" />
                                <p className="text-sm font-medium text-gray-600 mb-1">No conversations yet</p>
                                <p className="text-xs text-gray-400">Start a new chat to see it here</p>
                            </div>
                        ) : (
                            <div className="space-y-1">
                                {conversations.map((conv: Conversation) => {
                                    const lastMessage = conv.messages && conv.messages.length > 0
                                        ? conv.messages[conv.messages.length - 1]
                                        : null;
                                    const messagePreview = lastMessage
                                        ? (lastMessage.content.length > 50
                                            ? lastMessage.content.substring(0, 50) + "..."
                                            : lastMessage.content)
                                        : "No messages yet";
                                    const updatedTime = new Date(conv.updated_at || conv.created_at);
                                    const timeAgo = updatedTime.toLocaleDateString() === new Date().toLocaleDateString()
                                        ? updatedTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                                        : updatedTime.toLocaleDateString([], { month: 'short', day: 'numeric' });

                                    return (
                                        <button
                                            key={conv.id}
                                            onClick={() => {
                                                onConversationSelect?.(conv.id);
                                                // Keep in conversations mode to show the selected conversation
                                            }}
                                            className="w-full flex items-start gap-3 p-3 rounded-lg hover:bg-gray-50 transition-colors text-left group border border-transparent hover:border-gray-200"
                                        >
                                            <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-green-400 to-green-600 flex items-center justify-center shrink-0">
                                                <MessageSquare className="w-5 h-5 text-white" />
                                            </div>
                                            <div className="flex-1 min-w-0">
                                                <div className="flex items-center justify-between gap-2 mb-1">
                                                    <p className="text-sm font-medium text-gray-900 truncate">
                                                        {conv.title || "Untitled Chat"}
                                                    </p>
                                                    <div className="flex items-center gap-1 text-xs text-gray-400 shrink-0">
                                                        <Clock size={12} />
                                                        <span>{timeAgo}</span>
                                                    </div>
                                                </div>
                                                <p className="text-xs text-gray-500 truncate line-clamp-1">
                                                    {messagePreview}
                                                </p>
                                                {conv.messages && conv.messages.length > 0 && (
                                                    <p className="text-[10px] text-gray-400 mt-1">
                                                        {conv.messages.length} message{conv.messages.length !== 1 ? 's' : ''}
                                                    </p>
                                                )}
                                            </div>
                                        </button>
                                    );
                                })}
                            </div>
                        )}
                    </div>
                ) : sources.length === 0 && !isUploading && uploadProgress.length === 0 ? (
                    // Empty state with welcome message
                    <div className="flex-1 flex flex-col items-center justify-center p-6 text-center space-y-4">
                        <div className="w-14 h-14 bg-gradient-to-br from-purple-500 to-purple-600 rounded-2xl flex items-center justify-center shadow-lg shadow-purple-500/20">
                            <BookOpen size={28} className="text-white" />
                        </div>
                        <div className="space-y-2">
                            <h3 className="text-lg font-semibold text-gray-900">Query Your Knowledge Base</h3>
                            <p className="text-xs text-gray-500 leading-relaxed px-2">
                                Upload documents and ask questions. I&apos;ll find relevant information and provide AI-powered answers.
                            </p>
                        </div>
                        <button
                            onClick={onAddSource}
                            className="flex items-center justify-center gap-2 bg-purple-600 hover:bg-purple-700 text-white rounded-full py-2.5 px-6 text-sm font-medium transition-all shadow-lg shadow-purple-500/20"
                        >
                            <Upload size={16} />
                            <span>Upload a source</span>
                        </button>
                        <p className="text-[10px] text-gray-400 leading-relaxed px-4">
                            Supports PDF, DOCX, TXT, Markdown, HTML, JSON, CSV
                        </p>
                    </div>
                ) : (
                    <div className="p-4 flex flex-col gap-4 overflow-y-auto min-h-0">
                        {/* Add sources button */}
                        <button
                            onClick={onAddSource}
                            className="flex items-center justify-center gap-2 bg-purple-600 hover:bg-purple-700 text-white rounded-full py-2.5 px-4 text-sm font-medium transition-all shadow-sm shrink-0"
                        >
                            <Plus size={18} />
                            <span>Add sources</span>
                        </button>

                        {/* Upload Progress */}
                        {uploadProgress.length > 0 && (
                            <div className="space-y-2">
                                {uploadProgress.map((progress, i) => (
                                    <div key={i} className="bg-gray-50 rounded-xl p-3 border border-gray-100">
                                        <div className="flex items-center gap-3">
                                            {progress.status === "uploading" && (
                                                <div className="w-8 h-8 rounded-lg bg-blue-100 flex items-center justify-center">
                                                    <Loader2 className="w-4 h-4 text-blue-600 animate-spin" />
                                                </div>
                                            )}
                                            {progress.status === "processing" && (
                                                <div className="w-8 h-8 rounded-lg bg-purple-100 flex items-center justify-center">
                                                    <Loader2 className="w-4 h-4 text-purple-600 animate-spin" />
                                                </div>
                                            )}
                                            {progress.status === "done" && (
                                                <div className="w-8 h-8 rounded-lg bg-green-100 flex items-center justify-center">
                                                    <CheckCircle className="w-4 h-4 text-green-600" />
                                                </div>
                                            )}
                                            {progress.status === "error" && (
                                                <div className="w-8 h-8 rounded-lg bg-red-100 flex items-center justify-center">
                                                    <AlertCircle className="w-4 h-4 text-red-600" />
                                                </div>
                                            )}
                                            <div className="flex-1 min-w-0">
                                                <p className="text-sm font-medium text-gray-900 truncate">
                                                    {progress.filename}
                                                </p>
                                                <p className="text-xs text-gray-500">
                                                    {progress.status === "uploading" && "Uploading..."}
                                                    {progress.status === "processing" && "Processing & indexing..."}
                                                    {progress.status === "done" && `${progress.chunks} chunks indexed`}
                                                    {progress.status === "error" && "Failed"}
                                                </p>
                                            </div>
                                        </div>
                                        {(progress.status === "uploading" || progress.status === "processing") && (
                                            <div className="mt-2">
                                                <div className="w-full bg-gray-200 rounded-full h-1.5 overflow-hidden">
                                                    <div
                                                        className={`h-full rounded-full transition-all duration-500 ${progress.status === "uploading"
                                                            ? "bg-blue-500 w-1/3"
                                                            : "bg-purple-500 w-2/3 animate-pulse"
                                                            }`}
                                                    />
                                                </div>
                                            </div>
                                        )}
                                        {progress.status === "error" && progress.error && (
                                            <p className="text-xs text-red-600 mt-2 bg-red-50 p-2 rounded-lg">
                                                {progress.error}
                                            </p>
                                        )}
                                    </div>
                                ))}
                            </div>
                        )}

                        {/* Deep Research Tip - only show when not uploading */}
                        {!isUploading && sources.length > 0 && (
                            <div className="bg-[#f0f9ff] border border-[#e0f2fe] p-3 rounded-xl flex gap-3 items-start cursor-pointer hover:bg-[#e0f2fe] transition-colors group shrink-0">
                                <div className="p-1.5 bg-white rounded-lg shadow-sm border border-blue-50 shrink-0">
                                    <Icons.Search size={16} className="text-blue-500" />
                                </div>
                                <p className="text-xs text-blue-900 leading-normal font-medium line-clamp-2">
                                    Try <span className="font-semibold text-blue-600">Deep Research</span> for an in-depth report and new sources!
                                </p>
                            </div>
                        )}

                        {/* Search box section - only show when not uploading and has sources */}
                        {!isUploading && sources.length > 0 && (
                            <div className="space-y-3">
                                <div className="relative group shrink-0">
                                    <Icons.Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 group-focus-within:text-purple-500 transition-colors" />
                                    <input
                                        type="text"
                                        placeholder="Search your sources..."
                                        className="w-full bg-[#f8fafc] border border-gray-100 focus:border-purple-200 hover:border-gray-200 focus:bg-white focus:ring-4 focus:ring-purple-500/5 rounded-xl py-2.5 pl-10 pr-8 text-sm outline-none transition-all"
                                    />
                                </div>
                            </div>
                        )}

                        {/* Sources List */}
                        {sources.length > 0 && !isUploading && (
                            <div className="mt-2 space-y-1 min-h-0">
                                <div className="flex items-center justify-between py-2 px-1 text-xs font-semibold text-gray-500 shrink-0">
                                    <span className="truncate mr-2 text-[11px] uppercase tracking-wider">
                                        {sources.length} source{sources.length !== 1 ? 's' : ''}
                                    </span>
                                </div>

                                {sources.map((source) => (
                                    <div
                                        key={source.id}
                                        className="flex items-center gap-3 p-2 group cursor-pointer hover:bg-gray-50 rounded-lg transition-colors shrink-0"
                                    >
                                        <div className="p-1.5 bg-rose-50 rounded text-rose-500 shrink-0 border border-rose-100">
                                            <FileText size={14} />
                                        </div>
                                        <div className="flex-1 min-w-0">
                                            <span className="text-xs font-medium text-gray-600 block truncate">
                                                {source.title}
                                            </span>
                                            {source.chunks && (
                                                <span className="text-[10px] text-gray-400">
                                                    {source.chunks} chunks
                                                </span>
                                            )}
                                        </div>
                                        <button
                                            onClick={(e) => {
                                                e.stopPropagation();
                                                onDeleteSource?.(source.id);
                                            }}
                                            className="opacity-0 group-hover:opacity-100 p-1.5 hover:bg-red-50 hover:text-red-500 rounded transition-all text-gray-400"
                                        >
                                            <X size={14} />
                                        </button>
                                    </div>
                                ))}
                            </div>
                        )}

                        {/* Loading placeholder during upload */}
                        {isUploading && (
                            <div className="flex items-center gap-3 p-2 bg-gray-50 rounded-lg transition-colors shrink-0">
                                <div className="p-2 bg-purple-50 rounded text-purple-600 shrink-0">
                                    <FileText size={16} />
                                </div>
                                <span className="text-xs font-medium text-gray-700 flex-1 truncate">Processing...</span>
                                <div className="relative w-4 h-4 shrink-0">
                                    <div className="absolute inset-0 border-2 border-purple-100 rounded-full"></div>
                                    <div className="absolute inset-0 border-2 border-purple-500 rounded-full border-t-transparent animate-spin"></div>
                                </div>
                            </div>
                        )}
                    </div>
                )}
            </div>

            {/* Footer with Clear buttons - only show in sources mode */}
            {mode === "sources" && (sources.length > 0 || (stats && stats.total_chunks > 0)) && (
                <div className="p-4 border-t border-gray-100 space-y-2">
                    {sources.length > 0 && (
                        <button
                            onClick={onClearAll}
                            className="w-full flex items-center justify-center gap-2 px-4 py-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors text-sm font-medium"
                        >
                            <Trash2 className="w-4 h-4" />
                            Clear Session Sources
                        </button>
                    )}
                    {stats && stats.total_chunks > 0 && (
                        <button
                            onClick={() => setShowClearKBConfirm(true)}
                            className="w-full flex items-center justify-center gap-2 px-4 py-2 text-orange-600 hover:bg-orange-50 rounded-lg transition-colors text-sm font-medium border border-orange-200"
                        >
                            <ServerCrash className="w-4 h-4" />
                            Clear Entire Knowledge Base
                        </button>
                    )}
                </div>
            )}

            {/* Clear Knowledge Base Confirmation Modal */}
            {showClearKBConfirm && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
                    <div className="bg-white rounded-2xl p-6 max-w-md mx-4 shadow-xl">
                        <div className="flex items-center gap-3 mb-4">
                            <div className="w-12 h-12 bg-red-100 rounded-full flex items-center justify-center">
                                <AlertTriangle className="w-6 h-6 text-red-600" />
                            </div>
                            <div>
                                <h3 className="text-lg font-semibold text-gray-900">Clear Entire Knowledge Base?</h3>
                                <p className="text-sm text-gray-500">This action cannot be undone</p>
                            </div>
                        </div>

                        <div className="bg-red-50 border border-red-200 rounded-xl p-4 mb-6">
                            <p className="text-sm text-red-800 leading-relaxed">
                                This will permanently delete <strong>all documents and embeddings</strong> from ChromaDB
                                (both Docker and local instances). All {stats?.total_chunks || 0} chunks will be removed.
                            </p>
                        </div>

                        <div className="flex gap-3">
                            <button
                                onClick={() => setShowClearKBConfirm(false)}
                                disabled={isClearingKB}
                                className="flex-1 px-4 py-2.5 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl font-medium transition-colors disabled:opacity-50"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={handleClearKnowledgeBase}
                                disabled={isClearingKB}
                                className="flex-1 px-4 py-2.5 text-white bg-red-600 hover:bg-red-700 rounded-xl font-medium transition-colors flex items-center justify-center gap-2 disabled:opacity-50"
                            >
                                {isClearingKB ? (
                                    <>
                                        <Loader2 className="w-4 h-4 animate-spin" />
                                        Clearing...
                                    </>
                                ) : (
                                    <>
                                        <Trash2 className="w-4 h-4" />
                                        Clear Everything
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default Sidebar;
