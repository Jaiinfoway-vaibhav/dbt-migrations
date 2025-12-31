"use client";

import { useState } from "react";
import { UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { Share2, Settings, Grid3X3, Plus, Plug, ChevronLeft, Sparkles } from "lucide-react";
import NotificationCenter from "./NotificationCenter";
import IntegrationsPanel from "./IntegrationsPanel";

interface HeaderProps {
    title?: string;
    onCreateNotebook?: () => void;
    onShare?: () => void;
    onOpenBriefing?: () => void;
    currentUserId?: string;
    onConversationSelect?: (conversationId: string) => void;
}

const Header = ({
    title = "Intellibooks Studio",
    onCreateNotebook,
    onShare,
    onOpenBriefing,
    currentUserId,
    onConversationSelect
}: HeaderProps) => {
    const [showIntegrations, setShowIntegrations] = useState(false);
    const router = useRouter();

    return (
        <>
            <header className="flex items-center justify-between px-6 py-3 bg-white/80 backdrop-blur-xl border-b border-gray-200/50 shrink-0 relative z-40">
                <div className="flex items-center gap-4">
                    <button
                        onClick={() => router.push("/dashboard")}
                        className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
                    >
                        <ChevronLeft className="w-5 h-5 text-gray-600" />
                    </button>
                    <div className="w-10 h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-2xl flex items-center justify-center shadow-lg shadow-indigo-500/20">
                        <span className="text-white font-bold text-lg leading-none">IB</span>
                    </div>
                    <h1 className="text-xl font-semibold text-gray-900 truncate max-w-[500px]">{title}</h1>
                </div>

                <div className="flex items-center gap-3">
                    <button
                        onClick={onCreateNotebook}
                        className="flex items-center gap-2 bg-gradient-to-r from-indigo-500 to-purple-600 text-white px-4 py-2 rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20"
                    >
                        <Plus size={18} />
                        Create notebook
                    </button>

                    <button
                        onClick={onOpenBriefing}
                        className="flex items-center gap-2 px-3 py-2 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-xl font-medium hover:from-amber-600 hover:to-orange-600 transition-all shadow-lg shadow-amber-500/20"
                        title="Daily Briefing - See your updates from all connected services"
                    >
                        <Sparkles size={18} />
                        <span className="text-sm">My Day</span>
                    </button>

                    <button
                        onClick={() => setShowIntegrations(true)}
                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors flex items-center gap-1"
                        title="Connect integrations"
                    >
                        <Plug size={18} />
                        <span className="text-sm font-medium">Integrations</span>
                    </button>

                    <button
                        onClick={onShare}
                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors flex items-center gap-1"
                    >
                        <Share2 size={18} />
                        <span className="text-sm font-medium">Share</span>
                    </button>

                    <NotificationCenter 
                        currentUserId={currentUserId || ""} 
                        onConversationSelect={onConversationSelect}
                    />

                    <button
                        onClick={() => router.push("/settings")}
                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors flex items-center gap-1"
                    >
                        <Settings size={18} />
                        <span className="text-sm font-medium">Settings</span>
                    </button>

                    <button
                        onClick={() => router.push("/dashboard")}
                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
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
