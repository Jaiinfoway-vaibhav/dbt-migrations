import { FC } from "react";
import { SlidersHorizontal, MoreVertical, Sparkles, Share2, Database } from "lucide-react";

interface ChatHeaderProps {
    stats?: { total_chunks: number; status: string } | null;
    isConnected?: boolean;
    onShareClick?: () => void;
    onDatabaseConfigClick?: () => void;
    readOnly?: boolean;
}

export const ChatHeader: FC<ChatHeaderProps> = ({
    stats,
    isConnected = false,
    onShareClick,
    onDatabaseConfigClick,
    readOnly = false,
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
                {/* Connection Status */}
                <div
                    className={`w-1.5 h-1.5 min-[375px]:w-1.5 min-[375px]:h-1.5 sm:w-1.5 sm:h-1.5 md:w-2 md:h-2 rounded-full shrink-0 ${isConnected ? "bg-green-500" : "bg-red-500"}`}
                    title={isConnected ? "Connected" : "Disconnected"}
                />
            </div>
            <div className="flex items-center gap-0.5 min-[375px]:gap-0.5 sm:gap-1 md:gap-2 shrink-0">
                {!readOnly && onDatabaseConfigClick && (
                    <button
                        onClick={onDatabaseConfigClick}
                        className="p-0.5 min-[375px]:p-1 sm:p-1.5 text-gray-400 hover:bg-gray-100 rounded-md min-[375px]:rounded-lg transition-colors touch-manipulation shrink-0"
                        title="Configure Database"
                        aria-label="Configure Database"
                    >
                        <Database size={12} className="min-[375px]:w-3.5 min-[375px]:h-3.5 sm:w-4 sm:h-4 md:w-[18px] md:h-[18px]" />
                    </button>
                )}
                {!readOnly && onShareClick && (
                    <button
                        onClick={onShareClick}
                        className="p-0.5 min-[375px]:p-1 sm:p-1.5 text-gray-400 hover:bg-gray-100 rounded-md min-[375px]:rounded-lg transition-colors touch-manipulation shrink-0"
                        title="Share Conversation"
                        aria-label="Share Conversation"
                    >
                        <Share2 size={12} className="min-[375px]:w-3.5 min-[375px]:h-3.5 sm:w-4 sm:h-4 md:w-[18px] md:h-[18px]" />
                    </button>
                )}
                <button className="hidden md:flex p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors touch-manipulation shrink-0" aria-label="Settings">
                    <SlidersHorizontal size={18} />
                </button>
                <button className="hidden md:flex p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors touch-manipulation shrink-0" aria-label="More options">
                    <MoreVertical size={18} />
                </button>
            </div>
        </div>
    );
};
