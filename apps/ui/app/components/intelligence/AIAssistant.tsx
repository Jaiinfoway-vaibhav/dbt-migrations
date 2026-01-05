"use client";

import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Sparkles,
  TrendingUp,
  AlertCircle,
  CheckCircle2,
  Clock,
  Users,
  BarChart3,
  Zap,
  Target,
  ChevronRight,
  Loader2,
} from "lucide-react";

interface AIAssistantProps {
  userId: string;
  className?: string;
}

interface NextAction {
  activity_id: string;
  type: string;
  title: string;
  action: string;
  priority: "urgent" | "high";
  estimated_time: string;
  reasons: string[];
}

interface Insight {
  type: "warning" | "success" | "info";
  message: string;
  action?: string;
}

export function AIAssistant({ userId, className }: AIAssistantProps) {
  const [nextActions, setNextActions] = useState<NextAction[]>([]);
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchIntelligence();
    // Refresh every 5 minutes
    const interval = setInterval(fetchIntelligence, 5 * 60 * 1000);
    return () => clearInterval(interval);
  }, [userId]);

  const fetchIntelligence = async () => {
    try {
      // Validate userId first
      if (!userId) {
        console.error("No userId provided to AIAssistant");
        setLoading(false);
        return;
      }

      setLoading(true);
      setError(null);

      // Fetch next actions (GET is correct for this endpoint)
      const actionsResponse = await fetch(
        `http://localhost:8009/api/intelligence/next-actions?user_id=${userId}`
      );

      if (actionsResponse.ok) {
        const actionsData = await actionsResponse.json();
        setNextActions(actionsData?.next_actions || []);
      }

      // FIX: Fetch full analysis for insights using POST method
      const analysisResponse = await fetch(
        `http://localhost:8009/api/intelligence/analyze?user_id=${userId}&hours=168`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
        }
      );

      if (analysisResponse.ok) {
        const analysisData = await analysisResponse.json();

        // Convert recommendations to insights with null checks
        const recommendations = analysisData?.recommendations || [];
        const generatedInsights: Insight[] = recommendations.map((rec: string) => {
          let type: "warning" | "success" | "info" = "info";
          if (rec && typeof rec === 'string') {
            if (rec.includes("🔴") || rec.includes("urgent")) type = "warning";
            if (rec.includes("✅") || rec.includes("caught up")) type = "success";
          }

          return {
            type,
            message: (rec || "").replace(/🔴|🟡|🟢|✅|📋|🚧|👥/g, "").trim(),
          };
        });

        setInsights(generatedInsights);
      }

      setLoading(false);
    } catch (err) {
      console.error("Failed to fetch intelligence:", err);
      setError("Failed to load AI insights");
      setLoading(false);
    }
  };

  const getInsightIcon = (type: string) => {
    switch (type) {
      case "warning":
        return <AlertCircle className="text-orange-500" size={20} />;
      case "success":
        return <CheckCircle2 className="text-green-500" size={20} />;
      default:
        return <TrendingUp className="text-blue-500" size={20} />;
    }
  };

  const getPriorityColor = (priority: string) => {
    return priority === "urgent" ? "text-red-600" : "text-orange-600";
  };

  if (loading && nextActions.length === 0) {
    return (
      <div className={`flex items-center justify-center p-8 ${className}`}>
        <Loader2 className="animate-spin text-blue-500" size={32} />
      </div>
    );
  }

  return (
    <div className={`space-y-6 ${className}`}>
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="relative">
          <Sparkles className="text-blue-500" size={28} />
          <motion.div
            className="absolute -top-1 -right-1 w-2 h-2 bg-blue-500 rounded-full"
            animate={{ scale: [1, 1.5, 1] }}
            transition={{ duration: 2, repeat: Infinity }}
          />
        </div>
        <div>
          <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">
            AI Assistant
          </h2>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Your intelligent work companion
          </p>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-800 rounded-lg">
          <p className="text-sm text-red-700 dark:text-red-300">{error}</p>
        </div>
      )}

      {/* Next Best Actions */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Target className="text-blue-600" size={20} />
          <h3 className="font-semibold text-gray-900 dark:text-gray-100">
            Next Best Actions
          </h3>
        </div>

        <AnimatePresence mode="popLayout">
          {nextActions.length === 0 ? (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="text-center py-8 text-gray-500"
            >
              <CheckCircle2 size={48} className="mx-auto mb-2 text-green-500" />
              <p>All caught up! 🎉</p>
            </motion.div>
          ) : (
            nextActions.map((action, index) => (
              <motion.div
                key={action.activity_id}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                transition={{ delay: index * 0.1 }}
                className="group relative p-4 bg-white dark:bg-gray-800 border-2 border-gray-200 dark:border-gray-700 rounded-xl hover:border-blue-400 hover:shadow-md transition-all cursor-pointer"
              >
                {/* Priority Indicator */}
                <div className="absolute -left-2 top-4 w-1 h-8 bg-gradient-to-b from-red-500 to-orange-500 rounded-full" />

                <div className="flex items-start gap-3">
                  <div className="flex-shrink-0 mt-1">
                    <div className={`font-bold text-lg ${getPriorityColor(action.priority)}`}>
                      #{index + 1}
                    </div>
                  </div>

                  <div className="flex-1 min-w-0">
                    <h4 className="font-medium text-gray-900 dark:text-gray-100 mb-1 line-clamp-2">
                      {action.title}
                    </h4>

                    <p className="text-sm text-blue-600 dark:text-blue-400 mb-2 flex items-center gap-1">
                      <Zap size={14} />
                      {action.action}
                    </p>

                    <div className="flex items-center gap-3 text-xs text-gray-500">
                      <span className="flex items-center gap-1">
                        <Clock size={12} />
                        {action.estimated_time}
                      </span>
                      <span className="px-2 py-0.5 bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300 rounded">
                        {action.type}
                      </span>
                    </div>

                    {action.reasons && action.reasons.length > 0 && (
                      <div className="mt-2 pt-2 border-t border-gray-200 dark:border-gray-700">
                        <p className="text-xs text-gray-600 dark:text-gray-400">
                          {action.reasons[0]}
                        </p>
                      </div>
                    )}
                  </div>

                  <ChevronRight
                    size={20}
                    className="flex-shrink-0 text-gray-400 group-hover:text-blue-500 transition-colors"
                  />
                </div>
              </motion.div>
            ))
          )}
        </AnimatePresence>
      </div>

      {/* Smart Insights */}
      {insights.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <BarChart3 className="text-purple-600" size={20} />
            <h3 className="font-semibold text-gray-900 dark:text-gray-100">
              Smart Insights
            </h3>
          </div>

          <AnimatePresence mode="popLayout">
            {insights.map((insight, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                transition={{ delay: index * 0.05 }}
                className="p-3 bg-gradient-to-r from-white to-gray-50 dark:from-gray-800 dark:to-gray-900 border border-gray-200 dark:border-gray-700 rounded-lg"
              >
                <div className="flex items-start gap-3">
                  <div className="flex-shrink-0 mt-0.5">
                    {getInsightIcon(insight.type)}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-gray-700 dark:text-gray-300">
                      {insight.message}
                    </p>
                  </div>
                </div>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      )}

      {/* Productivity Stats */}
      <div className="p-4 bg-gradient-to-br from-blue-50 to-purple-50 dark:from-blue-950 dark:to-purple-950 rounded-xl border border-blue-200 dark:border-blue-800">
        <div className="flex items-center gap-2 mb-3">
          <TrendingUp className="text-blue-600" size={20} />
          <h3 className="font-semibold text-gray-900 dark:text-gray-100">
            Today's Focus
          </h3>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="p-3 bg-white/50 dark:bg-gray-900/50 rounded-lg">
            <p className="text-2xl font-bold text-blue-600">{nextActions.length}</p>
            <p className="text-xs text-gray-600 dark:text-gray-400">Priority Items</p>
          </div>
          <div className="p-3 bg-white/50 dark:bg-gray-900/50 rounded-lg">
            <p className="text-2xl font-bold text-green-600">
              {nextActions.filter((a) => a.priority === "urgent").length}
            </p>
            <p className="text-xs text-gray-600 dark:text-gray-400">Urgent</p>
          </div>
        </div>
      </div>

      {/* Refresh Button */}
      <motion.button
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        onClick={fetchIntelligence}
        disabled={loading}
        className="w-full py-2 px-4 bg-blue-500 hover:bg-blue-600 text-white rounded-lg font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
      >
        {loading ? (
          <>
            <Loader2 className="animate-spin" size={16} />
            Analyzing...
          </>
        ) : (
          <>
            <Sparkles size={16} />
            Refresh Insights
          </>
        )}
      </motion.button>
    </div>
  );
}
