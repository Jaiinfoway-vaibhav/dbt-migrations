"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
    X,
    Mail,
    MessageSquare,
    CheckSquare,
    Calendar,
    FileText,
    Clock,
    AlertCircle,
    RefreshCw,
    Sparkles,
    Inbox,
    Users,
    ExternalLink,
    Sun,
    Coffee,
    Zap,
    TrendingUp,
    Loader2,
    Send,
} from "lucide-react";
import { IntelligentMyDay } from "../intelligence/IntelligentMyDay";
import { formatDistanceToNow, parseISO, isValid, format, subHours } from "date-fns";
import { CONTEXT_AGGREGATOR_URL, DAILY_BRIEFING_URL } from "@/lib/config/api-urls";

// Types matching Context Aggregator API
interface Email {
    id: string;
    source: string;
    subject: string;
    sender: string;
    recipients: string[];
    snippet: string;
    timestamp: string;
    is_read: boolean;
    has_attachments: boolean;
    labels: string[];
}

interface ChatMessage {
    id: string;
    source: string;
    channel: string;
    sender: string;
    content: string;
    timestamp: string;
    thread_id?: string;
    reactions: string[];
}

interface Task {
    id: string;
    source: string;
    title: string;
    status: string;
    priority?: string;
    assignee?: string;
    due_date?: string;
    project?: string;
    sprint?: string;
    updated_at: string;
}

interface Meeting {
    id: string;
    source: string;
    title: string;
    start_time: string;
    end_time?: string;
    duration_minutes: number;
    participants: string[];
    has_recording: boolean;
    has_transcript: boolean;
    summary?: string;
}

interface Document {
    id: string;
    source: string;
    name: string;
    type: string;
    modified_by: string;
    modified_at: string;
    url?: string;
    size_bytes: number;
}

interface DailyContext {
    user_id: string;
    generated_at: string;
    period_start: string;
    period_end: string;
    emails: Email[];
    chats: ChatMessage[];
    documents: Document[];
    tasks: Task[];
    meetings: Meeting[];
    summary?: string;
    errors: Record<string, string>;
}

interface ContextSummary {
    counts: {
        emails: number;
        unread_emails: number;
        chats: number;
        documents: number;
        tasks: number;
        high_priority_tasks: number;
        meetings: number;
    };
}

interface DailyBriefingProps {
    isOpen: boolean;
    onClose: () => void;
    userId?: string;
    onStartConversation?: (prompt: string) => void;
}

type TabType = "overview" | "emails" | "chats" | "tasks" | "meetings" | "documents";

const sourceIcons: Record<string, string> = {
    gmail: "📧",
    zoho: "📨",
    slack: "💬",
    teams: "👥",
    "zoho-cliq": "💭",
    clickup: "✅",
    "azure-devops": "🔷",
    zoom: "📹",
    drive: "📁",
};

const priorityColors: Record<string, string> = {
    "1": "bg-red-100 text-red-700 border-red-200",
    high: "bg-red-100 text-red-700 border-red-200",
    urgent: "bg-red-100 text-red-700 border-red-200",
    "2": "bg-orange-100 text-orange-700 border-orange-200",
    medium: "bg-orange-100 text-orange-700 border-orange-200",
    "3": "bg-yellow-100 text-yellow-700 border-yellow-200",
    low: "bg-green-100 text-green-700 border-green-200",
    "4": "bg-green-100 text-green-700 border-green-200",
};

const statusColors: Record<string, string> = {
    "in progress": "bg-blue-100 text-blue-700",
    "in review": "bg-purple-100 text-purple-700",
    blocked: "bg-red-100 text-red-700",
    done: "bg-green-100 text-green-700",
    completed: "bg-green-100 text-green-700",
    open: "bg-gray-100 text-gray-700",
    new: "bg-gray-100 text-gray-700",
    todo: "bg-gray-100 text-gray-700",
};

