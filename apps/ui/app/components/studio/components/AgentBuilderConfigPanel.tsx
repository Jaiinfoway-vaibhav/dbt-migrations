import { PanelRight, PanelRightClose, Settings, Shield } from "lucide-react";
import { FC, useState, useEffect } from "react";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUser } from "@clerk/nextjs";
import ToolConfigurationView from "./ToolConfigurationView";
import AgentBasicForm from "./AgentBasicForm";
import SelectedToolsSummary from "./SelectedToolsSummary";
import SelectedSubagentsSummary from "./SelectedSubagentsSummary";
import OAuthConnectionsSection from "./OAuthConnectionsSection";
import KnowledgeBaseSection from "./KnowledgeBaseSection";
import CreateAgentButton from "./CreateAgentButton";
import PolicyConfiguration, { PolicyConfig } from "./PolicyConfiguration";

// Agent Builder Configuration Panel
interface AgentBuilderConfigPanelProps {
    isCollapsed: boolean;
    onToggle: () => void;
    selectedTool?: SelectedTool | null;
    selectedTools?: SelectedTool[];
    selectedSubagents?: Array<{
        id: string;
        name: string;
        description: string;
        system_prompt: string;
        tools: SelectedTool[];
    }>;
    onAgentCreated?: (agentId: string) => void;
    onToolSelect?: (tool: SelectedTool | null) => void;
    suggestedAgentConfig?: {
        agent_name?: string;
        agent_description?: string;
        system_prompt?: string;
    } | null;
}

// Model options for each provider
const MODEL_OPTIONS: Record<"openrouter" | "openai" | "anthropic", Array<{ value: string; label: string }>> = {
    openrouter: [
        { value: "anthropic/claude-sonnet-4", label: "Claude Sonnet 4 (via OpenRouter)" },
        { value: "anthropic/claude-opus-4", label: "Claude Opus 4 (via OpenRouter)" },
        { value: "openai/gpt-4o", label: "GPT-4o (via OpenRouter)" },
        { value: "openai/gpt-4-turbo", label: "GPT-4 Turbo (via OpenRouter)" },
        { value: "openai/gpt-3.5-turbo", label: "GPT-3.5 Turbo (via OpenRouter)" },
        { value: "google/gemini-pro-1.5", label: "Gemini Pro 1.5 (via OpenRouter)" },
        { value: "meta-llama/llama-3.1-405b-instruct", label: "Llama 3.1 405B (via OpenRouter)" },
    ],
    openai: [
        { value: "gpt-4o", label: "GPT-4o" },
        { value: "gpt-4-turbo", label: "GPT-4 Turbo" },
        { value: "gpt-4", label: "GPT-4" },
        { value: "gpt-3.5-turbo", label: "GPT-3.5 Turbo" },
    ],
    anthropic: [
        { value: "claude-sonnet-4-20250514", label: "Claude Sonnet 4" },
        { value: "claude-opus-4-20250514", label: "Claude Opus 4" },
        { value: "claude-3-5-sonnet-20241022", label: "Claude 3.5 Sonnet" },
        { value: "claude-3-opus-20240229", label: "Claude 3 Opus" },
        { value: "claude-3-sonnet-20240229", label: "Claude 3 Sonnet" },
    ],
};

