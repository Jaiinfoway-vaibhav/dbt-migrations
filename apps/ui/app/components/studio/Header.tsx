"use client";

import { useState, useRef, useEffect } from "react";
import { UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { Share2, Settings, Grid3X3, Plus, Plug, ChevronLeft, Menu, PanelRight, Users, Sparkles, FileText, Network, MessageSquare, History, ChevronDown, Loader2 } from "lucide-react";
import NotificationCenter from "./NotificationCenter";
import IntegrationsPanel from "./IntegrationsPanel";
import { useAppSelector, useAppDispatch } from "@/lib/store/hooks";
import { selectNotebookTitle, selectShowMobileSidebar, selectShowMobileStudio } from "@/lib/store/selectors/studioSelectors";
import { selectUserId } from "@/lib/store/selectors";
import { setMobileSidebar, setMobileStudio } from "@/lib/store/slices/studioLayoutSlice";
import { openModal } from "@/lib/store/slices/studioModalsSlice";

interface HeaderProps {
    onCreateNotebook?: () => void;
    onDocumentHistory?: () => void;
    onMindMapHistory?: () => void;
    onConversationSelect?: (conversationId: string) => void;
    // Chat session management
    onNewChat?: () => void;
    onViewChatHistory?: () => void;
    // Recording state for persistent indicator
    recordingState?: {
        isRecording: boolean;
        duration: number;
        sessionId: string | null;
        stopRecording: () => Promise<void>;
        formatDuration: (seconds: number) => string;
    };
}

const Header = ({
    onCreateNotebook,
    onDocumentHistory,
    onMindMapHistory,
    onConversationSelect,
    onNewChat,
    onViewChatHistory,
    recordingState
}: HeaderProps) => {
    const dispatch = useAppDispatch();
    
    // Redux selectors
    const title = useAppSelector(selectNotebookTitle) || "Intellibooks Studio";
    const currentSessionTitle = useAppSelector(selectNotebookTitle) || "New Chat";
    const currentUserId = useAppSelector(selectUserId);
    const showMobileSidebar = useAppSelector(selectShowMobileSidebar);
    const showMobileStudio = useAppSelector(selectShowMobileStudio);
    
    // Handlers that dispatch Redux actions
    const handleShare = () => {
        dispatch(openModal('showShareModal'));
    };
    
    const handleOpenBriefing = () => {
        dispatch(openModal('showDailyBriefing'));
    };
    
    const handleMeetings = () => {
        dispatch(openModal('showMeetingsModal'));
    };
    
    const handleMobileSidebarToggle = () => {
        dispatch(setMobileSidebar(!showMobileSidebar));
    };
    
    const handleMobileStudioToggle = () => {
        dispatch(setMobileStudio(!showMobileStudio));
    };
    
    const [showIntegrations, setShowIntegrations] = useState(false);
    const [showChatDropdown, setShowChatDropdown] = useState(false);
    const chatDropdownRef = useRef<HTMLDivElement>(null);
    const router = useRouter();

    // Close dropdown when clicking outside
    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (chatDropdownRef.current && !chatDropdownRef.current.contains(event.target as Node)) {
                setShowChatDropdown(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        return () => document.removeEventListener("mousedown", handleClickOutside);
    }, []);

    return (
        <>
            <header className="flex items-center justify-between px-2 min-[375px]:px-2.5 sm:px-3 md:px-6 py-2 min-[375px]:py-2.5 sm:py-3 bg-white/80 backdrop-blur-xl border-b border-gray-200/50 shrink-0 relative z-40 gap-1 min-[375px]:gap-1.5 sm:gap-2">
                <div className="flex items-center gap-1.5 min-[375px]:gap-2 sm:gap-2.5 md:gap-4 flex-1 min-w-0 overflow-hidden">
                    {/* Mobile menu button */}
                    <button
                        onClick={handleMobileSidebarToggle}
                        className="md:hidden p-1.5 min-[375px]:p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0 flex items-center justify-center"
                        aria-label="Toggle sidebar"
                    >
                        <Menu className="w-4 h-4 min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5 text-gray-600" />
                    </button>
                    <button
                        onClick={() => router.push("/dashboard")}
                        className="hidden md:flex p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                        aria-label="Back to dashboard"
                    >
                        <ChevronLeft className="w-5 h-5 text-gray-600" />
                    </button>
                    <div className="w-7 h-7 min-[375px]:w-8 min-[375px]:h-8 sm:w-9 sm:h-9 md:w-10 md:h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-xl sm:rounded-2xl flex items-center justify-center shadow-lg shadow-indigo-500/20 shrink-0">
                        <span className="text-white font-bold text-xs min-[375px]:text-sm sm:text-base md:text-lg leading-none">IB</span>
                    </div>
                    <h1 className="text-sm min-[375px]:text-base sm:text-lg md:text-xl font-semibold text-gray-900 truncate max-w-[90px] min-[375px]:max-w-[120px] sm:max-w-[150px] md:max-w-[200px] lg:max-w-[500px]">Intellibooks Studio</h1>
                </div>

                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 md:gap-2.5 lg:gap-3 shrink-0">
                    {/* Chat Sessions Dropdown - Prominent in Header */}
                    <div className="relative z-50" ref={chatDropdownRef}>
                        <button
                            onClick={() => setShowChatDropdown(!showChatDropdown)}
                            className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 px-2 min-[375px]:px-2.5 sm:px-3 py-1.5 min-[375px]:py-2 bg-gradient-to-r from-purple-500 to-indigo-600 hover:from-purple-600 hover:to-indigo-700 text-white rounded-lg transition-all shadow-sm hover:shadow-md shrink-0"
                            title="Manage Chats"
                            aria-label="Manage Chats"
                        >
                            <Sparkles size={14} className="min-[375px]:w-4 min-[375px]:h-4 sm:w-[18px] sm:h-[18px] shrink-0" />
                            <span className="text-xs min-[375px]:text-sm font-medium max-w-[80px] min-[375px]:max-w-[100px] sm:max-w-[120px] truncate">
                                {currentSessionTitle || "Chats"}
                            </span>
                            <ChevronDown size={14} className={`min-[375px]:w-4 min-[375px]:h-4 shrink-0 transition-transform ${showChatDropdown ? "rotate-180" : ""}`} />
                        </button>

                        {/* Dropdown Menu */}
                        {showChatDropdown && (
                            <div className="fixed mt-2 w-56 bg-white rounded-xl shadow-xl border border-gray-200 py-2 z-[100] animate-in fade-in slide-in-from-top-2 duration-200"
                                 style={{ 
                                     top: chatDropdownRef.current ? chatDropdownRef.current.getBoundingClientRect().bottom + 8 : 0,
                                     right: window.innerWidth - (chatDropdownRef.current?.getBoundingClientRect().right || 0)
                                 }}>
                                <div className="px-3 py-2 border-b border-gray-100">
                                    <p className="text-xs font-medium text-gray-500 uppercase tracking-wider">Chat Sessions</p>
                                </div>
                                
                                <button
                                    onClick={() => {
                                        onNewChat?.();
                                        setShowChatDropdown(false);
                                    }}
                                    className="w-full flex items-center gap-3 px-3 py-2.5 text-left hover:bg-purple-50 transition-colors"
                                >
                                    <div className="w-8 h-8 bg-gradient-to-br from-purple-500 to-indigo-600 rounded-lg flex items-center justify-center">
                                        <Plus size={16} className="text-white" />
                                    </div>
                                    <div>
                                        <p className="text-sm font-medium text-gray-900">New Chat</p>
                                        <p className="text-xs text-gray-500">Start a fresh conversation</p>
                                    </div>
                                </button>
                                
                                <button
                                    onClick={() => {
                                        onViewChatHistory?.();
                                        setShowChatDropdown(false);
                                    }}
                                    className="w-full flex items-center gap-3 px-3 py-2.5 text-left hover:bg-gray-50 transition-colors"
                                >
                                    <div className="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                                        <History size={16} className="text-gray-600" />
                                    </div>
                                    <div>
                                        <p className="text-sm font-medium text-gray-900">View All Chats</p>
                                        <p className="text-xs text-gray-500">Browse previous sessions</p>
                                    </div>
                                </button>
                            </div>
                        )}
                    </div>

                    <button
                        onClick={() => setShowIntegrations(true)}
                        className="hidden md:flex p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors items-center gap-1 shrink-0"
                        title="Connect integrations"
                        aria-label="Integrations"
                    >
                        <Plug size={18} />
                        <span className="hidden lg:inline text-sm font-medium">Integrations</span>
                    </button>

                    <button
                        onClick={handleMeetings}
                        className="flex items-center justify-center p-1.5 min-[375px]:p-2 sm:p-2.5 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors relative shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto w-[32px] min-[375px]:w-[36px] sm:w-auto"
                        title="Meetings"
                        aria-label="Meetings"
                    >
                        <Users size={16} className="min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5 shrink-0" />
                        <span className="hidden lg:inline text-sm font-medium ml-1.5">Meetings</span>
                        {recordingState?.isRecording && (
                            <span className="absolute -top-0.5 -right-0.5 w-2 h-2 min-[375px]:w-2.5 min-[375px]:h-2.5 sm:w-3 sm:h-3 bg-red-500 rounded-full animate-pulse" />
                        )}
                    </button>
                    
                    {/* Persistent Recording Indicator - Compact for 350px */}
                    {recordingState?.isRecording && (
                        <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 px-1.5 min-[375px]:px-2 sm:px-2.5 md:px-3 py-1 min-[375px]:py-1.5 sm:py-2 bg-red-50 border border-red-200 rounded-lg shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto">
                            <div className="w-2 h-2 min-[375px]:w-2.5 min-[375px]:h-2.5 sm:w-3 sm:h-3 bg-red-500 rounded-full animate-pulse shrink-0" />
                            <span className="text-[9px] min-[375px]:text-[10px] sm:text-xs font-medium text-red-700 whitespace-nowrap hidden min-[400px]:inline">
                                {recordingState.formatDuration(recordingState.duration)}
                            </span>
                            <button
                                onClick={() => {
                                    if (recordingState.stopRecording) {
                                        // Don't await - let it process in background
                                        recordingState.stopRecording().catch((error) => {
                                            console.error("[Header] Error stopping recording:", error);
                                        });
                                    }
                                }}
                                className="px-1.5 min-[375px]:px-2 sm:px-2.5 py-0.5 min-[375px]:py-1 text-[9px] min-[375px]:text-[10px] sm:text-xs font-medium bg-red-600 text-white rounded hover:bg-red-700 transition-colors shrink-0"
                                title="Stop Recording"
                                aria-label="Stop Recording"
                            >
                                Stop
                            </button>
                        </div>
                    )}
                    
                    {/* Mobile Studio toggle */}
                    <button
                        onClick={handleMobileStudioToggle}
                        className="md:hidden flex items-center justify-center p-1.5 min-[375px]:p-2 sm:p-2.5 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors shrink-0 h-[32px] min-[375px]:h-[36px] w-[32px] min-[375px]:w-[36px]"
                        aria-label="Toggle studio"
                    >
                        <PanelRight className="w-4 h-4 min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5" />
                    </button>

                    <div className="shrink-0">
                        <NotificationCenter 
                            currentUserId={currentUserId || ""} 
                            onConversationSelect={onConversationSelect}
                        />
                    </div>

                    <div className="shrink-0">
                        <UserButton afterSignOutUrl="/sign-in" />
                    </div>
                </div>
            </header>

            {/* Integrations Panel Modal */}
            <IntegrationsPanel
                isOpen={showIntegrations}
                onClose={() => setShowIntegrations(false)}
            />
        </>
    );
};

export default Header;
