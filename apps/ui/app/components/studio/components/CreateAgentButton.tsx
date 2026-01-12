import { FC } from "react";
import { CheckCircle2, RotateCw, FileText } from "lucide-react";
import { createAgentDirect } from "@/lib/api/agent_factory";
import { getNangoProviderKey } from "@/lib/hooks/use-nango-connections";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUploadAgentDocument } from "@/lib/hooks/use-agent-documents";
import { PolicyConfig } from "./PolicyConfiguration";

interface Subagent {
    id: string;
    name: string;
    description: string;
    system_prompt: string;
    tools: SelectedTool[];
}

interface CreateAgentButtonProps {
    agentName: string;
    agentDescription: string;
    systemPrompt: string;
    inputPlaceholder?: string;
    conversationStarter?: string;
    enableCitations?: boolean;
    enableKnowledgeBase?: boolean;
    allowFileUploads?: boolean;
    allowedFileTypes?: string[];
    enableHIL?: boolean;
    criticalTools?: string[];
    hilTimeoutSeconds?: number;
    hilApprovalMode?: "smart" | "always";
    hilCustomRules?: Array<{
        id: string;
        tool_name: string;
        field: string;
        condition: "<" | ">" | "==" | "!=" | "contains" | "regex";
        value: string | number;
        action: "auto_approve" | "require_approval";
    }>;
    hilSmartApprovalEnabled?: boolean;
    hilSmartApprovalConfidenceThreshold?: number;
    policyConfig?: PolicyConfig;
    llmProvider: "openrouter" | "openai" | "anthropic";
    llmModel: string;
    selectedTools: SelectedTool[];
    selectedSubagents: Subagent[];
    connectionMappings: Record<string, string>;
    createdAgentId: string | null;
    isCreating: boolean;
    userId?: string;
    selectedKnowledgeSourceTools: SelectedTool[];
    pendingFiles: File[];
    onAgentCreated: (agentId: string) => void;
    onIsCreatingChange: (isCreating: boolean) => void;
    onCreatedAgentIdChange: (agentId: string) => void;
    onPendingFilesChange: (files: File[]) => void;
}

