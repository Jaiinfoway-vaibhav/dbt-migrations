"use client";

import { useState } from "react";
import { UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { Share2, Settings, Grid3X3, Plus, Plug, ChevronLeft, Menu, PanelRight, Users, Sparkles, FileText, Network } from "lucide-react";
import NotificationCenter from "./NotificationCenter";
import IntegrationsPanel from "./IntegrationsPanel";

interface HeaderProps {
    title?: string;
    onCreateNotebook?: () => void;
    onShare?: () => void;
    onOpenBriefing?: () => void;
    onMeetings?: () => void;
    onDocumentHistory?: () => void;
    onMindMapHistory?: () => void;
    currentUserId?: string;
    onConversationSelect?: (conversationId: string) => void;
    onMobileSidebarToggle?: () => void;
    onMobileStudioToggle?: () => void;
    showMobileSidebar?: boolean;
    showMobileStudio?: boolean;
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
    title = "Intellibooks Studio",
    onCreateNotebook,
    onShare,
    onOpenBriefing,
    onMeetings,
    onDocumentHistory,
    onMindMapHistory,
    currentUserId,
    onConversationSelect,
    onMobileSidebarToggle,
    onMobileStudioToggle,
    showMobileSidebar,
    showMobileStudio,
    recordingState
}: HeaderProps) => {
    const [showIntegrations, setShowIntegrations] = useState(false);
    const router = useRouter();

    return (
        <>
            <header className="flex items-center justify-between px-2 min-[375px]:px-2.5 sm:px-3 md:px-6 py-2 min-[375px]:py-2.5 sm:py-3 bg-white/80 backdrop-blur-xl border-b border-gray-200/50 shrink-0 relative z-40 gap-1 min-[375px]:gap-1.5 sm:gap-2">
                <div className="flex items-center gap-1.5 min-[375px]:gap-2 sm:gap-2.5 md:gap-4 flex-1 min-w-0 overflow-hidden">
                    {/* Mobile menu button */}
                    {onMobileSidebarToggle && (
                        <button
                            onClick={onMobileSidebarToggle}
                            className="md:hidden p-1.5 min-[375px]:p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0 flex items-center justify-center"
                            aria-label="Toggle sidebar"
                        >
                            <Menu className="w-4 h-4 min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5 text-gray-600" />
                        </button>
                    )}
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
                    <h1 className="text-sm min-[375px]:text-base sm:text-lg md:text-xl font-semibold text-gray-900 truncate max-w-[90px] min-[375px]:max-w-[120px] sm:max-w-[150px] md:max-w-[200px] lg:max-w-[500px]">{title}</h1>
                </div>

                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 md:gap-2.5 lg:gap-3 shrink-0 overflow-x-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
                    <button
                        onClick={onCreateNotebook}
                        className="hidden md:flex items-center gap-2 bg-gradient-to-r from-indigo-500 to-purple-600 text-white px-3 md:px-4 py-2 rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 shrink-0"
                        aria-label="Create notebook"
                    >
                        <Plus size={18} />
                        <span className="hidden lg:inline">Create notebook</span>
                    </button>

                    {/* My Day button - COMMENTED OUT - Now available in main dashboard */}
                    {/* <button
                        onClick={onOpenBriefing}
                        className="flex items-center gap-1 min-[375px]:gap-1.5 px-2 min-[375px]:px-2.5 sm:px-3 md:px-3.5 py-1.5 min-[375px]:py-2 sm:py-2.5 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-lg sm:rounded-xl font-medium hover:from-amber-600 hover:to-orange-600 transition-all shadow-lg shadow-amber-500/20 shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto"
                        title="Daily Briefing - See your updates from all connected services"
                        aria-label="My Day"
                    >
                        <Sparkles size={18} />
                        <span className="text-sm">My Day</span>
                    </button> */}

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
                        onClick={onShare}
                        className="flex items-center justify-center p-1.5 min-[375px]:p-2 sm:p-2.5 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto w-[32px] min-[375px]:w-[36px] sm:w-auto"
                        title="Share"
                        aria-label="Share"
                    >
                        <Share2 size={16} className="min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5 shrink-0" />
                        <span className="hidden lg:inline text-sm font-medium ml-1.5">Share</span>
                    </button>

                    {/* Document History Button */}
                    <button
                        onClick={onDocumentHistory}
                        className="flex items-center justify-center p-1.5 min-[375px]:p-2 sm:p-2.5 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto w-[32px] min-[375px]:w-[36px] sm:w-auto"
                        title="Document History"
                        aria-label="Document History"
                    >
                        <FileText size={16} className="min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5 shrink-0" />
                        <span className="hidden lg:inline text-sm font-medium ml-1.5">Documents</span>
                    </button>

                    {/* Mind Map History Button */}
                    <button
                        onClick={onMindMapHistory}
                        className="flex items-center justify-center p-1.5 min-[375px]:p-2 sm:p-2.5 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto w-[32px] min-[375px]:w-[36px] sm:w-auto"
                        title="Mind Map History"
                        aria-label="Mind Map History"
                    >
                        <Network size={16} className="min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5 shrink-0" />
                        <span className="hidden lg:inline text-sm font-medium ml-1.5">Mind Maps</span>
                    </button>

                    <button
                        onClick={onMeetings}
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
                    {onMobileStudioToggle && (
                        <button
                            onClick={onMobileStudioToggle}
                            className="md:hidden flex items-center justify-center p-1.5 min-[375px]:p-2 sm:p-2.5 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors shrink-0 h-[32px] min-[375px]:h-[36px] w-[32px] min-[375px]:w-[36px]"
                            aria-label="Toggle studio"
                        >
                            <PanelRight className="w-4 h-4 min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5" />
                        </button>
                    )}

                    <div className="shrink-0">
                        <NotificationCenter 
                            currentUserId={currentUserId || ""} 
                            onConversationSelect={onConversationSelect}
                        />
                    </div>

                    <button
                        onClick={() => router.push("/settings")}
                        className="hidden md:flex p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors items-center gap-1 shrink-0"
                        title="Settings"
                        aria-label="Settings"
                    >
                        <Settings size={18} />
                        <span className="hidden lg:inline text-sm font-medium">Settings</span>
                    </button>

                    <button
                        onClick={() => router.push("/dashboard")}
                        className="hidden md:flex p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                        title="Dashboard"
                        aria-label="Dashboard"
                    >
                        <Grid3X3 size={18} />
                    </button>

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
