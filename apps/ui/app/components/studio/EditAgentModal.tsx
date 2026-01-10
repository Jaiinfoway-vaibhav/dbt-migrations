"use client";

import { FC, useState, useEffect, useRef } from "react";
import { X, Loader2, Wrench, Plus, Trash2, FileText, LinkIcon, Bot, Edit2 } from "lucide-react";
import { useAgent, useUpdateAgent } from "@/lib/hooks/use-agents";
import { useAgentDocuments } from "@/lib/hooks/use-agent-documents";
import { useUser } from "@clerk/nextjs";
import type { CreateDirectAgentRequest } from "@/lib/api/agent_factory";
import AgentBuilderConfigPanel from "./components/AgentBuilderConfigPanel";
import MCPServerBrowser from "./MCPServerBrowser";
import type { SelectedTool, SelectedSubagent } from "./AgentBuilderExplorer";
import SubagentConfigurationModal from "./components/SubagentConfigurationModal";
import { useMCPTools } from "@/lib/hooks/use-mcp";
import { useNangoConnections, getNangoProviderKey } from "@/lib/hooks/use-nango-connections";

interface EditAgentModalProps {
    agentId: string;
    isOpen: boolean;
    onClose: () => void;
    onSuccess?: () => void;
}

const EditAgentModal: FC<EditAgentModalProps> = ({ agentId, isOpen, onClose, onSuccess }) => {
    const { user } = useUser();
    const { data: agentDetails, isLoading } = useAgent(agentId, isOpen);
    const { data: agentDocuments = [], isLoading: isLoadingDocuments } = useAgentDocuments(agentId);
    const { data: allTools = [] } = useMCPTools();
    const { data: connections = [] } = useNangoConnections();
    const updateMutation = useUpdateAgent();
    
    const [selectedTools, setSelectedTools] = useState<SelectedTool[]>([]);
    const [selectedKnowledgeSourceTools, setSelectedKnowledgeSourceTools] = useState<SelectedTool[]>([]);
    const [selectedSubagents, setSelectedSubagents] = useState<SelectedSubagent[]>([]);
    const [showToolBrowser, setShowToolBrowser] = useState(false);
    const [showKnowledgeSourceBrowser, setShowKnowledgeSourceBrowser] = useState(false);
    const [showSubagentModal, setShowSubagentModal] = useState(false);
    const [editingSubagent, setEditingSubagent] = useState<SelectedSubagent | null>(null);
    const [activeTab, setActiveTab] = useState<"config" | "tools" | "knowledge" | "subagents">("config");

    // Ref to access config panel's internal state
    const configPanelRef = useRef<any>(null);

    // Track if we've initialized to prevent infinite loops
    const prevAgentIdRef = useRef<string | null>(null);
    const initializedAgentIdRef = useRef<string | null>(null);

    // Convert agent details to form format when loaded
    useEffect(() => {
        // Reset initialization when agentId changes or modal closes
        if (agentId !== prevAgentIdRef.current) {
            initializedAgentIdRef.current = null;
            prevAgentIdRef.current = agentId;
            // Reset state when agent changes
            if (!isOpen) {
                setSelectedTools([]);
                setSelectedKnowledgeSourceTools([]);
                setSelectedSubagents([]);
            }
        }

        // Only initialize once per agentId when agent details are loaded and modal is open
        if (agentDetails && isOpen && initializedAgentIdRef.current !== agentId && allTools.length > 0) {
            const agent = agentDetails as any;
            
            // Convert tools to SelectedTool format
            const tools: SelectedTool[] = ((agent.tools || []) as any[]).map((tool: any) => {
                const mcpTool = allTools.find((t: any) => t.name === tool.name && t.server === tool.server);
                const providerKey = tool.server ? getNangoProviderKey(tool.server) : undefined;
                const connection = providerKey ? connections.find((c: any) => 
                    c.provider === providerKey || c.provider_config_key === providerKey
                ) : undefined;
                
                return {
                    toolName: tool.name,
                    server: tool.server || "system",
                    description: tool.description || mcpTool?.description || "",
                    inputSchema: mcpTool?.inputSchema || {},
                    requiresOAuth: (mcpTool as any)?.requiresOAuth || false,
                    oauthProvider: providerKey || undefined,
                    connected: !!connection,
                };
            });

            // Extract knowledge source tools (tools used for knowledge base)
            const knowledgeTools = tools.filter(t => 
                t.server !== "system" && 
                (t.toolName.includes("search") || t.toolName.includes("query") || t.toolName.includes("retrieve"))
            );
            const regularTools = tools.filter(t => !knowledgeTools.includes(t));

            // Convert sub-agents
            const subagents: SelectedSubagent[] = ((agent.sub_agents || []) as any[]).map((sa: any, index: number) => {
                // Convert tool names to SelectedTool format
                const tools: SelectedTool[] = (sa.tools || []).map((toolName: string) => {
                    // Try to find the tool in allTools to get full details
                    const mcpTool = allTools.find((t: any) => t.name === toolName);
                    if (mcpTool) {
                        const providerKey = mcpTool.server ? getNangoProviderKey(mcpTool.server) : undefined;
                        const connection = providerKey ? connections.find((c: any) => 
                            c.provider === providerKey || c.provider_config_key === providerKey
                        ) : undefined;
                        return {
                            toolName: mcpTool.name,
                            server: mcpTool.server || "system",
                            description: mcpTool.description || "",
                            inputSchema: mcpTool.inputSchema || {},
                            requiresOAuth: (mcpTool as any)?.requiresOAuth || false,
                            oauthProvider: providerKey || undefined,
                            connected: !!connection,
                        };
                    }
                    // Fallback for tools not found (custom/system tools)
                    return {
                        toolName,
                        server: "system",
                        description: "",
                        inputSchema: {},
                        requiresOAuth: false,
                    };
                });
                
                return {
                    id: sa.id || `subagent-${index}`,
                    name: sa.name || "",
                    description: sa.description || "",
                    system_prompt: sa.system_prompt || "",
                    tools,
                };
            });

            setSelectedTools(regularTools);
            setSelectedKnowledgeSourceTools(knowledgeTools);
            setSelectedSubagents(subagents);
            initializedAgentIdRef.current = agentId;
        }
    }, [agentDetails, isOpen, agentId, allTools, connections]);

    if (!isOpen) return null;

    if (isLoading) {
        return (
            <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
                <div className="bg-white rounded-2xl p-6 max-w-md w-full mx-4">
                    <div className="flex items-center justify-center gap-3">
                        <Loader2 size={24} className="animate-spin text-indigo-600" />
                        <span className="text-gray-700">Loading agent details...</span>
                    </div>
                </div>
            </div>
        );
    }

    if (!agentDetails) {
        return (
            <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
                <div className="bg-white rounded-2xl p-6 max-w-md w-full mx-4">
                    <div className="text-center">
                        <p className="text-red-600 mb-4">Failed to load agent details</p>
                        <button
                            onClick={onClose}
                            className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300"
                        >
                            Close
                        </button>
                    </div>
                </div>
            </div>
        );
    }

    const handleSave = async () => {
        try {
            const agent = agentDetails as any;
            const allSelectedTools = [...selectedTools, ...selectedKnowledgeSourceTools];

            // Get current metadata state from config panel ref
            const currentMetadata = configPanelRef.current?.getMetadataState?.() || {};

            const updateRequest: CreateDirectAgentRequest = {
                name: agentDetails.name,
                description: agentDetails.description,
                system_prompt: agent.system_prompt || "",
                // Use current metadata from config panel
                input_placeholder: currentMetadata.input_placeholder || agent.metadata?.input_placeholder || null,
                conversation_starter: currentMetadata.conversation_starter || agent.metadata?.conversation_starter || null,
                enable_citations: currentMetadata.enable_citations ?? agent.metadata?.enable_citations ?? false,
                allow_file_uploads: currentMetadata.allow_file_uploads ?? agent.metadata?.allow_file_uploads ?? false,
                allowed_file_types: currentMetadata.allowed_file_types || agent.metadata?.allowed_file_types || [],
                enable_hil: currentMetadata.enable_hil ?? agent.metadata?.enable_hil ?? false,
                critical_tools: currentMetadata.critical_tools || agent.metadata?.critical_tools || [],
                hil_timeout_seconds: currentMetadata.hil_timeout_seconds || agent.metadata?.hil_timeout_seconds || 300,
                hil_approval_mode: currentMetadata.hil_approval_mode || agent.metadata?.hil_approval_mode || "smart",
                hil_custom_rules: currentMetadata.hil_custom_rules || agent.metadata?.hil_custom_rules || [],
                hil_smart_approval_enabled: currentMetadata.hil_smart_approval_enabled ?? agent.metadata?.hil_smart_approval_enabled ?? false,
                hil_smart_approval_confidence_threshold: currentMetadata.hil_smart_approval_confidence_threshold || agent.metadata?.hil_smart_approval_confidence_threshold || 0.8,
                policy_config: currentMetadata.policy_config ? {
                    enable_compliance: currentMetadata.policy_config.enable_compliance || false,
                    strict_mode: currentMetadata.policy_config.strict_mode || false,
                    log_violations: currentMetadata.policy_config.log_violations || true,
                    enable_audit_logging: currentMetadata.policy_config.enable_audit_logging || false,
                    compliance_level: currentMetadata.policy_config.compliance_level || "basic",
                    custom_policies: currentMetadata.policy_config.custom_policies || [],
                } : agent.metadata?.policy_config,
                llm_config: agent.llm_config || {
                    provider: "openrouter",
                    model: "anthropic/claude-sonnet-4",
                    temperature: 0.7,
                    max_tokens: 4096,
                },
                selected_tools: allSelectedTools.reduce((acc, tool) => {
                    const server = tool.server || "system";
                    if (!acc.find((s: any) => s.server === server)) {
                        acc.push({ server, tools: [] });
                    }
                    const serverGroup = acc.find((s: any) => s.server === server);
                    if (serverGroup) {
                        serverGroup.tools.push(tool.toolName);
                    }
                    return acc;
                }, [] as Array<{ server: string; tools: string[] }>),
                custom_tools: allSelectedTools.filter(t => t.server === "system").map(t => t.toolName),
                memory: agent.memory || { enable_memory: false },
                sub_agents: selectedSubagents.map(sa => ({
                    name: sa.name,
                    description: sa.description,
                    system_prompt: sa.system_prompt,
                    tools: sa.tools.map(t => t.toolName),
                })),
            };

            await updateMutation.mutateAsync({
                agentId,
                request: updateRequest,
                userId: user?.id,
            });
            onSuccess?.();
            onClose();
        } catch (error: any) {
            alert(`Failed to update agent: ${error.message || "Unknown error"}`);
        }
    };

    const handleRemoveTool = (toolToRemove: SelectedTool) => {
        setSelectedTools(prev => prev.filter(t => 
            t.toolName !== toolToRemove.toolName || t.server !== toolToRemove.server
        ));
    };

    const handleRemoveKnowledgeSource = (toolToRemove: SelectedTool) => {
        setSelectedKnowledgeSourceTools(prev => prev.filter(t => 
            t.toolName !== toolToRemove.toolName || t.server !== toolToRemove.server
        ));
    };


    return (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-2xl w-full max-w-6xl h-[90vh] flex flex-col shadow-2xl">
                {/* Header */}
                <div className="flex items-center justify-between p-6 border-b border-gray-200 shrink-0">
                    <div>
                        <h2 className="text-xl font-semibold text-gray-900">Edit Agent</h2>
                        <p className="text-sm text-gray-500 mt-1">{agentDetails.name}</p>
                    </div>
                    <button
                        onClick={onClose}
                        className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                    >
                        <X size={20} />
                    </button>
                </div>

                {/* Tabs */}
                <div className="flex border-b border-gray-200 shrink-0">
                    <button
                        onClick={() => setActiveTab("config")}
                        className={`px-6 py-3 text-sm font-medium transition-colors ${
                            activeTab === "config"
                                ? "text-indigo-600 border-b-2 border-indigo-600"
                                : "text-gray-500 hover:text-gray-700"
                        }`}
                    >
                        Configuration
                    </button>
                    <button
                        onClick={() => setActiveTab("tools")}
                        className={`px-6 py-3 text-sm font-medium transition-colors ${
                            activeTab === "tools"
                                ? "text-indigo-600 border-b-2 border-indigo-600"
                                : "text-gray-500 hover:text-gray-700"
                        }`}
                    >
                        Tools ({selectedTools.length})
                    </button>
                    <button
                        onClick={() => setActiveTab("subagents")}
                        className={`px-6 py-3 text-sm font-medium transition-colors ${
                            activeTab === "subagents"
                                ? "text-indigo-600 border-b-2 border-indigo-600"
                                : "text-gray-500 hover:text-gray-700"
                        }`}
                    >
                        Subagents ({selectedSubagents.length})
                    </button>
                    <button
                        onClick={() => setActiveTab("knowledge")}
                        className={`px-6 py-3 text-sm font-medium transition-colors ${
                            activeTab === "knowledge"
                                ? "text-indigo-600 border-b-2 border-indigo-600"
                                : "text-gray-500 hover:text-gray-700"
                        }`}
                    >
                        Knowledge Base
                    </button>
                </div>

                {/* Content */}
                <div className="flex-1 overflow-y-auto p-6">
                    {activeTab === "config" && (
                        <AgentBuilderConfigPanel
                            ref={configPanelRef}
                            isCollapsed={false}
                            onToggle={() => {}}
                            selectedTools={selectedTools}
                            selectedSubagents={selectedSubagents}
                            suggestedAgentConfig={{
                                agent_name: agentDetails.name,
                                agent_description: agentDetails.description,
                                system_prompt: (agentDetails as any).system_prompt || "",
                            }}
                            onAgentCreated={() => {}}
                            // Pass initial metadata for Edit mode
                            initialMetadata={(agentDetails as any).metadata}
                        />
                    )}

                    {activeTab === "tools" && (
                        <div className="space-y-6">
                            <div className="flex items-center justify-between">
                                <div>
                                    <h3 className="text-lg font-semibold text-gray-900">Agent Tools</h3>
                                    <p className="text-sm text-gray-500 mt-1">
                                        Manage tools that your agent can use
                                    </p>
                                </div>
                                <button
                                    onClick={() => setShowToolBrowser(true)}
                                    className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
                                >
                                    <Plus size={16} />
                                    Add Tool
                                </button>
                            </div>

                            {selectedTools.length === 0 ? (
                                <div className="text-center py-12 border-2 border-dashed border-gray-300 rounded-lg">
                                    <Wrench className="mx-auto h-12 w-12 text-gray-400" />
                                    <h3 className="mt-2 text-sm font-medium text-gray-900">No tools</h3>
                                    <p className="mt-1 text-sm text-gray-500">
                                        Get started by adding a tool to your agent.
                                    </p>
                                    <button
                                        onClick={() => setShowToolBrowser(true)}
                                        className="mt-4 inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
                                    >
                                        <Plus size={16} />
                                        Add Tool
                                    </button>
                                </div>
                            ) : (
                                <div className="grid gap-3">
                                    {selectedTools.map((tool, index) => (
                                        <div
                                            key={index}
                                            className="flex items-center justify-between p-4 bg-gray-50 border border-gray-200 rounded-lg"
                                        >
                                            <div className="flex items-center gap-3">
                                                <Wrench className="h-5 w-5 text-indigo-600" />
                                                <div>
                                                    <div className="font-medium text-gray-900">{tool.toolName}</div>
                                                    <div className="text-sm text-gray-500">
                                                        {tool.server.replace("-mcp", "")} {tool.description && "• " + tool.description}
                                                    </div>
                                                </div>
                                            </div>
                                            <button
                                                onClick={() => handleRemoveTool(tool)}
                                                className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                                                title="Remove tool"
                                            >
                                                <Trash2 size={16} />
                                            </button>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}

                    {activeTab === "subagents" && (
                        <div className="space-y-6">
                            <div className="flex items-center justify-between">
                                <div>
                                    <h3 className="text-lg font-semibold text-gray-900">Subagents</h3>
                                    <p className="text-sm text-gray-500 mt-1">
                                        Manage specialized subagents for your agent
                                    </p>
                                </div>
                                <button
                                    onClick={() => {
                                        setEditingSubagent(null);
                                        setShowSubagentModal(true);
                                    }}
                                    className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
                                >
                                    <Plus size={16} />
                                    Create Subagent
                                </button>
                            </div>

                            {selectedSubagents.length === 0 ? (
                                <div className="text-center py-12 border-2 border-dashed border-gray-300 rounded-lg">
                                    <Bot className="mx-auto h-12 w-12 text-gray-400" />
                                    <h3 className="mt-2 text-sm font-medium text-gray-900">No subagents</h3>
                                    <p className="mt-1 text-sm text-gray-500">
                                        Create specialized subagents to handle specific tasks.
                                    </p>
                                    <button
                                        onClick={() => {
                                            setEditingSubagent(null);
                                            setShowSubagentModal(true);
                                        }}
                                        className="mt-4 inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
                                    >
                                        <Plus size={16} />
                                        Create Subagent
                                    </button>
                                </div>
                            ) : (
                                <div className="space-y-3">
                                    {selectedSubagents.map((subagent) => (
                                        <div
                                            key={subagent.id}
                                            className="flex items-start justify-between p-4 bg-purple-50 border border-purple-200 rounded-lg"
                                        >
                                            <div className="flex-1 min-w-0">
                                                <div className="flex items-center gap-2 mb-1">
                                                    <Bot size={16} className="text-purple-600 shrink-0" />
                                                    <h4 className="font-medium text-purple-900">{subagent.name}</h4>
                                                </div>
                                                {subagent.description && (
                                                    <p className="text-sm text-purple-700 mt-1 mb-2">{subagent.description}</p>
                                                )}
                                                <div className="text-xs text-purple-600 mt-2">
                                                    {subagent.tools.length} tool{subagent.tools.length !== 1 ? 's' : ''}
                                                    {subagent.tools.length > 0 && (
                                                        <span className="ml-2">
                                                            ({subagent.tools.map(t => t.toolName).join(", ")})
                                                        </span>
                                                    )}
                                                </div>
                                            </div>
                                            <div className="flex items-center gap-2 ml-4 shrink-0">
                                                <button
                                                    onClick={() => {
                                                        setEditingSubagent(subagent);
                                                        setShowSubagentModal(true);
                                                    }}
                                                    className="p-2 text-purple-600 hover:bg-purple-100 rounded-lg transition-colors"
                                                    title="Edit subagent"
                                                >
                                                    <Edit2 size={16} />
                                                </button>
                                                <button
                                                    onClick={() => {
                                                        setSelectedSubagents(prev => prev.filter(sa => sa.id !== subagent.id));
                                                    }}
                                                    className="p-2 text-red-600 hover:bg-red-100 rounded-lg transition-colors"
                                                    title="Delete subagent"
                                                >
                                                    <Trash2 size={16} />
                                                </button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}

                    {activeTab === "knowledge" && (
                        <div className="space-y-6">
                            {/* Knowledge Source Tools */}
                            <div>
                                <div className="flex items-center justify-between mb-4">
                                    <div>
                                        <h3 className="text-lg font-semibold text-gray-900">MCP Knowledge Sources</h3>
                                        <p className="text-sm text-gray-500 mt-1">
                                            External knowledge sources connected via MCP
                                        </p>
                                    </div>
                                    <button
                                        onClick={() => setShowKnowledgeSourceBrowser(true)}
                                        className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
                                    >
                                        <Plus size={16} />
                                        Add Knowledge Source
                                    </button>
                                </div>

                                {selectedKnowledgeSourceTools.length === 0 ? (
                                    <div className="text-center py-8 border-2 border-dashed border-gray-300 rounded-lg">
                                        <LinkIcon className="mx-auto h-10 w-10 text-gray-400" />
                                        <h3 className="mt-2 text-sm font-medium text-gray-900">No knowledge sources</h3>
                                        <p className="mt-1 text-sm text-gray-500">
                                            Connect MCP knowledge sources to provide external data.
                                        </p>
                                    </div>
                                ) : (
                                    <div className="grid gap-3 mb-6">
                                        {selectedKnowledgeSourceTools.map((tool, index) => (
                                            <div
                                                key={index}
                                                className="flex items-center justify-between p-4 bg-gray-50 border border-gray-200 rounded-lg"
                                            >
                                                <div className="flex items-center gap-3">
                                                    <LinkIcon className="h-5 w-5 text-indigo-600" />
                                                    <div>
                                                        <div className="font-medium text-gray-900">{tool.toolName}</div>
                                                        <div className="text-sm text-gray-500">
                                                            {tool.server.replace("-mcp", "")}
                                                            {tool.connected ? (
                                                                <span className="ml-2 text-green-600">• Connected</span>
                                                            ) : (
                                                                <span className="ml-2 text-orange-600">• Not connected</span>
                                                            )}
                                                        </div>
                                                    </div>
                                                </div>
                                                <button
                                                    onClick={() => handleRemoveKnowledgeSource(tool)}
                                                    className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                                                    title="Remove knowledge source"
                                                >
                                                    <Trash2 size={16} />
                                                </button>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>

                            {/* Uploaded Documents */}
                            <div>
                                <div className="flex items-center justify-between mb-4">
                                    <div>
                                        <h3 className="text-lg font-semibold text-gray-900">Uploaded Documents</h3>
                                        <p className="text-sm text-gray-500 mt-1">
                                            Documents uploaded to the agent&apos;s knowledge base
                                        </p>
                                    </div>
                                </div>

                                {isLoadingDocuments ? (
                                    <div className="flex items-center justify-center py-8">
                                        <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
                                    </div>
                                ) : agentDocuments.length === 0 ? (
                                    <div className="text-center py-8 border-2 border-dashed border-gray-300 rounded-lg">
                                        <FileText className="mx-auto h-10 w-10 text-gray-400" />
                                        <h3 className="mt-2 text-sm font-medium text-gray-900">No documents</h3>
                                        <p className="mt-1 text-sm text-gray-500">
                                            Upload documents to provide knowledge to your agent.
                                        </p>
                                    </div>
                                ) : (
                                    <div className="grid gap-3">
                                        {agentDocuments.map((doc) => (
                                            <div
                                                key={doc.document_id}
                                                className="flex items-center justify-between p-4 bg-gray-50 border border-gray-200 rounded-lg"
                                            >
                                                <div className="flex items-center gap-3">
                                                    <FileText className="h-5 w-5 text-indigo-600" />
                                                    <div>
                                                        <div className="font-medium text-gray-900">{doc.filename}</div>
                                                        <div className="text-sm text-gray-500">
                                                            {doc.file_type} • {doc.chunks_count} chunks
                                                            {doc.status === "ready" ? (
                                                                <span className="ml-2 text-green-600">• Ready</span>
                                                            ) : doc.status === "processing" ? (
                                                                <span className="ml-2 text-yellow-600">• Processing</span>
                                                            ) : (
                                                                <span className="ml-2 text-red-600">• Error</span>
                                                            )}
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        </div>
                    )}
                </div>

                {/* Footer */}
                <div className="flex items-center justify-end gap-3 p-6 border-t border-gray-200 shrink-0">
                    <button
                        onClick={onClose}
                        className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
                    >
                        Cancel
                    </button>
                    <button
                        onClick={handleSave}
                        disabled={updateMutation.isPending}
                        className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                    >
                        {updateMutation.isPending && <Loader2 size={16} className="animate-spin" />}
                        Save Changes
                    </button>
                </div>

                {/* Tool Browser Modal */}
                {showToolBrowser && (
                    <MCPServerBrowser
                        isOpen={showToolBrowser}
                        onClose={() => setShowToolBrowser(false)}
                        selectedTools={selectedTools}
                        onToolsChange={(newTools) => {
                            setSelectedTools(newTools);
                            setShowToolBrowser(false);
                        }}
                    />
                )}

                {/* Knowledge Source Browser Modal */}
                {showKnowledgeSourceBrowser && (
                    <MCPServerBrowser
                        isOpen={showKnowledgeSourceBrowser}
                        onClose={() => setShowKnowledgeSourceBrowser(false)}
                        selectedTools={selectedKnowledgeSourceTools}
                        onToolsChange={(newTools) => {
                            setSelectedKnowledgeSourceTools(newTools);
                            setShowKnowledgeSourceBrowser(false);
                        }}
                    />
                )}

                {/* Subagent Configuration Modal */}
                {showSubagentModal && (
                    <SubagentConfigurationModal
                        isOpen={showSubagentModal}
                        onClose={() => {
                            setShowSubagentModal(false);
                            setEditingSubagent(null);
                        }}
                        subagent={editingSubagent}
                        onSave={(subagent) => {
                            if (editingSubagent) {
                                // Update existing
                                const index = selectedSubagents.findIndex(sa => sa.id === editingSubagent.id);
                                if (index !== -1) {
                                    const updated = [...selectedSubagents];
                                    updated[index] = subagent;
                                    setSelectedSubagents(updated);
                                }
                            } else {
                                // Create new
                                setSelectedSubagents([...selectedSubagents, subagent]);
                            }
                            setShowSubagentModal(false);
                            setEditingSubagent(null);
                        }}
                        existingSubagents={selectedSubagents}
                    />
                )}
            </div>
        </div>
    );
};

export default EditAgentModal;
