/**
 * Adaptive Suggestions System
 *
 * Generates personalized suggestions based on user preferences and behavior patterns
 */

import { BehaviorTrackingService, BehaviorPattern } from "./behaviorTracking";
import { UserPreferencesService, AIPreferences } from "./userPreferences";
import type { AIPrompt, AIInsight, QuickAction, ActivityData, AIFeatureType } from "./types";

export interface AdaptiveSuggestionContext {
  userId: string;
  feature: AIFeatureType;
  activityData: ActivityData;
  timeOfDay: "morning" | "afternoon" | "evening" | "night";
  dayOfWeek: number;
}

/**
 * Adaptive Suggestions Service
 */
export class AdaptiveSuggestionsService {
  /**
   * Enhance AI prompt with personalized suggestions
   */
  static enhancePrompt(
    basePrompt: AIPrompt,
    context: AdaptiveSuggestionContext
  ): AIPrompt {
    const preferences = UserPreferencesService.getPreferences(context.userId);
    const patterns = BehaviorTrackingService.getPatterns(context.userId);

    // Clone base prompt
    const enhanced = { ...basePrompt };

    // Personalize greeting based on time of day and patterns
    enhanced.greeting = this.personalizeGreeting(
      basePrompt.greeting,
      context,
      preferences,
      patterns
    );

    // Filter and sort insights based on preferences
    enhanced.insights = this.filterInsights(
      basePrompt.insights || [],
      preferences,
      patterns
    );

    // Personalize quick actions based on frequent usage
    enhanced.quickActions = this.personalizeActions(
      basePrompt.quickActions || [],
      preferences,
      patterns
    );

    // Generate adaptive suggestions
    enhanced.suggestions = this.generateAdaptiveSuggestions(
      context,
      preferences,
      patterns
    );

    return enhanced;
  }

  /**
   * Personalize greeting based on context and patterns
   */
  private static personalizeGreeting(
    baseGreeting: string,
    context: AdaptiveSuggestionContext,
    preferences: AIPreferences,
    patterns: BehaviorPattern | null
  ): string {
    const { timeOfDay, dayOfWeek } = context;

    // Time-based greeting
    let timeGreeting = "";
    switch (timeOfDay) {
      case "morning":
        timeGreeting = "Good morning";
        break;
      case "afternoon":
        timeGreeting = "Good afternoon";
        break;
      case "evening":
        timeGreeting = "Good evening";
        break;
      default:
        timeGreeting = "Hello";
    }

    // Add personalization based on patterns
    if (patterns) {
      const feature = context.feature;
      const featureData = patterns.featureUsage[feature];

      if (featureData) {
        // Returning user
        if (featureData.totalOpens > 10) {
          return `${timeGreeting}! Welcome back to your favorite feature.`;
        } else if (featureData.totalOpens > 5) {
          return `${timeGreeting}! ${baseGreeting}`;
        }
      }
    }

    // Default: use base greeting with time prefix
    return `${timeGreeting}! ${baseGreeting}`;
  }

  /**
   * Filter insights based on preferences and past behavior
   */
  private static filterInsights(
    insights: AIInsight[],
    preferences: AIPreferences,
    patterns: BehaviorPattern | null
  ): AIInsight[] {
    // Filter out insights that user consistently dismisses
    let filtered = insights;

    if (patterns) {
      filtered = insights.filter((insight) => {
        // Check if user has dismissed this type of insight before
        const insightType = insight.type;
        return BehaviorTrackingService.shouldShowSuggestion(
          preferences.userId,
          `insight-${insightType}`
        );
      });
    }

    // Sort by priority and user preferences
    return filtered.sort((a, b) => {
      const priorityOrder = { high: 3, medium: 2, low: 1 };
      return (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0);
    });
  }

  /**
   * Personalize quick actions based on usage patterns
   */
  private static personalizeActions(
    actions: QuickAction[],
    preferences: AIPreferences,
    patterns: BehaviorPattern | null
  ): QuickAction[] {
    if (!patterns) {
      return actions;
    }

    // Sort actions by frequency of use
    return actions.sort((a, b) => {
      const aPattern = patterns.actionPatterns[a.action];
      const bPattern = patterns.actionPatterns[b.action];

      const aCount = aPattern?.totalClicks || 0;
      const bCount = bPattern?.totalClicks || 0;

      return bCount - aCount;
    });
  }

