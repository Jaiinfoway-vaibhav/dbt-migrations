/**
 * Behavior Tracking System
 *
 * Tracks user interactions with AI features to improve suggestions
 */

export interface UserBehaviorEvent {
  id: string;
  userId: string;
  type:
    | "feature_opened"
    | "action_clicked"
    | "suggestion_accepted"
    | "suggestion_dismissed"
    | "chat_message_sent"
    | "preference_changed";
  feature?: string;
  action?: string;
  data?: Record<string, any>;
  timestamp: number;
}

export interface BehaviorPattern {
  userId: string;

  // Feature usage patterns
  featureUsage: {
    [feature: string]: {
      totalOpens: number;
      lastOpened: number;
      averageSessionDuration: number;
      preferredTimeOfDay: string[]; // ["morning", "afternoon"]
    };
  };

  // Action patterns
  actionPatterns: {
    [action: string]: {
      totalClicks: number;
      successRate: number;
      lastUsed: number;
    };
  };

  // Suggestion patterns
  suggestionPatterns: {
    acceptedTypes: string[];
    dismissedTypes: string[];
    acceptanceRate: number;
  };

  // Time patterns
  timePatterns: {
    mostActiveHours: number[]; // [9, 10, 14, 15]
    mostActiveDays: number[]; // [1,2,3,4,5] = Mon-Fri
    averageSessionDuration: number;
  };

  // Preferences learned from behavior
  learnedPreferences: {
    preferredFeatures: string[];
    frequentActions: string[];
    taskCategories: string[];
    emailPriorities: string[];
  };

  // Last analysis
  lastAnalyzed: number;
  updatedAt: number;
}

/**
 * Behavior Tracking Service
 */
export class BehaviorTrackingService {
  private static readonly STORAGE_KEY = "ai-behavior";
  private static readonly MAX_EVENTS = 1000; // Keep last 1000 events

