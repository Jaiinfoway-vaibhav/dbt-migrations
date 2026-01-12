"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
  Mail,
  MessageSquare,
  Target,
  Video,
  FileText,
  Search,
  Filter,
  Calendar,
  Clock,
  User,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Zap,
  TrendingUp,
  ListChecks,
} from "lucide-react";
import { SmartActivityCard } from "./SmartActivityCard";
import { EmailComposer } from "./EmailComposer";
import { EMAIL_SERVICE_URL } from "@/lib/config/api-urls";

interface ActivityDashboardProps {
  userId: string;
}

export function ActivityDashboard({ userId }: ActivityDashboardProps) {
  const [analysis, setAnalysis] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeFilter, setActiveFilter] = useState<"all" | "email" | "message" | "task" | "meeting" | "document">("all");
  const [priorityFilter, setPriorityFilter] = useState<"all" | "urgent" | "high" | "normal" | "low">("all");
  const [showEmailComposer, setShowEmailComposer] = useState(false);
  const [selectedActivity, setSelectedActivity] = useState<any>(null);

  useEffect(() => {
    fetchActivities();
  }, [userId]);

  const fetchActivities = async () => {
    try {
      setLoading(true);
      const response = await fetch(
        `/api/intelligence/analyze?user_id=${userId}&hours=168`,
        { method: "POST", headers: { "Content-Type": "application/json" } }
      );
      const data = await response.json();
      setAnalysis(data);
    } catch (error) {
      console.error("Failed to fetch activities:", error);
    } finally {
      setLoading(false);
    }
  };

  if (loading || !analysis) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-center">
          <RefreshCw className="w-12 h-12 text-indigo-600 animate-spin mx-auto mb-4" />
          <p className="text-gray-600">Loading your activities...</p>
        </div>
      </div>
    );
  }

  const activities = analysis?.activities || { urgent: [], high: [], normal: [], low: [] };
  const allActivities = [
    ...activities.urgent,
    ...activities.high,
    ...activities.normal,
    ...activities.low
  ];

  // Count by type
  const emails = allActivities.filter(a => a.activity_type === 'email');
  const messages = allActivities.filter(a => a.activity_type === 'message');
  const tasks = allActivities.filter(a => a.activity_type === 'task');
  const meetings = allActivities.filter(a => a.activity_type === 'meeting');
  const documents = allActivities.filter(a => a.activity_type === 'document');

  // Apply filters
  let filteredActivities = allActivities;

  // Filter by type
  if (activeFilter !== "all") {
    filteredActivities = filteredActivities.filter(a => a.activity_type === activeFilter);
  }

  // Filter by priority
  if (priorityFilter !== "all") {
    filteredActivities = filteredActivities.filter(a => a.priority === priorityFilter);
  }

  // Filter by search
  if (searchQuery) {
    filteredActivities = filteredActivities.filter(a => {
      const searchLower = searchQuery.toLowerCase();
      return (
        a.data?.subject?.toLowerCase().includes(searchLower) ||
        a.data?.title?.toLowerCase().includes(searchLower) ||
        a.data?.name?.toLowerCase().includes(searchLower) ||
        a.data?.text?.toLowerCase().includes(searchLower) ||
        a.data?.from?.toLowerCase().includes(searchLower) ||
        a.data?.sender?.toLowerCase().includes(searchLower) ||
        a.data?.author?.toLowerCase().includes(searchLower)
      );
    });
  }

  // Sort by priority
  const sortedActivities = filteredActivities.sort((a, b) => {
    const priorityOrder = { urgent: 4, high: 3, normal: 2, low: 1 };
    return (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0);
  });

  const handleSendEmail = async (emailData: any) => {
    try {
      const response = await fetch(`${EMAIL_SERVICE_URL}/api/email/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          reply_to: selectedActivity?.id,
          ...emailData,
        }),
      });

      if (!response.ok) throw new Error('Failed to send email');

      alert('Email sent successfully!');
      setShowEmailComposer(false);
      setSelectedActivity(null);
      fetchActivities();
    } catch (error) {
      console.error('Failed to send email:', error);
      throw error;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50 p-4 md:p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header with Stats */}
        <div className="bg-white rounded-2xl shadow-lg p-6">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 mb-6">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">My Activities</h1>
              <p className="text-gray-600 mt-1">All your work in one place</p>
            </div>
            <button
              onClick={fetchActivities}
              className="flex items-center gap-2 px-4 py-2 bg-indigo-50 text-indigo-600 rounded-lg hover:bg-indigo-100 transition-colors"
            >
              <RefreshCw className="w-4 h-4" />
              Refresh
            </button>
          </div>

          {/* Quick Stats Grid */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="bg-blue-50 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Mail className="w-5 h-5 text-blue-600" />
                <span className="text-sm font-medium text-blue-900">Emails</span>
              </div>
              <div className="text-2xl font-bold text-blue-900">{emails.length}</div>
            </div>
            <div className="bg-green-50 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <MessageSquare className="w-5 h-5 text-green-600" />
                <span className="text-sm font-medium text-green-900">Messages</span>
              </div>
              <div className="text-2xl font-bold text-green-900">{messages.length}</div>
            </div>
            <div className="bg-purple-50 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Target className="w-5 h-5 text-purple-600" />
                <span className="text-sm font-medium text-purple-900">Tasks</span>
              </div>
              <div className="text-2xl font-bold text-purple-900">{tasks.length}</div>
            </div>
            <div className="bg-red-50 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Video className="w-5 h-5 text-red-600" />
                <span className="text-sm font-medium text-red-900">Meetings</span>
              </div>
              <div className="text-2xl font-bold text-red-900">{meetings.length}</div>
            </div>
            <div className="bg-amber-50 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <FileText className="w-5 h-5 text-amber-600" />
                <span className="text-sm font-medium text-amber-900">Documents</span>
              </div>
              <div className="text-2xl font-bold text-amber-900">{documents.length}</div>
            </div>
          </div>
        </div>

        {/* Filters and Search */}
        <div className="bg-white rounded-2xl shadow-lg p-6">
          {/* Search Bar */}
          <div className="relative mb-4">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search emails, tasks, messages, meetings..."
              className="w-full pl-10 pr-4 py-3 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          {/* Type Filter Tabs */}
          <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
            {[
              { id: "all", label: "All", count: allActivities.length, icon: ListChecks },
              { id: "email", label: "Emails", count: emails.length, icon: Mail },
              { id: "message", label: "Messages", count: messages.length, icon: MessageSquare },
              { id: "task", label: "Tasks", count: tasks.length, icon: Target },
              { id: "meeting", label: "Meetings", count: meetings.length, icon: Video },
              { id: "document", label: "Documents", count: documents.length, icon: FileText },
            ].map((filter) => {
              const Icon = filter.icon;
              return (
                <button
                  key={filter.id}
                  onClick={() => setActiveFilter(filter.id as any)}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeFilter === filter.id
                      ? "bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {filter.label} ({filter.count})
                </button>
              );
            })}
          </div>

          {/* Priority Filter */}
          <div className="flex gap-2 overflow-x-auto">
            {[
              { id: "all", label: "All Priorities" },
              { id: "urgent", label: "Urgent", color: "red" },
              { id: "high", label: "High", color: "orange" },
              { id: "normal", label: "Normal", color: "blue" },
              { id: "low", label: "Low", color: "gray" },
            ].map((filter) => (
              <button
                key={filter.id}
                onClick={() => setPriorityFilter(filter.id as any)}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all whitespace-nowrap ${
                  priorityFilter === filter.id
                    ? `bg-${filter.color || 'indigo'}-100 text-${filter.color || 'indigo'}-700 border-2 border-${filter.color || 'indigo'}-300`
                    : "bg-gray-100 text-gray-600 hover:bg-gray-200"
                }`}
              >
                {filter.label}
              </button>
            ))}
          </div>
        </div>

        {/* Activities List */}
        <div className="bg-white rounded-2xl shadow-lg p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-bold text-gray-900">
              {filteredActivities.length} {filteredActivities.length === 1 ? 'Activity' : 'Activities'}
            </h2>
            {searchQuery && (
              <button
                onClick={() => setSearchQuery("")}
                className="text-sm text-indigo-600 hover:text-indigo-700"
              >
                Clear search
              </button>
            )}
          </div>

          <div className="space-y-4">
            {sortedActivities.length === 0 ? (
              <div className="text-center py-12">
                <CheckCircle2 className="w-16 h-16 mx-auto mb-4 text-green-500" />
                <h3 className="text-lg font-semibold text-gray-900 mb-2">All caught up!</h3>
                <p className="text-gray-600">No activities match your filters.</p>
              </div>
            ) : (
              sortedActivities.map((activity: any, idx: number) => (
                <SmartActivityCard
                  key={`${activity.activity_type}-${idx}`}
                  activity={activity}
                  priorityAnalysis={{
                    level: activity.priority,
                    score: activity.priority === "urgent" ? 95 : activity.priority === "high" ? 75 : 50,
                    reasons: [`${activity.priority} priority`]
                  }}
                  onAction={(action, act) => {
                    if (action === "reply" && act.activity_type === "email") {
                      setSelectedActivity(act);
                      setShowEmailComposer(true);
                    }
                  }}
                />
              ))
            )}
          </div>
        </div>
      </div>

      {/* Email Composer Modal */}
      {showEmailComposer && selectedActivity && (
        <EmailComposer
          activity={selectedActivity}
          onClose={() => {
            setShowEmailComposer(false);
            setSelectedActivity(null);
          }}
          onSend={handleSendEmail}
        />
      )}
    </div>
  );
}