const AgentBuilderConfigPanel: FC<AgentBuilderConfigPanelProps> = ({
    isCollapsed,
    onToggle,
    selectedTool,
    selectedTools = [],
    selectedSubagents = [],
    onAgentCreated,
    onToolSelect,
    suggestedAgentConfig,
}) => {
    const { user } = useUser();
    const [agentName, setAgentName] = useState("");
    const [agentDescription, setAgentDescription] = useState("");
    const [systemPrompt, setSystemPrompt] = useState("");
    const [inputPlaceholder, setInputPlaceholder] = useState("");
    const [conversationStarter, setConversationStarter] = useState("");
    const [llmProvider, setLlmProvider] = useState<"openrouter" | "openai" | "anthropic">("openrouter");
    const [llmModel, setLlmModel] = useState("anthropic/claude-sonnet-4");
    const [enableCitations, setEnableCitations] = useState(false);
    const [enableKnowledgeBase, setEnableKnowledgeBase] = useState(false);
    const [allowFileUploads, setAllowFileUploads] = useState(false);
    const [allowedFileTypes, setAllowedFileTypes] = useState<string[]>([]);
    const [enableHIL, setEnableHIL] = useState(false);
    const [criticalTools, setCriticalTools] = useState<string[]>([]);
    const [hilTimeoutSeconds, setHilTimeoutSeconds] = useState(300);
    const [hilApprovalMode, setHilApprovalMode] = useState<"smart" | "always">("smart");
    const [hilCustomRules, setHilCustomRules] = useState<Array<{
        id: string;
        tool_name: string;
        field: string;
        condition: "<" | ">" | "==" | "!=" | "contains" | "regex";
        value: string | number;
        action: "auto_approve" | "require_approval";
    }>>([]);
    const [hilSmartApprovalEnabled, setHilSmartApprovalEnabled] = useState(false);
    const [hilSmartApprovalConfidenceThreshold, setHilSmartApprovalConfidenceThreshold] = useState(0.8);
    const [isCreating, setIsCreating] = useState(false);
    const [activeTab, setActiveTab] = useState<"configuration" | "policy">("configuration");
    
    // Policy configuration state
    const [policyConfig, setPolicyConfig] = useState<PolicyConfig>({
        enableCompliance: false,
        strictMode: false,
        logViolations: true,
        enableAuditLogging: false,
        prohibitedTerms: [],
        customPolicies: [],
        complianceLevel: "basic",
    });
    
    // Connection mappings: maps MCP server name to selected connection ID
    const [connectionMappings, setConnectionMappings] = useState<Record<string, string>>({});
    
    // Agent ID for knowledge base (set after agent creation)
    const [createdAgentId, setCreatedAgentId] = useState<string | null>(null);
    
    // Knowledge base source tools
    const [selectedKnowledgeSourceTools, setSelectedKnowledgeSourceTools] = useState<SelectedTool[]>([]);
    
    // Pending files to upload after agent creation
    const [pendingFiles, setPendingFiles] = useState<File[]>([]);

    // Clear knowledge base state when toggle is turned off
    useEffect(() => {
        if (!enableKnowledgeBase) {
            setPendingFiles([]);
            setSelectedKnowledgeSourceTools([]);
        }
    }, [enableKnowledgeBase]);

    // Update model when provider changes
    useEffect(() => {
        const defaultModels: Record<"openrouter" | "openai" | "anthropic", string> = {
            openrouter: "anthropic/claude-sonnet-4",
            openai: "gpt-4o",
            anthropic: "claude-sonnet-4-20250514",
        };
        
        // Only update if current model is not in the new provider's options
        const currentModelExists = MODEL_OPTIONS[llmProvider].some(opt => opt.value === llmModel);
        if (!currentModelExists) {
            queueMicrotask(() => {
                setLlmModel(defaultModels[llmProvider]);
            });
        }
    }, [llmProvider, llmModel]);

    // Log when component receives props
    useEffect(() => {
        console.log("🔍 [AgentConfig] Component received suggestedAgentConfig:", suggestedAgentConfig);
        console.log("🔍 [AgentConfig] Current form state:", { agentName, agentDescription, systemPrompt });
    }, [suggestedAgentConfig, agentName, agentDescription, systemPrompt]);

    // Autofill form when suggested agent config is available
    useEffect(() => {
        console.log("🔍 [AgentConfig] useEffect triggered, suggestedAgentConfig:", suggestedAgentConfig);
        if (suggestedAgentConfig) {
            console.log("🔍 [AgentConfig] Autofilling form with:", suggestedAgentConfig);
            
            // Force update - always set if we have a suggestion (user can still edit)
            if (suggestedAgentConfig.agent_name) {
                console.log("✅ [AgentConfig] Setting agent name:", suggestedAgentConfig.agent_name);
                queueMicrotask(() => {
                    setAgentName(suggestedAgentConfig.agent_name || "");
                });
            }
            
            if (suggestedAgentConfig.agent_description) {
                console.log("✅ [AgentConfig] Setting agent description:", suggestedAgentConfig.agent_description);
                queueMicrotask(() => {
                    setAgentDescription(suggestedAgentConfig.agent_description || "");
                });
            }
            
            if (suggestedAgentConfig.system_prompt) {
                console.log("✅ [AgentConfig] Setting system prompt:", suggestedAgentConfig.system_prompt);
                queueMicrotask(() => {
                    setSystemPrompt(suggestedAgentConfig.system_prompt || "");
                });
            }
        } else {
            console.log("⚠️ [AgentConfig] No suggestedAgentConfig provided");
        }
    }, [suggestedAgentConfig]);

    if (isCollapsed) {
        return (
            <div className="w-12 bg-white border-l border-gray-200 flex flex-col items-center py-4 gap-4 transition-all duration-300 shrink-0">
                <button onClick={onToggle} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg">
                    <PanelRight size={20} />
                </button>
            </div>
        );
    }

    // Show tool configuration if a tool is selected
    if (selectedTool) {
        return (
            <ToolConfigurationView
                selectedTool={selectedTool}
                onBack={() => onToolSelect?.(null)}
                onToggle={onToggle}
            />
        );
    }

    // Show agent configuration (default view)
    return (
        <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
            {/* Header with Tabs */}
            <div className="shrink-0">
                <div className="flex items-center justify-between p-4 border-b border-gray-100">
                    <div className="flex items-center gap-2">
                        <Settings size={18} className="text-indigo-600" />
                        <span className="font-semibold text-gray-700 truncate">Agent Settings</span>
                    </div>
                    <button onClick={onToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                        <PanelRightClose size={18} />
                    </button>
                </div>
                
                {/* Tab Navigation */}
                <div className="flex border-b border-gray-200">
                    <button
                        onClick={() => setActiveTab("configuration")}
                        className={`flex-1 px-4 py-3 text-sm font-medium transition-colors border-b-2 ${
                            activeTab === "configuration"
                                ? "border-indigo-600 text-indigo-600 bg-indigo-50/50"
                                : "border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50"
                        }`}
                    >
                        <div className="flex items-center justify-center gap-2">
                            <Settings size={16} />
                            <span>Configuration</span>
                        </div>
                    </button>
                    <button
                        onClick={() => setActiveTab("policy")}
                        className={`flex-1 px-4 py-3 text-sm font-medium transition-colors border-b-2 ${
                            activeTab === "policy"
                                ? "border-indigo-600 text-indigo-600 bg-indigo-50/50"
                                : "border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50"
                        }`}
                    >
                        <div className="flex items-center justify-center gap-2">
                            <Shield size={16} />
                            <span>Policy & Compliance</span>
                        </div>
                    </button>
                </div>
            </div>

            {/* Tab Content */}
            <div className="flex-1 overflow-y-auto p-6 min-h-0">
                {activeTab === "configuration" ? (
                    <div className="space-y-6">
                        <AgentBasicForm
                            agentName={agentName}
                            agentDescription={agentDescription}
                            systemPrompt={systemPrompt}
                            inputPlaceholder={inputPlaceholder}
                            conversationStarter={conversationStarter}
                            enableCitations={enableCitations}
                            enableKnowledgeBase={enableKnowledgeBase}
                            allowFileUploads={allowFileUploads}
                            allowedFileTypes={allowedFileTypes}
                            enableHIL={enableHIL}
                            criticalTools={criticalTools}
                            hilTimeoutSeconds={hilTimeoutSeconds}
                            hilApprovalMode={hilApprovalMode}
                            hilCustomRules={hilCustomRules}
                            hilSmartApprovalEnabled={hilSmartApprovalEnabled}
                            hilSmartApprovalConfidenceThreshold={hilSmartApprovalConfidenceThreshold}
                            llmProvider={llmProvider}
                            llmModel={llmModel}
                            onAgentNameChange={setAgentName}
                            onAgentDescriptionChange={setAgentDescription}
                            onSystemPromptChange={setSystemPrompt}
                            onInputPlaceholderChange={setInputPlaceholder}
                            onConversationStarterChange={setConversationStarter}
                            onEnableCitationsChange={setEnableCitations}
                            onEnableKnowledgeBaseChange={setEnableKnowledgeBase}
                            onAllowFileUploadsChange={setAllowFileUploads}
                            onAllowedFileTypesChange={setAllowedFileTypes}
                            onEnableHILChange={setEnableHIL}
                            onCriticalToolsChange={setCriticalTools}
                            onHilTimeoutSecondsChange={setHilTimeoutSeconds}
                            onHilApprovalModeChange={setHilApprovalMode}
                            onHilCustomRulesChange={setHilCustomRules}
                            onHilSmartApprovalEnabledChange={setHilSmartApprovalEnabled}
                            onHilSmartApprovalConfidenceThresholdChange={setHilSmartApprovalConfidenceThreshold}
                            onLlmProviderChange={setLlmProvider}
                            onLlmModelChange={setLlmModel}
                            modelOptions={MODEL_OPTIONS}
                        />

                        <SelectedToolsSummary selectedTools={selectedTools} />

                        <SelectedSubagentsSummary selectedSubagents={selectedSubagents} />

                        <OAuthConnectionsSection
                            selectedTools={selectedTools}
                            selectedSubagents={selectedSubagents}
                            connectionMappings={connectionMappings}
                            onConnectionMappingsChange={setConnectionMappings}
                        />

                        {enableKnowledgeBase && (
                            <KnowledgeBaseSection
                                createdAgentId={createdAgentId}
                                selectedKnowledgeSourceTools={selectedKnowledgeSourceTools}
                                onSelectedKnowledgeSourceToolsChange={setSelectedKnowledgeSourceTools}
                                pendingFiles={pendingFiles}
                                onPendingFilesChange={setPendingFiles}
                            />
                        )}

                        <CreateAgentButton
                            agentName={agentName}
                            agentDescription={agentDescription}
                            systemPrompt={systemPrompt}
                            inputPlaceholder={inputPlaceholder}
                            conversationStarter={conversationStarter}
                            enableCitations={enableCitations}
                            enableKnowledgeBase={enableKnowledgeBase}
                            allowFileUploads={allowFileUploads}
                            allowedFileTypes={allowedFileTypes}
                            enableHIL={enableHIL}
                            criticalTools={criticalTools}
                            hilTimeoutSeconds={hilTimeoutSeconds}
                            hilApprovalMode={hilApprovalMode}
                            hilCustomRules={hilCustomRules}
                            hilSmartApprovalEnabled={hilSmartApprovalEnabled}
                            hilSmartApprovalConfidenceThreshold={hilSmartApprovalConfidenceThreshold}
                            policyConfig={policyConfig}
                            llmProvider={llmProvider}
                            llmModel={llmModel}
                            selectedTools={selectedTools}
                            selectedSubagents={selectedSubagents}
                            connectionMappings={connectionMappings}
                            createdAgentId={createdAgentId}
                            isCreating={isCreating}
                            userId={user?.id}
                            selectedKnowledgeSourceTools={selectedKnowledgeSourceTools}
                            pendingFiles={pendingFiles}
                            onAgentCreated={(agentId) => {
                                setCreatedAgentId(agentId);
                                onAgentCreated?.(agentId);
                            }}
                            onIsCreatingChange={setIsCreating}
                            onCreatedAgentIdChange={setCreatedAgentId}
                            onPendingFilesChange={setPendingFiles}
                        />
                    </div>
                ) : (
                    <PolicyConfiguration
                        policyConfig={policyConfig}
                        onPolicyConfigChange={setPolicyConfig}
                    />
                )}
            </div>
        </div>
    );
};

export default AgentBuilderConfigPanel;
