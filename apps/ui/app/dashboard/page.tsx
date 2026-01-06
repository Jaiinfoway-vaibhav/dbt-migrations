'use client';

import { useState } from 'react';
import { useUser, UserButton } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline';
import { SourceBreakdown } from '@/components/dashboard/SourceBreakdown';
import { TaskBoard } from '@/components/dashboard/TaskBoard';
import { PeopleHeatmap } from '@/components/dashboard/PeopleHeatmap';
import { IntelligentMyDay } from '@/components/intelligence/IntelligentMyDay';
import { ActivityDashboard } from '@/components/intelligence/ActivityDashboard';
import { ActionableMyDay } from '@/components/intelligence/ActionableMyDay';
import {
  LayoutDashboard,
  Bot,
  Workflow,
  FileText,
  MessageSquare,
  BookOpen,
  BarChart3,
  Brain,
  RefreshCw,
  X,
  Settings,
  Calendar,
  Sparkles,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

export default function DashboardPage() {
  const { isSignedIn, isLoaded, user } = useUser();
  const router = useRouter();
  const [activeNav, setActiveNav] = useState("dashboard");
  const [timeRange, setTimeRange] = useState<'7' | '30'>('7');
  const [showMobileSidebar, setShowMobileSidebar] = useState(false);
  const [showMyDay, setShowMyDay] = useState(false);
  const [activeView, setActiveView] = useState<'analytics' | 'myday'>('analytics');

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
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50">
      <div className="flex h-screen overflow-hidden">
        {/* Mobile overlay */}
        {showMobileSidebar && (
          <div
            className="fixed inset-0 bg-black/50 z-40 md:hidden backdrop-blur-sm"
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
          <header className="bg-white/90 backdrop-blur-xl border-b border-indigo-200/30 px-3 md:px-6 py-4 md:py-5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 md:gap-4 min-w-0 flex-1">
                {/* Mobile menu button */}
                <button
                  onClick={() => setShowMobileSidebar(!showMobileSidebar)}
                  className="md:hidden p-2 hover:bg-indigo-50 rounded-xl transition-all shrink-0"
                  aria-label="Toggle sidebar"
                >
                  <Brain className="w-5 h-5 text-indigo-600" />
                </button>
                <div className="min-w-0 flex-1 sm:flex-none">
                  <h1 className="text-base sm:text-lg md:text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent truncate flex items-center gap-1.5 sm:gap-2">
                    <Brain className="w-5 h-5 sm:w-6 md:w-8 sm:h-6 md:h-8 text-indigo-600 shrink-0" />
                    <span className="truncate">{activeView === 'analytics' ? 'Intelligence Dashboard</span>' : 'My Day'}</span>
                  </h1>
                  <p className="text-[10px] sm:text-xs md:text-sm text-gray-600 mt-1 truncate hidden sm:block font-medium">
                    {activeView === 'analytics'
                      ? '📊 Activity insights from Gmail, Slack, ClickUp, Zoom & more'
                      : '✨ Your intelligent daily briefing and prioritized tasks'}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 md:gap-3 shrink-0">
                {/* View Toggle */}
                <div className="flex items-center gap-1 bg-gradient-to-r from-indigo-50 to-purple-50 p-1.5 rounded-xl border border-indigo-100 shadow-sm">
                  <button
                    onClick={() => setActiveView('analytics')}
                    className={`flex items-center gap-1.5 px-3 md:px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                      activeView === 'analytics'
                        ? 'bg-white shadow-md text-indigo-600 scale-105'
                        : 'text-gray-600 hover:text-indigo-600 hover:bg-white/50'
                    }`}
                  >
                    <BarChart3 className="w-4 h-4" />
                    <span className="hidden md:inline">Analytics</span>
                  </button>
                  <button
                    onClick={() => setActiveView('myday')}
                    className={`flex items-center gap-1.5 px-3 md:px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                      activeView === 'myday'
                        ? 'bg-white shadow-md text-indigo-600 scale-105'
                        : 'text-gray-600 hover:text-indigo-600 hover:bg-white/50'
                    }`}
                  >
                    <Sparkles className="w-4 h-4" />
                    <span className="hidden md:inline">My Day</span>
                  </button>
                </div>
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
          <main className="flex-1 overflow-y-auto bg-gradient-to-br from-slate-50/50 via-blue-50/30 to-indigo-50/50">
            {activeView === 'analytics' ? (
              <div className="p-3 md:p-6">
                {/* Activity Timeline - Full Width */}
                <div className="mb-6">
                  <ActivityTimeline userId={userId} days={parseInt(timeRange)} />
                </div>

                {/* Source Breakdown & People Heatmap - Side by Side */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
                  <SourceBreakdown userId={userId} days={parseInt(timeRange)} />
                  <PeopleHeatmap userId={userId} days={parseInt(timeRange)} />
                </div>

                {/* Task Board - Full Width */}
                <div className="mb-3 sm:mb-4 md:mb-6">
                  <TaskBoard userId={userId} hours={parseInt(timeRange) * 24} />
                </div>

                {/* Quick Stats Summary */}
                <div className="bg-white/60 backdrop-blur-xl rounded-2xl md:rounded-3xl border border-gray-200/50 p-4 md:p-6 shadow-xl shadow-gray-900/5">
                  <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                    <Calendar className="w-5 h-5 text-indigo-600" />
                    Daily Briefing System Status
                  </h2>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="bg-green-50 rounded-xl p-4 border border-green-200">
                      <div className="flex items-center gap-2 mb-2">
                        <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                        <span className="text-sm font-medium text-green-900">Collection Active</span>
                      </div>
                      <p className="text-xs text-green-700">Scheduled daily at 9:00 AM</p>
                    </div>
                    <div className="bg-blue-50 rounded-xl p-4 border border-blue-200">
                      <div className="flex items-center gap-2 mb-2">
                        <div className="w-2 h-2 bg-blue-500 rounded-full"></div>
                        <span className="text-sm font-medium text-blue-900">Data Sources</span>
                      </div>
                      <p className="text-xs text-blue-700">Gmail, Slack, ClickUp, Zoom, Zoho</p>
                    </div>
                    <div className="bg-purple-50 rounded-xl p-4 border border-purple-200">
                      <div className="flex items-center gap-2 mb-2">
                        <div className="w-2 h-2 bg-purple-500 rounded-full"></div>
                        <span className="text-sm font-medium text-purple-900">Graph Database</span>
                      </div>
                      <p className="text-xs text-purple-700">Neo4j knowledge graph active</p>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="h-full">
                <ActionableMyDay userId={userId} />
              </div>
            )}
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
    <div className="w-full sm:w-56 md:w-64 bg-white/80 backdrop-blur-xl border-r border-indigo-200/30 flex flex-col h-full shadow-xl">
      {/* Logo */}
      <div className="p-3 sm:p-4 md:p-6 border-b border-indigo-200/30 bg-gradient-to-br from-indigo-50/50 to-purple-50/30">
        <div className="flex items-center gap-2 md:gap-3">
          <div className="w-7 h-7 sm:w-8 sm:h-8 md:w-10 md:h-10 bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 rounded-lg sm:rounded-xl md:rounded-2xl flex items-center justify-center shadow-lg shadow-indigo-500/30 shrink-0 animate-pulse">
            <div className="w-3.5 h-3.5 sm:w-4 sm:h-4 md:w-6 md:h-6 text-white font-bold text-[10px] sm:text-xs md:text-base">IB</div>
          </div>
          <span className="text-sm sm:text-base md:text-lg font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent truncate">Intellibooks Studio</span>
          {onClose && (
            <button
              onClick={onClose}
              className="ml-auto md:hidden p-1 text-gray-400 hover:bg-indigo-100 rounded-lg transition-colors shrink-0"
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
                  ? "bg-gradient-to-r from-indigo-500 to-purple-600 text-white shadow-lg shadow-indigo-500/30 scale-105"
                  : "text-gray-700 hover:bg-gradient-to-r hover:from-indigo-50 hover:to-purple-50 hover:text-indigo-600 hover:scale-102"
              }`}
            >
              <Icon className="w-4 h-4 md:w-5 md:h-5 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Settings */}
      <div className="p-3 md:p-4 border-t border-indigo-200/30 bg-gradient-to-br from-slate-50/50 to-indigo-50/30">
        <button className="w-full flex items-center gap-2 md:gap-3 px-3 md:px-4 py-2.5 md:py-3 rounded-xl md:rounded-2xl text-gray-700 hover:bg-gradient-to-r hover:from-indigo-50 hover:to-purple-50 hover:text-indigo-600 transition-all text-sm md:text-base touch-manipulation hover:shadow-md">
          <Settings className="w-4 h-4 md:w-5 md:h-5 shrink-0" />
          <span className="truncate">Settings</span>
        </button>
      </div>
    </div>
  );
}
