'use client';

import { useState } from 'react';
import { useUser, UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline';
import { SourceBreakdown } from '@/components/dashboard/SourceBreakdown';
import { TaskBoard } from '@/components/dashboard/TaskBoard';
import { PeopleHeatmap } from '@/components/dashboard/PeopleHeatmap';
import {
  LayoutDashboard,
  Bot,
  Workflow,
  FileText,
  MessageSquare,
  BookOpen,
  BarChart3,
  Settings,
  Brain,
  Calendar,
  RefreshCw,
  X,
} from "lucide-react";

export default function DashboardPage() {
  const { isSignedIn, isLoaded, user } = useUser();
  const router = useRouter();
  const [activeNav, setActiveNav] = useState("dashboard");
  const [timeRange, setTimeRange] = useState<'7' | '30'>('7');
  const [showMobileSidebar, setShowMobileSidebar] = useState(false);

  // Get user email for API calls
  const userId = user?.emailAddresses?.[0]?.emailAddress || 'demo@intellibooks.com';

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
      studio: "/studio",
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
          <header className="bg-white/80 backdrop-blur-xl border-b border-gray-200/50 px-3 md:px-6 py-2 md:py-3 lg:py-4">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 sm:gap-3">
              <div className="flex items-center gap-2 md:gap-4 min-w-0 flex-1 w-full sm:w-auto">
                {/* Mobile menu button */}
                <button
                  onClick={() => setShowMobileSidebar(!showMobileSidebar)}
                  className="md:hidden p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                  aria-label="Toggle sidebar"
                >
                  <Brain className="w-5 h-5 text-gray-600" />
                </button>
                <div className="min-w-0 flex-1 sm:flex-none">
                  <h1 className="text-base sm:text-lg md:text-2xl font-bold text-gray-900 truncate flex items-center gap-1.5 sm:gap-2">
                    <Brain className="w-5 h-5 sm:w-6 sm:h-6 text-indigo-600 shrink-0" />
                    <span className="truncate">Dashboard</span>
                  </h1>
                  <p className="text-[10px] sm:text-xs md:text-sm text-gray-500 mt-0.5 truncate hidden sm:block">
                    Activity insights from Gmail, Slack, ClickUp, Zoom & more
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1.5 sm:gap-2 md:gap-3 shrink-0 w-full sm:w-auto justify-end sm:justify-start">
                <select
                  value={timeRange}
                  onChange={(e) => setTimeRange(e.target.value as '7' | '30')}
                  className="px-2 sm:px-3 py-1.5 sm:py-2 border border-gray-200 rounded-lg bg-white text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="7">Last 7 days</option>
                  <option value="30">Last 30 days</option>
                </select>
                <button
                  onClick={() => window.location.reload()}
                  className="p-1.5 sm:p-2 rounded-lg sm:rounded-xl md:rounded-2xl bg-white/60 backdrop-blur-sm border border-gray-200/50 hover:bg-white/80 transition-all touch-manipulation"
                  aria-label="Refresh"
                >
                  <RefreshCw className="w-4 h-4 sm:w-5 sm:h-5 text-gray-600" />
                </button>
                <div className="hidden sm:block">
                  <UserButton afterSignOutUrl="/sign-in" />
                </div>
              </div>
            </div>
          </header>

          {/* Main Content Area */}
          <main className="flex-1 overflow-y-auto p-2 sm:p-3 md:p-4 lg:p-6">
            {/* Activity Timeline - Full Width */}
            <div className="mb-3 sm:mb-4 md:mb-6">
              <ActivityTimeline userId={userId} days={parseInt(timeRange)} />
            </div>

            {/* Source Breakdown & People Heatmap - Side by Side */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 sm:gap-4 md:gap-6 mb-3 sm:mb-4 md:mb-6">
              <SourceBreakdown userId={userId} days={parseInt(timeRange)} />
              <PeopleHeatmap userId={userId} days={parseInt(timeRange)} />
            </div>

            {/* Task Board - Full Width */}
            <div className="mb-3 sm:mb-4 md:mb-6">
              <TaskBoard userId={userId} hours={parseInt(timeRange) * 24} />
            </div>

            {/* Quick Stats Summary */}
            <div className="bg-white/60 backdrop-blur-xl rounded-xl sm:rounded-2xl md:rounded-3xl border border-gray-200/50 p-3 sm:p-4 md:p-6 shadow-xl shadow-gray-900/5">
              <h2 className="text-base sm:text-lg font-semibold text-gray-900 mb-3 sm:mb-4 flex items-center gap-2">
                <Calendar className="w-4 h-4 sm:w-5 sm:h-5 text-indigo-600 shrink-0" />
                <span className="truncate">Daily Briefing System Status</span>
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 sm:gap-4">
                <div className="bg-green-50 rounded-lg sm:rounded-xl p-3 sm:p-4 border border-green-200">
                  <div className="flex items-center gap-2 mb-1.5 sm:mb-2">
                    <div className="w-1.5 h-1.5 sm:w-2 sm:h-2 bg-green-500 rounded-full animate-pulse shrink-0"></div>
                    <span className="text-xs sm:text-sm font-medium text-green-900">Collection Active</span>
                  </div>
                  <p className="text-[10px] sm:text-xs text-green-700">Scheduled daily at 9:00 AM</p>
                </div>
                <div className="bg-blue-50 rounded-lg sm:rounded-xl p-3 sm:p-4 border border-blue-200">
                  <div className="flex items-center gap-2 mb-1.5 sm:mb-2">
                    <div className="w-1.5 h-1.5 sm:w-2 sm:h-2 bg-blue-500 rounded-full shrink-0"></div>
                    <span className="text-xs sm:text-sm font-medium text-blue-900">Data Sources</span>
                  </div>
                  <p className="text-[10px] sm:text-xs text-blue-700">Gmail, Slack, ClickUp, Zoom, Zoho</p>
                </div>
                <div className="bg-purple-50 rounded-lg sm:rounded-xl p-3 sm:p-4 border border-purple-200 sm:col-span-2 md:col-span-1">
                  <div className="flex items-center gap-2 mb-1.5 sm:mb-2">
                    <div className="w-1.5 h-1.5 sm:w-2 sm:h-2 bg-purple-500 rounded-full shrink-0"></div>
                    <span className="text-xs sm:text-sm font-medium text-purple-900">Graph Database</span>
                  </div>
                  <p className="text-[10px] sm:text-xs text-purple-700">Neo4j knowledge graph active</p>
                </div>
              </div>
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
    <div className="w-full sm:w-56 md:w-64 bg-white/60 backdrop-blur-xl border-r border-gray-200/50 flex flex-col h-full">
      {/* Logo */}
      <div className="p-3 sm:p-4 md:p-6 border-b border-gray-200/50">
        <div className="flex items-center gap-2 md:gap-3">
          <div className="w-7 h-7 sm:w-8 sm:h-8 md:w-10 md:h-10 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-lg sm:rounded-xl md:rounded-2xl flex items-center justify-center shadow-lg shadow-indigo-500/20 shrink-0">
            <div className="w-3.5 h-3.5 sm:w-4 sm:h-4 md:w-6 md:h-6 text-white font-bold text-[10px] sm:text-xs md:text-base">IB</div>
          </div>
          <span className="text-sm sm:text-base md:text-lg font-bold text-gray-900 truncate">Intellibooks Studio</span>
          {onClose && (
            <button
              onClick={onClose}
              className="ml-auto md:hidden p-1 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
              aria-label="Close sidebar"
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
