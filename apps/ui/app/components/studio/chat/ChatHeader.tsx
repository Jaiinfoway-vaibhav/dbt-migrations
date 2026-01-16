import { FC } from "react";
import { Sparkles, Share2, History } from "lucide-react";

interface ChatHeaderProps {
    stats?: { total_chunks: number; status: string } | null;
    isConnected?: boolean;
    onShareClick?: () => void;
    onDatabaseConfigClick?: () => void;
    readOnly?: boolean;
    isStudio?: boolean; // Only show session button in studio mode
    onSessionPanelOpen?: () => void; // Callback to open session management panel
    isShared?: boolean; // Whether this is a shared session
    userRole?: "owner" | "editor" | "viewer"; // User's role for this session
    onSharePanelOpen?: () => void; // Callback to open share panel (for shared sessions)
}

export const ChatHeader: FC<ChatHeaderProps> = ({
    stats,
    isConnected = false,
    onShareClick,
    readOnly = false,
    isStudio = false,
    onSessionPanelOpen,
    isShared = false,
    userRole,
    onSharePanelOpen,
}) => {
    return (
        <div className="flex items-center justify-between p-1.5 min-[375px]:p-2 sm:p-3 md:p-4 border-b border-gray-100 shrink-0 gap-1 min-[375px]:gap-1.5 sm:gap-2 min-w-0">
            <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 md:gap-3 min-w-0 flex-1 overflow-hidden">
                <div className="flex items-center gap-0.5 min-[375px]:gap-1 sm:gap-1.5 md:gap-2 shrink-0">
                    <Sparkles className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 sm:w-3.5 sm:h-3.5 md:w-4 md:h-4 text-purple-500 shrink-0" />
                    <span className="font-semibold text-[10px] min-[375px]:text-xs sm:text-sm md:text-base text-gray-700 whitespace-nowrap">Smart Chat</span>
                </div>
                {stats && (
                    <span className="text-[8px] min-[375px]:text-[9px] sm:text-[10px] md:text-xs text-gray-400 bg-gray-100 px-1 min-[375px]:px-1.5 sm:px-1.5 md:px-2 py-0.5 rounded-full whitespace-nowrap shrink-0">
                        {stats.total_chunks} chunks
                    </span>
                )}
                {/* Shared Session Badge */}
                {isShared && userRole && (
                    <span className={`text-[8px] min-[375px]:text-[9px] sm:text-[10px] md:text-xs px-1 min-[375px]:px-1.5 sm:px-1.5 md:px-2 py-0.5 rounded-full whitespace-nowrap shrink-0 font-medium ${
                        userRole === "owner"
                            ? "bg-purple-100 text-purple-700"
                            : userRole === "editor"
                            ? "bg-blue-100 text-blue-700"
                            : "bg-gray-100 text-gray-700"
                    }`}>
                        {userRole === "owner" ? "Owner" : userRole === "editor" ? "Collaborator" : "Viewer"}
                    </span>
                )}
                {/* Connection Status */}
                <div
                    className={`w-1.5 h-1.5 min-[375px]:w-1.5 min-[375px]:h-1.5 sm:w-1.5 sm:h-1.5 md:w-2 md:h-2 rounded-full shrink-0 ${isConnected ? "bg-green-500" : "bg-red-500"}`}
                    title={isConnected ? "Connected" : "Disconnected"}
                />
            </div>
            <div className="flex items-center gap-0.5 min-[375px]:gap-0.5 sm:gap-1 md:gap-2 shrink-0">
                {/* Session Management Button - Only in Studio Mode */}
                {isStudio && onSessionPanelOpen && (
                    <button
                        onClick={onSessionPanelOpen}
                        className="p-0.5 min-[375px]:p-1 sm:p-1.5 text-gray-400 hover:text-purple-600 hover:bg-purple-50 rounded-md min-[375px]:rounded-lg transition-colors touch-manipulation shrink-0"
                        title="View Chat Sessions"
                        aria-label="View Chat Sessions"
                    >
                        <History size={12} className="min-[375px]:w-3.5 min-[375px]:h-3.5 sm:w-4 sm:h-4 md:w-[18px] md:h-[18px]" />
                    </button>
                )}
                {/* Share Button - Show for non-readonly or shared sessions with owner/editor role */}
                {((!readOnly && onShareClick) || (isShared && onSharePanelOpen && (userRole === "owner" || userRole === "editor"))) && (
                    <button
                        onClick={isShared && onSharePanelOpen ? onSharePanelOpen : onShareClick}
                        className="p-0.5 min-[375px]:p-1 sm:p-1.5 text-gray-400 hover:bg-gray-100 rounded-md min-[375px]:rounded-lg transition-colors touch-manipulation shrink-0"
                        title={isShared ? "Manage Sharing" : "Share Conversation"}
                        aria-label={isShared ? "Manage Sharing" : "Share Conversation"}
                    >
                        <Share2 size={12} className="min-[375px]:w-3.5 min-[375px]:h-3.5 sm:w-4 sm:h-4 md:w-[18px] md:h-[18px]" />
                    </button>
                )}
            </div>
        </div>
    );
};