const CreateAgentButton: FC<CreateAgentButtonProps> = ({
    agentName,
    agentDescription,
    systemPrompt,
    inputPlaceholder = "",
    conversationStarter = "",
    enableCitations = false,
    enableKnowledgeBase = false,
    allowFileUploads = false,
    allowedFileTypes = [],
    enableHIL = false,
    criticalTools = [],
    hilTimeoutSeconds = 300,
    hilApprovalMode = "smart",
    hilCustomRules = [],
    hilSmartApprovalEnabled = false,
    hilSmartApprovalConfidenceThreshold = 0.8,
    policyConfig,
    llmProvider,
    llmModel,
    selectedTools,
    selectedSubagents,
    connectionMappings,
    createdAgentId,
    isCreating,
    userId,
    selectedKnowledgeSourceTools,
    pendingFiles,
    onAgentCreated,
    onIsCreatingChange,
    onCreatedAgentIdChange,
    onPendingFilesChange,
}) => {
    const uploadMutation = useUploadAgentDocument();
    const handleCreateAgent = async () => {
        if (!agentName.trim() || !agentDescription.trim() || selectedTools.length === 0) {
            alert("Please fill in agent name, description, and select at least one tool");
            return;
        }

        // Prevent duplicate creation
        if (createdAgentId) {
            alert("Agent already created. Please configure the knowledge base instead.");
            return;
        }

        onIsCreatingChange(true);
        try {
            // Combine selected tools with knowledge source tools
            const allTools = [...selectedTools, ...selectedKnowledgeSourceTools];
            
            // Group all tools by server
            const toolsByServer = new Map<string, string[]>();
            allTools.forEach(tool => {
                if (!toolsByServer.has(tool.server)) {
                    toolsByServer.set(tool.server, []);
                }
                // Avoid duplicates
                if (!toolsByServer.get(tool.server)!.includes(tool.toolName)) {
                    toolsByServer.get(tool.server)!.push(tool.toolName);
                }
            });

            const selectedToolsFormat = Array.from(toolsByServer.entries()).map(([server, tools]) => ({
                server,
                tools,
            }));
            
            // Add knowledge_search to custom_tools if knowledge base is enabled
            const customTools: string[] = [];
            if (enableKnowledgeBase) {
                customTools.push("knowledge_search");
            }

            // Format subagents for backend
            const subAgentsFormat = selectedSubagents.map(sa => ({
                name: sa.name,
                description: sa.description,
                system_prompt: sa.system_prompt,
                tools: sa.tools.map(t => t.toolName),
            }));

            // Format connection mappings for backend
            const connectionMappingsFormat = Object.entries(connectionMappings)
                .filter(([serverName]) => {
                    const hasTools = selectedTools.some(t => t.server === serverName) ||
                        selectedSubagents.some(sa => sa.tools.some(t => t.server === serverName));
                    return hasTools;
                })
                .map(([serverName, connectionId]) => {
                    const providerKey = getNangoProviderKey(serverName);
                    if (!providerKey) return null;
                    return {
                        mcp_server_name: serverName,
                        nango_provider_key: providerKey,
                        nango_connection_id: connectionId,
                    };
                })
                .filter(Boolean) as Array<{
                    mcp_server_name: string;
                    nango_provider_key: string;
                    nango_connection_id: string;
                }>;

            const response = await createAgentDirect(
                {
                    name: agentName,
                    description: agentDescription,
                    system_prompt: systemPrompt || `You are ${agentName}. ${agentDescription}`,
                    input_placeholder: inputPlaceholder || undefined,
                    conversation_starter: conversationStarter || undefined,
                    enable_citations: enableCitations,
                    allow_file_uploads: allowFileUploads,
                    allowed_file_types: allowedFileTypes.length > 0 ? allowedFileTypes : undefined,
                    enable_hil: enableHIL,
                    critical_tools: enableHIL && criticalTools.length > 0 ? criticalTools : undefined,
                    hil_timeout_seconds: enableHIL ? hilTimeoutSeconds : undefined,
                    hil_approval_mode: enableHIL ? hilApprovalMode : undefined,
                    hil_custom_rules: enableHIL && hilCustomRules.length > 0 ? hilCustomRules : undefined,
                    hil_smart_approval_enabled: enableHIL ? hilSmartApprovalEnabled : undefined,
                    hil_smart_approval_confidence_threshold: enableHIL && hilSmartApprovalEnabled ? hilSmartApprovalConfidenceThreshold : undefined,
                    policy_config: policyConfig ? {
                        enable_compliance: policyConfig.enableCompliance,
                        strict_mode: policyConfig.strictMode,
                        log_violations: policyConfig.logViolations,
                        enable_audit_logging: policyConfig.enableAuditLogging,
                        compliance_level: policyConfig.complianceLevel,
                        custom_policies: policyConfig.customPolicies,
                    } : undefined,
                    llm_config: {
                        provider: llmProvider,
                        model: llmModel,
                        temperature: 0.7,
                        max_tokens: 4096,
                    },
                    selected_tools: selectedToolsFormat,
                    custom_tools: customTools,
                    memory: { enable_memory: false },
                    sub_agents: subAgentsFormat,
                    connection_mappings: connectionMappingsFormat.length > 0 ? connectionMappingsFormat : undefined,
                },
                userId
            );

            // Store agent_id for knowledge base
            onCreatedAgentIdChange(response.agent_id);
            
            // Upload pending files after agent creation
            if (pendingFiles.length > 0) {
                try {
                    for (const file of pendingFiles) {
                        await uploadMutation.mutateAsync({ 
                            file, 
                            agentId: response.agent_id 
                        });
                    }
                    onPendingFilesChange([]); // Clear pending files after upload
                } catch (error) {
                    console.error("Failed to upload some files:", error);
                    // Continue even if file upload fails - files can be uploaded later
                }
            }
            
            alert(`Agent "${agentName}" created successfully!`);
            onAgentCreated(response.agent_id);
        } catch (error: any) {
            console.error("Failed to create agent:", error);
            alert(`Failed to create agent: ${error.response?.data?.detail || error.message}`);
        } finally {
            onIsCreatingChange(false);
        }
    };

    return (
        <div className="pt-4 border-t border-gray-200">
            {createdAgentId ? (
                <div className="px-4 py-3 bg-green-50 border border-green-200 rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                        <CheckCircle2 size={16} className="text-green-600" />
                        <span className="text-sm font-medium text-green-800">Agent Created Successfully</span>
                    </div>
                    <p className="text-xs text-green-700">
                        Your agent &quot;{agentName}&quot; has been created. You can now configure its knowledge base above.
                    </p>
                </div>
            ) : (
                <button
                    onClick={handleCreateAgent}
                    disabled={isCreating || !agentName.trim() || !agentDescription.trim() || selectedTools.length === 0 || !!createdAgentId}
                    className="w-full px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                    {isCreating ? (
                        <>
                            <RotateCw size={16} className="animate-spin" />
                            <span>Creating...</span>
                        </>
                    ) : (
                        <>
                            <FileText size={16} />
                            <span>Create Agent</span>
                        </>
                    )}
                </button>
            )}
        </div>
    );
};

export default CreateAgentButton;

