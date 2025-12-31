"use client";

import { useState, useEffect } from "react";
import { useUser, UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Bot,
  Workflow,
  FileText,
  MessageSquare,
  BookOpen,
  BarChart3,
  Settings,
  RefreshCw,
  Plus,
  Filter,
  Bell,
  Users,
  Zap,
  Clock,
  Shield,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  X,
} from "lucide-react";

interface DashboardMetrics {
  activeAgents: number;
  totalAgents: number;
  agentsByType: Record<string, number>;
  totalDocuments: number;
  totalChunks: number;
  ragStatus: string;
  tasksProcessed: number;
  avgResponseTime: string;
  fetchedAt: string;
}

export default function DashboardPage() {
  const { isSignedIn, isLoaded } = useUser();
  const router = useRouter();
  const [activeNav, setActiveNav] = useState("dashboard");
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [showMobileSidebar, setShowMobileSidebar] = useState(false);

  // Fetch real metrics from the API
  useEffect(() => {
    const fetchMetrics = async () => {
      try {
        const response = await fetch("/api/metrics");
        if (response.ok) {
          const data = await response.json();
          setMetrics(data.metrics);
        }
      } catch (error) {
        console.error("Failed to fetch metrics:", error);
      } finally {
        setIsLoading(false);
      }
    };

    if (isSignedIn) {
      fetchMetrics();
      // Refresh metrics every 30 seconds
      const interval = setInterval(fetchMetrics, 30000);
      return () => clearInterval(interval);
    }
  }, [isSignedIn]);

  if (!isLoaded || !isSignedIn) {
    return null;
  }

  const handleNavClick = (navId: string) => {
    setActiveNav(navId);
    const routes: Record<string, string> = {
      dashboard: "/dashboard",
      agents: "/agents",
      workflows: "/workflows",
      audio: "/audio",
      chat: "/chat",
      studio: "/studio",  // Unified studio for RAG, Chat, Agents
      analytics: "/analytics",
      settings: "/settings",
    };
    if (routes[navId]) {
      router.push(routes[navId]);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-white to-gray-100">
      <div className="flex h-screen overflow-hidden">
        {/* Mobile overlay */}
        {showMobileSidebar && (
          <div 
            className="fixed inset-0 bg-black/50 z-40 md:hidden"
            onClick={() => setShowMobileSidebar(false)}
          />
        )}

        {/* Left Sidebar */}
        <div className={`${showMobileSidebar ? 'fixed inset-y-0 left-0 z-50 md:relative md:z-auto' : 'hidden md:block'}`}>
          <Sidebar activeNav={activeNav} setActiveNav={handleNavClick} onClose={() => setShowMobileSidebar(false)} />
        </div>

        {/* Main Content */}
        <div className="flex-1 flex flex-col overflow-hidden min-w-0">
          {/* Header */}
          <header className="bg-white/80 backdrop-blur-xl border-b border-gray-200/50 px-3 md:px-6 py-3 md:py-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 md:gap-4 min-w-0 flex-1">
                {/* Mobile menu button */}
                <button
                  onClick={() => setShowMobileSidebar(!showMobileSidebar)}
                  className="md:hidden p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                  aria-label="Toggle sidebar"
                >
                  <LayoutDashboard className="w-5 h-5 text-gray-600" />
                </button>
                <div className="min-w-0">
                  <h1 className="text-lg md:text-2xl font-bold text-gray-900 truncate">Dashboard</h1>
                  <p className="text-xs md:text-sm text-gray-500 mt-0.5 truncate">
                    Monitor your AI agents and workflows
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 md:gap-3 shrink-0">
                <button className="p-2 rounded-xl md:rounded-2xl bg-white/60 backdrop-blur-sm border border-gray-200/50 hover:bg-white/80 transition-all touch-manipulation">
                  <RefreshCw className="w-4 h-4 md:w-5 md:h-5 text-gray-600" />
                </button>
                <button className="px-3 md:px-4 py-2 rounded-xl md:rounded-2xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white text-sm md:text-base font-medium flex items-center gap-2 hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20 touch-manipulation">
                  <Plus className="w-4 h-4" />
                  <span className="hidden sm:inline">New Agent</span>
                </button>
                <UserButton afterSignOutUrl="/sign-in" />
              </div>
            </div>
          </header>

          {/* Main Content Area */}
          <main className="flex-1 overflow-y-auto p-3 md:p-6">
            {/* Key Metrics */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4 mb-4 md:mb-6">
              <MetricCard
                icon={<Users className="w-5 h-5" />}
                value={isLoading ? "..." : String(metrics?.activeAgents || 0)}
                label="Active Agents"
                trend={`/${metrics?.totalAgents || 0} total`}
                iconBg="bg-green-500"
              />
              <MetricCard
                icon={<Zap className="w-5 h-5" />}
                value={isLoading ? "..." : String(metrics?.tasksProcessed || 0)}
                label="Tasks Processed"
                trend="today"
                iconBg="bg-blue-500"
              />
              <MetricCard
                icon={<Clock className="w-5 h-5" />}
                value={isLoading ? "..." : (metrics?.avgResponseTime || "N/A")}
                label="Avg Response Time"
                trend="avg"
                iconBg="bg-purple-500"
              />
              <MetricCard
                icon={<FileText className="w-5 h-5" />}
                value={isLoading ? "..." : String(metrics?.totalDocuments || 0)}
                label="Documents Indexed"
                trend={`${metrics?.totalChunks || 0} chunks`}
                iconBg="bg-indigo-500"
              />
            </div>

            {/* Active Agents and Recent Activity */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 md:gap-6 mb-4 md:mb-6">
              {/* Active Agents Section */}
              <div className="lg:col-span-2">
                <div className="bg-white/60 backdrop-blur-xl rounded-2xl md:rounded-3xl border border-gray-200/50 p-4 md:p-6 shadow-xl shadow-gray-900/5">
                  <div className="flex items-center justify-between mb-4 md:mb-6 gap-2">
                    <h2 className="text-base md:text-lg font-semibold text-gray-900 truncate">
                      Active Agents
                    </h2>
                    <button className="p-2 rounded-xl md:rounded-2xl bg-white/60 backdrop-blur-sm border border-gray-200/50 hover:bg-white/80 transition-all touch-manipulation shrink-0">
                      <Filter className="w-4 h-4 text-gray-600" />
                    </button>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 md:gap-4">
                    <AgentCard
                      name="Transcription Agent"
                      badge={metrics?.activeAgents ? "Active" : "Idle"}
                      description="Audio to Text"
                      tasks={`${metrics?.tasksProcessed ? Math.floor(metrics.tasksProcessed * 0.35) : 0} tasks`}
                      responseTime={metrics?.avgResponseTime || "N/A"}
                      confidence={metrics?.activeAgents ? 94 : 0}
                      iconBg="bg-green-500"
                    />
                    <AgentCard
                      name="Translation Agent"
                      badge={metrics?.activeAgents ? "Active" : "Idle"}
                      description="Multi-language"
                      tasks={`${metrics?.tasksProcessed ? Math.floor(metrics.tasksProcessed * 0.25) : 0} tasks`}
                      responseTime={metrics?.avgResponseTime || "N/A"}
                      confidence={metrics?.activeAgents ? 89 : 0}
                      iconBg="bg-amber-600"
                    />
                    <AgentCard
                      name="Summarization Agent"
                      badge={metrics?.activeAgents ? "Active" : "Idle"}
                      description="Key Points Extract"
                      tasks={`${metrics?.tasksProcessed ? Math.floor(metrics.tasksProcessed * 0.20) : 0} tasks`}
                      responseTime={metrics?.avgResponseTime || "N/A"}
                      confidence={metrics?.activeAgents ? 92 : 0}
                      iconBg="bg-blue-600"
                    />
                    <AgentCard
                      name="Intent Agent"
                      badge={metrics?.activeAgents ? "Active" : "Idle"}
                      description="Intent & Keywords"
                      tasks={`${metrics?.tasksProcessed ? Math.floor(metrics.tasksProcessed * 0.12) : 0} tasks`}
                      responseTime={metrics?.avgResponseTime || "N/A"}
                      confidence={metrics?.activeAgents ? 97 : 0}
                      iconBg="bg-purple-500"
                    />
                  </div>
                </div>
              </div>

              {/* Recent Activity */}
              <div className="bg-white/60 backdrop-blur-xl rounded-2xl md:rounded-3xl border border-gray-200/50 p-4 md:p-6 shadow-xl shadow-gray-900/5">
                <div className="flex items-center justify-between mb-4 md:mb-6 gap-2">
                  <h2 className="text-base md:text-lg font-semibold text-gray-900 truncate">
                    Recent Activity
                  </h2>
                  <Bell className="w-4 h-4 md:w-5 md:h-5 text-gray-400 shrink-0" />
                </div>
                <div className="space-y-4">
                  <ActivityItem
                    text="Audio file transcribed successfully"
                    agent="Transcription Agent"
                    time="2 min ago"
                    status="success"
                  />
                  <ActivityItem
                    text="Translation to Spanish completed"
                    agent="Translation Agent"
                    time="5 min ago"
                    status="success"
                  />
                  <ActivityItem
                    text="Summary generated with 5 key points"
                    agent="Summarization Agent"
                    time="8 min ago"
                    status="success"
                  />
                  <ActivityItem
                    text="Intent detected: Support inquiry"
                    agent="Intent Agent"
                    time="12 min ago"
                    status="success"
                  />
                  <ActivityItem
                    text="Audio quality too low for processing"
                    agent="Transcription Agent"
                    time="15 min ago"
                    status="warning"
                  />
                </div>
              </div>
            </div>

            {/* Live Processing Flow */}
            <div className="bg-white/60 backdrop-blur-xl rounded-2xl md:rounded-3xl border border-gray-200/50 p-4 md:p-6 shadow-xl shadow-gray-900/5">
              <div className="flex items-center justify-between mb-4 md:mb-6 gap-2">
                <h2 className="text-base md:text-lg font-semibold text-gray-900 truncate">
                  Live Processing Flow
                </h2>
                <div className="flex items-center gap-2 shrink-0">
                  <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                  <span className="text-xs md:text-sm text-gray-600 font-medium">Live</span>
                </div>
              </div>
              <ProcessingFlow />
            </div>
          </main>
        </div>
      </div>
    </div>
  );
}

// Sidebar Component
function Sidebar({
  activeNav,
  setActiveNav,
  onClose,
}: {
  activeNav: string;
  setActiveNav: (nav: string) => void;
  onClose?: () => void;
}) {
  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "agents", label: "Agents", icon: Bot },
    { id: "workflows", label: "Workflows", icon: Workflow },
    { id: "audio", label: "Audio Processing", icon: FileText },
    { id: "chat", label: "Chat", icon: MessageSquare },
    { id: "studio", label: "Studio", icon: BookOpen },
    { id: "analytics", label: "Analytics", icon: BarChart3 },
  ];

  return (
    <div className="w-64 bg-white/60 backdrop-blur-xl border-r border-gray-200/50 flex flex-col h-full">
      {/* Logo */}
      <div className="p-4 md:p-6 border-b border-gray-200/50">
        <div className="flex items-center gap-2 md:gap-3">
          <div className="w-8 h-8 md:w-10 md:h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-xl md:rounded-2xl flex items-center justify-center shadow-lg shadow-indigo-500/20 shrink-0">
            <div className="w-4 h-4 md:w-6 md:h-6 text-white font-bold text-xs md:text-base">IB</div>
          </div>
          <span className="text-base md:text-lg font-bold text-gray-900 truncate">Intellibooks Studio</span>
          {onClose && (
            <button
              onClick={onClose}
              className="ml-auto md:hidden p-1 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-3 md:p-4 space-y-2 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeNav === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                setActiveNav(item.id);
                onClose?.();
              }}
              className={`w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 rounded-xl md:rounded-2xl transition-all text-sm md:text-base touch-manipulation ${
                isActive
                  ? "bg-white/80 backdrop-blur-sm shadow-lg shadow-gray-900/5 text-gray-900 font-medium"
                  : "text-gray-600 hover:bg-white/40 hover:text-gray-900"
              }`}
            >
              <Icon className="w-4 h-4 md:w-5 md:h-5 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Settings */}
      <div className="p-3 md:p-4 border-t border-gray-200/50">
        <button className="w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 rounded-xl md:rounded-2xl text-gray-600 hover:bg-white/40 hover:text-gray-900 transition-all text-sm md:text-base touch-manipulation">
          <Settings className="w-4 h-4 md:w-5 md:h-5 shrink-0" />
          <span className="truncate">Settings</span>
        </button>
      </div>
    </div>
  );
}

// Metric Card Component
function MetricCard({
  icon,
  value,
  label,
  trend,
  iconBg,
}: {
  icon: React.ReactNode;
  value: string;
  label: string;
  trend: string;
  iconBg: string;
}) {
  return (
    <div className="bg-white/60 backdrop-blur-xl rounded-2xl md:rounded-3xl border border-gray-200/50 p-4 md:p-6 shadow-xl shadow-gray-900/5">
      <div className="flex items-start justify-between mb-3 md:mb-4">
        <div className={`w-10 h-10 md:w-12 md:h-12 ${iconBg} rounded-xl md:rounded-2xl flex items-center justify-center text-white shadow-lg shrink-0`}>
          {icon}
        </div>
        <span className="text-xs md:text-sm font-medium text-green-600 bg-green-50 px-2 py-1 rounded-lg md:rounded-xl truncate ml-2">
          {trend}
        </span>
      </div>
      <div className="text-2xl md:text-3xl font-bold text-gray-900 mb-1 truncate">{value}</div>
      <div className="text-xs md:text-sm text-gray-500 truncate">{label}</div>
    </div>
  );
}

// Agent Card Component
function AgentCard({
  name,
  badge,
  description,
  tasks,
  responseTime,
  confidence,
  iconBg,
}: {
  name: string;
  badge: string;
  description: string;
  tasks: string;
  responseTime: string;
  confidence: number;
  iconBg: string;
}) {
  return (
    <div className="bg-white/80 backdrop-blur-sm rounded-xl md:rounded-2xl border border-gray-200/50 p-3 md:p-4 hover:shadow-lg transition-all">
      <div className="flex items-start justify-between mb-2 md:mb-3 gap-2">
        <div className={`w-8 h-8 md:w-10 md:h-10 ${iconBg} rounded-lg md:rounded-xl flex items-center justify-center text-white shadow-md shrink-0`}>
          <FileText className="w-4 h-4 md:w-5 md:h-5" />
        </div>
        <span className="text-xs font-semibold bg-gray-100 text-gray-700 px-2 py-1 rounded-lg truncate">
          {badge}
        </span>
      </div>
      <h3 className="font-semibold text-sm md:text-base text-gray-900 mb-1 truncate">{name}</h3>
      <p className="text-xs text-gray-500 mb-2 md:mb-3 line-clamp-2">{description}</p>
      <div className="flex items-center justify-between text-xs text-gray-600 mb-2 md:mb-3 gap-2">
        <span className="truncate">{tasks}</span>
        <span className="truncate">{responseTime}</span>
      </div>
      <div className="space-y-1">
        <div className="flex items-center justify-between text-xs gap-2">
          <span className="text-gray-500 truncate">Confidence</span>
          <span className="font-medium text-gray-700 shrink-0">{confidence}%</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2 overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-green-400 to-green-500 rounded-full transition-all"
            style={{ width: `${confidence}%` }}
          ></div>
        </div>
      </div>
    </div>
  );
}

// Activity Item Component
function ActivityItem({
  text,
  agent,
  time,
  status,
}: {
  text: string;
  agent: string;
  time: string;
  status: "success" | "warning" | "error";
}) {
  const statusConfig = {
    success: { icon: CheckCircle2, color: "text-green-500", bg: "bg-green-50" },
    warning: { icon: AlertTriangle, color: "text-orange-500", bg: "bg-orange-50" },
    error: { icon: AlertCircle, color: "text-red-500", bg: "bg-red-50" },
  };

  const config = statusConfig[status];
  const Icon = config.icon;

  return (
    <div className="flex items-start gap-3">
      <div className={`w-2 h-2 ${config.color} rounded-full mt-2 flex-shrink-0`}></div>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-gray-900 font-medium line-clamp-2">{text}</p>
        <div className="flex items-center gap-2 mt-1 flex-wrap">
          <span className="text-xs text-gray-500 truncate">{agent}</span>
          <span className="text-xs text-gray-400 shrink-0">•</span>
          <span className="text-xs text-gray-500 truncate">{time}</span>
        </div>
      </div>
    </div>
  );
}

// Processing Flow Component
function ProcessingFlow() {
  const steps = [
    { label: "Audio", status: "completed", icon: FileText, message: "File uploaded" },
    { label: "Transcribe", status: "completed", icon: Bot, message: "Text extracted" },
    { label: "Translate", status: "processing", icon: BookOpen, message: "Processing..." },
    { label: "Summarize", status: "pending", icon: Users, message: "Awaiting" },
    { label: "Analyze", status: "pending", icon: Shield, message: "Awaiting" },
    { label: "Output", status: "pending", icon: CheckCircle2, message: "Awaiting" },
  ];

  return (
    <div className="flex items-center justify-between overflow-x-auto pb-2 -mx-2 px-2">
      {steps.map((step, index) => {
        const Icon = step.icon;
        const isLast = index === steps.length - 1;
        const statusColors = {
          completed: "bg-green-500 text-white",
          processing: "bg-blue-500 text-white animate-pulse",
          pending: "bg-gray-200 text-gray-400",
        };

        return (
          <div key={step.label} className="flex items-center flex-1 min-w-0">
            <div className="flex flex-col items-center flex-1 min-w-0">
              <div
                className={`w-8 h-8 md:w-12 md:h-12 rounded-xl md:rounded-2xl flex items-center justify-center shadow-lg mb-2 md:mb-3 shrink-0 ${statusColors[step.status as keyof typeof statusColors]}`}
              >
                <Icon className="w-4 h-4 md:w-6 md:h-6" />
              </div>
              <div className="text-center mb-1 min-w-0 w-full px-1">
                <p className="text-xs md:text-sm font-medium text-gray-900 truncate">{step.label}</p>
                <p className="text-[10px] md:text-xs text-gray-500 mt-0.5 line-clamp-1">{step.message}</p>
              </div>
            </div>
            {!isLast && (
              <div className="flex-1 mx-1 md:mx-2 mb-6 shrink-0 min-w-[20px]">
                <div className="h-0.5 bg-gradient-to-r from-gray-300 to-gray-200"></div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

