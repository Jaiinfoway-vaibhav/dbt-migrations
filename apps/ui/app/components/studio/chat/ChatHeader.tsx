"use client";

import { FC, useState } from "react";
import { Sparkles, Share2, Loader2 } from "lucide-react";
import { useAppSelector, useAppDispatch } from "@/lib/store/hooks";
import { selectSelectedAgentId, selectUseStaleData } from "@/lib/store/selectors/studioSelectors";
import { setUseStaleData } from "@/lib/store/slices/studioAgentsSlice";
import { useAgents } from "@/lib/hooks/use-agents";
import { useUser } from "@clerk/nextjs";
import { syncActivities, getLastSyncTime } from "@/lib/api/daily-briefing";

interface ChatHeaderProps {
    stats?: { total_chunks: number; status: string } | null;
    isConnected?: boolean;
    onShareClick?: () => void;
    onDatabaseConfigClick?: () => void;
    readOnly?: boolean;
    isStudio?: boolean; // Studio mode indicator
    isShared?: boolean; // Whether this is a shared session
    userRole?: "owner" | "editor" | "viewer"; // User's role for this session
    onSharePanelOpen?: () => void; // Callback to open share panel (for shared sessions)
}

export const ChatHeader: FC<ChatHeaderProps> = ({
    stats: _stats, // Unused but kept for API compatibility
    isConnected = false,
    onShareClick,
    readOnly = false,
    isShared = false,
    userRole,
    onSharePanelOpen,
}) => {
    const dispatch = useAppDispatch();
    const selectedAgentId = useAppSelector(selectSelectedAgentId);
    const useStaleData = useAppSelector(selectUseStaleData);
    const { user } = useUser();
    const userId = user?.id;
    const { data: agentsData } = useAgents(userId);
    const agents = agentsData?.agents || [];
    const selectedAgent = agents.find(a => a.agent_id === selectedAgentId);
    
    const [isLoadingData, setIsLoadingData] = useState(false);
    const [loadingMessage, setLoadingMessage] = useState<string>("");

    const handleToggleStaleData = async () => {
        const newValue = !useStaleData;
        dispatch(setUseStaleData(newValue));
        
        // When toggling to "Live Data" (newValue === false), sync data from MCP servers
        if (!newValue && selectedAgentId && userId) {
            setIsLoadingData(true);
            setLoadingMessage("Syncing data from MCP servers...");
            
            try {
                // Call sync endpoint to fetch and store last 24h data
                const result = await syncActivities(userId, selectedAgentId, 24);
                
                setLoadingMessage(`Synced ${result.activities_synced} activities`);
                
                // Clear loading after showing success message
                setTimeout(() => {
                    setIsLoadingData(false);
                    setLoadingMessage("");
                }, 2000);
            } catch (error) {
                console.error("Failed to sync activities:", error);
                setLoadingMessage("Sync failed. Using live data anyway.");
                
                // Clear loading after showing error
                setTimeout(() => {
                    setIsLoadingData(false);
                    setLoadingMessage("");
                }, 3000);
            }
        } else if (newValue) {
            // Toggling to "Stale Data" - check last sync time and sync from MCP if needed
            if (selectedAgentId && userId) {
                setIsLoadingData(true);
                setLoadingMessage("Checking last sync time...");
                
                try {
                    // Check when data was last synced
                    const syncInfo = await getLastSyncTime(userId, selectedAgentId);
                    
                    // If last sync was more than 1 hour ago (or never), sync from MCP servers
                    if (syncInfo.should_sync) {
                        setLoadingMessage("Syncing data from MCP servers...");
                        
                        // Sync from MCP servers and store in knowledge base
                        const result = await syncActivities(userId, selectedAgentId, 24);
                        
                        setLoadingMessage(`Synced ${result.activities_synced} activities from MCP servers`);
                        
                        // Clear loading after showing success message
                        setTimeout(() => {
                            setIsLoadingData(false);
                            setLoadingMessage("");
                        }, 2000);
                    } else {
                        // Data is fresh (< 1 hour old), just confirm we're using stale mode
                        const lastSync = syncInfo.last_sync_time 
                            ? new Date(syncInfo.last_sync_time).toLocaleTimeString()
                            : "recently";
                        setLoadingMessage(`Using cached data (synced ${lastSync})`);
                        
                        // Clear loading after showing message
                        setTimeout(() => {
                            setIsLoadingData(false);
                            setLoadingMessage("");
                        }, 2000);
                    }
                } catch (error) {
                    console.error("Failed to check/sync stale data:", error);
                    setLoadingMessage("Failed to sync data. Will use available cached data.");
                    
                    // Clear loading after showing error
                    setTimeout(() => {
                        setIsLoadingData(false);
                        setLoadingMessage("");
                    }, 3000);
                }
            } else {
                // No agent selected, just show brief message
                setIsLoadingData(true);
                setLoadingMessage("Switching to stale data mode...");
                
                setTimeout(() => {
                    setIsLoadingData(false);
                    setLoadingMessage("");
                }, 1000);
            }
        }
    };

    return (
        <div className="flex items-center justify-between p-1.5 min-[375px]:p-2 sm:p-3 md:p-4 border-b border-gray-100 shrink-0 gap-1 min-[375px]:gap-1.5 sm:gap-2 min-w-0">
            <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 md:gap-3 min-w-0 flex-1 overflow-hidden">
                <div className="flex items-center gap-0.5 min-[375px]:gap-1 sm:gap-1.5 md:gap-2 shrink-0">
                    <Sparkles className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 sm:w-3.5 sm:h-3.5 md:w-4 md:h-4 text-purple-500 shrink-0" />
                    <span className="font-semibold text-[10px] min-[375px]:text-xs sm:text-sm md:text-base text-gray-700 whitespace-nowrap">Smart Chat</span>
                </div>
                
                {/* Stale Data Toggle - Only show when an agent is selected */}
                {selectedAgentId && selectedAgent && (
                    <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 shrink-0">
                        {/* Loading Indicator */}
                        {isLoadingData && loadingMessage && (
                            <div className="flex items-center gap-1 min-[375px]:gap-1.5 px-1.5 min-[375px]:px-2 sm:px-2.5 py-0.5 min-[375px]:py-1 bg-indigo-50 rounded-md border border-indigo-200 shrink-0">
                                <Loader2 size={12} className="min-[375px]:w-3 min-[375px]:h-3 sm:w-3.5 sm:h-3.5 text-indigo-600 animate-spin shrink-0" />
                                <span className="text-[8px] min-[375px]:text-[9px] sm:text-[10px] md:text-xs text-indigo-700 whitespace-nowrap">
                                    {loadingMessage}
                                </span>
                            </div>
                        )}
                        
                        {/* Toggle Switch */}
                        <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 px-1.5 min-[375px]:px-2 sm:px-2.5 py-0.5 min-[375px]:py-1 bg-white rounded-md border border-gray-200 shrink-0">
                            <label 
                                className={`text-[8px] min-[375px]:text-[9px] sm:text-[10px] md:text-xs cursor-pointer whitespace-nowrap ${
                                    useStaleData ? "text-indigo-600 font-medium" : "text-gray-600"
                                }`}
                                htmlFor="stale-data-toggle-header"
                                title={useStaleData ? "Using stored data from knowledge base (last 24h)" : "Using real-time data from MCP calls"}
                            >
                                {useStaleData ? "Stale Data" : "Live Data"}
                            </label>
                            <button
                                id="stale-data-toggle-header"
                                type="button"
                                onClick={handleToggleStaleData}
                                disabled={readOnly || isLoadingData}
                                className={`relative inline-flex h-4 min-[375px]:h-4.5 sm:h-5 w-7 min-[375px]:w-8 sm:w-9 items-center rounded-full transition-colors shrink-0 ${
                                    useStaleData ? "bg-indigo-600" : "bg-gray-300"
                                } ${readOnly || isLoadingData ? "opacity-50 cursor-not-allowed" : "cursor-pointer"}`}
                                role="switch"
                                aria-checked={useStaleData}
                                aria-label={`Use stale data: ${useStaleData ? "on" : "off"}`}
                            >
                                <span
                                    className={`inline-block h-3 min-[375px]:h-3.5 sm:h-4 w-3 min-[375px]:w-3.5 sm:w-4 transform rounded-full bg-white transition-transform ${
                                        useStaleData ? "translate-x-3.5 min-[375px]:translate-x-4 sm:translate-x-5" : "translate-x-0.5 min-[375px]:translate-x-1"
                                    }`}
                                />
                            </button>
                        </div>
                    </div>
                )}
                {/* {stats && (
                    <span className="text-[8px] min-[375px]:text-[9px] sm:text-[10px] md:text-xs text-gray-400 bg-gray-100 px-1 min-[375px]:px-1.5 sm:px-1.5 md:px-2 py-0.5 rounded-full whitespace-nowrap shrink-0">
                        {stats.total_chunks} chunks
                    </span>
                )} */}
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
