"use client";

import { FC, useState, useRef, useEffect } from "react";
import { createPortal } from "react-dom";
import {
    Bot,
    Loader2,
    AlertCircle,
    Edit,
    Trash2,
} from "lucide-react";
import { useAgents, useDeleteAgent } from "@/lib/hooks/use-agents";
import { useUser } from "@clerk/nextjs";
import type { AgentInfo } from "@/lib/api/agent-factory";
import EditAgentModal from "./EditAgentModal";
import AgentFeaturesView from "./AgentFeaturesView";
import { useAgentDocuments } from "@/lib/hooks/use-agent-documents";

interface AgentStudioViewProps {
    selectedAgentId?: string | null;
    onAgentSelect?: (agentId: string) => void;
    onAgentEdit?: (agentId: string) => void;
    onAgentDelete?: (agentId: string) => void;
    isCollapsed?: boolean;
    onItemClick?: (label: string) => void;
    onNoteClick?: (viewName: string) => void;
    pendingGenerationLabel?: string;
    sessionDocumentsCount?: number; // For features when no agent is selected
}

const AgentStudioView: FC<AgentStudioViewProps> = ({
    selectedAgentId,
    onAgentSelect,
    onAgentEdit: _onAgentEdit, // Not used - we use EditAgentModal directly
    onAgentDelete,
    isCollapsed = false,
    onItemClick,
    onNoteClick,
    pendingGenerationLabel,
    sessionDocumentsCount = 0,
}) => {
    const { user } = useUser();
    const userId = user?.id;
    const containerRef = useRef<HTMLDivElement>(null);
    const [isNarrow, setIsNarrow] = useState(false);
    const [hoveredAgentId, setHoveredAgentId] = useState<string | null>(null);
    const buttonRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
    const [hoverCardPosition, setHoverCardPosition] = useState<{ top: number; left: number } | null>(null);
    const hoverTimeoutRef = useRef<NodeJS.Timeout | null>(null);
    const isHoveringCardRef = useRef<boolean>(false);
    const [editingAgentId, setEditingAgentId] = useState<string | null>(null);
    const [activeTab, setActiveTab] = useState<"agents" | "features">("agents");

    // Fetch agent documents to check if agent has knowledge base
    const { data: agentDocuments = [] } = useAgentDocuments(selectedAgentId);
    // Use agent documents if agent is selected, otherwise use session documents
    const hasSources = selectedAgentId ? agentDocuments.length > 0 : sessionDocumentsCount > 0;

    // Auto-switch to Features tab when agent with documents is selected
    useEffect(() => {
        if (selectedAgentId && hasSources && activeTab === "agents") {
            // Only auto-switch if user hasn't manually selected a tab yet
            // For now, let user manually switch to features tab
        }
    }, [selectedAgentId, hasSources, activeTab]);

    // Fetch agents using TanStack Query
    const { data: agentsData, isLoading, error, refetch } = useAgents(userId);
    const agents = agentsData?.agents || [];
    const deleteMutation = useDeleteAgent();

    // Get selected agent details
    const selectedAgent = agents.find(a => a.agent_id === selectedAgentId);
    const hoveredAgent = agents.find(a => a.agent_id === hoveredAgentId);

    // Detect narrow panel width - check parent container or use a more lenient threshold
    useEffect(() => {
        const checkWidth = () => {
            if (containerRef.current) {
                const width = containerRef.current.offsetWidth;
                // Consider narrow if less than 400px (more lenient to catch minimized panels)
                // Also check if parent is narrow
                const parent = containerRef.current.parentElement;
                const parentWidth = parent?.clientWidth || width;
                const isNarrowMode = width < 400 || parentWidth < 400;
                setIsNarrow(isNarrowMode);
            }
        };

        // Check immediately and after a short delay to catch initial render
        checkWidth();
        const timeout1 = setTimeout(checkWidth, 100);
        const timeout2 = setTimeout(checkWidth, 500); // Also check after animations
        
        // Also check on window resize
        window.addEventListener('resize', checkWidth);
        
        // Use ResizeObserver for container size changes
        const resizeObserver = new ResizeObserver(() => {
            // Use requestAnimationFrame to avoid too many checks
            requestAnimationFrame(checkWidth);
        });
        if (containerRef.current) {
            resizeObserver.observe(containerRef.current);
            // Also observe parent if available
            const parent = containerRef.current.parentElement;
            if (parent) {
                resizeObserver.observe(parent);
            }
        }

        return () => {
            clearTimeout(timeout1);
            clearTimeout(timeout2);
            window.removeEventListener('resize', checkWidth);
            resizeObserver.disconnect();
        };
    }, []);

    // Cleanup hover timeout on unmount
    useEffect(() => {
        return () => {
            if (hoverTimeoutRef.current) {
                clearTimeout(hoverTimeoutRef.current);
            }
        };
    }, []);

    const handleDelete = async (agent: AgentInfo) => {
        if (!confirm(`Are you sure you want to delete "${agent.name}"? This action cannot be undone.`)) {
            return;
        }
        
        deleteMutation.mutate(
            { agentId: agent.agent_id, userId },
            {
                onSuccess: () => {
                    onAgentDelete?.(agent.agent_id);
                    // If deleted agent was selected, clear selection
                    if (selectedAgentId === agent.agent_id) {
                        onAgentSelect?.("");
                    }
                },
                onError: (error: any) => {
                    alert(`Failed to delete agent: ${error.message || "Unknown error"}`);
                },
            }
        );
    };

    if (isLoading) {
        return (
            <div className="h-full flex items-center justify-center">
                <div className="text-center space-y-4">
                    <Loader2 size={32} className="text-indigo-600 animate-spin mx-auto" />
                    <p className="text-sm text-gray-500">Loading agents...</p>
                </div>
            </div>
        );
    }

    if (error) {
        return (
            <div className="h-full flex items-center justify-center p-6">
                <div className="text-center space-y-4">
                    <AlertCircle size={32} className="text-red-600 mx-auto" />
                    <div>
                        <h3 className="font-semibold text-gray-900">Failed to load agents</h3>
                        <p className="text-sm text-gray-500 mt-1">
                            {error instanceof Error ? error.message : "Unknown error"}
                        </p>
                    </div>
                    <button
                        onClick={() => refetch()}
                        className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
                    >
                        Retry
                    </button>
                </div>
            </div>
        );
    }

    // Collapsed view: show only agent icons in vertical list with hover cards
    if (isCollapsed) {
        const handleMouseEnter = (agentId: string, button: HTMLButtonElement) => {
            // Clear any pending timeout
            if (hoverTimeoutRef.current) {
                clearTimeout(hoverTimeoutRef.current);
                hoverTimeoutRef.current = null;
            }
            setHoveredAgentId(agentId);
            const rect = button.getBoundingClientRect();
            setHoverCardPosition({
                top: rect.top + rect.height / 2,
                left: rect.left - 16, // 16px margin from button
            });
        };

        const handleMouseLeave = () => {
            // Only hide if not hovering over the card
            if (!isHoveringCardRef.current) {
                // Add a small delay to allow moving to the card
                hoverTimeoutRef.current = setTimeout(() => {
                    if (!isHoveringCardRef.current) {
                        setHoveredAgentId(null);
                        setHoverCardPosition(null);
                    }
                }, 100);
            }
        };

        const handleCardMouseEnter = () => {
            // Clear any pending timeout
            if (hoverTimeoutRef.current) {
                clearTimeout(hoverTimeoutRef.current);
                hoverTimeoutRef.current = null;
            }
            isHoveringCardRef.current = true;
        };

        const handleCardMouseLeave = () => {
            isHoveringCardRef.current = false;
            setHoveredAgentId(null);
            setHoverCardPosition(null);
        };

        return (
            <>
                <div className="w-full flex flex-col items-center gap-2 pt-2">
                    {agents.length === 0 ? (
                        <div className="text-center py-4">
                            <Bot size={16} className="text-gray-300 mx-auto mb-1" />
                            <p className="text-[10px] text-gray-400">No agents</p>
                        </div>
                    ) : (
                        agents.map((agent) => (
                            <button
                                key={agent.agent_id}
                                ref={(el) => {
                                    if (el) {
                                        buttonRefs.current.set(agent.agent_id, el);
                                    } else {
                                        buttonRefs.current.delete(agent.agent_id);
                                    }
                                }}
                                onClick={() => onAgentSelect?.(agent.agent_id)}
                                onMouseEnter={(e) => handleMouseEnter(agent.agent_id, e.currentTarget)}
                                onMouseLeave={handleMouseLeave}
                                className={`relative p-2 rounded-lg transition-all ${
                                    selectedAgentId === agent.agent_id
                                        ? "bg-indigo-500"
                                        : "bg-indigo-100 hover:bg-indigo-200"
                                }`}
                                title={agent.name}
                            >
                                {selectedAgentId === agent.agent_id && agent.status === "active" && (
                                    <div className="absolute -top-0.5 -right-0.5 w-2 h-2 bg-green-500 rounded-full border border-white z-10"></div>
                                )}
                                <Bot 
                                    size={20} 
                                    className={selectedAgentId === agent.agent_id ? "text-white" : "text-indigo-600"} 
                                />
                            </button>
                        ))
                    )}
                </div>
                {/* Hover card - positioned using fixed positioning based on button position */}
                {hoveredAgent && hoveredAgentId && hoverCardPosition && (
                    <div 
                        className="fixed w-64 bg-white border border-gray-200 rounded-lg shadow-lg z-[100] p-3"
                        style={{
                            top: `${hoverCardPosition.top}px`,
                            left: `${hoverCardPosition.left - 256}px`, // 256px = 64 * 4 (w-64)
                            transform: 'translateY(-50%)',
                            pointerEvents: 'auto'
                        }}
                        onMouseEnter={handleCardMouseEnter}
                        onMouseLeave={handleCardMouseLeave}
                    >
                        {/* Arrow pointing to the agent icon - triangle using clip-path */}
                        <div 
                            className="absolute -right-2 top-1/2 -translate-y-1/2 z-10 w-4 h-4 bg-white border-r border-t border-b border-gray-200"
                            style={{
                                clipPath: 'polygon(0% 0%, 0% 100%, 100% 50%)'
                            }}
                        ></div>
                        <div className="space-y-2">
                            <div className="flex items-center gap-2">
                                <div className="p-1.5 bg-indigo-100 rounded">
                                    <Bot size={16} className="text-indigo-600" />
                                </div>
                                <div className="flex-1 min-w-0">
                                    <div className="flex items-center gap-1.5">
                                        <h3 className="text-sm font-semibold text-gray-900 truncate">{hoveredAgent.name}</h3>
                                        {/* Only show green dot if agent is active */}
                                        {hoveredAgent.status === "active" ? (
                                            <div className="w-1.5 h-1.5 bg-green-500 rounded-full shrink-0"></div>
                                        ) : null}
                                    </div>
                                </div>
                            </div>
                            {hoveredAgent.description && (
                                <p className="text-xs text-gray-600 line-clamp-3">{hoveredAgent.description}</p>
                            )}
                            <div className="flex items-center gap-3 text-xs text-gray-500 pt-1 border-t border-gray-100">
                                <span>{hoveredAgent.tools_count} Tools</span>
                                <span>•</span>
                                <span>{hoveredAgent.sub_agents_count} Sub-agents</span>
                                <span>•</span>
                                <span>{hoveredAgent.execution_count} Runs</span>
                            </div>
                            {hoveredAgent.is_owner && (
                                <div className="flex items-center gap-2 pt-1">
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            setEditingAgentId(hoveredAgent.agent_id);
                                        }}
                                        className="px-2 py-1 text-xs text-indigo-600 hover:bg-indigo-50 rounded transition-colors"
                                    >
                                        Edit
                                    </button>
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleDelete(hoveredAgent);
                                        }}
                                        className="px-2 py-1 text-xs text-red-600 hover:bg-red-50 rounded transition-colors"
                                    >
                                        Delete
                                    </button>
                                </div>
                            )}
                        </div>
                    </div>
                )}
                {/* Edit Agent Modal - rendered via portal to avoid overflow clipping */}
                {typeof window !== 'undefined' && editingAgentId && createPortal(
                    <EditAgentModal
                        agentId={editingAgentId}
                        isOpen={!!editingAgentId}
                        onClose={() => setEditingAgentId(null)}
                        onSuccess={() => {
                            setEditingAgentId(null);
                        }}
                    />,
                    document.body
                )}
            </>
        );
    }

    return (
        <div ref={containerRef} className="h-full flex flex-col relative">
            {/* Header with tabs */}
            <div className="border-b border-gray-100 shrink-0">
                {/* Selected agent info */}
                {selectedAgent && (
                    <div className="px-3 py-2 border-b border-gray-50">
                        <div className="space-y-1.5">
                            <div className="flex items-center gap-2">
                                <h3 className="text-sm font-semibold text-gray-900 truncate">{selectedAgent.name}</h3>
                                {selectedAgent.status === "active" && (
                                    <div className="w-2 h-2 bg-green-500 rounded-full shrink-0"></div>
                                )}
                            </div>
                            {selectedAgent.description && (
                                <p className="text-[10px] text-gray-600 line-clamp-2 leading-tight">{selectedAgent.description}</p>
                            )}
                            <div className="flex items-center gap-3 text-xs text-gray-600">
                                <span>{selectedAgent.tools_count} Tools</span>
                                <span>•</span>
                                <span>{selectedAgent.sub_agents_count} Sub-agents</span>
                                <span>•</span>
                                <span>{selectedAgent.execution_count} Runs</span>
                            </div>
                        </div>
                    </div>
                )}
                
                {/* Tabs */}
                <div className="flex items-center gap-1 px-2">
                    <button
                        onClick={() => setActiveTab("agents")}
                        className={`flex-1 px-3 py-2 text-xs font-medium transition-colors rounded-t-lg ${
                            activeTab === "agents"
                                ? "bg-white text-gray-900 border-t border-x border-gray-200"
                                : "text-gray-500 hover:text-gray-700"
                        }`}
                    >
                        Agents
                    </button>
                    <button
                        onClick={() => setActiveTab("features")}
                        className={`flex-1 px-3 py-2 text-xs font-medium transition-colors rounded-t-lg ${
                            activeTab === "features"
                                ? "bg-white text-gray-900 border-t border-x border-gray-200"
                                : "text-gray-500 hover:text-gray-700"
                        }`}
                    >
                        Features
                    </button>
                </div>
            </div>

            {/* Hover card view (shown on left when hovering in narrow mode) */}
            {isNarrow && hoveredAgent && (
                <div className="absolute left-full top-0 ml-2 w-64 bg-white border border-gray-200 rounded-lg shadow-lg z-50 p-3">
                    <div className="space-y-2">
                        <div className="flex items-center gap-2">
                            <div className="p-1.5 bg-indigo-100 rounded">
                                <Bot size={16} className="text-indigo-600" />
                            </div>
                            <div className="flex-1 min-w-0">
                                <h3 className="text-sm font-semibold text-gray-900 truncate">{hoveredAgent.name}</h3>
                                {hoveredAgent.status === "active" && (
                                    <div className="w-1.5 h-1.5 bg-green-500 rounded-full mt-0.5"></div>
                                )}
                            </div>
                        </div>
                        {hoveredAgent.description && (
                            <p className="text-xs text-gray-600 line-clamp-3">{hoveredAgent.description}</p>
                        )}
                        <div className="flex items-center gap-3 text-xs text-gray-500 pt-1 border-t border-gray-100">
                            <span>{hoveredAgent.tools_count} Tools</span>
                            <span>•</span>
                            <span>{hoveredAgent.sub_agents_count} Sub-agents</span>
                            <span>•</span>
                            <span>{hoveredAgent.execution_count} Runs</span>
                        </div>
                        {hoveredAgent.is_owner && (
                            <div className="flex items-center gap-2 pt-1">
                                <button
                                    onClick={() => setEditingAgentId(hoveredAgent.agent_id)}
                                    className="px-2 py-1 text-xs text-indigo-600 hover:bg-indigo-50 rounded transition-colors"
                                >
                                    Edit
                                </button>
                                <button
                                    onClick={() => handleDelete(hoveredAgent)}
                                    className="px-2 py-1 text-xs text-red-600 hover:bg-red-50 rounded transition-colors"
                                >
                                    Delete
                                </button>
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* Tab Content */}
            <div className="flex-1 overflow-hidden">
                {activeTab === "agents" ? (
                    /* Agent List - responsive: vertical list when narrow, 2 columns when wide */
                    <div className="h-full overflow-y-auto p-2">
                        {agents.length === 0 ? (
                            <div className="text-center py-8 space-y-2">
                                <Bot size={32} className="text-gray-300 mx-auto" />
                                <p className="text-xs text-gray-500">
                                    No agents created yet
                                </p>
                                <p className="text-[10px] text-gray-400">
                                    Create your first agent using the &quot;Create Agent&quot; option
                                </p>
                            </div>
                        ) : (
                            <div className={isNarrow ? "space-y-1.5" : "grid grid-cols-2 gap-2"}>
                                {agents.map((agent) => (
                                    <AgentCard
                                        key={agent.agent_id}
                                        agent={agent}
                                        isSelected={selectedAgentId === agent.agent_id}
                                        isNarrow={isNarrow}
                                        onSelect={() => onAgentSelect?.(agent.agent_id)}
                                        onEdit={() => setEditingAgentId(agent.agent_id)}
                                        onDelete={() => handleDelete(agent)}
                                        isDeleting={deleteMutation.isPending && selectedAgentId === agent.agent_id}
                                        onHover={() => setHoveredAgentId(agent.agent_id)}
                                        onHoverEnd={() => setHoveredAgentId(null)}
                                    />
                                ))}
                            </div>
                        )}
                    </div>
                ) : (
                    /* Features View */
                    <AgentFeaturesView
                        hasSources={hasSources}
                        agentId={selectedAgentId || undefined}
                        onItemClick={onItemClick}
                        pendingGenerationLabel={pendingGenerationLabel}
                        onNoteClick={onNoteClick}
                    />
                )}
            </div>
            {/* Edit Agent Modal - rendered via portal to avoid overflow clipping */}
            {typeof window !== 'undefined' && editingAgentId && createPortal(
                <EditAgentModal
                    agentId={editingAgentId}
                    isOpen={!!editingAgentId}
                    onClose={() => setEditingAgentId(null)}
                    onSuccess={() => {
                        setEditingAgentId(null);
                    }}
                />,
                document.body
            )}
        </div>
    );
};

interface AgentCardProps {
    agent: AgentInfo;
    isSelected: boolean;
    isNarrow: boolean;
    onSelect: () => void;
    onEdit: () => void;
    onDelete: () => void;
    isDeleting: boolean;
    onHover: () => void;
    onHoverEnd: () => void;
}

const AgentCard: FC<AgentCardProps> = ({
    agent,
    isSelected,
    isNarrow,
    onSelect,
    onEdit,
    onDelete,
    isDeleting,
    onHover,
    onHoverEnd,
}) => {
    // Narrow mode: vertical card list with icon (like sidebar)
    if (isNarrow) {
        return (
            <div
                className={`bg-white rounded-lg border transition-all cursor-pointer relative flex items-center gap-2 p-2 group ${
                    isSelected
                        ? "border-indigo-500 shadow-md bg-indigo-50/30"
                        : "border-gray-200 hover:border-gray-300"
                }`}
                onClick={onSelect}
                onMouseEnter={onHover}
                onMouseLeave={onHoverEnd}
            >
                {/* Active/Selected indicator - circular green badge */}
                {isSelected && (
                    <div className="absolute -top-1 -right-1 w-3 h-3 bg-green-500 rounded-full border-2 border-white z-10"></div>
                )}
                
                {/* Icon - always visible in narrow mode, more prominent */}
                <div className={`p-2 rounded-lg shrink-0 flex items-center justify-center ${isSelected ? 'bg-indigo-500' : 'bg-indigo-100'}`} style={{ minWidth: '40px', minHeight: '40px' }}>
                    <Bot size={20} className={isSelected ? 'text-white' : 'text-indigo-600'} />
                </div>
                
                {/* Agent name */}
                <div className="flex-1 min-w-0">
                    <h3 className={`text-xs font-medium truncate ${isSelected ? 'text-indigo-900' : 'text-gray-900'}`}>{agent.name}</h3>
                </div>
                
                {/* Edit and Delete buttons - only show for owned agents, visible on hover */}
                {agent.is_owner && (
                    <div className="flex items-center gap-0.5 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
                        <button
                            onClick={(e) => {
                                e.stopPropagation();
                                onEdit();
                            }}
                            className="p-1 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded transition-colors"
                            title="Edit agent"
                        >
                            <Edit size={12} />
                        </button>
                        <button
                            onClick={(e) => {
                                e.stopPropagation();
                                onDelete();
                            }}
                            disabled={isDeleting}
                            className="p-1 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
                            title="Delete agent"
                        >
                            {isDeleting ? (
                                <Loader2 size={12} className="animate-spin" />
                            ) : (
                                <Trash2 size={12} />
                            )}
                        </button>
                    </div>
                )}
            </div>
        );
    }

    // Wide mode: 2 column grid cards
    return (
        <div
            className={`bg-white rounded-lg border transition-all cursor-pointer relative ${
                isSelected
                    ? "border-indigo-500 shadow-md"
                    : "border-gray-200 hover:border-gray-300"
            }`}
            onClick={onSelect}
        >
            {/* Active/Selected indicator - circular green badge */}
            {isSelected && (
                <div className="absolute -top-1 -right-1 w-3 h-3 bg-green-500 rounded-full border-2 border-white z-10"></div>
            )}
            
            <div className="p-2.5">
                {/* Agent Header */}
                <div className="flex items-start justify-between gap-1.5 mb-2">
                    <div className="flex items-start gap-1.5 flex-1 min-w-0">
                        <div className="p-1 bg-indigo-100 rounded shrink-0">
                            <Bot size={12} className="text-indigo-600" />
                        </div>
                        <div className="flex-1 min-w-0">
                            <h3 className="text-xs font-medium text-gray-900 truncate leading-tight">{agent.name}</h3>
                            <p className="text-[10px] text-gray-500 mt-0.5 line-clamp-2 leading-tight">{agent.description}</p>
                        </div>
                    </div>
                    {/* Edit and Delete buttons - only show for owned agents */}
                    {agent.is_owner && (
                        <div className="flex items-center gap-0.5 shrink-0">
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    onEdit();
                                }}
                                className="p-1 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded transition-colors"
                                title="Edit agent"
                            >
                                <Edit size={10} />
                            </button>
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    onDelete();
                                }}
                                disabled={isDeleting}
                                className="p-1 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
                                title="Delete agent"
                            >
                                {isDeleting ? (
                                    <Loader2 size={10} className="animate-spin" />
                                ) : (
                                    <Trash2 size={10} />
                                )}
                            </button>
                        </div>
                    )}
                </div>

                {/* Status badge */}
                <div className="flex items-center gap-1 mt-1.5">
                    {agent.is_reused && (
                        <span className="text-[9px] text-blue-600 bg-blue-50 px-1 py-0.5 rounded">
                            Reused
                        </span>
                    )}
                </div>
            </div>
        </div>
    );
};

export default AgentStudioView;

