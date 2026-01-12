"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  Mail,
  MessageSquare,
  CheckSquare,
  Video,
  FileText,
  Clock,
  User,
  AlertCircle,
  TrendingUp,
  Archive,
  Forward,
  Calendar,
  Eye,
  Reply,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { EMAIL_SERVICE_URL } from "@/lib/config/api-urls";
import { formatDistanceToNow, parseISO, isValid } from "date-fns";
import { EmailComposer } from "./EmailComposer";

interface SmartActivityCardProps {
  activity: any;
  priorityAnalysis?: any;
  onAction?: (action: string, activity: any) => void;
}

const priorityColors = {
  urgent: "border-red-500 bg-red-50 dark:bg-red-950/20",
  high: "border-orange-500 bg-orange-50 dark:bg-orange-950/20",
  normal: "border-blue-500 bg-blue-50 dark:bg-blue-950/20",
  low: "border-gray-400 bg-gray-50 dark:bg-gray-950/20",
};

const priorityBadges = {
  urgent: { color: "bg-red-500", text: "Urgent", icon: AlertCircle },
  high: { color: "bg-orange-500", text: "High", icon: TrendingUp },
  normal: { color: "bg-blue-500", text: "Normal", icon: Clock },
  low: { color: "bg-gray-400", text: "Low", icon: Archive },
};

const activityIcons = {
  email: Mail,
  message: MessageSquare,
  task: CheckSquare,
  meeting: Video,
  document: FileText,
};