  /**
   * Track a user behavior event
   */
  static trackEvent(event: Omit<UserBehaviorEvent, "id" | "timestamp">): void {
    try {
      const fullEvent: UserBehaviorEvent = {
        ...event,
        id: `event-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
        timestamp: Date.now(),
      };

      // Get existing events
      const events = this.getEvents(event.userId);

      // Add new event
      events.push(fullEvent);

      // Keep only recent events
      const recentEvents = events.slice(-this.MAX_EVENTS);

      // Save to localStorage
      localStorage.setItem(
        `${this.STORAGE_KEY}-events-${event.userId}`,
        JSON.stringify(recentEvents)
      );

      console.log("[BehaviorTracking] Event tracked:", fullEvent.type, fullEvent.feature);

      // Trigger pattern analysis if needed
      if (recentEvents.length % 10 === 0) {
        // Analyze every 10 events
        this.analyzePatterns(event.userId);
      }
    } catch (error) {
      console.error("[BehaviorTracking] Failed to track event:", error);
    }
  }

  /**
   * Get all events for a user
   */
  static getEvents(userId: string): UserBehaviorEvent[] {
    try {
      const stored = localStorage.getItem(`${this.STORAGE_KEY}-events-${userId}`);
      return stored ? JSON.parse(stored) : [];
    } catch (error) {
      console.error("[BehaviorTracking] Failed to get events:", error);
      return [];
    }
  }

  /**
   * Get behavior patterns for a user
   */
  static getPatterns(userId: string): BehaviorPattern | null {
    try {
      const stored = localStorage.getItem(`${this.STORAGE_KEY}-patterns-${userId}`);
      return stored ? JSON.parse(stored) : null;
    } catch (error) {
      console.error("[BehaviorTracking] Failed to get patterns:", error);
      return null;
    }
  }

  /**
   * Analyze user behavior and extract patterns
   */
  static analyzePatterns(userId: string): BehaviorPattern {
    console.log("[BehaviorTracking] Analyzing patterns for user:", userId);

    const events = this.getEvents(userId);

    const patterns: BehaviorPattern = {
      userId,
      featureUsage: {},
      actionPatterns: {},
      suggestionPatterns: {
        acceptedTypes: [],
        dismissedTypes: [],
        acceptanceRate: 0,
      },
      timePatterns: {
        mostActiveHours: [],
        mostActiveDays: [],
        averageSessionDuration: 0,
      },
      learnedPreferences: {
        preferredFeatures: [],
        frequentActions: [],
        taskCategories: [],
        emailPriorities: [],
      },
      lastAnalyzed: Date.now(),
      updatedAt: Date.now(),
    };

    // Analyze feature usage
    const featureOpens: Record<string, number[]> = {};
    events
      .filter((e) => e.type === "feature_opened" && e.feature)
      .forEach((e) => {
        if (!featureOpens[e.feature!]) {
          featureOpens[e.feature!] = [];
        }
        featureOpens[e.feature!].push(e.timestamp);
      });

    Object.entries(featureOpens).forEach(([feature, timestamps]) => {
      const times = timestamps.map((ts) => new Date(ts));
      const hours = times.map((t) => t.getHours());

      patterns.featureUsage[feature] = {
        totalOpens: timestamps.length,
        lastOpened: Math.max(...timestamps),
        averageSessionDuration: 0, // TODO: Calculate from session data
        preferredTimeOfDay: this.categorizeTimeOfDay(hours),
      };
    });

    // Analyze action patterns
    const actionClicks: Record<string, { total: number; lastUsed: number }> = {};
    events
      .filter((e) => e.type === "action_clicked" && e.action)
      .forEach((e) => {
        if (!actionClicks[e.action!]) {
          actionClicks[e.action!] = { total: 0, lastUsed: 0 };
        }
        actionClicks[e.action!].total++;
        actionClicks[e.action!].lastUsed = Math.max(
          actionClicks[e.action!].lastUsed,
          e.timestamp
        );
      });

    Object.entries(actionClicks).forEach(([action, data]) => {
      patterns.actionPatterns[action] = {
        totalClicks: data.total,
        successRate: 1.0, // TODO: Track success/failure
        lastUsed: data.lastUsed,
      };
    });

    // Analyze suggestion patterns
    const acceptedSuggestions = events.filter(
      (e) => e.type === "suggestion_accepted"
    );
    const dismissedSuggestions = events.filter(
      (e) => e.type === "suggestion_dismissed"
    );

    patterns.suggestionPatterns.acceptedTypes = [
      ...new Set(
        acceptedSuggestions.map((e) => e.data?.suggestionType).filter(Boolean)
      ),
    ];
    patterns.suggestionPatterns.dismissedTypes = [
      ...new Set(
        dismissedSuggestions.map((e) => e.data?.suggestionType).filter(Boolean)
      ),
    ];

    const totalSuggestions =
      acceptedSuggestions.length + dismissedSuggestions.length;
    patterns.suggestionPatterns.acceptanceRate =
      totalSuggestions > 0 ? acceptedSuggestions.length / totalSuggestions : 0;

    // Analyze time patterns
    const eventTimes = events.map((e) => new Date(e.timestamp));
    const hours = eventTimes.map((t) => t.getHours());
    const days = eventTimes.map((t) => t.getDay());

    patterns.timePatterns.mostActiveHours = this.getMostFrequent(hours, 3);
    patterns.timePatterns.mostActiveDays = this.getMostFrequent(days, 3);

    // Learn preferences from behavior
    patterns.learnedPreferences.preferredFeatures = Object.entries(
      patterns.featureUsage
    )
      .sort((a, b) => b[1].totalOpens - a[1].totalOpens)
      .slice(0, 3)
      .map(([feature]) => feature);

    patterns.learnedPreferences.frequentActions = Object.entries(
      patterns.actionPatterns
    )
      .sort((a, b) => b[1].totalClicks - a[1].totalClicks)
      .slice(0, 5)
      .map(([action]) => action);

    // Save patterns
    try {
      localStorage.setItem(
        `${this.STORAGE_KEY}-patterns-${userId}`,
        JSON.stringify(patterns)
      );
      console.log("[BehaviorTracking] Patterns analyzed and saved");
    } catch (error) {
      console.error("[BehaviorTracking] Failed to save patterns:", error);
    }

    return patterns;
  }

  /**
   * Get personalized suggestions based on behavior patterns
   */
  static getPersonalizedSuggestions(
    userId: string,
    feature: string
  ): string[] {
    const patterns = this.getPatterns(userId);

    if (!patterns) {
      return []; // No patterns yet, use defaults
    }

    const suggestions: string[] = [];

    // Suggest based on frequently used actions
    if (patterns.learnedPreferences.frequentActions.length > 0) {
      suggestions.push(
        `Based on your usage, try: ${patterns.learnedPreferences.frequentActions[0]}`
      );
    }

    // Suggest based on time of day
    const currentHour = new Date().getHours();
    if (patterns.timePatterns.mostActiveHours.includes(currentHour)) {
      suggestions.push("You're usually most productive at this time!");
    }

    // Suggest based on feature usage
    const featureData = patterns.featureUsage[feature];
    if (featureData && featureData.totalOpens > 5) {
      suggestions.push(`You've used ${feature} ${featureData.totalOpens} times`);
    }

    return suggestions;
  }

  /**
   * Should we show this suggestion based on past behavior?
   */
  static shouldShowSuggestion(
    userId: string,
    suggestionType: string
  ): boolean {
    const patterns = this.getPatterns(userId);

    if (!patterns) {
      return true; // No patterns yet, show everything
    }

    // Don't show if user consistently dismisses this type
    if (patterns.suggestionPatterns.dismissedTypes.includes(suggestionType)) {
      const dismissCount = this.getEvents(userId).filter(
        (e) =>
          e.type === "suggestion_dismissed" &&
          e.data?.suggestionType === suggestionType
      ).length;

      // If dismissed 3+ times, stop showing
      if (dismissCount >= 3) {
        return false;
      }
    }

    // Show if user has accepted this type before
    if (patterns.suggestionPatterns.acceptedTypes.includes(suggestionType)) {
      return true;
    }

    // Default: show new suggestion types
    return true;
  }

  // ========== Helper Methods ==========

  private static categorizeTimeOfDay(hours: number[]): string[] {
    const counts = {
      morning: 0, // 6-12
      afternoon: 0, // 12-17
      evening: 0, // 17-22
      night: 0, // 22-6
    };

    hours.forEach((hour) => {
      if (hour >= 6 && hour < 12) counts.morning++;
      else if (hour >= 12 && hour < 17) counts.afternoon++;
      else if (hour >= 17 && hour < 22) counts.evening++;
      else counts.night++;
    });

    return Object.entries(counts)
      .filter(([_, count]) => count > 0)
      .sort((a, b) => b[1] - a[1])
      .map(([period]) => period);
  }

  private static getMostFrequent(arr: number[], limit: number): number[] {
    const counts: Record<number, number> = {};

    arr.forEach((item) => {
      counts[item] = (counts[item] || 0) + 1;
    });

    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, limit)
      .map(([item]) => parseInt(item));
  }

  /**
   * Clear all tracking data for a user
   */
  static clearData(userId: string): void {
    try {
      localStorage.removeItem(`${this.STORAGE_KEY}-events-${userId}`);
      localStorage.removeItem(`${this.STORAGE_KEY}-patterns-${userId}`);
      console.log("[BehaviorTracking] Cleared data for user:", userId);
    } catch (error) {
      console.error("[BehaviorTracking] Failed to clear data:", error);
    }
  }
}
