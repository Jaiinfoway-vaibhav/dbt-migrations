"use client";

import { FC, useState, useEffect } from "react";
import {
    Bot,
    Sparkles,
    CheckCircle2,
    Loader2,
    AlertCircle,
    ChevronRight,
    Key,
    Wrench,
    Users,
    Shield,
    Edit2,
    X,
    Check,
    ExternalLink,
    FileText,
} from "lucide-react";
import KnowledgeBaseSection from "./components/KnowledgeBaseSection";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUploadAgentDocument } from "@/lib/hooks/use-agent-documents";
import {
    type CredentialRequirement,
    type CredentialsRequest,
    type CreateAgentResponse
} from "@/lib/api/agent-factory";
import {
    useCreateWorkflow,
    useModifyPlan,
    useApprovePlan,
    useProvideCredentials,
    useCreateAgent,
    useWorkflowPlan,
} from "@/lib/hooks/use-agents";

interface AgentCreationPanelProps {
    onAgentCreated?: (agentId: string) => void;
    userId?: string;
}

type WorkflowStep = 
    | "describe"
    | "review"
    | "modify"
    | "credentials"
    | "creating"
    | "success";

const AgentCreationPanel: FC<AgentCreationPanelProps> = ({
    onAgentCreated,
    userId = "user-123"
}) => {
    const [currentStep, setCurrentStep] = useState<WorkflowStep>("describe");
    const [workflowId, setWorkflowId] = useState<string | null>(null);
    const [prompt, setPrompt] = useState("");
    const [credentialRequirements, setCredentialRequirements] = useState<CredentialRequirement[]>([]);
    const [credentials, setCredentials] = useState<CredentialsRequest>({
        smtp: {},
        oauth: {},
        custom: {},
        api_key: {}
    });
    const [createdAgent, setCreatedAgent] = useState<CreateAgentResponse | null>(null);
    const [enableCitations, setEnableCitations] = useState(false);
    const [enableKnowledgeBase, setEnableKnowledgeBase] = useState(false);
    const [modifications, setModifications] = useState<{
        description?: string;
        tools?: any[];
        sub_agents?: any[];
    }>({});
    
    // Knowledge base state
    const [createdAgentId, setCreatedAgentId] = useState<string | null>(null);
    const [pendingFiles, setPendingFiles] = useState<File[]>([]);
    const [selectedKnowledgeSourceTools, setSelectedKnowledgeSourceTools] = useState<SelectedTool[]>([]);
    const uploadMutation = useUploadAgentDocument();

    // Clear knowledge base state when toggle is turned off
    useEffect(() => {
        if (!enableKnowledgeBase) {
            setPendingFiles([]);
            setSelectedKnowledgeSourceTools([]);
        }
    }, [enableKnowledgeBase]);

    // TanStack Query hooks
    const createWorkflowMutation = useCreateWorkflow();
    const modifyPlanMutation = useModifyPlan();
    const approvePlanMutation = useApprovePlan();
    const provideCredentialsMutation = useProvideCredentials();
    const createAgentMutation = useCreateAgent();
    const { data: workflowPlanData } = useWorkflowPlan(workflowId, currentStep === "review" || currentStep === "modify");

    // Extract plan from workflow data
    const plan = workflowPlanData?.plan || null;
    
    // Combined error state from all mutations
    const error = createWorkflowMutation.error?.message ||
                  modifyPlanMutation.error?.message ||
                  approvePlanMutation.error?.message ||
                  provideCredentialsMutation.error?.message ||
                  createAgentMutation.error?.message ||
                  null;

    // Step 1: Describe Agent
    const handleDescribe = () => {
        if (!prompt.trim()) {
            return;
        }

        createWorkflowMutation.mutate(
            { prompt: prompt.trim(), userId },
            {
                onSuccess: (response) => {
                    setWorkflowId(response.workflow_id);
                    setCurrentStep("review");
                },
            }
        );
    };

    // Step 2: Review Plan
    const handleApprove = () => {
        if (!workflowId) return;

        approvePlanMutation.mutate({ workflowId, userId }, {
            onSuccess: (response) => {
                setCredentialRequirements(response.credential_requirements);
                
                // If no credentials needed, proceed directly to creation
                if (response.credential_requirements.length === 0) {
                    setCurrentStep("creating");
                    handleCreateAgent();
                } else {
                    setCurrentStep("credentials");
                }
            },
        });
    };

    // Step 3: Modify Plan
    const handleModify = () => {
        if (!workflowId) return;

        modifyPlanMutation.mutate(
            { workflowId, modifications, userId },
            {
                onSuccess: () => {
                    setModifications({});
                    setCurrentStep("review");
                },
            }
        );
    };

    // Step 4: Provide Credentials
    const handleProvideCredentials = () => {
        if (!workflowId) return;

        provideCredentialsMutation.mutate(
            { workflowId, credentials, userId },
            {
                onSuccess: () => {
                    setCurrentStep("creating");
                    handleCreateAgent();
                },
            }
        );
    };

    // Step 5: Create Agent
    const handleCreateAgent = () => {
        if (!workflowId) return;

        setCurrentStep("creating");

        createAgentMutation.mutate(
            { 
                workflowId, 
                enableCitations, 
                userId,
                hasKnowledgeBase: enableKnowledgeBase,
            },
            {
                onSuccess: async (response) => {
                    setCreatedAgent(response);
                    setCreatedAgentId(response.agent_id);
                    
                    // Upload pending files after agent creation
                    if (pendingFiles.length > 0) {
                        try {
                            for (const file of pendingFiles) {
                                await uploadMutation.mutateAsync({ 
                                    file, 
                                    agentId: response.agent_id 
                                });
                            }
                            setPendingFiles([]); // Clear pending files after upload
                        } catch (error) {
                            console.error("Failed to upload some files:", error);
                            // Continue even if file upload fails - files can be uploaded later
                        }
                    }
                    
                    setCurrentStep("success");
                    onAgentCreated?.(response.agent_id);
                },
                onError: () => {
                    setCurrentStep("credentials");
                },
            }
        );
    };

    const handleReset = () => {
        setCurrentStep("describe");
        setWorkflowId(null);
        setPrompt("");
        setCredentialRequirements([]);
        setCredentials({ smtp: {}, oauth: {}, custom: {}, api_key: {} });
        setCreatedAgent(null);
        setModifications({});
        setCreatedAgentId(null);
        setPendingFiles([]);
        setSelectedKnowledgeSourceTools([]);
    };

    // Render step content
    const renderStepContent = () => {
        switch (currentStep) {
            case "describe":
                return (
                    <div className="space-y-6">
                        <div className="text-center space-y-2">
                            <div className="w-16 h-16 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-2xl flex items-center justify-center mx-auto shadow-lg shadow-indigo-500/20">
                                <Sparkles size={32} className="text-white" />
                            </div>
                            <h3 className="text-xl font-semibold text-gray-900">Create Your AI Agent</h3>
                            <p className="text-sm text-gray-500">
                                Describe what you want your agent to do. We&apos;ll analyze your request and create a custom agent with the right tools and capabilities.
                            </p>
                        </div>

                        <div className="space-y-3">
                            <label className="block text-sm font-medium text-gray-700">
                                What should this agent do?
                            </label>
                            <textarea
                                value={prompt}
                                onChange={(e) => setPrompt(e.target.value)}
                                placeholder="e.g., Create an agent for RFP drafting that can research requirements, analyze documents, and generate professional RFP documents..."
                                className="w-full h-32 px-4 py-3 bg-gray-50 border border-gray-200 rounded-xl focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10 outline-none resize-none text-sm transition-all"
                                onKeyDown={(e) => {
                                    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                                        handleDescribe();
                                    }
                                }}
                            />
                            <p className="text-xs text-gray-400">
                                Press Cmd/Ctrl + Enter to generate plan
                            </p>
                        </div>

                        <button
                            onClick={handleDescribe}
                            disabled={createWorkflowMutation.isPending || !prompt.trim()}
                            className="w-full flex items-center justify-center gap-2 bg-gradient-to-r from-indigo-500 to-purple-600 text-white rounded-xl py-3 px-4 font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {createWorkflowMutation.isPending ? (
                                <>
                                    <Loader2 size={18} className="animate-spin" />
                                    <span>Analyzing your request...</span>
                                </>
                            ) : (
                                <>
                                    <Sparkles size={18} />
                                    <span>Generate Agent Plan</span>
                                </>
                            )}
                        </button>
                    </div>
                );

            case "review":
                return plan ? (
                    <div className="space-y-6">
                        <div className="flex items-center justify-between">
                            <div>
                                <h3 className="text-lg font-semibold text-gray-900">Agent Plan</h3>
                                <p className="text-sm text-gray-500">Review the proposed configuration</p>
                            </div>
                            <button
                                onClick={() => setCurrentStep("modify")}
                                className="flex items-center gap-2 px-3 py-1.5 text-sm text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                            >
                                <Edit2 size={16} />
                                Modify
                            </button>
                        </div>

                        {/* Agent Overview */}
                        <div className="bg-gradient-to-br from-indigo-50 to-purple-50 rounded-xl p-4 border border-indigo-100">
                            <div className="flex items-start gap-3">
                                <div className="p-2 bg-indigo-100 rounded-lg">
                                    <Bot size={20} className="text-indigo-600" />
                                </div>
                                <div className="flex-1">
                                    <h4 className="font-semibold text-gray-900">{plan.name}</h4>
                                    <p className="text-sm text-gray-600 mt-1">{plan.description}</p>
                                </div>
                            </div>
                        </div>

                        {/* Tools */}
                        <div>
                            <div className="flex items-center gap-2 mb-3">
                                <Wrench size={16} className="text-gray-600" />
                                <h4 className="font-semibold text-sm text-gray-900">Tools ({plan.tools.length})</h4>
                            </div>
                            <div className="space-y-2">
                                {plan.tools.map((tool, idx) => (
                                    <div key={idx} className="bg-gray-50 rounded-lg p-3 border border-gray-100">
                                        <div className="flex items-start gap-2">
                                            <div className="p-1 bg-blue-100 rounded">
                                                <Wrench size={14} className="text-blue-600" />
                                            </div>
                                            <div className="flex-1 min-w-0">
                                                <div className="font-medium text-sm text-gray-900">{tool.name}</div>
                                                <div className="text-xs text-gray-600 mt-0.5">{tool.description}</div>
                                            </div>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>

                        {/* Sub-agents */}
                        {plan.sub_agents && plan.sub_agents.length > 0 && (
                            <div>
                                <div className="flex items-center gap-2 mb-3">
                                    <Users size={16} className="text-gray-600" />
                                    <h4 className="font-semibold text-sm text-gray-900">Sub-agents ({plan.sub_agents.length})</h4>
                                </div>
                                <div className="space-y-2">
                                    {plan.sub_agents.map((subagent, idx) => (
                                        <div key={idx} className="bg-gray-50 rounded-lg p-3 border border-gray-100">
                                            <div className="flex items-start gap-2">
                                                <div className="p-1 bg-purple-100 rounded">
                                                    <Users size={14} className="text-purple-600" />
                                                </div>
                                                <div className="flex-1 min-w-0">
                                                    <div className="font-medium text-sm text-gray-900">{subagent.name}</div>
                                                    <div className="text-xs text-gray-600 mt-0.5">{subagent.description}</div>
                                                </div>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        )}

                        {/* Capabilities & Trust Level */}
                        <div className="grid grid-cols-2 gap-3">
                            <div className="bg-gray-50 rounded-lg p-3 border border-gray-100">
                                <div className="text-xs text-gray-500 mb-1">Capabilities</div>
                                <div className="flex flex-wrap gap-1">
                                    {plan.capabilities.map((cap, idx) => (
                                        <span key={idx} className="px-2 py-0.5 bg-indigo-100 text-indigo-700 text-xs rounded-full">
                                            {cap}
                                        </span>
                                    ))}
                                </div>
                            </div>
                            <div className="bg-gray-50 rounded-lg p-3 border border-gray-100">
                                <div className="text-xs text-gray-500 mb-1">Trust Level</div>
                                <div className="flex items-center gap-1">
                                    <Shield size={14} className="text-gray-600" />
                                    <span className="text-sm font-medium text-gray-900 capitalize">{plan.trust_level}</span>
                                </div>
                            </div>
                        </div>

                        {/* Knowledge Base Toggle */}
                        <div className="flex items-center justify-between p-4 bg-gradient-to-r from-blue-50 to-cyan-50 rounded-xl border border-blue-100">
                            <div className="flex-1">
                                <div className="flex items-center gap-2 mb-1">
                                    <FileText size={16} className="text-blue-600" />
                                    <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                        Enable Knowledge Base
                                    </label>
                                </div>
                                <p className="text-xs text-gray-600">
                                    Allow agent to search and use documents from knowledge base
                                </p>
                            </div>
                            <button
                                type="button"
                                onClick={() => setEnableKnowledgeBase(!enableKnowledgeBase)}
                                className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 ${
                                    enableKnowledgeBase ? "bg-blue-600" : "bg-gray-300"
                                }`}
                                role="switch"
                                aria-checked={enableKnowledgeBase}
                            >
                                <span
                                    className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                        enableKnowledgeBase ? "translate-x-6" : "translate-x-1"
                                    }`}
                                />
                            </button>
                        </div>

                        {/* Knowledge Base Section */}
                        {enableKnowledgeBase && (
                            <KnowledgeBaseSection
                                createdAgentId={null} // Not created yet
                                selectedKnowledgeSourceTools={selectedKnowledgeSourceTools}
                                onSelectedKnowledgeSourceToolsChange={setSelectedKnowledgeSourceTools}
                                pendingFiles={pendingFiles}
                                onPendingFilesChange={setPendingFiles}
                            />
                        )}

                        {/* Citations Toggle */}
                        <div className="flex items-center justify-between p-4 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-xl border border-indigo-100">
                            <div className="flex-1">
                                <div className="flex items-center gap-2 mb-1">
                                    <FileText size={16} className="text-indigo-600" />
                                    <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                        Enable Citations
                                    </label>
                                </div>
                                <p className="text-xs text-gray-600">
                                    Show source citations in agent responses when using knowledge base
                                </p>
                            </div>
                            <button
                                type="button"
                                onClick={() => setEnableCitations(!enableCitations)}
                                className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 ${
                                    enableCitations ? "bg-indigo-600" : "bg-gray-300"
                                }`}
                                role="switch"
                                aria-checked={enableCitations}
                            >
                                <span
                                    className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                        enableCitations ? "translate-x-6" : "translate-x-1"
                                    }`}
                                />
                            </button>
                        </div>

                        <div className="flex gap-3 pt-4 border-t border-gray-200">
                            <button
                                onClick={() => setCurrentStep("describe")}
                                className="flex-1 px-4 py-2.5 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl font-medium transition-colors"
                            >
                                Back
                            </button>
                            <button
                                onClick={handleApprove}
                                disabled={approvePlanMutation.isPending}
                                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-indigo-500 to-purple-600 text-white rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {approvePlanMutation.isPending ? (
                                    <>
                                        <Loader2 size={18} className="animate-spin" />
                                        <span>Processing...</span>
                                    </>
                                ) : (
                                    <>
                                        <span>Approve & Continue</span>
                                        <ChevronRight size={18} />
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                ) : null;

            case "modify":
                return plan ? (
                    <div className="space-y-6">
                        <div>
                            <h3 className="text-lg font-semibold text-gray-900">Modify Plan</h3>
                            <p className="text-sm text-gray-500">Make changes to the agent configuration</p>
                        </div>

                        <div className="space-y-3">
                            <label className="block text-sm font-medium text-gray-700">
                                Description
                            </label>
                            <textarea
                                value={modifications.description ?? plan.description}
                                onChange={(e) => setModifications({ ...modifications, description: e.target.value })}
                                className="w-full h-24 px-4 py-3 bg-gray-50 border border-gray-200 rounded-xl focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10 outline-none resize-none text-sm transition-all"
                            />
                        </div>

                        <div className="flex gap-3 pt-4 border-t border-gray-200">
                            <button
                                onClick={() => {
                                    setModifications({});
                                    setCurrentStep("review");
                                }}
                                className="flex-1 px-4 py-2.5 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl font-medium transition-colors"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={handleModify}
                                disabled={modifyPlanMutation.isPending}
                                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-indigo-500 to-purple-600 text-white rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {modifyPlanMutation.isPending ? (
                                    <>
                                        <Loader2 size={18} className="animate-spin" />
                                        <span>Saving...</span>
                                    </>
                                ) : (
                                    <>
                                        <span>Save Changes</span>
                                        <Check size={18} />
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                ) : null;

            case "credentials":
                return (
                    <div className="space-y-6">
                        <div>
                            <h3 className="text-lg font-semibold text-gray-900">Provide Credentials</h3>
                            <p className="text-sm text-gray-500">
                                Some tools require credentials to function properly
                            </p>
                        </div>

                        {credentialRequirements.length === 0 ? (
                            <div className="text-center py-8 space-y-2">
                                <CheckCircle2 size={48} className="text-green-500 mx-auto" />
                                <p className="text-sm text-gray-600">No credentials required!</p>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {credentialRequirements.map((req, idx) => (
                                    <div key={idx} className="bg-gray-50 rounded-xl p-4 border border-gray-200">
                                        <div className="flex items-start gap-3 mb-3">
                                            <div className="p-2 bg-indigo-100 rounded-lg">
                                                <Key size={18} className="text-indigo-600" />
                                            </div>
                                            <div className="flex-1">
                                                <div className="font-medium text-sm text-gray-900">{req.label}</div>
                                                <div className="text-xs text-gray-600 mt-1">{req.description}</div>
                                            </div>
                                            {req.required && (
                                                <span className="px-2 py-0.5 bg-red-100 text-red-700 text-xs rounded-full">
                                                    Required
                                                </span>
                                            )}
                                        </div>
                                        <input
                                            type={req.input_type === "password" ? "password" : req.input_type === "url" ? "url" : "text"}
                                            placeholder={`Enter ${req.label.toLowerCase()}`}
                                            value={
                                                credentials.api_key[req.name] || 
                                                credentials.oauth[req.name] || 
                                                credentials.custom[req.name] || 
                                                ""
                                            }
                                            onChange={(e) => {
                                                if (req.type === "api_key") {
                                                    setCredentials({
                                                        ...credentials,
                                                        api_key: { ...credentials.api_key, [req.name]: e.target.value }
                                                    });
                                                } else if (req.type === "oauth") {
                                                    setCredentials({
                                                        ...credentials,
                                                        oauth: { ...credentials.oauth, [req.name]: e.target.value }
                                                    });
                                                } else {
                                                    setCredentials({
                                                        ...credentials,
                                                        custom: { ...credentials.custom, [req.name]: e.target.value }
                                                    });
                                                }
                                            }}
                                            className="w-full px-4 py-2.5 bg-white border border-gray-200 rounded-lg focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10 outline-none text-sm transition-all"
                                        />
                                    </div>
                                ))}
                            </div>
                        )}

                        <div className="flex gap-3 pt-4 border-t border-gray-200">
                            <button
                                onClick={() => setCurrentStep("review")}
                                className="flex-1 px-4 py-2.5 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl font-medium transition-colors"
                            >
                                Back
                            </button>
                            <button
                                onClick={handleProvideCredentials}
                                disabled={provideCredentialsMutation.isPending}
                                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-indigo-500 to-purple-600 text-white rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {provideCredentialsMutation.isPending ? (
                                    <>
                                        <Loader2 size={18} className="animate-spin" />
                                        <span>Processing...</span>
                                    </>
                                ) : (
                                    <>
                                        <span>Continue</span>
                                        <ChevronRight size={18} />
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                );

            case "creating":
                return (
                    <div className="text-center py-12 space-y-4">
                        <div className="w-16 h-16 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-2xl flex items-center justify-center mx-auto shadow-lg shadow-indigo-500/20">
                            <Loader2 size={32} className="text-white animate-spin" />
                        </div>
                        <div>
                            <h3 className="text-lg font-semibold text-gray-900">Creating Your Agent</h3>
                            <p className="text-sm text-gray-500 mt-1">
                                {createAgentMutation.isPending
                                    ? "Setting up tools, sub-agents, and configurations..."
                                    : "Almost done..."}
                            </p>
                        </div>
                    </div>
                );

            case "success":
                return createdAgent ? (
                    <div className="space-y-6">
                        <div className="text-center space-y-4">
                            <div className="w-16 h-16 bg-gradient-to-br from-green-500 to-emerald-600 rounded-2xl flex items-center justify-center mx-auto shadow-lg shadow-green-500/20">
                                <CheckCircle2 size={32} className="text-white" />
                            </div>
                            <div>
                                <h3 className="text-lg font-semibold text-gray-900">Agent Created Successfully!</h3>
                                <p className="text-sm text-gray-500 mt-1">
                                    Your agent is ready to use
                                </p>
                            </div>
                        </div>

                        <div className="bg-gradient-to-br from-indigo-50 to-purple-50 rounded-xl p-4 border border-indigo-100">
                            <div className="flex items-start gap-3">
                                <div className="p-2 bg-indigo-100 rounded-lg">
                                    <Bot size={20} className="text-indigo-600" />
                                </div>
                                <div className="flex-1">
                                    <h4 className="font-semibold text-gray-900">{createdAgent.agent.name}</h4>
                                    <p className="text-sm text-gray-600 mt-1">{createdAgent.agent.description}</p>
                                    <div className="flex items-center gap-4 mt-3 text-xs text-gray-500">
                                        <span>{createdAgent.agent.tools_count} tools</span>
                                        <span>{createdAgent.agent.sub_agents_count} sub-agents</span>
                                        {(pendingFiles.length > 0 || selectedKnowledgeSourceTools.length > 0) && (
                                            <span className="flex items-center gap-1 text-indigo-600">
                                                <FileText size={12} />
                                                Knowledge Base
                                            </span>
                                        )}
                                    </div>
                                </div>
                            </div>
                        </div>
                        
                        {/* Show knowledge base upload status if files were uploaded */}
                        {createdAgentId && (pendingFiles.length === 0 && uploadMutation.isSuccess) && (
                            <div className="bg-green-50 border border-green-200 rounded-xl p-3">
                                <div className="flex items-center gap-2">
                                    <CheckCircle2 size={16} className="text-green-600" />
                                    <p className="text-xs text-green-800">
                                        Knowledge base documents uploaded successfully. Your agent can now search its knowledge base.
                                    </p>
                                </div>
                            </div>
                        )}

                        <div className="flex gap-3">
                            <button
                                onClick={handleReset}
                                className="flex-1 px-4 py-2.5 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl font-medium transition-colors"
                            >
                                Create Another
                            </button>
                            <button
                                onClick={() => onAgentCreated?.(createdAgent.agent_id)}
                                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-indigo-500 to-purple-600 text-white rounded-xl font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20"
                            >
                                <span>View Agent</span>
                                <ExternalLink size={18} />
                            </button>
                        </div>
                    </div>
                ) : null;

            default:
                return null;
        }
    };

    return (
        <div className="h-full flex flex-col">
            {/* Progress Steps */}
            <div className="px-4 py-3 border-b border-gray-100 bg-gray-50/50">
                <div className="flex items-center justify-between text-xs">
                    {[
                        { step: "describe", label: "Describe" },
                        { step: "review", label: "Review" },
                        { step: "credentials", label: "Credentials" },
                        { step: "creating", label: "Creating" },
                        { step: "success", label: "Done" }
                    ].map((item, idx, arr) => {
                        const stepIndex = ["describe", "review", "credentials", "creating", "success"].indexOf(currentStep);
                        const isActive = idx <= stepIndex;
                        const isCurrent = idx === stepIndex;

                        return (
                            <div key={item.step} className="flex items-center flex-1">
                                <div className="flex items-center gap-2 flex-1">
                                    <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-medium transition-all ${
                                        isActive
                                            ? "bg-indigo-600 text-white"
                                            : "bg-gray-200 text-gray-500"
                                    }`}>
                                        {isActive && !isCurrent ? (
                                            <Check size={12} />
                                        ) : (
                                            idx + 1
                                        )}
                                    </div>
                                    <span className={`text-xs font-medium ${
                                        isCurrent ? "text-indigo-600" : isActive ? "text-gray-700" : "text-gray-400"
                                    }`}>
                                        {item.label}
                                    </span>
                                </div>
                                {idx < arr.length - 1 && (
                                    <div className={`h-0.5 flex-1 mx-2 ${
                                        isActive ? "bg-indigo-600" : "bg-gray-200"
                                    }`} />
                                )}
                            </div>
                        );
                    })}
                </div>
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto p-6">
                {error && (
                    <div className="mb-4 bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3">
                        <AlertCircle size={20} className="text-red-600 shrink-0 mt-0.5" />
                        <div className="flex-1">
                            <div className="font-medium text-sm text-red-900">Error</div>
                            <div className="text-sm text-red-700 mt-1">{error}</div>
                        </div>
                        <button
                            onClick={() => {
                                // Clear errors from all mutations
                                createWorkflowMutation.reset();
                                modifyPlanMutation.reset();
                                approvePlanMutation.reset();
                                provideCredentialsMutation.reset();
                                createAgentMutation.reset();
                            }}
                            className="text-red-400 hover:text-red-600"
                        >
                            <X size={18} />
                        </button>
                    </div>
                )}

                {renderStepContent()}
            </div>
        </div>
    );
};

export default AgentCreationPanel;