export default function DailyBriefing({
    isOpen,
    onClose,
    userId,
    onStartConversation,
}: DailyBriefingProps) {
    const [viewMode, setViewMode] = useState<'list' | 'legacy'>('legacy');
    const [activeTab, setActiveTab] = useState<TabType>("overview");
    const [context, setContext] = useState<DailyContext | null>(null);
    const [summary, setSummary] = useState<ContextSummary | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [hours, setHours] = useState(168);
    const [refreshing, setRefreshing] = useState(false);
    const [dataSource, setDataSource] = useState<'stored' | 'live' | null>(null);

    const fetchContext = async (forceLive = false) => {
        if (!userId) return;

        setLoading(true);
        setError(null);

        try {
            // OPTIMIZATION: First try to load from stored Daily Briefing data (FAST)
            // Only make live MCP calls if forced or no stored data available
            if (!forceLive) {
                try {
                    console.log('[DailyBriefing] Attempting to load from stored data...');
                    const storedRes = await fetch(
                        `${DAILY_BRIEFING_URL}/api/activities?user_id=${encodeURIComponent(userId)}&hours=${hours}`
                    );

                    if (storedRes.ok) {
                        const storedData = await storedRes.json();

                        // Check if we have meaningful data
                        if (storedData.activities && storedData.activities.length > 0) {
                            console.log(`[DailyBriefing] ✓ Loaded ${storedData.activities.length} activities from stored data`);

                            // Transform stored activities to match DailyContext format
                            const transformedContext = transformStoredToContext(storedData.activities, userId);
                            setContext(transformedContext);
                            setDataSource('stored');

                            // Also fetch stats for summary
                            const statsRes = await fetch(
                                `${DAILY_BRIEFING_URL}/api/stats?user_id=${encodeURIComponent(userId)}&days=${Math.ceil(hours / 24)}`
                            );
                            if (statsRes.ok) {
                                const statsData = await statsRes.json();
                                setSummary(transformStatsToSummary(statsData.stats));
                            }

                            setLoading(false);
                            return; // Success! Exit early
                        }
                    }
                } catch (storedError) {
                    console.log('[DailyBriefing] Stored data unavailable, will try live data');
                }
            }

            // Fallback to live MCP data (SLOW)
            console.log('[DailyBriefing] Loading from live MCP sources...');
            const res = await fetch(
                `${CONTEXT_AGGREGATOR_URL}/api/daily-context?user_id=${encodeURIComponent(userId)}&hours=${hours}`
            );

            if (!res.ok) {
                throw new Error("Failed to fetch context");
            }

            const data = await res.json();
            setContext(data.context);
            setSummary(data.summary);
            setDataSource('live');
        } catch (err) {
            setError(err instanceof Error ? err.message : "An error occurred");
        } finally {
            setLoading(false);
        }
    };

    const handleRefresh = async (forceLive = false) => {
        setRefreshing(true);
        await fetchContext(forceLive);
        setRefreshing(false);
    };

    // useEffect MUST come before any conditional returns
    useEffect(() => {
        if (isOpen && userId) {
            fetchContext();
        }
    }, [isOpen, userId, hours]);

    // If user selects List view, render that instead
    if (isOpen && viewMode === 'list') {
        return (
            <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm"
                onClick={onClose}
            >
                <motion.div
                    initial={{ scale: 0.95, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    exit={{ scale: 0.95, opacity: 0 }}
                    onClick={(e) => e.stopPropagation()}
                    className="absolute inset-4 md:inset-8 bg-white dark:bg-gray-900 rounded-2xl shadow-2xl overflow-hidden"
                >
                    {/* Header with view toggle */}
                    <div className="absolute top-4 right-16 z-50 flex gap-2">
                        <button
                            onClick={() => setViewMode('list')}
                            className={`px-3 py-1.5 rounded-lg flex items-center gap-2 text-sm transition-all ${
                                viewMode === 'list' ? 'bg-blue-600 text-white' : 'bg-gray-200 text-gray-700'
                            }`}
                        >
                            <Sparkles size={14} />
                            Intelligent
                        </button>
                        <button
                            onClick={() => setViewMode('legacy')}
                            className={`px-3 py-1.5 rounded-lg text-sm transition-all ${
                                viewMode === 'legacy' ? 'bg-gray-600 text-white' : 'bg-gray-200 text-gray-700'
                            }`}
                        >
                            Classic
                        </button>
                    </div>

                    <button
                        onClick={onClose}
                        className="absolute top-4 right-4 z-50 p-2 rounded-lg bg-gray-200 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-700"
                    >
                        <X size={20} />
                    </button>

                    <div className="h-full overflow-auto">
                        <IntelligentMyDay userId={userId} />
                    </div>
                </motion.div>
            </motion.div>
        );
    }

    // Continue with legacy/classic view if not list...

    // Transform stored activities to DailyContext format
    const transformStoredToContext = (activities: any[], userId: string): DailyContext => {
        // Validate and ensure activities is an array
        const safeActivities = Array.isArray(activities) ? activities : [];

        const now = new Date();
        const periodStart = subHours(now, hours);

        // Helper to safely get timestamp
        const safeTimestamp = (activity: any): string => {
            try {
                const ts = activity?.timestamp;
                if (!ts) return new Date().toISOString();

                // If it's already a valid ISO string, return it
                if (typeof ts === 'string' && ts.includes('T')) {
                    const testDate = new Date(ts);
                    if (!isNaN(testDate.getTime())) return ts;
                }

                // Try to parse and convert
                const parsed = new Date(ts);
                if (!isNaN(parsed.getTime())) return parsed.toISOString();

                // Fallback to current time
                return new Date().toISOString();
            } catch {
                return new Date().toISOString();
            }
        };

        return {
            user_id: userId,
            generated_at: now.toISOString(),
            period_start: periodStart.toISOString(),
            period_end: now.toISOString(),
            emails: safeActivities
                .filter((a) => a?.activity_type === 'email')
                .map((a) => ({
                    id: a?.activity_id || a?.id || '',
                    source: a?.source || 'unknown',
                    subject: a?.data?.subject || a?.metadata?.subject || a?.summary || '',
                    sender: a?.data?.sender || a?.metadata?.from?.email || '',
                    recipients: a?.data?.recipients ||
                               (Array.isArray(a?.metadata?.to) ? a.metadata.to.map((r: any) => r?.email || r).filter(Boolean) : []),
                    snippet: a?.data?.snippet || a?.metadata?.body_preview || a?.summary || '',
                    timestamp: safeTimestamp(a),
                    is_read: a?.is_read !== undefined ? a.is_read : !(a?.metadata?.unread),
                    has_attachments: a?.data?.has_attachments || a?.metadata?.has_attachments || false,
                    labels: Array.isArray(a?.data?.labels) ? a.data.labels : (Array.isArray(a?.metadata?.labels) ? a.metadata.labels : []),
                })),
            chats: safeActivities
                .filter((a) => a?.activity_type === 'message')
                .map((a) => ({
                    id: a?.activity_id || a?.id || '',
                    source: a?.source || 'unknown',
                    channel: a?.data?.channel || a?.metadata?.channel || '',
                    sender: a?.data?.sender || a?.metadata?.user?.name || '',
                    content: a?.data?.content || a?.metadata?.text || a?.summary || '',
                    timestamp: safeTimestamp(a),
                    thread_id: a?.data?.thread_id || a?.metadata?.thread_ts,
                    reactions: a?.data?.reactions ||
                              (Array.isArray(a?.metadata?.reactions) ? a.metadata.reactions.map((r: any) => r?.emoji).filter(Boolean) : []),
                })),
            tasks: safeActivities
                .filter((a) => a?.activity_type === 'task')
                .map((a) => ({
                    id: a?.activity_id || a?.id || '',
                    source: a?.source || 'unknown',
                    title: a?.data?.title || a?.metadata?.title || a?.summary || '',
                    status: a?.data?.status || a?.metadata?.status || 'open',
                    priority: a?.priority || a?.data?.priority || a?.metadata?.priority,
                    assignee: a?.data?.assignee || a?.metadata?.assignee?.name,
                    due_date: a?.data?.due_date || a?.metadata?.due_date,
                    project: a?.data?.project || a?.metadata?.project,
                    sprint: a?.data?.sprint || a?.metadata?.sprint,
                    updated_at: safeTimestamp(a),
                })),
            meetings: safeActivities
                .filter((a) => a?.activity_type === 'meeting')
                .map((a) => ({
                    id: a?.activity_id || a?.id || '',
                    source: a?.source || 'unknown',
                    title: a?.data?.title || a?.metadata?.title || a?.summary || '',
                    start_time: a?.data?.start_time || a?.metadata?.start_time || safeTimestamp(a),
                    end_time: a?.data?.end_time || a?.metadata?.end_time,
                    duration_minutes: a?.data?.duration_minutes || a?.metadata?.duration_minutes || 0,
                    participants: a?.data?.participants ||
                                 (Array.isArray(a?.metadata?.participants) ? a.metadata.participants.map((p: any) => p?.name || p?.email).filter(Boolean) : []),
                    has_recording: !!(a?.data?.recording_url || a?.metadata?.recording_url),
                    has_transcript: !!(a?.data?.transcript_url || a?.metadata?.transcript_url),
                    summary: a?.summary || '',
                })),
            documents: safeActivities
                .filter((a) => a?.activity_type === 'document')
                .map((a) => ({
                    id: a?.activity_id || a?.id || '',
                    source: a?.source || 'unknown',
                    name: a?.data?.name || a?.metadata?.title || a?.summary || '',
                    type: a?.data?.type || a?.metadata?.file_type || '',
                    modified_by: a?.data?.modified_by || a?.metadata?.author || '',
                    modified_at: safeTimestamp(a),
                    url: a?.data?.url || a?.metadata?.url,
                    size_bytes: a?.data?.size_bytes || a?.metadata?.file_size || 0,
                })),
            errors: {},
        };
    };

    // Transform stats to ContextSummary format
    const transformStatsToSummary = (stats: any): ContextSummary => {
        return {
            counts: {
                emails: stats.by_type?.email || 0,
                unread_emails: stats.by_priority?.high || 0, // Approximate with high priority
                chats: stats.by_type?.message || 0,
                documents: stats.by_type?.document || 0,
                tasks: stats.by_type?.task || 0,
                high_priority_tasks: stats.by_priority?.high || 0,
                meetings: stats.by_type?.meeting || 0,
            },
        };
    };

    const formatTime = (timestamp: string) => {
        try {
            const date = parseISO(timestamp);
            if (!isValid(date)) return 'Unknown time';
            return formatDistanceToNow(date, { addSuffix: true });
        } catch {
            return 'Unknown time';
        }
    };

    const formatMeetingTime = (timestamp: string) => {
        try {
            const date = parseISO(timestamp);
            if (!isValid(date)) return 'Unknown time';
            return format(date, 'h:mm a');
        } catch {
            return 'Unknown time';
        }
    };

    const getGreeting = () => {
        const hour = new Date().getHours();
        if (hour < 12) return { text: "Good Morning", icon: Coffee };
        if (hour < 17) return { text: "Good Afternoon", icon: Sun };
        return { text: "Good Evening", icon: Sun };
    };

    const handleAskAbout = (type: string, item?: any) => {
        let prompt = "";
        switch (type) {
            case "prioritize":
                prompt = "Based on my current tasks and emails, help me prioritize my work for today. What should I focus on first?";
                break;
            case "summarize_emails":
                prompt = "Summarize the important emails I received in the last 24 hours. What requires my immediate attention?";
                break;
            case "summarize_chats":
                prompt = "Summarize the key discussions from my Slack and Teams messages. Are there any action items for me?";
                break;
            case "plan_day":
                prompt = "Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.";
                break;
            case "blocked_tasks":
                prompt = "Which of my tasks are blocked or need attention? How can I unblock them?";
                break;
            case "email":
                if (item) {
                    prompt = `Help me draft a response to the email from ${item.sender} about "${item.subject}"`;
                }
                break;
            case "task":
                if (item) {
                    prompt = `Tell me more about the task "${item.title}" and suggest how to approach it.`;
                }
                break;
        }

        if (prompt && onStartConversation) {
            onStartConversation(prompt);
            onClose();
        }
    };

    const greeting = getGreeting();
    const GreetingIcon = greeting.icon;

    const tabs: { id: TabType; label: string; icon: any; count?: number }[] = [
        { id: "overview", label: "Overview", icon: Sparkles },
        { id: "emails", label: "Emails", icon: Mail, count: summary?.counts.unread_emails },
        { id: "chats", label: "Messages", icon: MessageSquare, count: context?.chats.length },
        { id: "tasks", label: "Tasks", icon: CheckSquare, count: summary?.counts.tasks },
        { id: "meetings", label: "Meetings", icon: Calendar, count: context?.meetings.length },
        { id: "documents", label: "Documents", icon: FileText, count: context?.documents.length },
    ];

    return (
        <>
            {/* Backdrop - click to close */}
            <motion.div
                key="briefing-backdrop"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="fixed inset-0 z-40 bg-black/20"
                onClick={onClose}
            />
            {/* Sliding Sidebar Panel - Integrated design */}
            <motion.div
                key="briefing-panel"
                initial={{ x: "100%" }}
                animate={{ x: 0 }}
                exit={{ x: "100%" }}
                transition={{ type: "spring", damping: 30, stiffness: 350 }}
                className="fixed right-0 top-0 z-50 h-full w-full max-w-3xl bg-gray-50 border-l border-gray-200 overflow-hidden flex flex-col"
            >
                {/* Header - Clean, integrated design */}
                <div className="bg-white border-b border-gray-200 px-3 min-[375px]:px-4 sm:px-6 py-2.5 min-[375px]:py-3 sm:py-4">
                    <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 min-[375px]:gap-3">
                        <div className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 min-w-0 flex-1">
                            <div className="w-8 h-8 min-[375px]:w-9 min-[375px]:h-9 sm:w-10 sm:h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-lg min-[375px]:rounded-xl flex items-center justify-center text-white shrink-0">
                                <GreetingIcon size={16} className="min-[375px]:w-[18px] min-[375px]:h-[18px] sm:w-5 sm:h-5" />
                            </div>
                            <div className="min-w-0 flex-1">
                                <h2 className="text-base min-[375px]:text-lg font-semibold text-gray-900 truncate">{greeting.text}!</h2>
                                <p className="text-gray-500 text-xs min-[375px]:text-sm truncate">
                                    Your briefing for the last {hours} hours
                                </p>
                            </div>
                        </div>
                        <div className="flex items-center gap-1.5 min-[375px]:gap-2 w-full sm:w-auto justify-end sm:justify-start">
                            {/* Data source indicator */}
                            {dataSource && (
                                <div className={`px-2 min-[375px]:px-2.5 sm:px-3 py-1 min-[375px]:py-1.5 sm:py-1 rounded-lg text-[10px] min-[375px]:text-xs font-medium shrink-0 whitespace-nowrap flex items-center ${
                                    dataSource === 'stored'
                                        ? 'bg-green-100 text-green-700'
                                        : 'bg-blue-100 text-blue-700'
                                }`}>
                                    {dataSource === 'stored' ? '⚡ Fast' : '🔄 Live'}
                                </div>
                            )}
                            <select
                                value={hours}
                                onChange={(e) => setHours(Number(e.target.value))}
                                className="bg-gray-100 text-gray-700 border border-gray-200 rounded-lg px-2 min-[375px]:px-2.5 sm:px-3 py-1.5 min-[375px]:py-2 text-xs min-[375px]:text-sm cursor-pointer hover:bg-gray-200 transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 shrink-0 h-[32px] min-[375px]:h-[36px] sm:h-auto"
                            >
                                <option value={12}>12 hours</option>
                                <option value={24}>24 hours</option>
                                <option value={48}>48 hours</option>
                                <option value={72}>3 days</option>
                            </select>
                            <div className="relative group shrink-0">
                                <button
                                    onClick={() => handleRefresh(false)}
                                    disabled={refreshing}
                                    className="p-1.5 min-[375px]:p-2 bg-gray-100 text-gray-600 rounded-lg hover:bg-gray-200 transition-colors disabled:opacity-50 h-[32px] min-[375px]:h-[36px] w-[32px] min-[375px]:w-[36px] flex items-center justify-center"
                                    title="Refresh from cache"
                                    aria-label="Refresh"
                                >
                                    <RefreshCw size={14} className={`min-[375px]:w-[16px] min-[375px]:h-[16px] sm:w-[18px] sm:h-[18px] ${refreshing ? "animate-spin" : ""}`} />
                                </button>
                                {/* Dropdown for force live refresh */}
                                <button
                                    onClick={() => handleRefresh(true)}
                                    disabled={refreshing}
                                    className="absolute top-0 left-full ml-1 p-1.5 min-[375px]:p-2 bg-blue-100 text-blue-600 rounded-lg hover:bg-blue-200 transition-colors disabled:opacity-50 opacity-0 group-hover:opacity-100 hidden sm:block"
                                    title="Force refresh from live sources (slower)"
                                    aria-label="Force refresh"
                                >
                                    <Zap size={14} className="min-[375px]:w-[16px] min-[375px]:h-[16px] sm:w-[18px] sm:h-[18px]" />
                                </button>
                            </div>
                            <button
                                onClick={onClose}
                                className="p-1.5 min-[375px]:p-2 bg-gray-100 text-gray-600 rounded-lg hover:bg-gray-200 transition-colors shrink-0 h-[32px] min-[375px]:h-[36px] w-[32px] min-[375px]:w-[36px] flex items-center justify-center"
                                title="Close"
                                aria-label="Close"
                            >
                                <X size={14} className="min-[375px]:w-[16px] min-[375px]:h-[16px] sm:w-[18px] sm:h-[18px]" />
                            </button>
                        </div>
                    </div>

                    {/* Quick Stats - Cards row */}
                    {summary && (
                        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-2 min-[375px]:gap-2.5 sm:gap-3 mt-3 min-[375px]:mt-4">
                            <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-lg min-[375px]:rounded-xl p-2 min-[375px]:p-2.5 sm:p-3 border border-blue-200">
                                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 mb-0.5 min-[375px]:mb-1">
                                    <Mail size={12} className="min-[375px]:w-[13px] min-[375px]:h-[13px] sm:w-[14px] sm:h-[14px] text-blue-600 shrink-0" />
                                    <span className="text-[10px] min-[375px]:text-xs text-blue-600 font-medium truncate">Emails</span>
                                </div>
                                <p className="text-lg min-[375px]:text-xl sm:text-2xl font-bold text-blue-700">{summary.counts.unread_emails}</p>
                            </div>
                            <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-lg min-[375px]:rounded-xl p-2 min-[375px]:p-2.5 sm:p-3 border border-purple-200">
                                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 mb-0.5 min-[375px]:mb-1">
                                    <MessageSquare size={12} className="min-[375px]:w-[13px] min-[375px]:h-[13px] sm:w-[14px] sm:h-[14px] text-purple-600 shrink-0" />
                                    <span className="text-[10px] min-[375px]:text-xs text-purple-600 font-medium truncate">Messages</span>
                                </div>
                                <p className="text-lg min-[375px]:text-xl sm:text-2xl font-bold text-purple-700">{summary.counts.chats}</p>
                            </div>
                            <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-lg min-[375px]:rounded-xl p-2 min-[375px]:p-2.5 sm:p-3 border border-green-200">
                                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 mb-0.5 min-[375px]:mb-1">
                                    <CheckSquare size={12} className="min-[375px]:w-[13px] min-[375px]:h-[13px] sm:w-[14px] sm:h-[14px] text-green-600 shrink-0" />
                                    <span className="text-[10px] min-[375px]:text-xs text-green-600 font-medium truncate">Tasks</span>
                                </div>
                                <p className="text-lg min-[375px]:text-xl sm:text-2xl font-bold text-green-700">{summary.counts.tasks}</p>
                            </div>
                            <div className="bg-gradient-to-br from-orange-50 to-orange-100 rounded-lg min-[375px]:rounded-xl p-2 min-[375px]:p-2.5 sm:p-3 border border-orange-200">
                                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 mb-0.5 min-[375px]:mb-1">
                                    <Calendar size={12} className="min-[375px]:w-[13px] min-[375px]:h-[13px] sm:w-[14px] sm:h-[14px] text-orange-600 shrink-0" />
                                    <span className="text-[10px] min-[375px]:text-xs text-orange-600 font-medium truncate">Meetings</span>
                                </div>
                                <p className="text-lg min-[375px]:text-xl sm:text-2xl font-bold text-orange-700">{summary.counts.meetings}</p>
                            </div>
                            <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-lg min-[375px]:rounded-xl p-2 min-[375px]:p-2.5 sm:p-3 border border-gray-200 col-span-2 sm:col-span-1">
                                <div className="flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 mb-0.5 min-[375px]:mb-1">
                                    <FileText size={12} className="min-[375px]:w-[13px] min-[375px]:h-[13px] sm:w-[14px] sm:h-[14px] text-gray-600 shrink-0" />
                                    <span className="text-[10px] min-[375px]:text-xs text-gray-600 font-medium truncate">Docs</span>
                                </div>
                                <p className="text-lg min-[375px]:text-xl sm:text-2xl font-bold text-gray-700">{summary.counts.documents}</p>
                            </div>
                        </div>
                    )}
                </div>

                {/* Tabs - Clean integrated design */}
                <div className="bg-white border-b border-gray-200 px-3 min-[375px]:px-4 sm:px-6">
                    <div className="flex gap-0.5 min-[375px]:gap-1 overflow-x-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
                        {tabs.map((tab) => {
                            const Icon = tab.icon;
                            return (
                                <button
                                    key={tab.id}
                                    onClick={() => setActiveTab(tab.id)}
                                    className={`px-2 min-[375px]:px-3 sm:px-4 py-2 min-[375px]:py-2.5 sm:py-3 text-xs min-[375px]:text-sm font-medium border-b-2 transition-all flex items-center gap-1 min-[375px]:gap-1.5 sm:gap-2 shrink-0 whitespace-nowrap ${
                                        activeTab === tab.id
                                            ? "border-indigo-600 text-indigo-600 bg-indigo-50/50"
                                            : "border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50"
                                    }`}
                                >
                                    <Icon size={14} className="min-[375px]:w-[15px] min-[375px]:h-[15px] sm:w-4 sm:h-4 shrink-0" />
                                    <span className="hidden min-[400px]:inline">{tab.label}</span>
                                    {tab.count !== undefined && tab.count > 0 && (
                                        <span className={`px-1.5 min-[375px]:px-2 py-0.5 text-[10px] min-[375px]:text-xs rounded-full font-medium shrink-0 ${
                                            activeTab === tab.id
                                                ? "bg-indigo-100 text-indigo-700"
                                                : "bg-gray-100 text-gray-600"
                                        }`}>
                                            {tab.count}
                                        </span>
                                    )}
                                </button>
                            );
                        })}
                    </div>
                </div>

                {/* Content */}
                <div className="flex-1 overflow-y-auto p-3 min-[375px]:p-4 sm:p-6 bg-gray-50">
                    {loading ? (
                        <div className="flex flex-col items-center justify-center h-full text-gray-500">
                            <Loader2 size={24} className="min-[375px]:w-7 min-[375px]:h-7 sm:w-8 sm:h-8 animate-spin mb-2 min-[375px]:mb-3" />
                            <p className="text-xs min-[375px]:text-sm">Loading your daily briefing...</p>
                        </div>
                    ) : error ? (
                        <div className="flex flex-col items-center justify-center h-full text-gray-500">
                            <AlertCircle size={24} className="min-[375px]:w-7 min-[375px]:h-7 sm:w-8 sm:h-8 mb-2 min-[375px]:mb-3 text-red-400" />
                            <p className="text-red-600 text-xs min-[375px]:text-sm text-center px-2">{error}</p>
                            <button
                                onClick={handleRefresh}
                                className="mt-2 min-[375px]:mt-3 px-3 min-[375px]:px-3.5 sm:px-3 py-1.5 min-[375px]:py-2 bg-indigo-600 text-white text-xs min-[375px]:text-sm rounded-lg hover:bg-indigo-700 transition-colors"
                            >
                                Try Again
                            </button>
                        </div>
                    ) : (
                            <>
                                {/* Overview Tab */}
                                {activeTab === "overview" && (
                                    <div className="space-y-4 min-[375px]:space-y-5 sm:space-y-6">
                                        {/* AI Actions */}
                                        <div className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 sm:p-5 border border-indigo-100">
                                            <div className="flex items-center gap-1.5 min-[375px]:gap-2 mb-3 min-[375px]:mb-4">
                                                <Sparkles size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px] text-indigo-600 shrink-0" />
                                                <h3 className="font-semibold text-sm min-[375px]:text-base text-gray-900">AI Assistant</h3>
                                            </div>
                                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                <button
                                                    onClick={() => handleAskAbout("plan_day")}
                                                    className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 p-2.5 min-[375px]:p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-8 h-8 min-[375px]:w-9 min-[375px]:h-9 sm:w-10 sm:h-10 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600 group-hover:bg-indigo-600 group-hover:text-white transition-colors shrink-0">
                                                        <Calendar size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px]" />
                                                    </div>
                                                    <div className="min-w-0 flex-1">
                                                        <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">Plan My Day</p>
                                                        <p className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">Get a smart schedule</p>
                                                    </div>
                                                </button>
                                                <button
                                                    onClick={() => handleAskAbout("prioritize")}
                                                    className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 p-2.5 min-[375px]:p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-8 h-8 min-[375px]:w-9 min-[375px]:h-9 sm:w-10 sm:h-10 bg-purple-100 rounded-lg flex items-center justify-center text-purple-600 group-hover:bg-purple-600 group-hover:text-white transition-colors shrink-0">
                                                        <TrendingUp size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px]" />
                                                    </div>
                                                    <div className="min-w-0 flex-1">
                                                        <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">Prioritize Tasks</p>
                                                        <p className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">Focus on what matters</p>
                                                    </div>
                                                </button>
                                                <button
                                                    onClick={() => handleAskAbout("summarize_emails")}
                                                    className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 p-2.5 min-[375px]:p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-8 h-8 min-[375px]:w-9 min-[375px]:h-9 sm:w-10 sm:h-10 bg-pink-100 rounded-lg flex items-center justify-center text-pink-600 group-hover:bg-pink-600 group-hover:text-white transition-colors shrink-0">
                                                        <Mail size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px]" />
                                                    </div>
                                                    <div className="min-w-0 flex-1">
                                                        <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">Summarize Emails</p>
                                                        <p className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">Key points at a glance</p>
                                                    </div>
                                                </button>
                                                <button
                                                    onClick={() => handleAskAbout("summarize_chats")}
                                                    className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 p-2.5 min-[375px]:p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-8 h-8 min-[375px]:w-9 min-[375px]:h-9 sm:w-10 sm:h-10 bg-green-100 rounded-lg flex items-center justify-center text-green-600 group-hover:bg-green-600 group-hover:text-white transition-colors shrink-0">
                                                        <MessageSquare size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px]" />
                                                    </div>
                                                    <div className="min-w-0 flex-1">
                                                        <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">Chat Summary</p>
                                                        <p className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">Action items from chats</p>
                                                    </div>
                                                </button>
                                            </div>
                                        </div>

                                        {/* Two Column Layout */}
                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 min-[375px]:gap-5 sm:gap-6">
                                            {/* Priority Items */}
                                            <div className="space-y-3 min-[375px]:space-y-4">
                                                <h3 className="font-semibold text-sm min-[375px]:text-base text-gray-900 flex items-center gap-1.5 min-[375px]:gap-2">
                                                    <Zap size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px] text-amber-500 shrink-0" />
                                                    Needs Attention
                                                </h3>

                                                {/* Unread Emails */}
                                                {context?.emails.filter(e => !e.is_read).slice(0, 3).map((email) => (
                                                    <div
                                                        key={email.id}
                                                        className="p-3 min-[375px]:p-4 bg-white border border-gray-200 rounded-lg min-[375px]:rounded-xl hover:shadow-md transition-shadow cursor-pointer group"
                                                        onClick={() => handleAskAbout("email", email)}
                                                    >
                                                        <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                            <span className="text-base min-[375px]:text-lg shrink-0">{sourceIcons[email.source] || "📧"}</span>
                                                            <div className="flex-1 min-w-0">
                                                                <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">{email.subject}</p>
                                                                <p className="text-xs min-[375px]:text-sm text-gray-500 truncate">{email.sender}</p>
                                                                <p className="text-[10px] min-[375px]:text-xs text-gray-400 mt-1 line-clamp-2">{email.snippet}</p>
                                                            </div>
                                                            <span className="text-[10px] min-[375px]:text-xs text-gray-400 whitespace-nowrap shrink-0">{formatTime(email.timestamp)}</span>
                                                        </div>
                                                        <div className="mt-2 flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                                                            <button className="text-[10px] min-[375px]:text-xs px-2 py-1 bg-indigo-100 text-indigo-600 rounded hover:bg-indigo-200 transition-colors">
                                                                <Send size={10} className="min-[375px]:w-3 min-[375px]:h-3 inline mr-1" />
                                                                Draft Reply
                                                            </button>
                                                        </div>
                                                    </div>
                                                ))}

                                                {/* High Priority Tasks */}
                                                {context?.tasks
                                                    .filter(t => t.priority && ["1", "high", "urgent"].includes(t.priority.toLowerCase()))
                                                    .slice(0, 3)
                                                    .map((task) => (
                                                        <div
                                                            key={task.id}
                                                            className="p-3 min-[375px]:p-4 bg-white border border-gray-200 rounded-lg min-[375px]:rounded-xl hover:shadow-md transition-shadow cursor-pointer"
                                                            onClick={() => handleAskAbout("task", task)}
                                                        >
                                                            <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                                <span className="text-base min-[375px]:text-lg shrink-0">{sourceIcons[task.source] || "✅"}</span>
                                                                <div className="flex-1 min-w-0">
                                                                    <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">{task.title}</p>
                                                                    <div className="flex items-center gap-1.5 min-[375px]:gap-2 mt-1 flex-wrap">
                                                                        {task.priority && (
                                                                            <span className={`text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 rounded-full border ${priorityColors[task.priority.toLowerCase()] || "bg-gray-100"}`}>
                                                                                {task.priority}
                                                                            </span>
                                                                        )}
                                                                        <span className={`text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 rounded-full ${statusColors[task.status.toLowerCase()] || "bg-gray-100"}`}>
                                                                            {task.status}
                                                                        </span>
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    ))}
                                            </div>

                                            {/* Today's Schedule */}
                                            <div className="space-y-3 min-[375px]:space-y-4">
                                                <h3 className="font-semibold text-sm min-[375px]:text-base text-gray-900 flex items-center gap-1.5 min-[375px]:gap-2">
                                                    <Calendar size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px] text-indigo-500 shrink-0" />
                                                    Today&apos;s Schedule
                                                </h3>

                                                {context?.meetings.length === 0 ? (
                                                    <div className="p-4 min-[375px]:p-5 sm:p-6 bg-gray-50 rounded-lg min-[375px]:rounded-xl text-center text-gray-500">
                                                        <Calendar size={24} className="min-[375px]:w-7 min-[375px]:h-7 sm:w-8 sm:h-8 mx-auto mb-2 text-gray-300" />
                                                        <p className="text-xs min-[375px]:text-sm">No meetings scheduled</p>
                                                    </div>
                                                ) : (
                                                    context?.meetings.slice(0, 5).map((meeting) => (
                                                        <div
                                                            key={meeting.id}
                                                            className="p-3 min-[375px]:p-4 bg-white border border-gray-200 rounded-lg min-[375px]:rounded-xl hover:shadow-md transition-shadow"
                                                        >
                                                            <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                                <div className="text-center shrink-0">
                                                                    <span className="text-base min-[375px]:text-lg">{sourceIcons[meeting.source] || "📹"}</span>
                                                                </div>
                                                                <div className="flex-1 min-w-0">
                                                                    <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">{meeting.title}</p>
                                                                    <p className="text-xs min-[375px]:text-sm text-gray-500">
                                                                        {formatMeetingTime(meeting.start_time)} • {meeting.duration_minutes}min
                                                                    </p>
                                                                    {meeting.participants.length > 0 && (
                                                                        <div className="flex items-center gap-1 mt-1.5 min-[375px]:mt-2">
                                                                            <Users size={10} className="min-[375px]:w-3 min-[375px]:h-3 text-gray-400 shrink-0" />
                                                                            <span className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">
                                                                                {meeting.participants.slice(0, 3).join(", ")}
                                                                                {meeting.participants.length > 3 && ` +${meeting.participants.length - 3}`}
                                                                            </span>
                                                                        </div>
                                                                    )}
                                                                </div>
                                                                <div className="flex flex-col gap-1 shrink-0">
                                                                    {meeting.has_recording && (
                                                                        <span className="text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 bg-blue-100 text-blue-600 rounded">📹</span>
                                                                    )}
                                                                    {meeting.has_transcript && (
                                                                        <span className="text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 bg-green-100 text-green-600 rounded">📝</span>
                                                                    )}
                                                                </div>
                                                            </div>
                                                        </div>
                                                    ))
                                                )}
                                            </div>
                                        </div>

                                        {/* Recent Activity */}
                                        <div>
                                            <h3 className="font-semibold text-sm min-[375px]:text-base text-gray-900 flex items-center gap-1.5 min-[375px]:gap-2 mb-3 min-[375px]:mb-4">
                                                <Clock size={16} className="min-[375px]:w-[17px] min-[375px]:h-[17px] sm:w-[18px] sm:h-[18px] text-gray-500 shrink-0" />
                                                Recent Activity
                                            </h3>
                                            <div className="space-y-1.5 min-[375px]:space-y-2">
                                                {context?.chats.slice(0, 5).map((chat) => (
                                                    <div
                                                        key={chat.id}
                                                        className="p-2.5 min-[375px]:p-3 bg-gray-50 rounded-lg flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 hover:bg-gray-100 transition-colors"
                                                    >
                                                        <span className="text-base min-[375px]:text-lg shrink-0">{sourceIcons[chat.source] || "💬"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="text-xs min-[375px]:text-sm">
                                                                <span className="font-medium">{chat.sender}</span>
                                                                <span className="text-gray-500"> in </span>
                                                                <span className="text-indigo-600">{chat.channel}</span>
                                                            </p>
                                                            <p className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">{chat.content}</p>
                                                        </div>
                                                        <span className="text-[10px] min-[375px]:text-xs text-gray-400 whitespace-nowrap shrink-0">
                                                            {formatTime(chat.timestamp)}
                                                        </span>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    </div>
                                )}

                                {/* Emails Tab */}
                                {activeTab === "emails" && (
                                    <div className="space-y-2 min-[375px]:space-y-2.5 sm:space-y-3">
                                        {context?.emails.length === 0 ? (
                                            <div className="text-center py-8 min-[375px]:py-10 sm:py-12 text-gray-500">
                                                <Inbox size={32} className="min-[375px]:w-10 min-[375px]:h-10 sm:w-12 sm:h-12 mx-auto mb-3 min-[375px]:mb-4 text-gray-300" />
                                                <p className="text-xs min-[375px]:text-sm">No emails in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.emails.map((email) => (
                                                <div
                                                    key={email.id}
                                                    className={`p-3 min-[375px]:p-4 rounded-lg min-[375px]:rounded-xl border transition-all hover:shadow-md cursor-pointer ${
                                                        email.is_read
                                                            ? "bg-white border-gray-200"
                                                            : "bg-blue-50 border-blue-200"
                                                    }`}
                                                    onClick={() => handleAskAbout("email", email)}
                                                >
                                                    <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                        <span className="text-lg min-[375px]:text-xl shrink-0">{sourceIcons[email.source] || "📧"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <div className="flex items-center gap-1.5 min-[375px]:gap-2">
                                                                <p className={`font-medium text-xs min-[375px]:text-sm truncate ${email.is_read ? "text-gray-700" : "text-gray-900"}`}>
                                                                    {email.subject}
                                                                </p>
                                                                {email.has_attachments && <span className="text-xs min-[375px]:text-sm shrink-0">📎</span>}
                                                            </div>
                                                            <p className="text-xs min-[375px]:text-sm text-gray-500 truncate">{email.sender}</p>
                                                            <p className="text-xs min-[375px]:text-sm text-gray-400 mt-1 line-clamp-2">{email.snippet}</p>
                                                            {email.labels.length > 0 && (
                                                                <div className="flex gap-1 mt-1.5 min-[375px]:mt-2 flex-wrap">
                                                                    {email.labels.slice(0, 3).map((label) => (
                                                                        <span key={label} className="text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 bg-gray-100 text-gray-600 rounded">
                                                                            {label}
                                                                        </span>
                                                                    ))}
                                                                </div>
                                                            )}
                                                        </div>
                                                        <span className="text-[10px] min-[375px]:text-xs text-gray-400 whitespace-nowrap shrink-0">
                                                            {formatTime(email.timestamp)}
                                                        </span>
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                )}

                                {/* Chats Tab */}
                                {activeTab === "chats" && (
                                    <div className="space-y-2 min-[375px]:space-y-2.5 sm:space-y-3">
                                        {context?.chats.length === 0 ? (
                                            <div className="text-center py-8 min-[375px]:py-10 sm:py-12 text-gray-500">
                                                <MessageSquare size={32} className="min-[375px]:w-10 min-[375px]:h-10 sm:w-12 sm:h-12 mx-auto mb-3 min-[375px]:mb-4 text-gray-300" />
                                                <p className="text-xs min-[375px]:text-sm">No chat messages in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.chats.map((chat) => (
                                                <div
                                                    key={chat.id}
                                                    className="p-3 min-[375px]:p-4 bg-white rounded-lg min-[375px]:rounded-xl border border-gray-200 hover:shadow-md transition-shadow"
                                                >
                                                    <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                        <span className="text-lg min-[375px]:text-xl shrink-0">{sourceIcons[chat.source] || "💬"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <div className="flex items-center gap-1.5 min-[375px]:gap-2 flex-wrap">
                                                                <p className="font-medium text-xs min-[375px]:text-sm text-gray-900">{chat.sender}</p>
                                                                <span className="text-gray-400 text-xs min-[375px]:text-sm">in</span>
                                                                <p className="text-indigo-600 text-xs min-[375px]:text-sm">#{chat.channel}</p>
                                                            </div>
                                                            <p className="text-xs min-[375px]:text-sm text-gray-600 mt-1 break-words">{chat.content}</p>
                                                            {chat.reactions.length > 0 && (
                                                                <div className="flex gap-1 mt-1.5 min-[375px]:mt-2 flex-wrap">
                                                                    {chat.reactions.map((r, i) => (
                                                                        <span key={i} className="text-xs min-[375px]:text-sm">{r}</span>
                                                                    ))}
                                                                </div>
                                                            )}
                                                        </div>
                                                        <span className="text-[10px] min-[375px]:text-xs text-gray-400 whitespace-nowrap shrink-0">
                                                            {formatTime(chat.timestamp)}
                                                        </span>
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                )}

                                {/* Tasks Tab */}
                                {activeTab === "tasks" && (
                                    <div className="space-y-2 min-[375px]:space-y-2.5 sm:space-y-3">
                                        {context?.tasks.length === 0 ? (
                                            <div className="text-center py-8 min-[375px]:py-10 sm:py-12 text-gray-500">
                                                <CheckSquare size={32} className="min-[375px]:w-10 min-[375px]:h-10 sm:w-12 sm:h-12 mx-auto mb-3 min-[375px]:mb-4 text-gray-300" />
                                                <p className="text-xs min-[375px]:text-sm">No tasks updated in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.tasks.map((task) => (
                                                <div
                                                    key={task.id}
                                                    className="p-3 min-[375px]:p-4 bg-white rounded-lg min-[375px]:rounded-xl border border-gray-200 hover:shadow-md transition-shadow cursor-pointer"
                                                    onClick={() => handleAskAbout("task", task)}
                                                >
                                                    <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                        <span className="text-lg min-[375px]:text-xl shrink-0">{sourceIcons[task.source] || "✅"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">{task.title}</p>
                                                            <div className="flex items-center gap-1.5 min-[375px]:gap-2 mt-1.5 min-[375px]:mt-2 flex-wrap">
                                                                <span className={`text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 rounded-full ${statusColors[task.status.toLowerCase()] || "bg-gray-100 text-gray-600"}`}>
                                                                    {task.status}
                                                                </span>
                                                                {task.priority && (
                                                                    <span className={`text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 rounded-full border ${priorityColors[task.priority.toLowerCase()] || "bg-gray-100"}`}>
                                                                        P{task.priority}
                                                                    </span>
                                                                )}
                                                                {task.project && (
                                                                    <span className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">
                                                                        📁 {task.project}
                                                                    </span>
                                                                )}
                                                                {task.assignee && (
                                                                    <span className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">
                                                                        👤 {task.assignee}
                                                                    </span>
                                                                )}
                                                            </div>
                                                            {task.due_date && (
                                                                <p className="text-[10px] min-[375px]:text-xs text-gray-400 mt-1.5 min-[375px]:mt-2">
                                                                    Due: {(() => {
                                                                        try {
                                                                            const dueDate = parseISO(task.due_date);
                                                                            return isValid(dueDate) ? format(dueDate, 'MMM d, yyyy') : 'Invalid date';
                                                                        } catch {
                                                                            return 'Invalid date';
                                                                        }
                                                                    })()}
                                                                </p>
                                                            )}
                                                        </div>
                                                        <span className="text-[10px] min-[375px]:text-xs text-gray-400 whitespace-nowrap shrink-0">
                                                            {formatTime(task.updated_at)}
                                                        </span>
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                )}

                                {/* Meetings Tab */}
                                {activeTab === "meetings" && (
                                    <div className="space-y-2 min-[375px]:space-y-2.5 sm:space-y-3">
                                        {context?.meetings.length === 0 ? (
                                            <div className="text-center py-8 min-[375px]:py-10 sm:py-12 text-gray-500">
                                                <Calendar size={32} className="min-[375px]:w-10 min-[375px]:h-10 sm:w-12 sm:h-12 mx-auto mb-3 min-[375px]:mb-4 text-gray-300" />
                                                <p className="text-xs min-[375px]:text-sm">No meetings in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.meetings.map((meeting) => (
                                                <div
                                                    key={meeting.id}
                                                    className="p-3 min-[375px]:p-4 bg-white rounded-lg min-[375px]:rounded-xl border border-gray-200 hover:shadow-md transition-shadow"
                                                >
                                                    <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                        <span className="text-lg min-[375px]:text-xl shrink-0">{sourceIcons[meeting.source] || "📹"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">{meeting.title}</p>
                                                            <p className="text-xs min-[375px]:text-sm text-gray-500 mt-1">
                                                                {(() => {
                                                                    try {
                                                                        const meetingDate = parseISO(meeting.start_time);
                                                                        return isValid(meetingDate)
                                                                            ? format(meetingDate, 'MMM d, yyyy h:mm a')
                                                                            : 'Unknown time';
                                                                    } catch {
                                                                        return 'Unknown time';
                                                                    }
                                                                })()} • {meeting.duration_minutes} minutes
                                                            </p>
                                                            {meeting.participants.length > 0 && (
                                                                <div className="flex items-center gap-1.5 min-[375px]:gap-2 mt-1.5 min-[375px]:mt-2">
                                                                    <Users size={12} className="min-[375px]:w-[13px] min-[375px]:h-[13px] sm:w-[14px] sm:h-[14px] text-gray-400 shrink-0" />
                                                                    <span className="text-[10px] min-[375px]:text-xs text-gray-500 truncate">
                                                                        {meeting.participants.join(", ")}
                                                                    </span>
                                                                </div>
                                                            )}
                                                            <div className="flex gap-1.5 min-[375px]:gap-2 mt-1.5 min-[375px]:mt-2 flex-wrap">
                                                                {meeting.has_recording && (
                                                                    <span className="text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 min-[375px]:py-1 bg-blue-100 text-blue-600 rounded-lg">
                                                                        📹 Recording Available
                                                                    </span>
                                                                )}
                                                                {meeting.has_transcript && (
                                                                    <span className="text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 min-[375px]:py-1 bg-green-100 text-green-600 rounded-lg">
                                                                        📝 Transcript Available
                                                                    </span>
                                                                )}
                                                            </div>
                                                        </div>
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                )}

                                {/* Documents Tab */}
                                {activeTab === "documents" && (
                                    <div className="space-y-2 min-[375px]:space-y-2.5 sm:space-y-3">
                                        {context?.documents.length === 0 ? (
                                            <div className="text-center py-8 min-[375px]:py-10 sm:py-12 text-gray-500">
                                                <FileText size={32} className="min-[375px]:w-10 min-[375px]:h-10 sm:w-12 sm:h-12 mx-auto mb-3 min-[375px]:mb-4 text-gray-300" />
                                                <p className="text-xs min-[375px]:text-sm">No documents modified in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.documents.map((doc) => (
                                                <div
                                                    key={doc.id}
                                                    className="p-3 min-[375px]:p-4 bg-white rounded-lg min-[375px]:rounded-xl border border-gray-200 hover:shadow-md transition-shadow"
                                                >
                                                    <div className="flex items-start gap-2 min-[375px]:gap-2.5 sm:gap-3">
                                                        <span className="text-lg min-[375px]:text-xl shrink-0">{sourceIcons[doc.source] || "📁"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="font-medium text-xs min-[375px]:text-sm text-gray-900 truncate">{doc.name}</p>
                                                            <p className="text-xs min-[375px]:text-sm text-gray-500 mt-1 truncate">
                                                                Modified by {doc.modified_by}
                                                            </p>
                                                            <div className="flex items-center gap-1.5 min-[375px]:gap-2 mt-1.5 min-[375px]:mt-2 flex-wrap">
                                                                <span className="text-[10px] min-[375px]:text-xs px-1.5 min-[375px]:px-2 py-0.5 bg-gray-100 text-gray-600 rounded">
                                                                    {doc.type.split("/").pop()}
                                                                </span>
                                                                {doc.url && (
                                                                    <a
                                                                        href={doc.url}
                                                                        target="_blank"
                                                                        rel="noopener noreferrer"
                                                                        className="text-[10px] min-[375px]:text-xs text-indigo-600 hover:underline flex items-center gap-1"
                                                                    >
                                                                        Open <ExternalLink size={10} className="min-[375px]:w-[11px] min-[375px]:h-[11px]" />
                                                                    </a>
                                                                )}
                                                            </div>
                                                        </div>
                                                        <span className="text-[10px] min-[375px]:text-xs text-gray-400 whitespace-nowrap shrink-0">
                                                            {formatTime(doc.modified_at)}
                                                        </span>
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                )}
                            </>
                        )}
                    </div>

                {/* Footer with Errors */}
                {context?.errors && Object.keys(context.errors).length > 0 && (
                    <div className="border-t border-gray-200 px-3 min-[375px]:px-4 sm:px-6 py-2 min-[375px]:py-2.5 sm:py-3 bg-amber-50">
                        <div className="flex items-center gap-1.5 min-[375px]:gap-2 text-amber-700 text-xs min-[375px]:text-sm">
                            <AlertCircle size={14} className="min-[375px]:w-[15px] min-[375px]:h-[15px] sm:w-4 sm:h-4 shrink-0" />
                            <span className="break-words">Some sources had issues: {Object.keys(context.errors).join(", ")}</span>
                        </div>
                    </div>
                )}
            </motion.div>
        </>
    );
}
