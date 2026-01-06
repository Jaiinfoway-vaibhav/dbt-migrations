"use client";

import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
} from "recharts";
import { CircularProgressbar, buildStyles } from "react-circular-progressbar";
import "react-circular-progressbar/dist/styles.css";
import {
  Sparkles,
  TrendingUp,
  Clock,
  AlertCircle,
  CheckCircle2,
  Calendar,
  Filter,
  RefreshCw,
  Loader2,
  BarChart3,
  Users,
  Target,
  Zap,
} from "lucide-react";
import { AIAssistant } from "./AIAssistant";
import { SmartActivityCard } from "./SmartActivityCard";

interface IntelligentMyDayProps {
  userId: string;
  className?: string;
}

const PRIORITY_COLORS = {
  urgent: "#EF4444",
  high: "#F97316",
  normal: "#3B82F6",
  low: "#9CA3AF",
};

export function IntelligentMyDay({ userId, className }: IntelligentMyDayProps) {
  const [loading, setLoading] = useState(true);
  const [analysis, setAnalysis] = useState<any>(null);
  const [activeFilter, setActiveFilter] = useState<string>("all");
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    fetchIntelligence();
  }, [userId]);

  const fetchIntelligence = async () => {
    // Validate userId before making request
    if (!userId) {
      console.error("No userId provided");
      setLoading(false);
      setRefreshing(false);
      return;
    }

    try {
      setRefreshing(true);
      // FIX: Use POST method as required by Intelligence Engine
      const response = await fetch(
        `http://localhost:8009/api/intelligence/analyze?user_id=${userId}&hours=168`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
        }
      );

      if (response.ok) {
        const data = await response.json();
        setAnalysis(data);
      } else {
        console.error(`API returned ${response.status}: ${response.statusText}`);
        setAnalysis(null);
      }

      setLoading(false);
      setRefreshing(false);
    } catch (error) {
      console.error("Failed to fetch intelligence:", error);
      setAnalysis(null);
      setLoading(false);
      setRefreshing(false);
    }
  };

  if (loading) {
    return (
      <div className={`flex items-center justify-center min-h-screen ${className}`}>
        <div className="text-center">
          <Loader2 className="animate-spin text-blue-500 mx-auto mb-4" size={48} />
          <p className="text-gray-600 dark:text-gray-400">Analyzing your work...</p>
        </div>
      </div>
    );
  }

  // Better error handling - distinguish between error and no data
  if (!analysis) {
    return (
      <div className={`flex items-center justify-center min-h-screen ${className}`}>
        <div className="text-center">
          <AlertCircle className="text-red-500 mx-auto mb-4" size={48} />
          <p className="text-gray-600 dark:text-gray-400 mb-2">Failed to load intelligence data</p>
          <button
            onClick={() => {
              setLoading(true);
              fetchIntelligence();
            }}
            className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  // FIX: Add null checks before destructuring
  const summary = analysis?.summary || { total_activities: 0, urgent: 0, high: 0, normal: 0, low: 0 };
  const activities = analysis?.activities || { urgent: [], high: [], normal: [], low: [] };
  const insights = analysis?.insights || [];
  const recommendations = analysis?.recommendations || [];

  // Check if there are no activities at all
  if (summary.total_activities === 0) {
    return (
      <div className={`min-h-screen bg-gradient-to-br from-gray-50 to-blue-50 dark:from-gray-900 dark:to-blue-950 ${className}`}>
        <div className="max-w-4xl mx-auto p-6">
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex items-center justify-between mb-6"
          >
            <div>
              <h1 className="text-4xl font-bold text-gray-900 dark:text-gray-100 flex items-center gap-3">
                <Sparkles className="text-blue-500" />
                My Day
              </h1>
            </div>
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={fetchIntelligence}
              disabled={refreshing}
              className="flex items-center gap-2 px-4 py-2 bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition-colors disabled:opacity-50"
            >
              <RefreshCw className={refreshing ? "animate-spin" : ""} size={16} />
              Refresh
            </motion.button>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2 }}
            className="bg-white dark:bg-gray-800 rounded-2xl shadow-xl p-12 text-center"
          >
            <div className="max-w-md mx-auto">
              <CheckCircle2 size={80} className="mx-auto mb-6 text-green-500" />
              <h2 className="text-3xl font-bold text-gray-900 dark:text-gray-100 mb-4">
                All Caught Up! 🎉
              </h2>
              <p className="text-lg text-gray-600 dark:text-gray-400 mb-6">
                You have no activities in the last 7 days. Enjoy your free time, or check back later for new updates.
              </p>
              <div className="space-y-3 text-left bg-blue-50 dark:bg-blue-950 rounded-lg p-6">
                <p className="text-sm text-gray-700 dark:text-gray-300 font-medium">
                  💡 What you can do:
                </p>
                <ul className="space-y-2 text-sm text-gray-600 dark:text-gray-400">
                  <li className="flex items-start gap-2">
                    <span className="text-blue-500">•</span>
                    <span>Connect your email, Slack, ClickUp, or other tools to start seeing activities</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-blue-500">•</span>
                    <span>Check your integrations in Settings to ensure they're working correctly</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-blue-500">•</span>
                    <span>Click Refresh to manually check for new activities</span>
                  </li>
                </ul>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    );
  }

  // Prepare chart data
  const priorityChartData = [
    { name: "Urgent", value: summary.urgent, color: PRIORITY_COLORS.urgent },
    { name: "High", value: summary.high, color: PRIORITY_COLORS.high },
    { name: "Normal", value: summary.normal, color: PRIORITY_COLORS.normal },
    { name: "Low", value: summary.low, color: PRIORITY_COLORS.low },
  ];

  // FIX: Count activity types from all priority levels
  const getAllActivities = () => {
    return [
      ...(activities.urgent || []),
      ...(activities.high || []),
      ...(activities.normal || []),
      ...(activities.low || [])
    ];
  };

  const allActivities = getAllActivities();

  // Count by activity type across all priorities
  const activityTypeCounts = allActivities.reduce((acc: Record<string, number>, activity: any) => {
    const type = activity.activity_type || 'unknown';
    acc[type] = (acc[type] || 0) + 1;
    return acc;
  }, {});

  const activityTypeData = Object.entries(activityTypeCounts).map(([type, count]) => ({
    name: type.charAt(0).toUpperCase() + type.slice(1),
    count: count as number,
  }));

  // Filter activities
  const getFilteredActivities = () => {
    if (activeFilter === "all") {
      return [...(activities.urgent || []), ...(activities.high || [])].slice(0, 20);
    }
    return activities[activeFilter as keyof typeof activities] || [];
  };

  const filteredActivities = getFilteredActivities();

  // Calculate productivity score
  const calculateProductivityScore = () => {
    const total = summary.total_activities;
    const urgent = summary.urgent;
    const high = summary.high;

    // Good if low urgent/high ratio
    if (total === 0) return 100;
    const urgencyRatio = (urgent + high) / total;
    return Math.max(0, Math.min(100, 100 - urgencyRatio * 100));
  };

  const productivityScore = calculateProductivityScore();

  return (
    <div className={`min-h-screen bg-gradient-to-br from-gray-50 to-blue-50 dark:from-gray-900 dark:to-blue-950 ${className}`}>
      <div className="max-w-7xl mx-auto p-6 space-y-6">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex items-center justify-between"
        >
          <div>
            <h1 className="text-4xl font-bold text-gray-900 dark:text-gray-100 flex items-center gap-3">
              <Sparkles className="text-blue-500" />
              My Day
            </h1>
            <p className="text-gray-600 dark:text-gray-400 mt-1">
              AI-powered intelligent work dashboard
            </p>
          </div>

          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={fetchIntelligence}
            disabled={refreshing}
            className="flex items-center gap-2 px-4 py-2 bg-blue-500 hover:bg-blue-600 text-white rounded-lg transition-colors disabled:opacity-50"
          >
            <RefreshCw className={refreshing ? "animate-spin" : ""} size={16} />
            Refresh
          </motion.button>
        </motion.div>

        {/* Overview Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* Total Activities */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.1 }}
            className="p-6 bg-white dark:bg-gray-800 rounded-xl shadow-lg border-2 border-blue-200 dark:border-blue-800"
          >
            <div className="flex items-center justify-between mb-4">
              <div className="p-3 bg-blue-100 dark:bg-blue-900 rounded-lg">
                <BarChart3 className="text-blue-600" size={24} />
              </div>
              <TrendingUp className="text-green-500" size={20} />
            </div>
            <p className="text-3xl font-bold text-gray-900 dark:text-gray-100">
              {summary.total_activities}
            </p>
            <p className="text-sm text-gray-600 dark:text-gray-400">Total Activities</p>
          </motion.div>

          {/* Urgent Count */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2 }}
            className="p-6 bg-gradient-to-br from-red-50 to-orange-50 dark:from-red-950 dark:to-orange-950 rounded-xl shadow-lg border-2 border-red-200 dark:border-red-800"
          >
            <div className="flex items-center justify-between mb-4">
              <div className="p-3 bg-red-100 dark:bg-red-900 rounded-lg">
                <AlertCircle className="text-red-600" size={24} />
              </div>
              <Zap className="text-orange-500" size={20} />
            </div>
            <p className="text-3xl font-bold text-red-600">{summary.urgent}</p>
            <p className="text-sm text-gray-600 dark:text-gray-400">Urgent Items</p>
          </motion.div>

          {/* High Priority */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.3 }}
            className="p-6 bg-gradient-to-br from-orange-50 to-yellow-50 dark:from-orange-950 dark:to-yellow-950 rounded-xl shadow-lg border-2 border-orange-200 dark:border-orange-800"
          >
            <div className="flex items-center justify-between mb-4">
              <div className="p-3 bg-orange-100 dark:bg-orange-900 rounded-lg">
                <Target className="text-orange-600" size={24} />
              </div>
              <TrendingUp className="text-orange-500" size={20} />
            </div>
            <p className="text-3xl font-bold text-orange-600">{summary.high}</p>
            <p className="text-sm text-gray-600 dark:text-gray-400">High Priority</p>
          </motion.div>

          {/* Productivity Score */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.4 }}
            className="p-6 bg-gradient-to-br from-green-50 to-emerald-50 dark:from-green-950 dark:to-emerald-950 rounded-xl shadow-lg border-2 border-green-200 dark:border-green-800"
          >
            <div className="flex items-center justify-between">
              <div className="flex-1">
                <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
                  Productivity Score
                </p>
                <p className="text-2xl font-bold text-green-600">
                  {Math.round(productivityScore)}%
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  {productivityScore > 70 ? "Excellent!" : productivityScore > 50 ? "Good" : "Needs Focus"}
                </p>
              </div>
              <div className="w-20 h-20">
                <CircularProgressbar
                  value={productivityScore}
                  styles={buildStyles({
                    pathColor: productivityScore > 70 ? "#10B981" : productivityScore > 50 ? "#F59E0B" : "#EF4444",
                    textColor: "#10B981",
                    trailColor: "#E5E7EB",
                  })}
                />
              </div>
            </div>
          </motion.div>
        </div>

        {/* Main Content Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column - AI Assistant */}
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.5 }}
            className="lg:col-span-1"
          >
            <div className="sticky top-6">
              <AIAssistant userId={userId} />
            </div>
          </motion.div>

          {/* Middle + Right Columns - Activities and Charts */}
          <div className="lg:col-span-2 space-y-6">
            {/* Charts Row */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Priority Distribution Pie Chart */}
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.6 }}
                className="p-6 bg-white dark:bg-gray-800 rounded-xl shadow-lg"
              >
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
                  Priority Distribution
                </h3>
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart>
                    <Pie
                      data={priorityChartData}
                      cx="50%"
                      cy="50%"
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                      label={(entry) => `${entry.name}: ${entry.value}`}
                    >
                      {priorityChartData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </motion.div>

              {/* Activity Type Bar Chart */}
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.7 }}
                className="p-6 bg-white dark:bg-gray-800 rounded-xl shadow-lg"
              >
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
                  Activity Types
                </h3>
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={activityTypeData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                    <XAxis dataKey="name" tick={{ fill: "#6B7280", fontSize: 12 }} />
                    <YAxis tick={{ fill: "#6B7280", fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#3B82F6" radius={[8, 8, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </motion.div>
            </div>

            {/* Recommendations Banner */}
            {recommendations && recommendations.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.8 }}
                className="p-4 bg-gradient-to-r from-purple-50 to-pink-50 dark:from-purple-950 dark:to-pink-950 rounded-xl border-2 border-purple-200 dark:border-purple-800"
              >
                <div className="flex items-start gap-3">
                  <Sparkles className="text-purple-600 flex-shrink-0 mt-1" size={24} />
                  <div className="flex-1">
                    <h3 className="font-semibold text-gray-900 dark:text-gray-100 mb-2">
                      Smart Recommendations
                    </h3>
                    <ul className="space-y-1">
                      {recommendations.slice(0, 3).map((rec: string, index: number) => (
                        <li key={index} className="text-sm text-gray-700 dark:text-gray-300 flex items-start gap-2">
                          <span className="text-purple-500">•</span>
                          <span>{rec}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </motion.div>
            )}

            {/* Filter Tabs */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.9 }}
              className="flex items-center gap-2 flex-wrap"
            >
              {["all", "urgent", "high", "normal", "low"].map((filter) => (
                <motion.button
                  key={filter}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={() => setActiveFilter(filter)}
                  className={`px-4 py-2 rounded-lg font-medium transition-all ${
                    activeFilter === filter
                      ? "bg-blue-500 text-white shadow-lg"
                      : "bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700"
                  }`}
                >
                  {filter.charAt(0).toUpperCase() + filter.slice(1)}
                  {filter !== "all" && activities[filter] && (
                    <span className="ml-2 text-xs">({activities[filter].length})</span>
                  )}
                </motion.button>
              ))}
            </motion.div>

            {/* Activity Cards */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 1.0 }}
              className="space-y-4"
            >
              <AnimatePresence mode="popLayout">
                {filteredActivities.length === 0 ? (
                  <div className="text-center py-12 text-gray-500">
                    <CheckCircle2 size={48} className="mx-auto mb-4 text-green-500" />
                    <p>No activities in this category</p>
                  </div>
                ) : (
                  filteredActivities.map((activity: any) => (
                    <SmartActivityCard
                      key={activity.activity_id}
                      activity={activity}
                      priorityAnalysis={activity.priority_analysis}
                      onAction={(action, act) => {
                        console.log("Action:", action, "on activity:", act.activity_id);
                      }}
                    />
                  ))
                )}
              </AnimatePresence>
            </motion.div>
          </div>
        </div>
      </div>
    </div>
  );
}
