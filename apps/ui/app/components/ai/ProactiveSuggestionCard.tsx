/**
 * Proactive Suggestion Card Component
 *
 * Displays AI-generated proactive suggestions as notification-style cards
 */

import React from "react";
import {
  AlertCircle,
  Info,
  CheckCircle,
  Clock,
  Mail,
  Calendar,
  CheckSquare,
  XCircle,
  Bell,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import type { ProactiveSuggestion, QuickAction } from "@/lib/ai-features/types";

interface ProactiveSuggestionCardProps {
  suggestion: ProactiveSuggestion;
  onAction?: (action: QuickAction) => void;
  onDismiss?: () => void;
}

export function ProactiveSuggestionCard({
  suggestion,
  onAction,
  onDismiss,
}: ProactiveSuggestionCardProps) {
  const getTypeIcon = () => {
    switch (suggestion.type) {
      case "urgent":
        return <AlertCircle className="w-5 h-5 text-red-600" />;
      case "warning":
        return <AlertCircle className="w-5 h-5 text-amber-600" />;
      case "info":
        return <Info className="w-5 h-5 text-blue-600" />;
      case "reminder":
        return <Clock className="w-5 h-5 text-purple-600" />;
      default:
        return <Bell className="w-5 h-5 text-gray-600" />;
    }
  };

  const getTypeStyles = () => {
    switch (suggestion.type) {
      case "urgent":
        return "bg-red-50 border-red-200 text-red-900";
      case "warning":
        return "bg-amber-50 border-amber-200 text-amber-900";
      case "info":
        return "bg-blue-50 border-blue-200 text-blue-900";
      case "reminder":
        return "bg-purple-50 border-purple-200 text-purple-900";
      default:
        return "bg-gray-50 border-gray-200 text-gray-900";
    }
  };

  const getPriorityBadge = () => {
    if (suggestion.priority === "high") {
      return (
        <span className="px-2 py-0.5 text-xs font-semibold bg-red-100 text-red-800 rounded-full">
          High Priority
        </span>
      );
    }
    if (suggestion.priority === "medium") {
      return (
        <span className="px-2 py-0.5 text-xs font-semibold bg-amber-100 text-amber-800 rounded-full">
          Medium
        </span>
      );
    }
    return null;
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: -20, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      transition={{ duration: 0.2 }}
      className={`rounded-lg border p-4 shadow-lg ${getTypeStyles()}`}
    >
      {/* Header */}
      <div className="flex items-start justify-between mb-2">
        <div className="flex items-center gap-2 flex-1">
          {getTypeIcon()}
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <h4 className="text-sm font-semibold">{suggestion.title}</h4>
              {getPriorityBadge()}
            </div>
          </div>
        </div>
        {onDismiss && (
          <button
            onClick={onDismiss}
            className="text-gray-400 hover:text-gray-600 transition-colors ml-2"
            aria-label="Dismiss"
          >
            <XCircle className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Message */}
      <p className="text-sm mb-3 ml-7">{suggestion.message}</p>

      {/* Actions */}
      {suggestion.actions && suggestion.actions.length > 0 && (
        <div className="flex flex-wrap gap-2 ml-7">
          {suggestion.actions.map((action) => (
            <button
              key={action.id}
              onClick={() => onAction?.(action)}
              className={`px-3 py-1.5 text-xs rounded-md transition-colors font-medium ${
                action.variant === "primary"
                  ? "bg-blue-600 hover:bg-blue-700 text-white"
                  : action.variant === "secondary"
                  ? "bg-white hover:bg-gray-50 border border-gray-300 text-gray-900"
                  : "bg-transparent hover:bg-white/50 text-gray-700"
              }`}
            >
              {action.label}
            </button>
          ))}
        </div>
      )}

      {/* Timestamp */}
      <div className="mt-2 ml-7">
        <p className="text-xs text-gray-500">
          {new Date(suggestion.timestamp).toLocaleTimeString()}
        </p>
      </div>
    </motion.div>
  );
}

/**
 * Proactive Suggestions Container
 *
 * Displays multiple proactive suggestions in a stacked layout
 */
interface ProactiveSuggestionsContainerProps {
  suggestions: ProactiveSuggestion[];
  onAction?: (suggestion: ProactiveSuggestion, action: QuickAction) => void;
  onDismiss?: (suggestionId: string) => void;
  maxVisible?: number;
}

export function ProactiveSuggestionsContainer({
  suggestions,
  onAction,
  onDismiss,
  maxVisible = 3,
}: ProactiveSuggestionsContainerProps) {
  // Sort by priority and timestamp
  const sortedSuggestions = [...suggestions]
    .filter((s) => !s.dismissed)
    .sort((a, b) => {
      // Priority order: high > medium > low
      const priorityOrder = { high: 3, medium: 2, low: 1 };
      const priorityDiff =
        (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0);

      if (priorityDiff !== 0) return priorityDiff;

      // Sort by timestamp (newest first)
      return b.timestamp - a.timestamp;
    })
    .slice(0, maxVisible);

  if (sortedSuggestions.length === 0) {
    return null;
  }

  return (
    <div className="fixed top-4 right-4 z-50 space-y-3 w-96 max-w-[calc(100vw-2rem)]">
      <AnimatePresence>
        {sortedSuggestions.map((suggestion) => (
          <ProactiveSuggestionCard
            key={suggestion.id}
            suggestion={suggestion}
            onAction={(action) => onAction?.(suggestion, action)}
            onDismiss={() => onDismiss?.(suggestion.id)}
          />
        ))}
      </AnimatePresence>

      {/* Show count if there are more */}
      {suggestions.filter((s) => !s.dismissed).length > maxVisible && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="text-center"
        >
          <p className="text-xs text-gray-500">
            +{suggestions.filter((s) => !s.dismissed).length - maxVisible} more
            suggestions
          </p>
        </motion.div>
      )}
    </div>
  );
}

/**
 * Inline Proactive Suggestion (for embedding in chat or panels)
 */
interface InlineProactiveSuggestionProps {
  suggestion: ProactiveSuggestion;
  onAction?: (action: QuickAction) => void;
  onDismiss?: () => void;
  compact?: boolean;
}

export function InlineProactiveSuggestion({
  suggestion,
  onAction,
  onDismiss,
  compact = false,
}: InlineProactiveSuggestionProps) {
  const getTypeIcon = () => {
    switch (suggestion.type) {
      case "urgent":
        return <AlertCircle className="w-4 h-4 text-red-600" />;
      case "warning":
        return <AlertCircle className="w-4 h-4 text-amber-600" />;
      case "info":
        return <Info className="w-4 h-4 text-blue-600" />;
      case "reminder":
        return <Clock className="w-4 h-4 text-purple-600" />;
      default:
        return <Bell className="w-4 h-4 text-gray-600" />;
    }
  };

  const getTypeStyles = () => {
    switch (suggestion.type) {
      case "urgent":
        return "bg-red-50 border-red-200";
      case "warning":
        return "bg-amber-50 border-amber-200";
      case "info":
        return "bg-blue-50 border-blue-200";
      case "reminder":
        return "bg-purple-50 border-purple-200";
      default:
        return "bg-gray-50 border-gray-200";
    }
  };

  if (compact) {
    return (
      <div className={`rounded-lg border p-3 ${getTypeStyles()}`}>
        <div className="flex items-center gap-2 mb-2">
          {getTypeIcon()}
          <p className="text-sm font-medium flex-1">{suggestion.title}</p>
          {onDismiss && (
            <button
              onClick={onDismiss}
              className="text-gray-400 hover:text-gray-600"
              aria-label="Dismiss"
            >
              <XCircle className="w-3 h-3" />
            </button>
          )}
        </div>
        {suggestion.actions && suggestion.actions.length > 0 && (
          <div className="flex gap-2 ml-6">
            {suggestion.actions.slice(0, 2).map((action) => (
              <button
                key={action.id}
                onClick={() => onAction?.(action)}
                className="text-xs text-blue-600 hover:text-blue-700 font-medium"
              >
                {action.label}
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className={`rounded-lg border p-4 ${getTypeStyles()}`}>
      <div className="flex items-start gap-3">
        <div className="flex-shrink-0 mt-0.5">{getTypeIcon()}</div>
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between mb-1">
            <h4 className="text-sm font-semibold">{suggestion.title}</h4>
            {onDismiss && (
              <button
                onClick={onDismiss}
                className="text-gray-400 hover:text-gray-600 ml-2"
                aria-label="Dismiss"
              >
                <XCircle className="w-4 h-4" />
              </button>
            )}
          </div>
          <p className="text-sm text-gray-700 mb-3">{suggestion.message}</p>
          {suggestion.actions && suggestion.actions.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {suggestion.actions.map((action) => (
                <button
                  key={action.id}
                  onClick={() => onAction?.(action)}
                  className={`px-3 py-1.5 text-xs rounded-md transition-colors font-medium ${
                    action.variant === "primary"
                      ? "bg-blue-600 hover:bg-blue-700 text-white"
                      : "bg-white hover:bg-gray-50 border border-gray-300 text-gray-900"
                  }`}
                >
                  {action.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
