/**
 * AI Context Card Component
 * Displays AI-generated context and insights in the chat panel
 */

import React from "react";
import {
  Sparkles,
  AlertCircle,
  Info,
  CheckCircle,
  XCircle,
  Calendar,
  Mail,
  CheckSquare,
  Video,
  Network,
  ChevronRight,
} from "lucide-react";
import type { AIContext, AIInsight, QuickAction } from "@/lib/ai-features/types";

interface AIContextCardProps {
  context: AIContext;
  onQuickAction?: (action: QuickAction) => void;
  onSuggestionClick?: (suggestion: string) => void;
  onDismiss?: () => void;
}

export function AIContextCard({
  context,
  onQuickAction,
  onSuggestionClick,
  onDismiss,
}: AIContextCardProps) {
  const { feature, prompt } = context;

  // Get feature icon and color
  const getFeatureIcon = () => {
    switch (feature) {
      case "ai-day-planner":
        return <Sparkles className="w-5 h-5 text-purple-600" />;
      case "ai-meeting-assistant":
        return <Video className="w-5 h-5 text-green-600" />;
      case "ai-calendar-brain":
        return <Calendar className="w-5 h-5 text-orange-600" />;
      case "ai-email-concierge":
        return <Mail className="w-5 h-5 text-pink-600" />;
      case "ai-task-commander":
        return <CheckSquare className="w-5 h-5 text-indigo-600" />;
      case "ai-knowledge-navigator":
        return <Network className="w-5 h-5 text-teal-600" />;
      default:
        return <Sparkles className="w-5 h-5 text-blue-600" />;
    }
  };

  const getFeatureColor = () => {
    switch (feature) {
      case "ai-day-planner":
        return "purple";
      case "ai-meeting-assistant":
        return "green";
      case "ai-calendar-brain":
        return "orange";
      case "ai-email-concierge":
        return "pink";
      case "ai-task-commander":
        return "indigo";
      case "ai-knowledge-navigator":
        return "teal";
      default:
        return "blue";
    }
  };

  const getFeatureTitle = () => {
    switch (feature) {
      case "ai-day-planner":
        return "AI Day Planner";
      case "ai-meeting-assistant":
        return "AI Meeting Assistant";
      case "ai-calendar-brain":
        return "AI Calendar Brain";
      case "ai-email-concierge":
        return "AI Email Concierge";
      case "ai-task-commander":
        return "AI Task Commander";
      case "ai-knowledge-navigator":
        return "AI Knowledge Navigator";
      default:
        return "AI Assistant";
    }
  };

  const color = getFeatureColor();

  const getInsightIcon = (insight: AIInsight) => {
    switch (insight.type) {
      case "warning":
        return <AlertCircle className="w-4 h-4 text-amber-600" />;
      case "error":
        return <XCircle className="w-4 h-4 text-red-600" />;
      case "success":
        return <CheckCircle className="w-4 h-4 text-green-600" />;
      default:
        return <Info className="w-4 h-4 text-blue-600" />;
    }
  };

  const getInsightBg = (type: string) => {
    switch (type) {
      case "warning":
        return "bg-amber-50 border-amber-200 text-amber-900";
      case "error":
        return "bg-red-50 border-red-200 text-red-900";
      case "success":
        return "bg-green-50 border-green-200 text-green-900";
      default:
        return "bg-blue-50 border-blue-200 text-blue-900";
    }
  };

  return (
    <div className={`bg-gradient-to-br from-${color}-50 to-white border border-${color}-200 rounded-lg p-4 shadow-sm mb-4`}>
      {/* Header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2">
          {getFeatureIcon()}
          <h3 className="text-sm font-semibold text-gray-900">{getFeatureTitle()}</h3>
        </div>
        {onDismiss && (
          <button
            onClick={onDismiss}
            className="text-gray-400 hover:text-gray-600 transition-colors"
            aria-label="Dismiss"
          >
            <XCircle className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Greeting */}
      <div className="mb-3">
        <p className="text-sm font-medium text-gray-800">{prompt.greeting}</p>
        {prompt.analysis && (
          <p className="text-xs text-gray-600 mt-1">{prompt.analysis}</p>
        )}
      </div>

      {/* Insights */}
      {prompt.insights && prompt.insights.length > 0 && (
        <div className="space-y-2 mb-3">
          {prompt.insights.map((insight) => (
            <div
              key={insight.id}
              className={`flex items-start gap-2 p-2 rounded border text-xs ${getInsightBg(
                insight.type
              )}`}
            >
              {getInsightIcon(insight)}
              <span className="flex-1">{insight.message}</span>
            </div>
          ))}
        </div>
      )}

      {/* Quick Actions */}
      {prompt.quickActions && prompt.quickActions.length > 0 && (
        <div className="space-y-2 mb-3">
          <p className="text-xs font-semibold text-gray-700 uppercase tracking-wide">
            Quick Actions
          </p>
          <div className="flex flex-wrap gap-2">
            {prompt.quickActions.map((action) => (
              <button
                key={action.id}
                onClick={() => onQuickAction?.(action)}
                className={`px-3 py-1.5 text-xs rounded-md transition-colors ${
                  action.variant === "primary"
                    ? `bg-${color}-600 hover:bg-${color}-700 text-white font-medium`
                    : action.variant === "secondary"
                    ? `bg-white hover:bg-${color}-50 border border-${color}-300 text-gray-900`
                    : `bg-white hover:bg-gray-100 border border-gray-300 text-gray-700`
                }`}
              >
                {action.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Suggestions */}
      {prompt.suggestions && prompt.suggestions.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-gray-700 uppercase tracking-wide mb-2">
            Try Asking
          </p>
          <div className="space-y-1">
            {prompt.suggestions.slice(0, 3).map((suggestion, idx) => (
              <button
                key={idx}
                onClick={() => onSuggestionClick?.(suggestion)}
                className="w-full text-left flex items-start gap-2 p-2 rounded hover:bg-white hover:shadow-sm transition-all text-xs text-gray-700 group"
              >
                <ChevronRight className="w-3 h-3 text-gray-400 group-hover:text-gray-600 mt-0.5 flex-shrink-0" />
                <span className="flex-1 italic">"{suggestion}"</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * Simplified AI Context Banner
 * Compact version for displaying at the top of chat
 */
interface AIContextBannerProps {
  context: AIContext;
  onExpand?: () => void;
  onDismiss?: () => void;
}

export function AIContextBanner({
  context,
  onExpand,
  onDismiss,
}: AIContextBannerProps) {
  const { feature, prompt } = context;

  const getFeatureTitle = () => {
    switch (feature) {
      case "ai-day-planner":
        return "Day Planner";
      case "ai-meeting-assistant":
        return "Meeting Assistant";
      case "ai-calendar-brain":
        return "Calendar Brain";
      case "ai-email-concierge":
        return "Email Concierge";
      case "ai-task-commander":
        return "Task Commander";
      case "ai-knowledge-navigator":
        return "Knowledge Navigator";
      default:
        return "AI Assistant";
    }
  };

  const getFeatureColor = () => {
    switch (feature) {
      case "ai-day-planner":
        return "purple";
      case "ai-meeting-assistant":
        return "green";
      case "ai-calendar-brain":
        return "orange";
      case "ai-email-concierge":
        return "pink";
      case "ai-task-commander":
        return "indigo";
      case "ai-knowledge-navigator":
        return "teal";
      default:
        return "blue";
    }
  };

  const color = getFeatureColor();

  return (
    <div
      className={`bg-gradient-to-r from-${color}-50 to-white border border-${color}-200 rounded-lg p-3 mb-3 flex items-center justify-between cursor-pointer hover:shadow-md transition-all`}
      onClick={onExpand}
    >
      <div className="flex items-center gap-2 flex-1">
        <Sparkles className={`w-4 h-4 text-${color}-600`} />
        <div>
          <p className="text-xs font-semibold text-gray-900">{getFeatureTitle()}</p>
          <p className="text-xs text-gray-600 line-clamp-1">{prompt.greeting}</p>
        </div>
      </div>
      {onDismiss && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDismiss();
          }}
          className="text-gray-400 hover:text-gray-600 transition-colors ml-2"
          aria-label="Dismiss"
        >
          <XCircle className="w-4 h-4" />
        </button>
      )}
    </div>
  );
}
