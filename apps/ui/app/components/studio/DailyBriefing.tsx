"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
    X,
    Mail,
    MessageSquare,
    CheckSquare,
    Calendar,
    FileText,
    Clock,
    AlertCircle,
    ChevronRight,
    RefreshCw,
    Sparkles,
    Inbox,
    Users,
    ExternalLink,
    Filter,
    Sun,
    Coffee,
    Zap,
    TrendingUp,
    Bell,
    MailOpen,
    MessageCircle,
    ListTodo,
    Video,
    Loader2,
    Settings,
    Send,
    LayoutDashboard,
} from "lucide-react";
import { Spectacular3DDashboard } from "../dashboard/Spectacular3DDashboard";
import { IntelligentMyDay } from "../intelligence/IntelligentMyDay";
import { formatDistanceToNow, parseISO, isValid, format, subHours } from "date-fns";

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

    // Define constants and functions that will be used by useEffect
    const CONTEXT_AGGREGATOR_URL = "http://localhost:8006";
    const DAILY_BRIEFING_URL = "http://localhost:8008";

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
                    timestamp: a?.timestamp || new Date().toISOString(),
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
                    timestamp: a?.timestamp || new Date().toISOString(),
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
                    updated_at: a?.timestamp || new Date().toISOString(),
                })),
            meetings: safeActivities
                .filter((a) => a?.activity_type === 'meeting')
                .map((a) => ({
                    id: a?.activity_id || a?.id || '',
                    source: a?.source || 'unknown',
                    title: a?.data?.title || a?.metadata?.title || a?.summary || '',
                    start_time: a?.data?.start_time || a?.metadata?.start_time || a?.timestamp || new Date().toISOString(),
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
                    modified_at: a?.timestamp || new Date().toISOString(),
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
                <div className="bg-white border-b border-gray-200 px-6 py-4">
                    <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                            <div className="w-10 h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-xl flex items-center justify-center text-white">
                                <GreetingIcon size={20} />
                            </div>
                            <div>
                                <h2 className="text-lg font-semibold text-gray-900">{greeting.text}!</h2>
                                <p className="text-gray-500 text-sm">
                                    Your briefing for the last {hours} hours
                                </p>
                            </div>
                        </div>
                        <div className="flex items-center gap-2">
                            {/* Data source indicator */}
                            {dataSource && (
                                <div className={`px-3 py-1 rounded-lg text-xs font-medium ${
                                    dataSource === 'stored'
                                        ? 'bg-green-100 text-green-700'
                                        : 'bg-blue-100 text-blue-700'
                                }`}>
                                    {dataSource === 'stored' ? '⚡ Fast (Cached)' : '🔄 Live'}
                                </div>
                            )}
                            <select
                                value={hours}
                                onChange={(e) => setHours(Number(e.target.value))}
                                className="bg-gray-100 text-gray-700 border border-gray-200 rounded-lg px-3 py-2 text-sm cursor-pointer hover:bg-gray-200 transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500"
                            >
                                <option value={12}>12 hours</option>
                                <option value={24}>24 hours</option>
                                <option value={48}>48 hours</option>
                                <option value={72}>3 days</option>
                            </select>
                            <div className="relative group">
                                <button
                                    onClick={() => handleRefresh(false)}
                                    disabled={refreshing}
                                    className="p-2 bg-gray-100 text-gray-600 rounded-lg hover:bg-gray-200 transition-colors disabled:opacity-50"
                                    title="Refresh from cache"
                                >
                                    <RefreshCw size={18} className={refreshing ? "animate-spin" : ""} />
                                </button>
                                {/* Dropdown for force live refresh */}
                                <button
                                    onClick={() => handleRefresh(true)}
                                    disabled={refreshing}
                                    className="absolute top-0 left-full ml-1 p-2 bg-blue-100 text-blue-600 rounded-lg hover:bg-blue-200 transition-colors disabled:opacity-50 opacity-0 group-hover:opacity-100"
                                    title="Force refresh from live sources (slower)"
                                >
                                    <Zap size={18} />
                                </button>
                            </div>
                            <button
                                onClick={onClose}
                                className="p-2 bg-gray-100 text-gray-600 rounded-lg hover:bg-gray-200 transition-colors"
                                title="Close"
                            >
                                <X size={18} />
                            </button>
                        </div>
                    </div>

                    {/* Quick Stats - Cards row */}
                    {summary && (
                        <div className="grid grid-cols-5 gap-3 mt-4">
                            <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-3 border border-blue-200">
                                <div className="flex items-center gap-2 mb-1">
                                    <Mail size={14} className="text-blue-600" />
                                    <span className="text-xs text-blue-600 font-medium">Emails</span>
                                </div>
                                <p className="text-2xl font-bold text-blue-700">{summary.counts.unread_emails}</p>
                            </div>
                            <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-xl p-3 border border-purple-200">
                                <div className="flex items-center gap-2 mb-1">
                                    <MessageSquare size={14} className="text-purple-600" />
                                    <span className="text-xs text-purple-600 font-medium">Messages</span>
                                </div>
                                <p className="text-2xl font-bold text-purple-700">{summary.counts.chats}</p>
                            </div>
                            <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-xl p-3 border border-green-200">
                                <div className="flex items-center gap-2 mb-1">
                                    <CheckSquare size={14} className="text-green-600" />
                                    <span className="text-xs text-green-600 font-medium">Tasks</span>
                                </div>
                                <p className="text-2xl font-bold text-green-700">{summary.counts.tasks}</p>
                            </div>
                            <div className="bg-gradient-to-br from-orange-50 to-orange-100 rounded-xl p-3 border border-orange-200">
                                <div className="flex items-center gap-2 mb-1">
                                    <Calendar size={14} className="text-orange-600" />
                                    <span className="text-xs text-orange-600 font-medium">Meetings</span>
                                </div>
                                <p className="text-2xl font-bold text-orange-700">{summary.counts.meetings}</p>
                            </div>
                            <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-xl p-3 border border-gray-200">
                                <div className="flex items-center gap-2 mb-1">
                                    <FileText size={14} className="text-gray-600" />
                                    <span className="text-xs text-gray-600 font-medium">Docs</span>
                                </div>
                                <p className="text-2xl font-bold text-gray-700">{summary.counts.documents}</p>
                            </div>
                        </div>
                    )}
                </div>

                {/* Tabs - Clean integrated design */}
                <div className="bg-white border-b border-gray-200 px-6">
                    <div className="flex gap-1">
                        {tabs.map((tab) => {
                            const Icon = tab.icon;
                            return (
                                <button
                                    key={tab.id}
                                    onClick={() => setActiveTab(tab.id)}
                                    className={`px-4 py-3 text-sm font-medium border-b-2 transition-all flex items-center gap-2 ${
                                        activeTab === tab.id
                                            ? "border-indigo-600 text-indigo-600 bg-indigo-50/50"
                                            : "border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50"
                                    }`}
                                >
                                    <Icon size={16} />
                                    {tab.label}
                                    {tab.count !== undefined && tab.count > 0 && (
                                        <span className={`px-2 py-0.5 text-xs rounded-full font-medium ${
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
                <div className="flex-1 overflow-y-auto p-6 bg-gray-50">
                    {loading ? (
                        <div className="flex flex-col items-center justify-center h-full text-gray-500">
                            <Loader2 size={32} className="animate-spin mb-3" />
                            <p className="text-sm">Loading your daily briefing...</p>
                        </div>
                    ) : error ? (
                        <div className="flex flex-col items-center justify-center h-full text-gray-500">
                            <AlertCircle size={32} className="mb-3 text-red-400" />
                            <p className="text-red-600 text-sm">{error}</p>
                            <button
                                onClick={handleRefresh}
                                className="mt-3 px-3 py-1.5 bg-indigo-600 text-white text-sm rounded-lg hover:bg-indigo-700"
                            >
                                Try Again
                            </button>
                        </div>
                    ) : (
                            <>
                                {/* Overview Tab */}
                                {activeTab === "overview" && (
                                    <div className="space-y-6">
                                        {/* AI Actions */}
                                        <div className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-xl p-5 border border-indigo-100">
                                            <div className="flex items-center gap-2 mb-4">
                                                <Sparkles size={18} className="text-indigo-600" />
                                                <h3 className="font-semibold text-gray-900">AI Assistant</h3>
                                            </div>
                                            <div className="grid grid-cols-2 gap-3">
                                                <button
                                                    onClick={() => handleAskAbout("plan_day")}
                                                    className="flex items-center gap-3 p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-10 h-10 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600 group-hover:bg-indigo-600 group-hover:text-white transition-colors">
                                                        <Calendar size={18} />
                                                    </div>
                                                    <div>
                                                        <p className="font-medium text-gray-900">Plan My Day</p>
                                                        <p className="text-xs text-gray-500">Get a smart schedule</p>
                                                    </div>
                                                </button>
                                                <button
                                                    onClick={() => handleAskAbout("prioritize")}
                                                    className="flex items-center gap-3 p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center text-purple-600 group-hover:bg-purple-600 group-hover:text-white transition-colors">
                                                        <TrendingUp size={18} />
                                                    </div>
                                                    <div>
                                                        <p className="font-medium text-gray-900">Prioritize Tasks</p>
                                                        <p className="text-xs text-gray-500">Focus on what matters</p>
                                                    </div>
                                                </button>
                                                <button
                                                    onClick={() => handleAskAbout("summarize_emails")}
                                                    className="flex items-center gap-3 p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-10 h-10 bg-pink-100 rounded-lg flex items-center justify-center text-pink-600 group-hover:bg-pink-600 group-hover:text-white transition-colors">
                                                        <Mail size={18} />
                                                    </div>
                                                    <div>
                                                        <p className="font-medium text-gray-900">Summarize Emails</p>
                                                        <p className="text-xs text-gray-500">Key points at a glance</p>
                                                    </div>
                                                </button>
                                                <button
                                                    onClick={() => handleAskAbout("summarize_chats")}
                                                    className="flex items-center gap-3 p-3 bg-white rounded-lg border border-indigo-200 hover:border-indigo-400 hover:shadow-md transition-all text-left group"
                                                >
                                                    <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center text-green-600 group-hover:bg-green-600 group-hover:text-white transition-colors">
                                                        <MessageSquare size={18} />
                                                    </div>
                                                    <div>
                                                        <p className="font-medium text-gray-900">Chat Summary</p>
                                                        <p className="text-xs text-gray-500">Action items from chats</p>
                                                    </div>
                                                </button>
                                            </div>
                                        </div>

                                        {/* Two Column Layout */}
                                        <div className="grid grid-cols-2 gap-6">
                                            {/* Priority Items */}
                                            <div className="space-y-4">
                                                <h3 className="font-semibold text-gray-900 flex items-center gap-2">
                                                    <Zap size={18} className="text-amber-500" />
                                                    Needs Attention
                                                </h3>

                                                {/* Unread Emails */}
                                                {context?.emails.filter(e => !e.is_read).slice(0, 3).map((email) => (
                                                    <div
                                                        key={email.id}
                                                        className="p-4 bg-white border border-gray-200 rounded-xl hover:shadow-md transition-shadow cursor-pointer group"
                                                        onClick={() => handleAskAbout("email", email)}
                                                    >
                                                        <div className="flex items-start gap-3">
                                                            <span className="text-lg">{sourceIcons[email.source] || "📧"}</span>
                                                            <div className="flex-1 min-w-0">
                                                                <p className="font-medium text-gray-900 truncate">{email.subject}</p>
                                                                <p className="text-sm text-gray-500">{email.sender}</p>
                                                                <p className="text-xs text-gray-400 mt-1 line-clamp-2">{email.snippet}</p>
                                                            </div>
                                                            <span className="text-xs text-gray-400">{formatTime(email.timestamp)}</span>
                                                        </div>
                                                        <div className="mt-2 flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                                                            <button className="text-xs px-2 py-1 bg-indigo-100 text-indigo-600 rounded hover:bg-indigo-200">
                                                                <Send size={12} className="inline mr-1" />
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
                                                            className="p-4 bg-white border border-gray-200 rounded-xl hover:shadow-md transition-shadow cursor-pointer"
                                                            onClick={() => handleAskAbout("task", task)}
                                                        >
                                                            <div className="flex items-start gap-3">
                                                                <span className="text-lg">{sourceIcons[task.source] || "✅"}</span>
                                                                <div className="flex-1 min-w-0">
                                                                    <p className="font-medium text-gray-900">{task.title}</p>
                                                                    <div className="flex items-center gap-2 mt-1">
                                                                        {task.priority && (
                                                                            <span className={`text-xs px-2 py-0.5 rounded-full border ${priorityColors[task.priority.toLowerCase()] || "bg-gray-100"}`}>
                                                                                {task.priority}
                                                                            </span>
                                                                        )}
                                                                        <span className={`text-xs px-2 py-0.5 rounded-full ${statusColors[task.status.toLowerCase()] || "bg-gray-100"}`}>
                                                                            {task.status}
                                                                        </span>
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    ))}
                                            </div>

                                            {/* Today's Schedule */}
                                            <div className="space-y-4">
                                                <h3 className="font-semibold text-gray-900 flex items-center gap-2">
                                                    <Calendar size={18} className="text-indigo-500" />
                                                    Today&apos;s Schedule
                                                </h3>

                                                {context?.meetings.length === 0 ? (
                                                    <div className="p-6 bg-gray-50 rounded-xl text-center text-gray-500">
                                                        <Calendar size={32} className="mx-auto mb-2 text-gray-300" />
                                                        <p>No meetings scheduled</p>
                                                    </div>
                                                ) : (
                                                    context?.meetings.slice(0, 5).map((meeting) => (
                                                        <div
                                                            key={meeting.id}
                                                            className="p-4 bg-white border border-gray-200 rounded-xl hover:shadow-md transition-shadow"
                                                        >
                                                            <div className="flex items-start gap-3">
                                                                <div className="text-center">
                                                                    <span className="text-lg">{sourceIcons[meeting.source] || "📹"}</span>
                                                                </div>
                                                                <div className="flex-1 min-w-0">
                                                                    <p className="font-medium text-gray-900">{meeting.title}</p>
                                                                    <p className="text-sm text-gray-500">
                                                                        {formatMeetingTime(meeting.start_time)} • {meeting.duration_minutes}min
                                                                    </p>
                                                                    {meeting.participants.length > 0 && (
                                                                        <div className="flex items-center gap-1 mt-2">
                                                                            <Users size={12} className="text-gray-400" />
                                                                            <span className="text-xs text-gray-500">
                                                                                {meeting.participants.slice(0, 3).join(", ")}
                                                                                {meeting.participants.length > 3 && ` +${meeting.participants.length - 3}`}
                                                                            </span>
                                                                        </div>
                                                                    )}
                                                                </div>
                                                                <div className="flex flex-col gap-1">
                                                                    {meeting.has_recording && (
                                                                        <span className="text-xs px-2 py-0.5 bg-blue-100 text-blue-600 rounded">📹</span>
                                                                    )}
                                                                    {meeting.has_transcript && (
                                                                        <span className="text-xs px-2 py-0.5 bg-green-100 text-green-600 rounded">📝</span>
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
                                            <h3 className="font-semibold text-gray-900 flex items-center gap-2 mb-4">
                                                <Clock size={18} className="text-gray-500" />
                                                Recent Activity
                                            </h3>
                                            <div className="space-y-2">
                                                {context?.chats.slice(0, 5).map((chat) => (
                                                    <div
                                                        key={chat.id}
                                                        className="p-3 bg-gray-50 rounded-lg flex items-center gap-3 hover:bg-gray-100 transition-colors"
                                                    >
                                                        <span className="text-lg">{sourceIcons[chat.source] || "💬"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="text-sm">
                                                                <span className="font-medium">{chat.sender}</span>
                                                                <span className="text-gray-500"> in </span>
                                                                <span className="text-indigo-600">{chat.channel}</span>
                                                            </p>
                                                            <p className="text-xs text-gray-500 truncate">{chat.content}</p>
                                                        </div>
                                                        <span className="text-xs text-gray-400 whitespace-nowrap">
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
                                    <div className="space-y-3">
                                        {context?.emails.length === 0 ? (
                                            <div className="text-center py-12 text-gray-500">
                                                <Inbox size={48} className="mx-auto mb-4 text-gray-300" />
                                                <p>No emails in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.emails.map((email) => (
                                                <div
                                                    key={email.id}
                                                    className={`p-4 rounded-xl border transition-all hover:shadow-md cursor-pointer ${
                                                        email.is_read
                                                            ? "bg-white border-gray-200"
                                                            : "bg-blue-50 border-blue-200"
                                                    }`}
                                                    onClick={() => handleAskAbout("email", email)}
                                                >
                                                    <div className="flex items-start gap-3">
                                                        <span className="text-xl">{sourceIcons[email.source] || "📧"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <div className="flex items-center gap-2">
                                                                <p className={`font-medium ${email.is_read ? "text-gray-700" : "text-gray-900"}`}>
                                                                    {email.subject}
                                                                </p>
                                                                {email.has_attachments && <span className="text-sm">📎</span>}
                                                            </div>
                                                            <p className="text-sm text-gray-500">{email.sender}</p>
                                                            <p className="text-sm text-gray-400 mt-1 line-clamp-2">{email.snippet}</p>
                                                            {email.labels.length > 0 && (
                                                                <div className="flex gap-1 mt-2">
                                                                    {email.labels.slice(0, 3).map((label) => (
                                                                        <span key={label} className="text-xs px-2 py-0.5 bg-gray-100 text-gray-600 rounded">
                                                                            {label}
                                                                        </span>
                                                                    ))}
                                                                </div>
                                                            )}
                                                        </div>
                                                        <span className="text-xs text-gray-400 whitespace-nowrap">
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
                                    <div className="space-y-3">
                                        {context?.chats.length === 0 ? (
                                            <div className="text-center py-12 text-gray-500">
                                                <MessageSquare size={48} className="mx-auto mb-4 text-gray-300" />
                                                <p>No chat messages in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.chats.map((chat) => (
                                                <div
                                                    key={chat.id}
                                                    className="p-4 bg-white rounded-xl border border-gray-200 hover:shadow-md transition-shadow"
                                                >
                                                    <div className="flex items-start gap-3">
                                                        <span className="text-xl">{sourceIcons[chat.source] || "💬"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <div className="flex items-center gap-2">
                                                                <p className="font-medium text-gray-900">{chat.sender}</p>
                                                                <span className="text-gray-400">in</span>
                                                                <p className="text-indigo-600">#{chat.channel}</p>
                                                            </div>
                                                            <p className="text-sm text-gray-600 mt-1">{chat.content}</p>
                                                            {chat.reactions.length > 0 && (
                                                                <div className="flex gap-1 mt-2">
                                                                    {chat.reactions.map((r, i) => (
                                                                        <span key={i} className="text-sm">{r}</span>
                                                                    ))}
                                                                </div>
                                                            )}
                                                        </div>
                                                        <span className="text-xs text-gray-400 whitespace-nowrap">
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
                                    <div className="space-y-3">
                                        {context?.tasks.length === 0 ? (
                                            <div className="text-center py-12 text-gray-500">
                                                <CheckSquare size={48} className="mx-auto mb-4 text-gray-300" />
                                                <p>No tasks updated in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.tasks.map((task) => (
                                                <div
                                                    key={task.id}
                                                    className="p-4 bg-white rounded-xl border border-gray-200 hover:shadow-md transition-shadow cursor-pointer"
                                                    onClick={() => handleAskAbout("task", task)}
                                                >
                                                    <div className="flex items-start gap-3">
                                                        <span className="text-xl">{sourceIcons[task.source] || "✅"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="font-medium text-gray-900">{task.title}</p>
                                                            <div className="flex items-center gap-2 mt-2 flex-wrap">
                                                                <span className={`text-xs px-2 py-0.5 rounded-full ${statusColors[task.status.toLowerCase()] || "bg-gray-100 text-gray-600"}`}>
                                                                    {task.status}
                                                                </span>
                                                                {task.priority && (
                                                                    <span className={`text-xs px-2 py-0.5 rounded-full border ${priorityColors[task.priority.toLowerCase()] || "bg-gray-100"}`}>
                                                                        P{task.priority}
                                                                    </span>
                                                                )}
                                                                {task.project && (
                                                                    <span className="text-xs text-gray-500">
                                                                        📁 {task.project}
                                                                    </span>
                                                                )}
                                                                {task.assignee && (
                                                                    <span className="text-xs text-gray-500">
                                                                        👤 {task.assignee}
                                                                    </span>
                                                                )}
                                                            </div>
                                                            {task.due_date && (
                                                                <p className="text-xs text-gray-400 mt-2">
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
                                                        <span className="text-xs text-gray-400 whitespace-nowrap">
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
                                    <div className="space-y-3">
                                        {context?.meetings.length === 0 ? (
                                            <div className="text-center py-12 text-gray-500">
                                                <Calendar size={48} className="mx-auto mb-4 text-gray-300" />
                                                <p>No meetings in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.meetings.map((meeting) => (
                                                <div
                                                    key={meeting.id}
                                                    className="p-4 bg-white rounded-xl border border-gray-200 hover:shadow-md transition-shadow"
                                                >
                                                    <div className="flex items-start gap-3">
                                                        <span className="text-xl">{sourceIcons[meeting.source] || "📹"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="font-medium text-gray-900">{meeting.title}</p>
                                                            <p className="text-sm text-gray-500 mt-1">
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
                                                                <div className="flex items-center gap-2 mt-2">
                                                                    <Users size={14} className="text-gray-400" />
                                                                    <span className="text-xs text-gray-500">
                                                                        {meeting.participants.join(", ")}
                                                                    </span>
                                                                </div>
                                                            )}
                                                            <div className="flex gap-2 mt-2">
                                                                {meeting.has_recording && (
                                                                    <span className="text-xs px-2 py-1 bg-blue-100 text-blue-600 rounded-lg">
                                                                        📹 Recording Available
                                                                    </span>
                                                                )}
                                                                {meeting.has_transcript && (
                                                                    <span className="text-xs px-2 py-1 bg-green-100 text-green-600 rounded-lg">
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
                                    <div className="space-y-3">
                                        {context?.documents.length === 0 ? (
                                            <div className="text-center py-12 text-gray-500">
                                                <FileText size={48} className="mx-auto mb-4 text-gray-300" />
                                                <p>No documents modified in the selected period</p>
                                            </div>
                                        ) : (
                                            context?.documents.map((doc) => (
                                                <div
                                                    key={doc.id}
                                                    className="p-4 bg-white rounded-xl border border-gray-200 hover:shadow-md transition-shadow"
                                                >
                                                    <div className="flex items-start gap-3">
                                                        <span className="text-xl">{sourceIcons[doc.source] || "📁"}</span>
                                                        <div className="flex-1 min-w-0">
                                                            <p className="font-medium text-gray-900">{doc.name}</p>
                                                            <p className="text-sm text-gray-500 mt-1">
                                                                Modified by {doc.modified_by}
                                                            </p>
                                                            <div className="flex items-center gap-2 mt-2">
                                                                <span className="text-xs px-2 py-0.5 bg-gray-100 text-gray-600 rounded">
                                                                    {doc.type.split("/").pop()}
                                                                </span>
                                                                {doc.url && (
                                                                    <a
                                                                        href={doc.url}
                                                                        target="_blank"
                                                                        rel="noopener noreferrer"
                                                                        className="text-xs text-indigo-600 hover:underline flex items-center gap-1"
                                                                    >
                                                                        Open <ExternalLink size={10} />
                                                                    </a>
                                                                )}
                                                            </div>
                                                        </div>
                                                        <span className="text-xs text-gray-400 whitespace-nowrap">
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
                    <div className="border-t border-gray-200 px-6 py-3 bg-amber-50">
                        <div className="flex items-center gap-2 text-amber-700 text-sm">
                            <AlertCircle size={16} />
                            <span>Some sources had issues: {Object.keys(context.errors).join(", ")}</span>
                        </div>
                    </div>
                )}
            </motion.div>
        </>
    );
}