  /**
   * Generate adaptive suggestions based on context and patterns
   */
  private static generateAdaptiveSuggestions(
    context: AdaptiveSuggestionContext,
    preferences: AIPreferences,
    patterns: BehaviorPattern | null
  ): string[] {
    const suggestions: string[] = [];
    const { feature, timeOfDay, activityData } = context;

    // Add pattern-based suggestions
    if (patterns) {
      const personalSuggestions = BehaviorTrackingService.getPersonalizedSuggestions(
        context.userId,
        feature
      );
      suggestions.push(...personalSuggestions);
    }

    // Add time-based suggestions
    if (timeOfDay === "morning") {
      suggestions.push("What are my priorities for today?");
      suggestions.push("Show me my morning schedule");
    } else if (timeOfDay === "afternoon") {
      suggestions.push("How's my day going so far?");
      suggestions.push("What should I focus on this afternoon?");
    } else if (timeOfDay === "evening") {
      suggestions.push("Summarize my day");
      suggestions.push("What do I need to prepare for tomorrow?");
    }

    // Add feature-specific suggestions based on preferences
    switch (feature) {
      case "ai-day-planner":
        if (preferences.priorities.focusTime) {
          suggestions.push("When's my best focus time today?");
        }
        if (activityData.stats.urgentTasks > 0) {
          suggestions.push("Help me prioritize my urgent tasks");
        }
        break;

      case "ai-meeting-assistant":
        if (activityData.stats.todaysMeetings > 0) {
          suggestions.push("Brief me on my next meeting");
          suggestions.push("Find gaps in my meeting schedule");
        }
        break;

      case "ai-email-concierge":
        if (preferences.priorities.emailPriority.includes("urgent")) {
          suggestions.push("Show me emails that need immediate response");
        }
        suggestions.push("Help me draft a response to my latest email");
        break;

      case "ai-task-commander":
        suggestions.push("What tasks should I do first?");
        if (activityData.tasks && activityData.tasks.length > 10) {
          suggestions.push("Help me organize my task list");
        }
        break;

      case "ai-calendar-brain":
        suggestions.push("Find me time for a 30-minute break");
        suggestions.push("When am I free for meetings this week?");
        break;

      case "ai-knowledge-navigator":
        suggestions.push("What documents am I working on?");
        suggestions.push("Find related documents for my current project");
        break;
    }

    // Limit to top suggestions based on frequency setting
    const frequency = UserPreferencesService.getSuggestionFrequency(preferences);
    const limit = Math.max(3, Math.floor(suggestions.length * frequency));

    return suggestions.slice(0, limit);
  }

  /**
   * Learn from user interaction
   */
  static learnFromInteraction(
    userId: string,
    interactionType: "accepted" | "dismissed",
    suggestionType: string,
    context?: Record<string, any>
  ): void {
    // Track the interaction
    BehaviorTrackingService.trackEvent({
      userId,
      type:
        interactionType === "accepted"
          ? "suggestion_accepted"
          : "suggestion_dismissed",
      data: {
        suggestionType,
        ...context,
      },
    });

    // Update preferences if this suggests a pattern
    const patterns = BehaviorTrackingService.getPatterns(userId);
    if (patterns) {
      // If user consistently accepts a type, increase proactiveness
      if (
        interactionType === "accepted" &&
        patterns.suggestionPatterns.acceptanceRate > 0.7
      ) {
        const preferences = UserPreferencesService.getPreferences(userId);
        if (preferences.aiBehavior.proactiveness === "low") {
          preferences.aiBehavior.proactiveness = "medium";
          UserPreferencesService.savePreferences(preferences);
        }
      }

      // If user consistently dismisses, decrease proactiveness
      if (
        interactionType === "dismissed" &&
        patterns.suggestionPatterns.acceptanceRate < 0.3
      ) {
        const preferences = UserPreferencesService.getPreferences(userId);
        if (preferences.aiBehavior.proactiveness === "high") {
          preferences.aiBehavior.proactiveness = "medium";
          UserPreferencesService.savePreferences(preferences);
        }
      }
    }
  }

  /**
   * Get recommended features for user
   */
  static getRecommendedFeatures(userId: string): AIFeatureType[] {
    const patterns = BehaviorTrackingService.getPatterns(userId);

    if (!patterns) {
      // New user: recommend all features
      return [
        "ai-day-planner",
        "ai-meeting-assistant",
        "ai-calendar-brain",
        "ai-email-concierge",
        "ai-task-commander",
        "ai-knowledge-navigator",
      ];
    }

    // Return features sorted by usage
    return patterns.learnedPreferences.preferredFeatures as AIFeatureType[];
  }

  /**
   * Get optimal notification time for user
   */
  static getOptimalNotificationTime(userId: string): {
    hour: number;
    confidence: number;
  } {
    const patterns = BehaviorTrackingService.getPatterns(userId);
    const preferences = UserPreferencesService.getPreferences(userId);

    if (!patterns || patterns.timePatterns.mostActiveHours.length === 0) {
      // Default to start of working hours
      const [hour] = preferences.workSchedule.workingHours.start.split(":");
      return { hour: parseInt(hour), confidence: 0.3 };
    }

    // Return most active hour
    const optimalHour = patterns.timePatterns.mostActiveHours[0];
    const confidence = patterns.timePatterns.mostActiveHours.length / 10; // 0-1 scale

    return { hour: optimalHour, confidence };
  }

  /**
   * Predict user's next action
   */
  static predictNextAction(userId: string, currentFeature: AIFeatureType): {
    action: string;
    confidence: number;
  } | null {
    const patterns = BehaviorTrackingService.getPatterns(userId);

    if (!patterns) {
      return null;
    }

    // Find most frequently used action in this feature
    const featureActions = Object.entries(patterns.actionPatterns)
      .filter(([action]) => action.startsWith(currentFeature))
      .sort((a, b) => b[1].totalClicks - a[1].totalClicks);

    if (featureActions.length === 0) {
      return null;
    }

    const [action, data] = featureActions[0];
    const totalClicks = Object.values(patterns.actionPatterns).reduce(
      (sum, p) => sum + p.totalClicks,
      0
    );

    return {
      action,
      confidence: data.totalClicks / totalClicks,
    };
  }
}
