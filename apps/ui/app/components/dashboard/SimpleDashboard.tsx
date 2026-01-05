"use client";

import { useEffect, useState } from "react";
import {
  Mail,
  MessageSquare,
  CheckSquare,
  Video,
  AlertCircle,
  TrendingUp,
  Clock,
  Activity,
  ArrowUp,
  ArrowDown
} from "lucide-react";

interface DashboardProps {
  userId: string;
}

interface Summary {
  total_activities: number;
  urgent: number;
  high: number;
  normal: number;
  low: number;
}

interface Activities {
  urgent: any[];
  high: any[];
  normal: any[];
  low: any[];
}

export function SimpleDashboard({ userId }: DashboardProps) {
  const [summary, setSummary] = useState<Summary>({
    total_activities: 0,
    urgent: 0,
    high: 0,
    normal: 0,
    low: 0,
  });
  const [activities, setActivities] = useState<Activities>({
    urgent: [],
    high: [],
    normal: [],
    low: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const response = await fetch(
          `http://localhost:8009/api/intelligence/analyze?user_id=${userId}&hours=168`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
            },
          }
        );

        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();
        setSummary(data.summary || {
          total_activities: 0,
          urgent: 0,
          high: 0,
          normal: 0,
          low: 0,
        });
        setActivities(data.activities || { urgent: [], high: [], normal: [], low: [] });
      } catch (err: any) {
        console.error("Error fetching intelligence data:", err);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [userId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="text-center">
          <Activity className="w-12 h-12 text-indigo-600 animate-spin mx-auto mb-4" />
          <p className="text-gray-600">Loading your dashboard...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-center">
        <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />
        <h3 className="text-lg font-semibold text-red-900 mb-2">Failed to load data</h3>
        <p className="text-red-700">{error}</p>
      </div>
    );
  }

  if (summary.total_activities === 0) {
    return (
      <div className="bg-white rounded-2xl shadow-sm p-12 text-center border border-gray-200">
        <Activity className="w-16 h-16 text-gray-300 mx-auto mb-4" />
        <h2 className="text-2xl font-bold text-gray-900 mb-2">No Activities Yet</h2>
        <p className="text-gray-600 mb-4">
          Connect your services to start seeing insights here.
        </p>
      </div>
    );
  }

  // Calculate activity breakdown by type
  const allActivities = [
    ...activities.urgent,
    ...activities.high,
    ...activities.normal,
    ...activities.low,
  ];

  const emailCount = allActivities.filter(a => a.activity_type === "email").length;
  const messageCount = allActivities.filter(a => a.activity_type === "message").length;
  const taskCount = allActivities.filter(a => a.activity_type === "task").length;
  const meetingCount = allActivities.filter(a => a.activity_type === "meeting").length;

  const stats = [
    {
      label: "Total Activities",
      value: summary.total_activities,
      icon: Activity,
      color: "text-blue-600",
      bg: "bg-blue-50",
      change: "+12%",
      positive: true
    },
    {
      label: "Urgent Items",
      value: summary.urgent,
      icon: AlertCircle,
      color: "text-red-600",
      bg: "bg-red-50",
      change: "+5%",
      positive: false
    },
    {
      label: "High Priority",
      value: summary.high,
      icon: TrendingUp,
      color: "text-orange-600",
      bg: "bg-orange-50",
      change: "-3%",
      positive: true
    },
    {
      label: "Normal Priority",
      value: summary.normal,
      icon: Clock,
      color: "text-green-600",
      bg: "bg-green-50",
      change: "+8%",
      positive: true
    },
  ];

  const activityTypes = [
    {
      label: "Emails",
      count: emailCount,
      icon: Mail,
      color: "text-blue-600",
      bg: "bg-blue-50",
      border: "border-blue-200"
    },
    {
      label: "Messages",
      count: messageCount,
      icon: MessageSquare,
      color: "text-purple-600",
      bg: "bg-purple-50",
      border: "border-purple-200"
    },
    {
      label: "Tasks",
      count: taskCount,
      icon: CheckSquare,
      color: "text-green-600",
      bg: "bg-green-50",
      border: "border-green-200"
    },
    {
      label: "Meetings",
      count: meetingCount,
      icon: Video,
      color: "text-indigo-600",
      bg: "bg-indigo-50",
      border: "border-indigo-200"
    },
  ];

  return (
    <div className="space-y-6">
      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat, index) => (
          <div
            key={index}
            className="bg-white rounded-xl border border-gray-200 p-6 hover:shadow-lg transition-shadow"
          >
            <div className="flex items-start justify-between mb-4">
              <div className={`p-3 rounded-lg ${stat.bg}`}>
                <stat.icon className={`w-6 h-6 ${stat.color}`} />
              </div>
              <div className="flex items-center text-sm">
                {stat.positive ? (
                  <ArrowUp className="w-4 h-4 text-green-600" />
                ) : (
                  <ArrowDown className="w-4 h-4 text-red-600" />
                )}
                <span className={stat.positive ? "text-green-600 ml-1" : "text-red-600 ml-1"}>
                  {stat.change}
                </span>
              </div>
            </div>
            <h3 className="text-sm font-medium text-gray-600 mb-1">{stat.label}</h3>
            <p className="text-3xl font-bold text-gray-900">{stat.value}</p>
          </div>
        ))}
      </div>

      {/* Activity Types */}
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Activity Breakdown</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {activityTypes.map((type, index) => (
            <div
              key={index}
              className={`border ${type.border} ${type.bg} rounded-lg p-4 text-center hover:shadow-md transition-shadow`}
            >
              <type.icon className={`w-8 h-8 ${type.color} mx-auto mb-2`} />
              <p className="text-2xl font-bold text-gray-900 mb-1">{type.count}</p>
              <p className="text-sm text-gray-600">{type.label}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Priority Distribution */}
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Priority Distribution</h2>
        <div className="space-y-4">
          {[
            { label: "Urgent", count: summary.urgent, color: "bg-red-500", percentage: (summary.urgent / summary.total_activities) * 100 },
            { label: "High", count: summary.high, color: "bg-orange-500", percentage: (summary.high / summary.total_activities) * 100 },
            { label: "Normal", count: summary.normal, color: "bg-blue-500", percentage: (summary.normal / summary.total_activities) * 100 },
            { label: "Low", count: summary.low, color: "bg-gray-400", percentage: (summary.low / summary.total_activities) * 100 },
          ].map((priority, index) => (
            <div key={index}>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-gray-700">{priority.label}</span>
                <span className="text-sm text-gray-600">{priority.count} items ({Math.round(priority.percentage)}%)</span>
              </div>
              <div className="w-full bg-gray-100 rounded-full h-3 overflow-hidden">
                <div
                  className={`h-full ${priority.color} transition-all duration-500`}
                  style={{ width: `${priority.percentage}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-gradient-to-br from-blue-50 to-indigo-50 rounded-xl border border-blue-200 p-6">
          <h3 className="text-sm font-medium text-gray-700 mb-2">Emails</h3>
          <p className="text-3xl font-bold text-blue-600 mb-1">{emailCount}</p>
          <p className="text-sm text-gray-600">
            {activities.urgent.filter(a => a.activity_type === "email").length} urgent
          </p>
        </div>
        <div className="bg-gradient-to-br from-purple-50 to-pink-50 rounded-xl border border-purple-200 p-6">
          <h3 className="text-sm font-medium text-gray-700 mb-2">Messages</h3>
          <p className="text-3xl font-bold text-purple-600 mb-1">{messageCount}</p>
          <p className="text-sm text-gray-600">
            {activities.urgent.filter(a => a.activity_type === "message").length} urgent
          </p>
        </div>
        <div className="bg-gradient-to-br from-green-50 to-emerald-50 rounded-xl border border-green-200 p-6">
          <h3 className="text-sm font-medium text-gray-700 mb-2">Tasks</h3>
          <p className="text-3xl font-bold text-green-600 mb-1">{taskCount}</p>
          <p className="text-sm text-gray-600">
            {activities.urgent.filter(a => a.activity_type === "task").length} urgent
          </p>
        </div>
      </div>
    </div>
  );
}
