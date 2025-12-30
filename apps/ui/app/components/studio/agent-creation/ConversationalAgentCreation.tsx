"use client";

import { FC, useState, useCallback, useEffect } from "react";
import { Bot, Loader2, CheckCircle2, Sparkles } from "lucide-react";
import { useCreateWorkflow, useWorkflowPlan, useProcessComments, useApprovePlan, useProvideCredentials, useCreateAgent } from "@/lib/hooks/use-agents";
import { CommentableSection } from "./CommentableSection";
import { CommentableToolItem } from "./CommentableToolItem";
import { CommentableSubAgentItem } from "./CommentableSubAgentItem";
import { DiffView } from "./DiffView";
import type { AgentPlan } from "@/lib/api/agent-factory";

interface ConversationalAgentCreationProps {
    onAgentCreated?: (agentId: string) => void;
    userId?: string;
}

interface Comment {
    targetId: string;
    text: string;
    timestamp: string;
}

export const ConversationalAgentCreation: FC<ConversationalAgentCreationProps> = ({
    onAgentCreated,
    userId = "user-123",
}) => {
    const [prompt, setPrompt] = useState("");
    const [workflowId, setWorkflowId] = useState<string | null>(null);
    const [comments, setComments] = useState<Record<string, Comment[]>>({});
    const [pendingComments, setPendingComments] = useState<Comment[]>([]);
    const [showDiff, setShowDiff] = useState(false);
    const [diff, setDiff] = useState<any>(null);
    const [credentialRequirements, setCredentialRequirements] = useState<any[]>([]);
    const [credentials, setCredentials] = useState<any>({});
    const [createdAgent, setCreatedAgent] = useState<any>(null);
    const [isMac, setIsMac] = useState(false);

    useEffect(() => {
        queueMicrotask(() => {  
            setIsMac(typeof window !== 'undefined' && navigator.platform.includes('Mac'));
        });
    }, []);

    const createWorkflowMutation = useCreateWorkflow();
    const { data: workflowData } = useWorkflowPlan(workflowId, !!workflowId);
    const processCommentsMutation = useProcessComments();
    const approvePlanMutation = useApprovePlan();
    const provideCredentialsMutation = useProvideCredentials();
    const createAgentMutation = useCreateAgent();

    const plan = workflowData?.plan as AgentPlan | null;

    const handleSubmitPrompt = () => {
        if (!prompt.trim()) return;

        createWorkflowMutation.mutate(
            { prompt: prompt.trim(), userId },
            {
                onSuccess: (response) => {
                    setWorkflowId(response.workflow_id);
                    setPrompt("");
                },
            }
        );
    };

    const handleAddComment = useCallback((targetId: string, commentText: string) => {
        const newComment: Comment = {
            targetId,
            text: commentText,
            timestamp: new Date().toISOString(),
        };

        setPendingComments((prev) => [...prev, newComment]);
        setComments((prev) => ({
            ...prev,
            [targetId]: [...(prev[targetId] || []), newComment],
        }));
    }, []);

    const handleProcessComments = () => {
        if (!workflowId || pendingComments.length === 0) return;

        processCommentsMutation.mutate(
            {
                workflowId,
                comments: pendingComments,
                userId,
            },
            {
                onSuccess: (data) => {
                    setDiff(data.diff);
                    setShowDiff(true);
                    setPendingComments([]);
                    // Clear comments since plan has been updated
                    setComments({});
                    // Plan will be updated via query invalidation
                },
            }
        );
    };

    const handleApprove = () => {
        if (!workflowId) return;

        approvePlanMutation.mutate(
            { workflowId, userId },
            {
                onSuccess: (response) => {
                    setCredentialRequirements(response.credential_requirements || []);
                    
                    if (response.credential_requirements.length === 0) {
                        handleCreateAgent();
                    }
                },
            }
        );
    };

    const handleProvideCredentials = () => {
        if (!workflowId) return;

        provideCredentialsMutation.mutate(
            { workflowId, credentials, userId },
            {
                onSuccess: () => {
                    handleCreateAgent();
                },
            }
        );
    };

    const handleCreateAgent = () => {
        if (!workflowId) return;

        createAgentMutation.mutate(
            { workflowId, userId },
            {
                onSuccess: (response) => {
                    setCreatedAgent(response);
                    onAgentCreated?.(response.agent_id);
                },
            }
        );
    };

    // Initial state - prompt input
    if (!workflowId && !createWorkflowMutation.isPending) {
        return (
            <div className="h-full flex flex-col bg-gradient-to-b from-gray-50/50 to-white">
                <div className="flex-1 overflow-y-auto">
                    <div className="max-w-3xl mx-auto px-8 py-12">
                        {/* Header Section */}
                        <div className="text-center mb-12">
                            <div className="inline-flex items-center justify-center w-20 h-20 bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 rounded-3xl shadow-xl shadow-indigo-500/25 mb-6 relative">
                                <Sparkles size={40} className="text-white relative z-10" />
                                <div className="absolute inset-0 bg-gradient-to-br from-white/20 to-transparent rounded-3xl"></div>
                            </div>
                            <h1 className="text-3xl font-bold text-gray-900 mb-3 tracking-tight">
                                Create Your AI Agent
                            </h1>
                            <p className="text-base text-gray-600 max-w-xl mx-auto leading-relaxed">
                                Describe what you want your agent to do. Our AI will analyze your request and create a custom agent tailored to your needs.
                            </p>
                        </div>

                        {/* Input Section */}
                        <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-6 space-y-4">
                            <div className="flex items-center gap-2 mb-2">
                                <div className="w-2 h-2 rounded-full bg-indigo-500"></div>
                                <label className="text-sm font-semibold text-gray-700">
                                    What should your agent do?
                                </label>
                            </div>
                            
                            <div className="relative">
                                <textarea
                                    value={prompt}
                                    onChange={(e) => setPrompt(e.target.value)}
                                    placeholder="e.g., Create an agent that tracks my todos and syncs with Notion..."
                                    className="w-full min-h-[160px] px-5 py-4 bg-gray-50/50 border-2 border-gray-200 rounded-xl focus:border-indigo-400 focus:ring-4 focus:ring-indigo-500/10 outline-none resize-none text-sm text-gray-900 placeholder:text-gray-400 transition-all duration-200 hover:border-gray-300"
                                    onKeyDown={(e) => {
                                        if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                                            e.preventDefault();
                                            handleSubmitPrompt();
                                        }
                                    }}
                                />
                                <div className="absolute bottom-3 right-3 flex items-center gap-2 text-xs text-gray-400">
                                    <kbd className="px-2 py-1 bg-gray-100 border border-gray-200 rounded text-[10px] font-mono">
                                        {isMac ? '⌘' : 'Ctrl'}
                                    </kbd>
                                    <span>+</span>
                                    <kbd className="px-2 py-1 bg-gray-100 border border-gray-200 rounded text-[10px] font-mono">Enter</kbd>
                                    <span>to submit</span>
                                </div>
                            </div>

                            {/* Example Prompts */}
                            <div className="pt-2">
                                <p className="text-xs font-medium text-gray-500 mb-2">Example prompts:</p>
                                <div className="flex flex-wrap gap-2">
                                    {[
                                        "Track todos and sync with Notion",
                                        "Draft RFPs for cloud services",
                                        "Analyze customer feedback",
                                        "Manage email workflows"
                                    ].map((example, idx) => (
                                        <button
                                            key={idx}
                                            onClick={() => setPrompt(example)}
                                            className="px-3 py-1.5 text-xs font-medium text-gray-600 bg-gray-100 hover:bg-gray-200 border border-gray-200 rounded-lg transition-colors"
                                        >
                                            {example}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        </div>

                        {/* Action Button */}
                        <div className="mt-6">
                            <button
                                onClick={handleSubmitPrompt}
                                disabled={createWorkflowMutation.isPending || !prompt.trim()}
                                className="w-full group relative flex items-center justify-center gap-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl py-4 px-6 font-semibold text-sm shadow-lg shadow-indigo-500/25 hover:shadow-xl hover:shadow-indigo-500/30 hover:from-indigo-700 hover:to-purple-700 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:shadow-lg disabled:hover:shadow-indigo-500/25 overflow-hidden"
                            >
                                <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/10 to-white/0 translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-1000"></div>
                                {createWorkflowMutation.isPending ? (
                                    <>
                                        <Loader2 size={20} className="animate-spin relative z-10" />
                                        <span className="relative z-10">Analyzing your request...</span>
                                    </>
                                ) : (
                                    <>
                                        <Sparkles size={20} className="relative z-10" />
                                        <span className="relative z-10">Generate Agent Plan</span>
                                    </>
                                )}
                            </button>
                        </div>

                        {/* Info Section */}
                        <div className="mt-8 pt-6 border-t border-gray-100">
                            <div className="grid grid-cols-3 gap-6 text-center">
                                <div>
                                    <div className="w-10 h-10 bg-indigo-100 rounded-xl flex items-center justify-center mx-auto mb-2">
                                        <Bot size={20} className="text-indigo-600" />
                                    </div>
                                    <p className="text-xs font-medium text-gray-700 mb-1">AI-Powered</p>
                                    <p className="text-xs text-gray-500">Intelligent agent creation</p>
                                </div>
                                <div>
                                    <div className="w-10 h-10 bg-purple-100 rounded-xl flex items-center justify-center mx-auto mb-2">
                                        <Sparkles size={20} className="text-purple-600" />
                                    </div>
                                    <p className="text-xs font-medium text-gray-700 mb-1">Customizable</p>
                                    <p className="text-xs text-gray-500">Tailored to your needs</p>
                                </div>
                                <div>
                                    <div className="w-10 h-10 bg-pink-100 rounded-xl flex items-center justify-center mx-auto mb-2">
                                        <CheckCircle2 size={20} className="text-pink-600" />
                                    </div>
                                    <p className="text-xs font-medium text-gray-700 mb-1">Ready to Use</p>
                                    <p className="text-xs text-gray-500">Deploy instantly</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // Loading state
    if (createWorkflowMutation.isPending) {
        return (
            <div className="h-full flex items-center justify-center">
                <div className="text-center space-y-4">
                    <Loader2 size={32} className="animate-spin text-indigo-600 mx-auto" />
                    <p className="text-sm text-gray-500">Analyzing your request...</p>
                </div>
            </div>
        );
    }

    // Success state
    if (createdAgent) {
        return (
            <div className="h-full flex flex-col">
                <div className="flex-1 overflow-y-auto p-6">
                    <div className="max-w-2xl mx-auto space-y-6">
                        <div className="text-center space-y-4">
                            <div className="w-16 h-16 bg-gradient-to-br from-green-500 to-emerald-600 rounded-2xl flex items-center justify-center mx-auto shadow-lg shadow-green-500/20">
                                <CheckCircle2 size={32} className="text-white" />
                            </div>
                            <div>
                                <h3 className="text-lg font-semibold text-gray-900">Agent Created Successfully!</h3>
                                <p className="text-sm text-gray-500 mt-1">Your agent is ready to use</p>
                            </div>
                        </div>

                        <div className="bg-indigo-50 rounded-xl p-4 border border-indigo-100">
                            <div className="flex items-start gap-3">
                                <div className="p-2 bg-indigo-100 rounded-lg">
                                    <Bot size={20} className="text-indigo-600" />
                                </div>
                                <div className="flex-1">
                                    <h4 className="font-semibold text-gray-900">{createdAgent.agent.name}</h4>
                                    <p className="text-sm text-gray-600 mt-1">{createdAgent.agent.description}</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // Plan display state
    if (plan && workflowId) {
        return (
            <div className="h-full flex flex-col">
                <div className="flex-1 overflow-y-auto p-6">
                    <div className="max-w-3xl mx-auto space-y-6">
                        {/* AI Message */}
                        <div className="flex gap-3">
                            <div className="w-8 h-8 rounded-full bg-indigo-100 flex items-center justify-center flex-shrink-0">
                                <Bot size={16} className="text-indigo-600" />
                            </div>
                            <div className="flex-1">
                                <div className="text-sm font-medium text-gray-900 mb-1">AI Assistant</div>
                                <div className="text-sm text-gray-700">
                                    I&apos;ve created a plan for your agent. Review it below and add comments on any section you&apos;d like to change.
                                </div>
                            </div>
                        </div>

                        {/* Plan Display */}
                        <div className="bg-white rounded-lg border border-gray-200 p-6 space-y-6">
                            {/* Agent Name */}
                            <CommentableSection
                                targetId="name"
                                label="Agent Name"
                                value={plan.name}
                                onComment={handleAddComment}
                                comments={comments["name"] || []}
                            />

                            {/* Description */}
                            <CommentableSection
                                targetId="description"
                                label="Description"
                                value={plan.description}
                                onComment={handleAddComment}
                                comments={comments["description"] || []}
                            />

                            {/* Tools */}
                            <div>
                                <div className="text-sm font-medium text-gray-900 mb-3">
                                    Tools ({plan.tools.length})
                                </div>
                                <div className="space-y-2">
                                    {plan.tools.map((tool, idx) => (
                                        <CommentableToolItem
                                            key={idx}
                                            tool={tool}
                                            onComment={handleAddComment}
                                            comments={comments[`tool:${tool.name}`] || []}
                                        />
                                    ))}
                                </div>
                            </div>

                            {/* Sub-agents */}
                            {plan.sub_agents && plan.sub_agents.length > 0 && (
                                <div>
                                    <div className="text-sm font-medium text-gray-900 mb-3">
                                        Sub-agents ({plan.sub_agents.length})
                                    </div>
                                    <div className="space-y-2">
                                        {plan.sub_agents.map((subAgent, idx) => (
                                            <CommentableSubAgentItem
                                                key={idx}
                                                subAgent={subAgent}
                                                onComment={handleAddComment}
                                                comments={comments[`subagent:${subAgent.name}`] || []}
                                            />
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Diff View */}
                            {showDiff && diff && <DiffView diff={diff} />}

                            {/* Process Comments Button */}
                            {pendingComments.length > 0 && (
                                <div className="pt-4 border-t border-gray-200">
                                    <button
                                        onClick={handleProcessComments}
                                        disabled={processCommentsMutation.isPending}
                                        className="w-full flex items-center justify-center gap-2 bg-blue-600 text-white rounded-lg py-2.5 px-4 font-medium hover:bg-blue-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                    >
                                        {processCommentsMutation.isPending ? (
                                            <>
                                                <Loader2 size={18} className="animate-spin" />
                                                <span>Processing comments...</span>
                                            </>
                                        ) : (
                                            <>
                                                <span>Apply {pendingComments.length} Comment{pendingComments.length > 1 ? "s" : ""}</span>
                                            </>
                                        )}
                                    </button>
                                </div>
                            )}

                            {/* Credentials */}
                            {credentialRequirements.length > 0 && (
                                <div className="pt-4 border-t border-gray-200 space-y-4">
                                    <div className="text-sm font-medium text-gray-900">Credentials Required</div>
                                    {credentialRequirements.map((req, idx) => (
                                        <div key={idx} className="space-y-2">
                                            <label className="block text-xs font-medium text-gray-700">
                                                {req.label}
                                            </label>
                                            <input
                                                type={req.input_type === "password" ? "password" : "text"}
                                                placeholder={req.description}
                                                value={credentials[req.name] || ""}
                                                onChange={(e) =>
                                                    setCredentials({ ...credentials, [req.name]: e.target.value })
                                                }
                                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                                            />
                                        </div>
                                    ))}
                                    <button
                                        onClick={handleProvideCredentials}
                                        disabled={provideCredentialsMutation.isPending}
                                        className="w-full flex items-center justify-center gap-2 bg-indigo-600 text-white rounded-lg py-2.5 px-4 font-medium hover:bg-indigo-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                    >
                                        {provideCredentialsMutation.isPending ? (
                                            <>
                                                <Loader2 size={18} className="animate-spin" />
                                                <span>Processing...</span>
                                            </>
                                        ) : (
                                            <span>Continue</span>
                                        )}
                                    </button>
                                </div>
                            )}

                            {/* Approve Button */}
                            {pendingComments.length === 0 && credentialRequirements.length === 0 && (
                                <div className="pt-4 border-t border-gray-200">
                                    <button
                                        onClick={handleApprove}
                                        disabled={approvePlanMutation.isPending}
                                        className="w-full flex items-center justify-center gap-2 bg-indigo-600 text-white rounded-lg py-2.5 px-4 font-medium hover:bg-indigo-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                    >
                                        {approvePlanMutation.isPending ? (
                                            <>
                                                <Loader2 size={18} className="animate-spin" />
                                                <span>Processing...</span>
                                            </>
                                        ) : (
                                            <span>Approve & Continue</span>
                                        )}
                                    </button>
                                </div>
                            )}

                            {/* Creating state */}
                            {createAgentMutation.isPending && (
                                <div className="pt-4 border-t border-gray-200 text-center py-4">
                                    <Loader2 size={24} className="animate-spin text-indigo-600 mx-auto mb-2" />
                                    <p className="text-sm text-gray-500">Creating your agent...</p>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    return null;
};

