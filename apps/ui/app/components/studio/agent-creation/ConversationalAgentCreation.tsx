"use client";

import { FC, useState, useCallback, useEffect } from "react";
import { Bot, Loader2, CheckCircle2, Sparkles } from "lucide-react";
import { useCreateWorkflow, useWorkflowPlan, useProcessComments, useApprovePlan, useProvideCredentials, useCreateAgent } from "@/lib/hooks/use-agents";
import { CommentableSection } from "./CommentableSection";
import { CommentableToolItem } from "./CommentableToolItem";
import { CommentableSubAgentItem } from "./CommentableSubAgentItem";
import { DiffView } from "./DiffView";
import type { AgentPlan } from "@/lib/api/agent_factory";

interface ConversationalAgentCreationProps {
    onAgentCreated?: (agentId: string) => void;
    userId?: string;
    sessionId?: string;
}

interface Comment {
    targetId: string;
    text: string;
    timestamp: string;
}

export const ConversationalAgentCreation: FC<ConversationalAgentCreationProps> = ({
    onAgentCreated,
    userId = "user-123",
    sessionId,
}) => {
    const [prompt, setPrompt] = useState("");
    const [workflowId, setWorkflowId] = useState<string | null>(null);
    const [clarificationQuestions, setClarificationQuestions] = useState<string[]>([]);
    const [contextSummary, setContextSummary] = useState<string | null>(null);
    const [needsClarification, setNeedsClarification] = useState(false);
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
            { prompt: prompt.trim(), userId, sessionId },
            {
                onSuccess: (response) => {
                    setWorkflowId(response.workflow_id);
                    
                    // Check if clarification is needed
                    if (response.state === "needs_clarification") {
                        setNeedsClarification(true);
                        setClarificationQuestions(response.questions || []);
                        setContextSummary(response.context_summary || null);
                        // Keep prompt in input so user can refine it
                    } else {
                        // Plan generated successfully
                        setNeedsClarification(false);
                        setClarificationQuestions([]);
                        setContextSummary(null);
                        setPrompt("");
                    }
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

    // Clarification needed state
    if (needsClarification && clarificationQuestions.length > 0) {
        return (
            <div className="h-full flex flex-col bg-gradient-to-b from-gray-50/50 to-white overflow-hidden">
                <div className="flex-1 overflow-y-auto">
                    <div className="max-w-3xl mx-auto px-4 md:px-8 py-6 md:py-12">
                        {/* Header Section */}
                        <div className="text-center mb-6 md:mb-12">
                            <div className="inline-flex items-center justify-center w-16 h-16 md:w-20 md:h-20 bg-gradient-to-br from-amber-500 via-orange-500 to-red-500 rounded-2xl md:rounded-3xl shadow-xl shadow-amber-500/25 mb-4 md:mb-6 relative shrink-0">
                                <Bot size={32} className="md:w-10 md:h-10 text-white relative z-10" />
                                <div className="absolute inset-0 bg-gradient-to-br from-white/20 to-transparent rounded-2xl md:rounded-3xl"></div>
                            </div>
                            <h1 className="text-2xl md:text-3xl font-bold text-gray-900 mb-2 md:mb-3 tracking-tight px-2">
                                Need More Information
                            </h1>
                            <p className="text-sm md:text-base text-gray-600 max-w-xl mx-auto leading-relaxed px-2">
                                To create the best agent for you, I need a bit more detail:
                            </p>
                        </div>

                        {/* Context Summary */}
                        {contextSummary && (
                            <div className="mb-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
                                <p className="text-sm text-blue-800">
                                    <strong>What I understand so far:</strong> {contextSummary}
                                </p>
                            </div>
                        )}

                        {/* Questions */}
                        <div className="bg-white rounded-xl md:rounded-2xl border border-gray-200 shadow-sm p-4 md:p-6 space-y-4">
                            <div className="flex items-center gap-2 mb-2">
                                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-amber-500 shrink-0"></div>
                                <label className="text-xs md:text-sm font-semibold text-gray-700">
                                    Questions:
                                </label>
                            </div>
                            
                            <ul className="space-y-3">
                                {clarificationQuestions.map((question, idx) => (
                                    <li key={idx} className="flex items-start gap-3">
                                        <span className="text-amber-600 font-semibold mt-1">{idx + 1}.</span>
                                        <p className="text-sm text-gray-700 flex-1">{question}</p>
                                    </li>
                                ))}
                            </ul>
                        </div>

                        {/* Input Section */}
                        <div className="mt-6 bg-white rounded-xl md:rounded-2xl border border-gray-200 shadow-sm p-4 md:p-6 space-y-3 md:space-y-4">
                            <div className="flex items-center gap-2 mb-1 md:mb-2">
                                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-indigo-500 shrink-0"></div>
                                <label className="text-xs md:text-sm font-semibold text-gray-700 truncate">
                                    Your response:
                                </label>
                            </div>
                            
                            <div className="relative">
                                <textarea
                                    value={prompt}
                                    onChange={(e) => setPrompt(e.target.value)}
                                    placeholder="Provide more details about your requirements..."
                                    className="w-full min-h-[120px] md:min-h-[160px] px-3 md:px-5 py-2.5 md:py-4 pb-12 md:pb-14 bg-gray-50/50 border-2 border-gray-200 rounded-lg md:rounded-xl focus:border-indigo-400 focus:ring-2 md:focus:ring-4 focus:ring-indigo-500/10 outline-none resize-none text-xs md:text-sm text-gray-900 placeholder:text-gray-400 transition-all duration-200 hover:border-gray-300 break-words"
                                    onKeyDown={(e) => {
                                        if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                                            e.preventDefault();
                                            handleSubmitPrompt();
                                        }
                                    }}
                                />
                                <div className="absolute bottom-2 md:bottom-3 right-2 md:right-3 flex items-center gap-1 md:gap-2 text-[9px] md:text-xs text-gray-400 bg-white/80 backdrop-blur-sm px-1.5 py-0.5 rounded border border-gray-200/50 shadow-sm">
                                    <kbd className="px-1 md:px-1.5 py-0.5 bg-gray-100 border border-gray-200 rounded text-[8px] md:text-[10px] font-mono shrink-0">
                                        {isMac ? '⌘' : 'Ctrl'}
                                    </kbd>
                                    <span className="shrink-0 text-[8px] md:text-[10px]">+</span>
                                    <kbd className="px-1 md:px-1.5 py-0.5 bg-gray-100 border border-gray-200 rounded text-[8px] md:text-[10px] font-mono shrink-0">Enter</kbd>
                                </div>
                            </div>
                        </div>

                        {/* Action Button */}
                        <div className="mt-4 md:mt-6">
                            <button
                                onClick={handleSubmitPrompt}
                                disabled={createWorkflowMutation.isPending || !prompt.trim()}
                                className="w-full group relative flex items-center justify-center gap-2 md:gap-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-lg md:rounded-xl py-3 md:py-4 px-4 md:px-6 font-semibold text-xs md:text-sm shadow-lg shadow-indigo-500/25 hover:shadow-xl hover:shadow-indigo-500/30 hover:from-indigo-700 hover:to-purple-700 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:shadow-lg disabled:hover:shadow-indigo-500/25 overflow-hidden touch-manipulation"
                            >
                                <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/10 to-white/0 translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-1000"></div>
                                {createWorkflowMutation.isPending ? (
                                    <>
                                        <Loader2 size={18} className="md:w-5 md:h-5 animate-spin relative z-10 shrink-0" />
                                        <span className="relative z-10 truncate">Analyzing your response...</span>
                                    </>
                                ) : (
                                    <>
                                        <Sparkles size={18} className="md:w-5 md:h-5 relative z-10 shrink-0" />
                                        <span className="relative z-10 truncate">Continue</span>
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // Initial state - prompt input
    if (!workflowId && !createWorkflowMutation.isPending) {
        return (
            <div className="h-full flex flex-col bg-gradient-to-b from-gray-50/50 to-white overflow-hidden">
                <div className="flex-1 overflow-y-auto">
                    <div className="max-w-3xl mx-auto px-4 md:px-8 py-6 md:py-12">
                        {/* Header Section */}
                        <div className="text-center mb-6 md:mb-12">
                            <div className="inline-flex items-center justify-center w-16 h-16 md:w-20 md:h-20 bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 rounded-2xl md:rounded-3xl shadow-xl shadow-indigo-500/25 mb-4 md:mb-6 relative shrink-0">
                                <Sparkles size={32} className="md:w-10 md:h-10 text-white relative z-10" />
                                <div className="absolute inset-0 bg-gradient-to-br from-white/20 to-transparent rounded-2xl md:rounded-3xl"></div>
                            </div>
                            <h1 className="text-2xl md:text-3xl font-bold text-gray-900 mb-2 md:mb-3 tracking-tight px-2">
                                Create Your AI Agent
                            </h1>
                            <p className="text-sm md:text-base text-gray-600 max-w-xl mx-auto leading-relaxed px-2 line-clamp-3">
                                Describe what you want your agent to do. Our AI will analyze your request and create a custom agent tailored to your needs.
                            </p>
                        </div>

                        {/* Input Section */}
                        <div className="bg-white rounded-xl md:rounded-2xl border border-gray-200 shadow-sm p-4 md:p-6 space-y-3 md:space-y-4">
                            <div className="flex items-center gap-2 mb-1 md:mb-2">
                                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-indigo-500 shrink-0"></div>
                                <label className="text-xs md:text-sm font-semibold text-gray-700 truncate">
                                    What should your agent do?
                                </label>
                            </div>
                            
                            <div className="relative">
                                <textarea
                                    value={prompt}
                                    onChange={(e) => setPrompt(e.target.value)}
                                    placeholder="e.g., Create an agent that tracks my todos and syncs with Notion..."
                                    className="w-full min-h-[120px] md:min-h-[160px] px-3 md:px-5 py-2.5 md:py-4 pb-12 md:pb-14 bg-gray-50/50 border-2 border-gray-200 rounded-lg md:rounded-xl focus:border-indigo-400 focus:ring-2 md:focus:ring-4 focus:ring-indigo-500/10 outline-none resize-none text-xs md:text-sm text-gray-900 placeholder:text-gray-400 transition-all duration-200 hover:border-gray-300 break-words"
                                    onKeyDown={(e) => {
                                        if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                                            e.preventDefault();
                                            handleSubmitPrompt();
                                        }
                                    }}
                                />
                                <div className="absolute bottom-2 md:bottom-3 right-2 md:right-3 flex items-center gap-1 md:gap-2 text-[9px] md:text-xs text-gray-400 bg-white/80 backdrop-blur-sm px-1.5 py-0.5 rounded border border-gray-200/50 shadow-sm">
                                    <kbd className="px-1 md:px-1.5 py-0.5 bg-gray-100 border border-gray-200 rounded text-[8px] md:text-[10px] font-mono shrink-0">
                                        {isMac ? '⌘' : 'Ctrl'}
                                    </kbd>
                                    <span className="shrink-0 text-[8px] md:text-[10px]">+</span>
                                    <kbd className="px-1 md:px-1.5 py-0.5 bg-gray-100 border border-gray-200 rounded text-[8px] md:text-[10px] font-mono shrink-0">Enter</kbd>
                                </div>
                            </div>

                            {/* Example Prompts */}
                            <div className="pt-2">
                                <p className="text-[10px] md:text-xs font-medium text-gray-500 mb-2">Example prompts:</p>
                                <div className="flex flex-wrap gap-1.5 md:gap-2">
                                    {[
                                        "Track todos and sync with Notion",
                                        "Draft RFPs for cloud services",
                                        "Analyze customer feedback",
                                        "Manage email workflows"
                                    ].map((example, idx) => (
                                        <button
                                            key={idx}
                                            onClick={() => setPrompt(example)}
                                            className="px-2.5 md:px-3 py-1.5 text-[11px] md:text-xs font-medium text-gray-600 bg-gray-100 hover:bg-gray-200 border border-gray-200 rounded-lg transition-colors touch-manipulation break-words"
                                        >
                                            {example}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        </div>

                        {/* Action Button */}
                        <div className="mt-4 md:mt-6">
                            <button
                                onClick={handleSubmitPrompt}
                                disabled={createWorkflowMutation.isPending || !prompt.trim()}
                                className="w-full group relative flex items-center justify-center gap-2 md:gap-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-lg md:rounded-xl py-3 md:py-4 px-4 md:px-6 font-semibold text-xs md:text-sm shadow-lg shadow-indigo-500/25 hover:shadow-xl hover:shadow-indigo-500/30 hover:from-indigo-700 hover:to-purple-700 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:shadow-lg disabled:hover:shadow-indigo-500/25 overflow-hidden touch-manipulation"
                            >
                                <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/10 to-white/0 translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-1000"></div>
                                {createWorkflowMutation.isPending ? (
                                    <>
                                        <Loader2 size={18} className="md:w-5 md:h-5 animate-spin relative z-10 shrink-0" />
                                        <span className="relative z-10 truncate">Analyzing your request...</span>
                                    </>
                                ) : (
                                    <>
                                        <Sparkles size={18} className="md:w-5 md:h-5 relative z-10 shrink-0" />
                                        <span className="relative z-10 truncate">Generate Agent Plan</span>
                                    </>
                                )}
                            </button>
                        </div>

                        {/* Info Section */}
                        <div className="mt-6 md:mt-8 pt-4 md:pt-6 border-t border-gray-100">
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 md:gap-6 text-center">
                                <div>
                                    <div className="w-8 h-8 md:w-10 md:h-10 bg-indigo-100 rounded-lg md:rounded-xl flex items-center justify-center mx-auto mb-1.5 md:mb-2 shrink-0">
                                        <Bot size={16} className="md:w-5 md:h-5 text-indigo-600" />
                                    </div>
                                    <p className="text-[11px] md:text-xs font-medium text-gray-700 mb-0.5 md:mb-1 truncate">AI-Powered</p>
                                    <p className="text-[10px] md:text-xs text-gray-500 line-clamp-2">Intelligent agent creation</p>
                                </div>
                                <div>
                                    <div className="w-8 h-8 md:w-10 md:h-10 bg-purple-100 rounded-lg md:rounded-xl flex items-center justify-center mx-auto mb-1.5 md:mb-2 shrink-0">
                                        <Sparkles size={16} className="md:w-5 md:h-5 text-purple-600" />
                                    </div>
                                    <p className="text-[11px] md:text-xs font-medium text-gray-700 mb-0.5 md:mb-1 truncate">Customizable</p>
                                    <p className="text-[10px] md:text-xs text-gray-500 line-clamp-2">Tailored to your needs</p>
                                </div>
                                <div>
                                    <div className="w-8 h-8 md:w-10 md:h-10 bg-pink-100 rounded-lg md:rounded-xl flex items-center justify-center mx-auto mb-1.5 md:mb-2 shrink-0">
                                        <CheckCircle2 size={16} className="md:w-5 md:h-5 text-pink-600" />
                                    </div>
                                    <p className="text-[11px] md:text-xs font-medium text-gray-700 mb-0.5 md:mb-1 truncate">Ready to Use</p>
                                    <p className="text-[10px] md:text-xs text-gray-500 line-clamp-2">Deploy instantly</p>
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
            <div className="h-full flex items-center justify-center p-4">
                <div className="text-center space-y-3 md:space-y-4">
                    <Loader2 size={24} className="md:w-8 md:h-8 animate-spin text-indigo-600 mx-auto" />
                    <p className="text-xs md:text-sm text-gray-500 truncate">Analyzing your request...</p>
                </div>
            </div>
        );
    }

    // Success state
    if (createdAgent) {
        return (
            <div className="h-full flex flex-col overflow-hidden">
                <div className="flex-1 overflow-y-auto p-4 md:p-6">
                    <div className="max-w-2xl mx-auto space-y-4 md:space-y-6">
                        <div className="text-center space-y-3 md:space-y-4">
                            <div className="w-12 h-12 md:w-16 md:h-16 bg-gradient-to-br from-green-500 to-emerald-600 rounded-xl md:rounded-2xl flex items-center justify-center mx-auto shadow-lg shadow-green-500/20 shrink-0">
                                <CheckCircle2 size={24} className="md:w-8 md:h-8 text-white" />
                            </div>
                            <div>
                                <h3 className="text-base md:text-lg font-semibold text-gray-900 truncate">Agent Created Successfully!</h3>
                                <p className="text-xs md:text-sm text-gray-500 mt-1 truncate">Your agent is ready to use</p>
                            </div>
                        </div>

                        <div className="bg-indigo-50 rounded-lg md:rounded-xl p-3 md:p-4 border border-indigo-100">
                            <div className="flex items-start gap-2 md:gap-3">
                                <div className="p-1.5 md:p-2 bg-indigo-100 rounded-lg shrink-0">
                                    <Bot size={16} className="md:w-5 md:h-5 text-indigo-600" />
                                </div>
                                <div className="flex-1 min-w-0">
                                    <h4 className="font-semibold text-sm md:text-base text-gray-900 truncate">{createdAgent.agent.name}</h4>
                                    <p className="text-xs md:text-sm text-gray-600 mt-1 line-clamp-3 break-words">{createdAgent.agent.description}</p>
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
            <div className="h-full flex flex-col overflow-hidden">
                <div className="flex-1 overflow-y-auto p-3 md:p-6">
                    <div className="max-w-3xl mx-auto space-y-4 md:space-y-6">
                        {/* AI Message */}
                        <div className="flex gap-2 md:gap-3">
                            <div className="w-7 h-7 md:w-8 md:h-8 rounded-full bg-indigo-100 flex items-center justify-center flex-shrink-0">
                                <Bot size={14} className="md:w-4 md:h-4 text-indigo-600" />
                            </div>
                            <div className="flex-1 min-w-0">
                                <div className="text-xs md:text-sm font-medium text-gray-900 mb-1 truncate">AI Assistant</div>
                                <div className="text-xs md:text-sm text-gray-700 break-words">
                                    I&apos;ve created a plan for your agent. Review it below and add comments on any section you&apos;d like to change.
                                </div>
                            </div>
                        </div>

                        {/* Plan Display */}
                        <div className="bg-white rounded-lg border border-gray-200 p-4 md:p-6 space-y-4 md:space-y-6">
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
                                <div className="text-xs md:text-sm font-medium text-gray-900 mb-2 md:mb-3 truncate">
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
                                    <div className="text-xs md:text-sm font-medium text-gray-900 mb-2 md:mb-3 truncate">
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
                                <div className="pt-3 md:pt-4 border-t border-gray-200">
                                    <button
                                        onClick={handleProcessComments}
                                        disabled={processCommentsMutation.isPending}
                                        className="w-full flex items-center justify-center gap-2 bg-blue-600 text-white rounded-lg py-2 md:py-2.5 px-3 md:px-4 text-xs md:text-sm font-medium hover:bg-blue-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed touch-manipulation"
                                    >
                                        {processCommentsMutation.isPending ? (
                                            <>
                                                <Loader2 size={16} className="md:w-[18px] md:h-[18px] animate-spin shrink-0" />
                                                <span className="truncate">Processing comments...</span>
                                            </>
                                        ) : (
                                            <>
                                                <span className="truncate">Apply {pendingComments.length} Comment{pendingComments.length > 1 ? "s" : ""}</span>
                                            </>
                                        )}
                                    </button>
                                </div>
                            )}

                            {/* Credentials */}
                            {credentialRequirements.length > 0 && (
                                <div className="pt-3 md:pt-4 border-t border-gray-200 space-y-3 md:space-y-4">
                                    <div className="text-xs md:text-sm font-medium text-gray-900 truncate">Credentials Required</div>
                                    {credentialRequirements.map((req, idx) => (
                                        <div key={idx} className="space-y-1.5 md:space-y-2">
                                            <label className="block text-[11px] md:text-xs font-medium text-gray-700 truncate">
                                                {req.label}
                                            </label>
                                            <input
                                                type={req.input_type === "password" ? "password" : "text"}
                                                placeholder={req.description}
                                                value={credentials[req.name] || ""}
                                                onChange={(e) =>
                                                    setCredentials({ ...credentials, [req.name]: e.target.value })
                                                }
                                                className="w-full px-3 py-2 text-xs md:text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 touch-manipulation"
                                            />
                                        </div>
                                    ))}
                                    <button
                                        onClick={handleProvideCredentials}
                                        disabled={provideCredentialsMutation.isPending}
                                        className="w-full flex items-center justify-center gap-2 bg-indigo-600 text-white rounded-lg py-2 md:py-2.5 px-3 md:px-4 text-xs md:text-sm font-medium hover:bg-indigo-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed touch-manipulation"
                                    >
                                        {provideCredentialsMutation.isPending ? (
                                            <>
                                                <Loader2 size={16} className="md:w-[18px] md:h-[18px] animate-spin shrink-0" />
                                                <span className="truncate">Processing...</span>
                                            </>
                                        ) : (
                                            <span className="truncate">Continue</span>
                                        )}
                                    </button>
                                </div>
                            )}

                            {/* Approve Button */}
                            {pendingComments.length === 0 && credentialRequirements.length === 0 && (
                                <div className="pt-3 md:pt-4 border-t border-gray-200">
                                    <button
                                        onClick={handleApprove}
                                        disabled={approvePlanMutation.isPending}
                                        className="w-full flex items-center justify-center gap-2 bg-indigo-600 text-white rounded-lg py-2 md:py-2.5 px-3 md:px-4 text-xs md:text-sm font-medium hover:bg-indigo-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed touch-manipulation"
                                    >
                                        {approvePlanMutation.isPending ? (
                                            <>
                                                <Loader2 size={16} className="md:w-[18px] md:h-[18px] animate-spin shrink-0" />
                                                <span className="truncate">Processing...</span>
                                            </>
                                        ) : (
                                            <span className="truncate">Approve & Continue</span>
                                        )}
                                    </button>
                                </div>
                            )}

                            {/* Creating state */}
                            {createAgentMutation.isPending && (
                                <div className="pt-3 md:pt-4 border-t border-gray-200 text-center py-3 md:py-4">
                                    <Loader2 size={20} className="md:w-6 md:h-6 animate-spin text-indigo-600 mx-auto mb-2" />
                                    <p className="text-xs md:text-sm text-gray-500 truncate">Creating your agent...</p>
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

