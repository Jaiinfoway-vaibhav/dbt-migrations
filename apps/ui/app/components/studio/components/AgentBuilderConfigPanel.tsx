import { PanelRight, PanelRightClose, Settings, Shield, Database, RefreshCw, Trash2, Loader2, Plus } from "lucide-react";
import { forwardRef, useState, useEffect, useRef, useImperativeHandle } from "react";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUser } from "@clerk/nextjs";
import ToolConfigurationView from "./ToolConfigurationView";
import AgentBasicForm from "./AgentBasicForm";
import SelectedToolsSummary from "./SelectedToolsSummary";
import SelectedSubagentsSummary from "./SelectedSubagentsSummary";
import SubagentConfigurationModal from "./SubagentConfigurationModal";
import OAuthConnectionsSection from "./OAuthConnectionsSection";
import KnowledgeBaseSection from "./KnowledgeBaseSection";
import CreateAgentButton from "./CreateAgentButton";
import PolicyConfiguration, { PolicyConfig } from "./PolicyConfiguration";
import { seedClaims, clearSeededClaims, getSeededClaimsStats } from "@/lib/api/agent_factory";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { SelectedSubagent } from "../AgentBuilderExplorer";

// Agent Builder Configuration Panel
interface AgentBuilderConfigPanelProps {
    isCollapsed: boolean;
    onToggle: () => void;
    selectedTool?: SelectedTool | null;
    selectedTools?: SelectedTool[];
    selectedSubagents?: SelectedSubagent[];
    onSubagentsChange?: (subagents: SelectedSubagent[]) => void;
    onAgentCreated?: (agentId: string) => void;
    onToolSelect?: (tool: SelectedTool | null) => void;
    suggestedAgentConfig?: {
        agent_name?: string;
        agent_description?: string;
        system_prompt?: string;
    } | null;
    // New props for Edit mode
    initialMetadata?: any; // Make it flexible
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

const AgentBuilderConfigPanel = forwardRef<any, AgentBuilderConfigPanelProps>(({
    isCollapsed,
    onToggle,
    selectedTool,
    selectedTools = [],
    selectedSubagents = [],
    onSubagentsChange,
    onAgentCreated,
    onToolSelect,
    suggestedAgentConfig,
    initialMetadata,
}, ref) => {
    const [showSubagentModal, setShowSubagentModal] = useState(false);
    const [editingSubagent, setEditingSubagent] = useState<SelectedSubagent | null>(null);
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
    
    // Claims seeding
    const queryClient = useQueryClient();
    const [showClaimsSeeder, setShowClaimsSeeder] = useState(true);
    const userIdForClaims = user?.id || "user-123";
    const seedClaimsMutation = useMutation({
        mutationFn: ({ count, clearExisting }: { count: number; clearExisting: boolean }) => 
            seedClaims(count, clearExisting, userIdForClaims),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["seededClaimsStats"] });
        },
    });
    const clearClaimsMutation = useMutation({
        mutationFn: () => clearSeededClaims(userIdForClaims),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["seededClaimsStats"] });
        },
    });
    const { data: claimsStats } = useQuery({
        queryKey: ["seededClaimsStats", userIdForClaims],
        queryFn: () => getSeededClaimsStats(userIdForClaims),
        enabled: showClaimsSeeder,
    });

    // Track if we're initializing to prevent triggering onChange during init
    const isInitializingRef = useRef(false);
    const prevInitialMetadataRef = useRef(initialMetadata);

    // Initialize from initialMetadata (for Edit mode)
    useEffect(() => {
        // Check if initialMetadata has changed (new agent opened)
        const hasMetadataChanged = initialMetadata !== prevInitialMetadataRef.current;

        if (initialMetadata && (hasMetadataChanged || !isInitializingRef.current)) {
            isInitializingRef.current = true;
            setInputPlaceholder(initialMetadata.input_placeholder || "");
            setConversationStarter(initialMetadata.conversation_starter || "");
            setEnableCitations(initialMetadata.enable_citations);
            setAllowFileUploads(initialMetadata.allow_file_uploads);
            setAllowedFileTypes(initialMetadata.allowed_file_types);
            setEnableHIL(initialMetadata.enable_hil);
            setCriticalTools(initialMetadata.critical_tools);
            setHilTimeoutSeconds(initialMetadata.hil_timeout_seconds);
            setHilApprovalMode(initialMetadata.hil_approval_mode);
            setHilCustomRules(initialMetadata.hil_custom_rules);
            setHilSmartApprovalEnabled(initialMetadata.hil_smart_approval_enabled);
            setHilSmartApprovalConfidenceThreshold(initialMetadata.hil_smart_approval_confidence_threshold);
            if (initialMetadata.policy_config) {
                setPolicyConfig(initialMetadata.policy_config);
            }
            prevInitialMetadataRef.current = initialMetadata;

            // Use setTimeout to mark initialization complete after all state updates
            setTimeout(() => {
                isInitializingRef.current = false;
            }, 0);
        }
    }, [initialMetadata]);

    // Expose metadata state via ref for parent to access on save
    useImperativeHandle(ref, () => ({
        getMetadataState: () => ({
            input_placeholder: inputPlaceholder || null,
            conversation_starter: conversationStarter || null,
            enable_citations: enableCitations,
            allow_file_uploads: allowFileUploads,
            allowed_file_types: allowedFileTypes,
            enable_hil: enableHIL,
            critical_tools: criticalTools,
            hil_timeout_seconds: hilTimeoutSeconds,
            hil_approval_mode: hilApprovalMode,
            hil_custom_rules: hilCustomRules,
            hil_smart_approval_enabled: hilSmartApprovalEnabled,
            hil_smart_approval_confidence_threshold: hilSmartApprovalConfidenceThreshold,
            policy_config: policyConfig,
        }),
    }), [
        inputPlaceholder,
        conversationStarter,
        enableCitations,
        allowFileUploads,
        allowedFileTypes,
        enableHIL,
        criticalTools,
        hilTimeoutSeconds,
        hilApprovalMode,
        hilCustomRules,
        hilSmartApprovalEnabled,
        hilSmartApprovalConfidenceThreshold,
        policyConfig,
    ]);

    // Clear knowledge base state when toggle is turned off
    const prevEnableKnowledgeBase = useRef(enableKnowledgeBase);
    useEffect(() => {
        if (prevEnableKnowledgeBase.current && !enableKnowledgeBase) {
            // Only clear when transitioning from enabled to disabled
            // This is intentional - we want to clear state when the toggle is turned off
            queueMicrotask(() => {
                setPendingFiles([]);
                setSelectedKnowledgeSourceTools([]);
            });
        }
        prevEnableKnowledgeBase.current = enableKnowledgeBase;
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
                            selectedTools={selectedTools}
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

                        <div>
                            <div className="flex items-center justify-between mb-2">
                                <label className="block text-sm font-medium text-gray-700">
                                    Subagents
                                </label>
                                {onSubagentsChange && (
                                    <button
                                        onClick={() => {
                                            setEditingSubagent(null);
                                            setShowSubagentModal(true);
                                        }}
                                        className="flex items-center gap-1 px-3 py-1.5 text-sm bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors"
                                    >
                                        <Plus size={14} />
                                        Create
                                    </button>
                                )}
                            </div>
                            <SelectedSubagentsSummary 
                                selectedSubagents={selectedSubagents || []} 
                                onSubagentsChange={onSubagentsChange}
                            />
                        </div>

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

                        {/* Claims Seeder - Always visible for test data seeding */}
                        <div className="p-4 bg-gradient-to-r from-amber-50 to-orange-50 rounded-xl border border-amber-200">
                            <div className="flex items-center justify-between mb-3">
                                <div className="flex items-center gap-2">
                                    <Database size={18} className="text-amber-600" />
                                    <h4 className="text-sm font-semibold text-gray-900">Test Data Seeding</h4>
                                </div>
                                <button
                                    onClick={() => setShowClaimsSeeder(!showClaimsSeeder)}
                                    className="text-xs text-amber-600 hover:text-amber-700 font-medium"
                                >
                                    {showClaimsSeeder ? "Hide" : "Show"}
                                </button>
                            </div>
                            
                            {showClaimsSeeder && (
                                <div className="space-y-3">
                                    {claimsStats && (
                                        <div className="text-xs text-gray-600 bg-white p-2 rounded border border-amber-100">
                                            <div className="flex justify-between mb-1">
                                                <span>Total Seeded Claims:</span>
                                                <span className="font-semibold">{claimsStats.total_seeded}</span>
                                            </div>
                                            <div className="flex justify-between mb-1">
                                                <span>Total Amount:</span>
                                                <span className="font-semibold">${claimsStats.total_amount.toFixed(2)}</span>
                                            </div>
                                            <div className="text-xs text-gray-500 mt-1">
                                                By Status: {Object.entries(claimsStats.by_status).map(([status, count]) => `${status}: ${count}`).join(", ")}
                                            </div>
                                        </div>
                                    )}
                                    
                                    <div className="flex gap-2">
                                        <button
                                            onClick={() => seedClaimsMutation.mutate({ count: 20, clearExisting: true })}
                                            disabled={seedClaimsMutation.isPending}
                                            className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-amber-600 text-white rounded-lg text-sm font-medium hover:bg-amber-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                                        >
                                            {seedClaimsMutation.isPending ? (
                                                <>
                                                    <Loader2 size={14} className="animate-spin" />
                                                    <span>Seeding...</span>
                                                </>
                                            ) : (
                                                <>
                                                    <RefreshCw size={14} />
                                                    <span>Seed Claims (20)</span>
                                                </>
                                            )}
                                        </button>
                                        <button
                                            onClick={() => clearClaimsMutation.mutate()}
                                            disabled={clearClaimsMutation.isPending}
                                            className="flex items-center justify-center gap-2 px-3 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                                        >
                                            {clearClaimsMutation.isPending ? (
                                                <Loader2 size={14} className="animate-spin" />
                                            ) : (
                                                <Trash2 size={14} />
                                            )}
                                        </button>
                                    </div>
                                    
                                    {(seedClaimsMutation.isSuccess || clearClaimsMutation.isSuccess) && (
                                        <div className="text-xs text-green-600 bg-green-50 p-2 rounded border border-green-200">
                                            {seedClaimsMutation.isSuccess && `✅ Seeded ${seedClaimsMutation.data?.inserted} claims`}
                                            {clearClaimsMutation.isSuccess && `✅ Cleared ${clearClaimsMutation.data?.deleted} claims`}
                                        </div>
                                    )}
                                    
                                    {(seedClaimsMutation.isError || clearClaimsMutation.isError) && (
                                        <div className="text-xs text-red-600 bg-red-50 p-2 rounded border border-red-200">
                                            Error: {seedClaimsMutation.error?.message || clearClaimsMutation.error?.message}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>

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

                {/* Subagent Configuration Modal */}
                {showSubagentModal && onSubagentsChange && (
                    <SubagentConfigurationModal
                        isOpen={showSubagentModal}
                        onClose={() => {
                            setShowSubagentModal(false);
                            setEditingSubagent(null);
                        }}
                        subagent={editingSubagent}
                        onSave={(subagent) => {
                            if (editingSubagent) {
                                const index = (selectedSubagents || []).findIndex(sa => sa.id === editingSubagent.id);
                                if (index !== -1) {
                                    const updated = [...(selectedSubagents || [])];
                                    updated[index] = subagent;
                                    onSubagentsChange(updated);
                                }
                            } else {
                                onSubagentsChange([...(selectedSubagents || []), subagent]);
                            }
                            setShowSubagentModal(false);
                            setEditingSubagent(null);
                        }}
                        existingSubagents={selectedSubagents || []}
                    />
                )}
            </div>
        </div>
    );
});

AgentBuilderConfigPanel.displayName = "AgentBuilderConfigPanel";

export default AgentBuilderConfigPanel;
