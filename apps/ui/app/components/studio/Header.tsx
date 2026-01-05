"use client";

import { useState } from "react";
import { UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { Share2, Settings, Grid3X3, Plus, Plug, ChevronLeft, Menu, PanelRight, Users, Sparkles } from "lucide-react";
import NotificationCenter from "./NotificationCenter";
import IntegrationsPanel from "./IntegrationsPanel";

interface HeaderProps {
    title?: string;
    onCreateNotebook?: () => void;
    onShare?: () => void;
    onOpenBriefing?: () => void;
    onMeetings?: () => void;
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
            <header className="flex items-center justify-between px-3 md:px-6 py-3 bg-white/80 backdrop-blur-xl border-b border-gray-200/50 shrink-0 relative z-40">
                <div className="flex items-center gap-2 md:gap-4 flex-1 min-w-0">
                    {/* Mobile menu button */}
                    {onMobileSidebarToggle && (
                        <button
                            onClick={onMobileSidebarToggle}
                            className="md:hidden p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                            aria-label="Toggle sidebar"
                        >
                            <Menu className="w-5 h-5 text-gray-600" />
                        </button>
                    )}
                    <button
                        onClick={() => router.push("/dashboard")}
                        className="hidden md:flex p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                    >
                        <ChevronLeft className="w-5 h-5 text-gray-600" />
                    </button>
                    <div className="w-8 h-8 md:w-10 md:h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-2xl flex items-center justify-center shadow-lg shadow-indigo-500/20 shrink-0">
                        <span className="text-white font-bold text-sm md:text-lg leading-none">IB</span>
                    </div>
                    <h1 className="text-base md:text-xl font-semibold text-gray-900 truncate max-w-[150px] sm:max-w-[200px] md:max-w-[500px]">{title}</h1>
                </div>

                <div className="flex items-center gap-1 md:gap-3">
                    <button
                        onClick={onCreateNotebook}
                        className="hidden md:flex items-center gap-2 bg-gradient-to-r from-indigo-500 to-purple-600 text-white px-3 md:px-4 py-2 rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20"
                    >
                        <Plus size={18} />
                        Create notebook
                    </button>

                    {/* My Day button - COMMENTED OUT - Now available in main dashboard */}
                    {/* <button
                        onClick={onOpenBriefing}
                        className="flex items-center gap-2 px-3 py-2 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-xl font-medium hover:from-amber-600 hover:to-orange-600 transition-all shadow-lg shadow-amber-500/20"
                        title="Daily Briefing - See your updates from all connected services"
                    >
                        <Sparkles size={18} />
                        <span className="text-sm">My Day</span>
                    </button> */}

                    <button
                        onClick={() => setShowIntegrations(true)}
                        className="hidden md:flex p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors items-center gap-1"
                        title="Connect integrations"
                    >
                        <Plug size={18} />
                        <span className="hidden lg:inline text-sm font-medium">Integrations</span>
                    </button>

                    <button
                        onClick={onShare}
                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors flex items-center gap-1"
                        title="Share"
                    >
                        <Share2 size={18} />
                        <span className="hidden lg:inline text-sm font-medium">Share</span>
                    </button>

                    <button
                        onClick={onMeetings}
                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors flex items-center gap-1 relative"
                        title="Meetings"
                    >
                        <Users size={18} />
                        <span className="hidden lg:inline text-sm font-medium">Meetings</span>
                        {recordingState?.isRecording && (
                            <span className="absolute -top-1 -right-1 w-3 h-3 bg-red-500 rounded-full animate-pulse" />
                        )}
                    </button>
                    
                    {/* Persistent Recording Indicator */}
                    {recordingState?.isRecording && (
                        <div className="flex items-center gap-2 px-3 py-1.5 bg-red-50 border border-red-200 rounded-lg">
                            <div className="w-2 h-2 bg-red-500 rounded-full animate-pulse" />
                            <span className="text-xs font-medium text-red-700">
                                Recording {recordingState.formatDuration(recordingState.duration)}
                            </span>
                            <button
                                onClick={async () => {
                                    if (recordingState.stopRecording) {
                                        await recordingState.stopRecording();
                                    }
                                }}
                                className="px-2 py-0.5 text-xs font-medium bg-red-600 text-white rounded hover:bg-red-700 transition-colors"
                                title="Stop Recording"
                            >
                                Stop
                            </button>
                        </div>
                    )}
                    
                    {/* Mobile Studio toggle */}
                    {onMobileStudioToggle && (
                        <button
                            onClick={onMobileStudioToggle}
                            className="md:hidden p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                            aria-label="Toggle studio"
                        >
                            <PanelRight className="w-5 h-5" />
                        </button>
                    )}

                    <NotificationCenter 
                        currentUserId={currentUserId || ""} 
                        onConversationSelect={onConversationSelect}
                    />

                    <button
                        onClick={() => router.push("/settings")}
                        className="hidden md:flex p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors items-center gap-1"
                        title="Settings"
                    >
                        <Settings size={18} />
                        <span className="hidden lg:inline text-sm font-medium">Settings</span>
                    </button>

                    <button
                        onClick={() => router.push("/dashboard")}
                        className="hidden md:flex p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                        title="Dashboard"
                    >
                        <Grid3X3 size={18} />
                    </button>

                    <UserButton afterSignOutUrl="/sign-in" />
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
