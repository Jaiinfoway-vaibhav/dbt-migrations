import { FC } from "react";
import { Search, Sparkles, FileText, Database, MessageCircle } from "lucide-react";

interface EmptyStateProps {
    hasSources: boolean;
    isUploading: boolean;
    onQueryClick: (query: string) => void;
}

export const EmptyState: FC<EmptyStateProps> = ({
    hasSources,
    isUploading,
    onQueryClick,
}) => {
    if (isUploading) {
        return (
            <div className="h-full flex flex-col items-center justify-center p-4 md:p-8 text-center space-y-4 md:space-y-6 animate-pulse">
                <div className="w-20 h-28 md:w-24 md:h-32 bg-amber-50 rounded-lg border-2 border-amber-200 flex flex-col items-center justify-center shadow-sm relative overflow-hidden shrink-0">
                    <div className="absolute left-0 top-0 bottom-0 w-2 bg-amber-200"></div>
                    <div className="w-10 h-14 md:w-12 md:h-16 bg-white rounded flex flex-col p-1 gap-1">
                        <div className="h-1 bg-gray-100 rounded w-full"></div>
                        <div className="h-1 bg-gray-100 rounded w-2/3"></div>
                    </div>
                </div>
                <div className="space-y-1 px-4">
                    <h3 className="text-lg md:text-2xl font-semibold text-gray-900">Processing document...</h3>
                    <p className="text-xs md:text-sm text-gray-500 font-medium">Extracting and indexing content</p>
                </div>
            </div>
        );
    }

    if (!hasSources) {
        return (
            <div className="h-full flex flex-col items-center justify-center p-4 md:p-8 text-center space-y-3 md:space-y-4">
                <div className="w-10 h-10 md:w-12 md:h-12 bg-gray-100 rounded-xl flex items-center justify-center shrink-0">
                    <Search size={20} className="md:w-6 md:h-6 text-gray-400" />
                </div>
                <div className="space-y-2 px-4">
                    <h3 className="text-base md:text-lg font-medium text-gray-700">Start a conversation</h3>
                    <p className="text-xs md:text-sm text-gray-400 max-w-sm line-clamp-3">
                        Upload documents using the sidebar, or just start chatting. I&apos;ll automatically search your knowledge base when needed.
                    </p>
                </div>
            </div>
        );
    }

    // Suggested queries for smart chat
    const suggestedQueries = [
        { icon: <Search className="w-5 h-5" />, text: "What are the main topics in my documents?" },
        { icon: <Database className="w-5 h-5" />, text: "Find information about..." },
        { icon: <FileText className="w-5 h-5" />, text: "Summarize the key points" },
        { icon: <Sparkles className="w-5 h-5" />, text: "What insights can you provide?" },
    ];

    return (
        <div className="h-full flex flex-col items-center justify-center p-4 md:p-8 text-center overflow-y-auto">
            <div className="w-12 h-12 md:w-16 md:h-16 bg-gradient-to-br from-purple-500 to-purple-600 rounded-xl md:rounded-2xl flex items-center justify-center mb-4 md:mb-6 shadow-lg shadow-purple-500/20 shrink-0">
                <Sparkles size={24} className="md:w-8 md:h-8 text-white" />
            </div>
            <h3 className="text-lg md:text-xl font-semibold text-gray-900 mb-2 px-2">
                Smart Chat Ready
            </h3>
            <p className="text-sm md:text-base text-gray-500 mb-2 max-w-md px-4 line-clamp-3">
                Ask anything! I&apos;ll automatically determine whether to chat directly or search your knowledge base.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-2 md:gap-4 text-[10px] md:text-xs text-gray-400 mb-4 md:mb-6 px-4">
                <div className="flex items-center gap-1 whitespace-nowrap">
                    <MessageCircle className="w-3 h-3 shrink-0" />
                    <span className="truncate">General Chat</span>
                </div>
                <div className="flex items-center gap-1 whitespace-nowrap">
                    <Database className="w-3 h-3 shrink-0" />
                    <span className="truncate">Knowledge Search</span>
                </div>
                <div className="flex items-center gap-1 whitespace-nowrap">
                    <Sparkles className="w-3 h-3 shrink-0" />
                    <span className="truncate">Smart Hybrid</span>
                </div>
            </div>

            {/* Suggested Queries */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 md:gap-3 w-full max-w-2xl px-2">
                {suggestedQueries.map((query, index) => (
                    <button
                        key={index}
                        onClick={() => onQueryClick(query.text)}
                        className="flex items-center gap-2 md:gap-3 p-3 md:p-4 bg-gray-50 hover:bg-gray-100 rounded-lg md:rounded-xl border border-gray-200 transition-colors text-left touch-manipulation"
                    >
                        <div className="w-8 h-8 md:w-10 md:h-10 bg-white rounded-lg flex items-center justify-center text-purple-600 border border-gray-200 shrink-0">
                            {query.icon}
                        </div>
                        <span className="text-xs md:text-sm font-medium text-gray-700 line-clamp-2 break-words">{query.text}</span>
                    </button>
                ))}
            </div>
        </div>
    );
};
