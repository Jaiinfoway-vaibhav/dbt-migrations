"use client";

import { FC, useState, useEffect } from "react";
import {
    Bot,
    Play,
    Loader2,
    AlertCircle,
    CheckCircle2,
    XCircle,
    Search,
    Edit,
    Trash2,
} from "lucide-react";
import { useAgents, useExecuteAgent, useDeleteAgent, useAgent } from "@/lib/hooks/use-agents";
import { useUser } from "@clerk/nextjs";
import type { AgentInfo } from "@/lib/api/agent_factory";
import { useAgentConnections, useSetAgentConnection } from "@/lib/hooks/use-agent-connections";
import { useNangoConnections } from "@/lib/hooks/use-nango-connections";
import { Link2 } from "lucide-react";
import { useAppSelector } from "@/lib/store/hooks";
import { selectUseStaleData } from "@/lib/store/selectors/studioSelectors";

interface AgentListPanelProps {
    onAgentSelect?: (agentId: string) => void;
    onAgentExecute?: (agentId: string, result: string) => void;
    onAgentEdit?: (agentId: string) => void;
}

const AgentListPanel: FC<AgentListPanelProps> = ({ onAgentSelect, onAgentExecute, onAgentEdit }) => {
    const { user } = useUser();
    const userId = user?.id;
    const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
    const [taskInput, setTaskInput] = useState("");
    const [searchQuery, setSearchQuery] = useState("");

    // Fetch agents using TanStack Query
    const { data: agentsData, isLoading, error, refetch } = useAgents(userId);
    const agents = agentsData?.agents || [];

    // Fetch full agent details only for the selected agent
    const { data: selectedAgentDetails } = useAgent(selectedAgentId || "", !!selectedAgentId);
    
    // Extract input placeholder for selected agent
    const selectedAgentPlaceholder = selectedAgentDetails?.metadata?.input_placeholder || 
                                     agents.find(a => a.agent_id === selectedAgentId)?.metadata?.input_placeholder ||
                                     "Enter a task for this agent to execute...";

    // Debug logging
    useEffect(() => {
        if (userId) {
            console.log("AgentListPanel: userId =", userId);
            console.log("AgentListPanel: agentsData =", agentsData);
            console.log("AgentListPanel: agents count =", agents.length);
        }
    }, [userId, agentsData, agents.length]);

    // Execute agent mutation
    const executeMutation = useExecuteAgent();
    
    // Get useStaleData from Redux
    const useStaleData = useAppSelector(selectUseStaleData);

    // Filter agents based on search
    const filteredAgents = agents.filter((agent) =>
        agent.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        agent.description.toLowerCase().includes(searchQuery.toLowerCase())
    );

    const handleExecute = (agentId: string) => {
        if (!taskInput.trim()) return;

        executeMutation.mutate(
            {
                agentId,
                task: taskInput.trim(),
                userId,
                useStaleData: useStaleData, // Get from Redux
            },
            {
                onSuccess: (result) => {
                    if (result.success && result.result) {
                        onAgentExecute?.(agentId, result.result);
                    }
                    setTaskInput("");
                },
            }
        );
    };

    const handleSelectAgent = (agentId: string) => {
        setSelectedAgentId(agentId);
        onAgentSelect?.(agentId);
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

    return (
        <div className="h-full flex flex-col">
            {/* Header */}
            <div className="px-4 py-3 border-b border-gray-100 bg-gray-50/50">
                <div className="flex items-center justify-between mb-3">
                    <h2 className="font-semibold text-gray-900">Your Agents</h2>
                    <span className="text-xs text-gray-500 bg-gray-100 px-2 py-1 rounded-full">
                        {agents.length} {agents.length === 1 ? "agent" : "agents"}
                    </span>
                </div>

                {/* Search */}
                <div className="relative">
                    <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                    <input
                        type="text"
                        placeholder="Search agents..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className="w-full pl-10 pr-4 py-2 bg-white border border-gray-200 rounded-lg text-sm focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10 outline-none transition-all"
                    />
                </div>
            </div>

            {/* Agent List */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
                {filteredAgents.length === 0 ? (
                    <div className="text-center py-12 space-y-2">
                        <Bot size={48} className="text-gray-300 mx-auto" />
                        <p className="text-sm text-gray-500">
                            {searchQuery ? "No agents found" : "No agents created yet"}
                        </p>
                        {!searchQuery && (
                            <p className="text-xs text-gray-400">
                                Create your first agent using the &quot;Create Agent&quot; option
                            </p>
                        )}
                    </div>
                ) : (
                    filteredAgents.map((agent) => (
                        <AgentCard
                            key={agent.agent_id}
                            agent={agent}
                            isSelected={selectedAgentId === agent.agent_id}
                            onSelect={() => handleSelectAgent(agent.agent_id)}
                            onExecute={(_task) => handleExecute(agent.agent_id)}
                            onEdit={() => onAgentEdit?.(agent.agent_id)}
                            taskInput={taskInput}
                            setTaskInput={setTaskInput}
                            isExecuting={executeMutation.isPending && selectedAgentId === agent.agent_id}
                            executionResult={
                                executeMutation.isSuccess && selectedAgentId === agent.agent_id
                                    ? executeMutation.data
                                    : null
                            }
                            inputPlaceholder={selectedAgentId === agent.agent_id ? selectedAgentPlaceholder : undefined}
                        />
                    ))
                )}
            </div>
        </div>
    );
};

interface AgentCardProps {
    agent: AgentInfo;
    isSelected: boolean;
    onSelect: () => void;
    onExecute: (task: string) => void;
    onEdit: () => void;
    taskInput: string;
    setTaskInput: (value: string) => void;
    isExecuting: boolean;
    executionResult: any;
    inputPlaceholder?: string;
}

const AgentCard: FC<AgentCardProps> = ({
    agent,
    isSelected,
    onSelect,
    onExecute,
    onEdit,
    taskInput,
    setTaskInput,
    isExecuting,
    executionResult,
    inputPlaceholder,
}) => {
    const { user } = useUser();
    const userId = user?.id;
    
    // Use provided placeholder or fallback to default
    const placeholder = inputPlaceholder || agent.metadata?.input_placeholder || "Enter a task for this agent to execute...";
    
    // Fetch agent connections and available Nango connections
    const { data: agentConnections = [] } = useAgentConnections(agent.agent_id, userId);
    const { data: nangoConnections = [] } = useNangoConnections();
    const setConnectionMutation = useSetAgentConnection(agent.agent_id, userId);
    const deleteMutation = useDeleteAgent();
    
    const handleDelete = async () => {
        if (!confirm(`Are you sure you want to delete "${agent.name}"? This action cannot be undone.`)) {
            return;
        }
        
        deleteMutation.mutate(
            { agentId: agent.agent_id, userId },
            {
                onSuccess: () => {
                    // Agent list will automatically refresh via query invalidation
                },
                onError: (error: any) => {
                    alert(`Failed to delete agent: ${error.message || "Unknown error"}`);
                },
            }
        );
    };
    
    return (
        <div
            className={`bg-white rounded-xl border-2 transition-all cursor-pointer ${
                isSelected
                    ? "border-indigo-500 shadow-lg shadow-indigo-500/10"
                    : "border-gray-200 hover:border-gray-300"
            }`}
            onClick={onSelect}
        >
            <div className="p-4">
                {/* Agent Header */}
                <div className="flex items-start justify-between mb-3">
                    <div className="flex items-start gap-3 flex-1">
                        <div className="p-2 bg-indigo-100 rounded-lg">
                            <Bot size={20} className="text-indigo-600" />
                        </div>
                        <div className="flex-1 min-w-0">
                            <h3 className="font-semibold text-gray-900 truncate">{agent.name}</h3>
                            <p className="text-xs text-gray-500 mt-0.5 line-clamp-2">{agent.description}</p>
                        </div>
                    </div>
                    <div className="flex items-center gap-2">
                        {agent.is_reused && (
                            <span className="px-2 py-0.5 bg-blue-100 text-blue-700 text-xs rounded-full">
                                Reused
                            </span>
                        )}
                        <span
                            className={`px-2 py-0.5 text-xs rounded-full ${
                                agent.status === "active"
                                    ? "bg-green-100 text-green-700"
                                    : "bg-gray-100 text-gray-600"
                            }`}
                        >
                            {agent.status}
                        </span>
                        {/* Edit and Delete buttons - only show for owned agents */}
                        {agent.is_owner && (
                            <div className="flex items-center gap-1">
                                <button
                                    onClick={(e) => {
                                        e.stopPropagation();
                                        onEdit();
                                    }}
                                    className="p-1.5 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                                    title="Edit agent"
                                >
                                    <Edit size={14} />
                                </button>
                                <button
                                    onClick={(e) => {
                                        e.stopPropagation();
                                        handleDelete();
                                    }}
                                    disabled={deleteMutation.isPending}
                                    className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50"
                                    title="Delete agent"
                                >
                                    {deleteMutation.isPending ? (
                                        <Loader2 size={14} className="animate-spin" />
                                    ) : (
                                        <Trash2 size={14} />
                                    )}
                                </button>
                            </div>
                        )}
                    </div>
                </div>

                {/* Agent Stats */}
                <div className="grid grid-cols-3 gap-2 mb-3">
                    <div className="text-center p-2 bg-gray-50 rounded-lg">
                        <div className="text-sm font-semibold text-gray-900">{agent.tools_count}</div>
                        <div className="text-xs text-gray-500">Tools</div>
                    </div>
                    <div className="text-center p-2 bg-gray-50 rounded-lg">
                        <div className="text-sm font-semibold text-gray-900">{agent.sub_agents_count}</div>
                        <div className="text-xs text-gray-500">Sub-agents</div>
                    </div>
                    <div className="text-center p-2 bg-gray-50 rounded-lg">
                        <div className="text-sm font-semibold text-gray-900">{agent.execution_count}</div>
                        <div className="text-xs text-gray-500">Runs</div>
                    </div>
                </div>

                {/* Connection Management (only when selected) */}
                {isSelected && (
                    <div className="mb-3 pt-3 border-t border-gray-100">
                        <div className="flex items-center justify-between mb-2">
                            <div className="flex items-center gap-2">
                                <Link2 size={14} className="text-gray-500" />
                                <span className="text-xs font-medium text-gray-700">OAuth Connections</span>
                            </div>
                        </div>
                        <div className="space-y-2">
                            {/* Gmail Connection */}
                            {(() => {
                                const gmailConnection = agentConnections.find(c => c.mcp_server_name === "gmail-mcp");
                                const gmailNangoConnections = nangoConnections.filter(
                                    c => c.provider === "google-mail" || c.provider_config_key === "google-mail"
                                );
                                // Debug logging
                                // gmailNangoConnections = All Gmail connections available in Nango for this user
                                // gmailConnection = Agent-specific connection mapping (if set)
                                console.log("gmailNangoConnections (available in Nango):", gmailNangoConnections);
                                console.log("gmailConnection (agent-specific mapping):", gmailConnection);
                                if (gmailNangoConnections.length === 0) {
                                    return (
                                        <div className="px-2 py-1.5 bg-yellow-50 border border-yellow-200 rounded text-xs">
                                            <span className="text-yellow-800">
                                                No Gmail connection. Connect in Settings → Integrations.
                                            </span>
                                        </div>
                                    );
                                }
                                
                                return (
                                    <div className="px-2 py-1.5 bg-blue-50 border border-blue-200 rounded">
                                        <label className="block text-xs font-medium text-blue-900 mb-1">
                                            Gmail
                                        </label>
                                        <select
                                            value={gmailConnection?.connection_id || gmailNangoConnections[0]?.connectionId || ""}
                                            onChange={(e) => {
                                                if (e.target.value) {
                                                    setConnectionMutation.mutate({
                                                        mcp_server_name: "gmail-mcp",
                                                        nango_provider_key: "google-mail",
                                                        nango_connection_id: e.target.value,
                                                    });
                                                }
                                            }}
                                            disabled={setConnectionMutation.isPending}
                                            className="w-full px-2 py-1 text-xs border border-blue-300 rounded focus:outline-none focus:ring-1 focus:ring-blue-500 bg-white"
                                            onClick={(e) => e.stopPropagation()}
                                        >
                                            {gmailNangoConnections.map((conn) => (
                                                <option key={conn.connectionId} value={conn.connectionId}>
                                                    {conn.email || conn.connectionId}
                                                </option>
                                            ))}
                                        </select>
                                        {gmailConnection ? (
                                            <p className="text-xs text-green-600 mt-1">
                                                ✅ Using agent-specific connection: {gmailNangoConnections.find(c => c.connectionId === gmailConnection.connection_id)?.email || gmailConnection.connection_id}
                                            </p>
                                        ) : (
                                            <p className="text-xs text-amber-600 mt-1">
                                                ⚠️ No agent-specific mapping set. Currently using default connection: {gmailNangoConnections[0]?.email || gmailNangoConnections[0]?.connectionId || "Not set"}
                                                <br />
                                                <span className="text-amber-700 font-medium">Select a connection above to set agent-specific mapping for isolation.</span>
                                            </p>
                                        )}
                                    </div>
                                );
                            })()}
                        </div>
                    </div>
                )}

                {/* Task Input & Execute (only when selected) */}
                {isSelected && (
                    <div className="space-y-3 pt-3 border-t border-gray-100">
                        <div>
                            <label className="block text-xs font-medium text-gray-700 mb-1">
                                Task for this agent
                            </label>
                            <textarea
                                value={taskInput}
                                onChange={(e) => setTaskInput(e.target.value)}
                                placeholder={placeholder}
                                className="w-full px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10 outline-none resize-none"
                                rows={3}
                                onClick={(e) => e.stopPropagation()}
                            />
                        </div>

                        <button
                            onClick={(e) => {
                                e.stopPropagation();
                                onExecute(taskInput);
                            }}
                            disabled={isExecuting || !taskInput.trim()}
                            className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-indigo-500 to-purple-600 text-white rounded-lg font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {isExecuting ? (
                                <>
                                    <Loader2 size={18} className="animate-spin" />
                                    <span>Executing...</span>
                                </>
                            ) : (
                                <>
                                    <Play size={18} />
                                    <span>Execute Agent</span>
                                </>
                            )}
                        </button>

                        {/* Execution Result */}
                        {executionResult && (
                            <div
                                className={`p-3 rounded-lg border ${
                                    executionResult.success
                                        ? "bg-green-50 border-green-200"
                                        : "bg-red-50 border-red-200"
                                }`}
                            >
                                <div className="flex items-start gap-2">
                                    {executionResult.success ? (
                                        <CheckCircle2 size={18} className="text-green-600 shrink-0 mt-0.5" />
                                    ) : (
                                        <XCircle size={18} className="text-red-600 shrink-0 mt-0.5" />
                                    )}
                                    <div className="flex-1 min-w-0">
                                        <div
                                            className={`text-sm font-medium ${
                                                executionResult.success ? "text-green-900" : "text-red-900"
                                            }`}
                                        >
                                            {executionResult.success ? "Success" : "Error"}
                                        </div>
                                        {executionResult.result && (
                                            <div className="text-xs text-gray-700 mt-1 whitespace-pre-wrap">
                                                {executionResult.result}
                                            </div>
                                        )}
                                        {executionResult.error && (
                                            <div className="text-xs text-red-700 mt-1">{executionResult.error}</div>
                                        )}
                                        {executionResult.tools_used && executionResult.tools_used.length > 0 && (
                                            <div className="text-xs text-gray-500 mt-2">
                                                Tools used: {executionResult.tools_used.join(", ")}
                                            </div>
                                        )}
                                    </div>
                                </div>
                            </div>
                        )}
                    </div>
                )}
            </div>
        </div>
    );
};

export default AgentListPanel;