export function SmartActivityCard({
  activity,
  priorityAnalysis,
  onAction,
}: SmartActivityCardProps) {
  const [showEmailComposer, setShowEmailComposer] = useState(false);

  const activityType = activity.activity_type || "email";
  const data = activity.data || {};
  const priority = priorityAnalysis?.level || "normal";
  const score = priorityAnalysis?.score || 0;
  const reasons = priorityAnalysis?.reasons || [];
  const recommendations = priorityAnalysis?.recommendations || [];
  const delegation = priorityAnalysis?.delegation || {};

  const Icon = activityIcons[activityType as keyof typeof activityIcons] || Mail;
  const PriorityIcon = priorityBadges[priority as keyof typeof priorityBadges]?.icon || Clock;
  const priorityBadge = priorityBadges[priority as keyof typeof priorityBadges];

  // Get title based on activity type
  const getTitle = () => {
    if (activityType === "email") return data.subject || "No Subject";
    if (activityType === "task") return data.name || data.title || "Untitled Task";
    if (activityType === "meeting") return data.title || data.name || "Untitled Meeting";
    if (activityType === "message") return data.text || data.content || "Message";
    if (activityType === "document") return data.name || data.title || "Untitled Document";
    return "Activity";
  };

  const getSubtitle = () => {
    if (activityType === "email") return data.sender || "Unknown Sender";
    if (activityType === "task") return data.status || "To Do";
    if (activityType === "meeting") {
      const attendees = data.attendees || [];
      return `${attendees.length} attendees`;
    }
    return "";
  };

  const getSnippet = () => {
    if (activityType === "email") return data.snippet || data.body_preview || "";
    if (activityType === "task") return data.description || "";
    if (activityType === "message") return data.text || data.content || "";
    return "";
  };

  const handleQuickAction = (action: string) => {
    if (action === "reply" && activityType === "email") {
      setShowEmailComposer(true);
      return;
    }

    if (onAction) {
      onAction(action, activity);
    }
  };

  const handleSendEmail = async (emailData: any) => {
    try {
      // TODO: Replace with actual API endpoint
      const response = await fetch(`${EMAIL_SERVICE_URL}/api/email/send`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_id: activity.user_id,
          reply_to: activity.id,
          ...emailData,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to send email');
      }

      console.log('Email sent successfully');
      // Optionally call onAction to notify parent
      if (onAction) {
        onAction('email_sent', activity);
      }
    } catch (error) {
      console.error('Error sending email:', error);
      throw error;
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -20 }}
      transition={{ duration: 0.2 }}
      className={cn(
        "group relative rounded-xl border-2 p-4 transition-all hover:shadow-lg cursor-pointer",
        priorityColors[priority as keyof typeof priorityColors]
      )}
    >
      {/* Priority Badge */}
      <div className="absolute -top-3 -right-3">
        <motion.div
          whileHover={{ scale: 1.1 }}
          className={cn(
            "flex items-center gap-1 px-3 py-1 rounded-full text-white text-xs font-bold shadow-lg",
            priorityBadge.color
          )}
        >
          <PriorityIcon size={12} />
          {priorityBadge.text}
        </motion.div>
      </div>

      {/* Main Content */}
      <div className="flex items-start gap-4">
        {/* Icon */}
        <div className={cn(
          "flex-shrink-0 p-3 rounded-lg",
          priority === "urgent" ? "bg-red-100 dark:bg-red-900" :
          priority === "high" ? "bg-orange-100 dark:bg-orange-900" :
          "bg-blue-100 dark:bg-blue-900"
        )}>
          <Icon size={24} className={cn(
            priority === "urgent" ? "text-red-600 dark:text-red-300" :
            priority === "high" ? "text-orange-600 dark:text-orange-300" :
            "text-blue-600 dark:text-blue-300"
          )} />
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          {/* Title & Score */}
          <div className="flex items-start justify-between gap-2 mb-2">
            <h3 className="font-semibold text-gray-900 dark:text-gray-100 line-clamp-2">
              {getTitle()}
            </h3>
            <span className="text-xs font-mono text-gray-500 dark:text-gray-400 flex-shrink-0">
              {Math.round(score)}
            </span>
          </div>

          {/* Subtitle */}
          {getSubtitle() && (
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
              {getSubtitle()}
            </p>
          )}

          {/* Snippet */}
          {getSnippet() && (
            <p className="text-sm text-gray-500 dark:text-gray-500 line-clamp-2 mb-3">
              {getSnippet()}
            </p>
          )}

          {/* AI Insights */}
          {reasons.length > 0 && (
            <div className="mb-3 p-2 bg-white/50 dark:bg-gray-900/50 rounded-lg border border-gray-200 dark:border-gray-700">
              <p className="text-xs font-medium text-gray-700 dark:text-gray-300 mb-1 flex items-center gap-1">
                <AlertCircle size={12} />
                Why this priority:
              </p>
              <ul className="text-xs text-gray-600 dark:text-gray-400 space-y-1">
                {reasons.slice(0, 2).map((reason: string, i: number) => (
                  <li key={i} className="flex items-start gap-1">
                    <span className="text-gray-400">•</span>
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Recommendations */}
          {recommendations.length > 0 && (
            <div className="mb-3">
              <p className="text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">
                Recommended:
              </p>
              <p className="text-xs text-blue-600 dark:text-blue-400">
                {recommendations[0]}
              </p>
            </div>
          )}

          {/* Delegation Badge */}
          {delegation.can_delegate && (
            <div className="mb-3 inline-flex items-center gap-1 px-2 py-1 bg-purple-100 dark:bg-purple-900 text-purple-700 dark:text-purple-300 rounded text-xs">
              <Forward size={12} />
              Can delegate
              {delegation.suggested_person && ` to ${delegation.suggested_person}`}
            </div>
          )}

          {/* Quick Actions */}
          <div className="flex items-center gap-2 pt-2 border-t border-gray-200 dark:border-gray-700 opacity-0 group-hover:opacity-100 transition-opacity">
            {activityType === "email" && (
              <>
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleQuickAction("reply");
                  }}
                  className="flex items-center gap-1 px-3 py-1 bg-blue-500 hover:bg-blue-600 text-white text-xs rounded-lg transition-colors"
                >
                  <Reply size={12} />
                  Reply
                </motion.button>
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleQuickAction("mark_read");
                  }}
                  className="flex items-center gap-1 px-3 py-1 bg-gray-500 hover:bg-gray-600 text-white text-xs rounded-lg transition-colors"
                >
                  <Eye size={12} />
                  Mark Read
                </motion.button>
              </>
            )}

            {activityType === "task" && (
              <>
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleQuickAction("complete");
                  }}
                  className="flex items-center gap-1 px-3 py-1 bg-green-500 hover:bg-green-600 text-white text-xs rounded-lg transition-colors"
                >
                  <CheckSquare size={12} />
                  Complete
                </motion.button>
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleQuickAction("schedule");
                  }}
                  className="flex items-center gap-1 px-3 py-1 bg-blue-500 hover:bg-blue-600 text-white text-xs rounded-lg transition-colors"
                >
                  <Calendar size={12} />
                  Schedule
                </motion.button>
              </>
            )}

            {activityType === "meeting" && (
              <>
                {data.join_url && (
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={(e) => {
                      e.stopPropagation();
                      window.open(data.join_url, '_blank');
                    }}
                    className="flex items-center gap-1 px-3 py-1 bg-green-500 hover:bg-green-600 text-white text-xs rounded-lg transition-colors"
                  >
                    <Video size={12} />
                    Join Meeting
                  </motion.button>
                )}
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleQuickAction("schedule_followup");
                  }}
                  className="flex items-center gap-1 px-3 py-1 bg-blue-500 hover:bg-blue-600 text-white text-xs rounded-lg transition-colors"
                >
                  <Calendar size={12} />
                  Schedule Follow-up
                </motion.button>
              </>
            )}

            {delegation.can_delegate && (
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={(e) => {
                  e.stopPropagation();
                  handleQuickAction("delegate");
                }}
                className="flex items-center gap-1 px-3 py-1 bg-purple-500 hover:bg-purple-600 text-white text-xs rounded-lg transition-colors"
              >
                <Forward size={12} />
                Delegate
              </motion.button>
            )}

            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={(e) => {
                e.stopPropagation();
                handleQuickAction("view_full");
              }}
              className="flex items-center gap-1 px-3 py-1 bg-indigo-500 hover:bg-indigo-600 text-white text-xs rounded-lg transition-colors ml-auto"
            >
              <Eye size={12} />
              View Full
            </motion.button>

            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={(e) => {
                e.stopPropagation();
                handleQuickAction("snooze");
              }}
              className="flex items-center gap-1 px-3 py-1 bg-gray-400 hover:bg-gray-500 text-white text-xs rounded-lg transition-colors"
            >
              <Clock size={12} />
              Snooze
            </motion.button>
          </div>

          {/* Timestamp */}
          <div className="flex items-center gap-1 mt-2 text-xs text-gray-400">
            <Clock size={10} />
            {(() => {
              try {
                const date = parseISO(activity.timestamp);
                return isValid(date)
                  ? formatDistanceToNow(date, { addSuffix: true })
                  : 'Unknown time';
              } catch {
                return 'Unknown time';
              }
            })()}
          </div>
        </div>
      </div>

      {/* Email Composer Modal */}
      {showEmailComposer && (
        <EmailComposer
          activity={activity}
          onClose={() => setShowEmailComposer(false)}
          onSend={handleSendEmail}
        />
      )}
    </motion.div>
  );
}
