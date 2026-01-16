/**
 * User Preferences Storage
 *
 * Manages user preferences for AI features and personalization
 */

export interface AIPreferences {
  userId: string;

  // Feature preferences
  enabledFeatures: {
    dayPlanner: boolean;
    meetingAssistant: boolean;
    calendarBrain: boolean;
    emailConcierge: boolean;
    taskCommander: boolean;
    knowledgeNavigator: boolean;
  };

  // Notification preferences
  notifications: {
    proactiveEnabled: boolean;
    urgentOnly: boolean;
    quietHours: {
      enabled: boolean;
      start: string; // "22:00"
      end: string; // "08:00"
    };
    channels: {
      inApp: boolean;
      email: boolean;
      push: boolean;
    };
  };

  // Work preferences
  workSchedule: {
    workingHours: {
      start: string; // "09:00"
      end: string; // "17:00"
    };
    workingDays: number[]; // [1,2,3,4,5] = Mon-Fri
    timezone: string;
    lunchBreak: {
      enabled: boolean;
      start: string;
      duration: number; // minutes
    };
  };

  // AI behavior preferences
  aiBehavior: {
    responseStyle: "formal" | "casual" | "balanced";
    detailLevel: "brief" | "moderate" | "detailed";
    proactiveness: "low" | "medium" | "high";
    suggestionFrequency: "rarely" | "sometimes" | "often";
  };

  // Priority preferences
  priorities: {
    taskPriority: ("urgent" | "important" | "routine")[];
    emailPriority: ("urgent" | "important" | "routine")[];
    focusTime: boolean; // Should AI protect focus time?
    meetingPreference: "mornings" | "afternoons" | "no-preference";
  };

  // Learning preferences
  learning: {
    trackBehavior: boolean;
    adaptSuggestions: boolean;
    rememberChoices: boolean;
  };

  // Updated timestamp
  updatedAt: number;
  createdAt: number;
}

// Default preferences
export const DEFAULT_PREFERENCES: Omit<AIPreferences, "userId" | "createdAt" | "updatedAt"> = {
  enabledFeatures: {
    dayPlanner: true,
    meetingAssistant: true,
    calendarBrain: true,
    emailConcierge: true,
    taskCommander: true,
    knowledgeNavigator: true,
  },
  notifications: {
    proactiveEnabled: true,
    urgentOnly: false,
    quietHours: {
      enabled: true,
      start: "22:00",
      end: "08:00",
    },
    channels: {
      inApp: true,
      email: false,
      push: false,
    },
  },
  workSchedule: {
    workingHours: {
      start: "09:00",
      end: "17:00",
    },
    workingDays: [1, 2, 3, 4, 5], // Mon-Fri
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    lunchBreak: {
      enabled: true,
      start: "12:00",
      duration: 60,
    },
  },
  aiBehavior: {
    responseStyle: "balanced",
    detailLevel: "moderate",
    proactiveness: "medium",
    suggestionFrequency: "sometimes",
  },
  priorities: {
    taskPriority: ["urgent", "important", "routine"],
    emailPriority: ["urgent", "important", "routine"],
    focusTime: true,
    meetingPreference: "no-preference",
  },
  learning: {
    trackBehavior: true,
    adaptSuggestions: true,
    rememberChoices: true,
  },
};

/**
 * User Preferences Service
 */
export class UserPreferencesService {
  private static readonly STORAGE_KEY = "ai-preferences";

  /**
   * Get user preferences (from localStorage)
   */
  static getPreferences(userId: string): AIPreferences {
    try {
      const stored = localStorage.getItem(`${this.STORAGE_KEY}-${userId}`);

      if (stored) {
        const parsed = JSON.parse(stored);
        return {
          ...DEFAULT_PREFERENCES,
          ...parsed,
          userId,
        };
      }

      // Return defaults if not found
      return {
        ...DEFAULT_PREFERENCES,
        userId,
        createdAt: Date.now(),
        updatedAt: Date.now(),
      };
    } catch (error) {
      console.error("[UserPreferences] Failed to get preferences:", error);
      return {
        ...DEFAULT_PREFERENCES,
        userId,
        createdAt: Date.now(),
        updatedAt: Date.now(),
      };
    }
  }

  /**
   * Save user preferences
   */
  static savePreferences(preferences: AIPreferences): void {
    try {
      const toSave = {
        ...preferences,
        updatedAt: Date.now(),
      };

      localStorage.setItem(
        `${this.STORAGE_KEY}-${preferences.userId}`,
        JSON.stringify(toSave)
      );

      console.log("[UserPreferences] Saved preferences for user:", preferences.userId);
    } catch (error) {
      console.error("[UserPreferences] Failed to save preferences:", error);
    }
  }

  /**
   * Update specific preference field
   */
  static updatePreference<K extends keyof AIPreferences>(
    userId: string,
    key: K,
    value: AIPreferences[K]
  ): void {
    const preferences = this.getPreferences(userId);
    preferences[key] = value;
    this.savePreferences(preferences);
  }

  /**
   * Check if user is in quiet hours
   */
  static isInQuietHours(preferences: AIPreferences): boolean {
    if (!preferences.notifications.quietHours.enabled) {
      return false;
    }

    const now = new Date();
    const currentTime = `${now.getHours().toString().padStart(2, "0")}:${now.getMinutes().toString().padStart(2, "0")}`;

    const { start, end } = preferences.notifications.quietHours;

    // Handle overnight quiet hours (e.g., 22:00 - 08:00)
    if (start > end) {
      return currentTime >= start || currentTime < end;
    }

    // Handle same-day quiet hours (e.g., 12:00 - 13:00)
    return currentTime >= start && currentTime < end;
  }

  /**
   * Check if current time is within working hours
   */
  static isWorkingHours(preferences: AIPreferences): boolean {
    const now = new Date();
    const currentDay = now.getDay();
    const currentTime = `${now.getHours().toString().padStart(2, "0")}:${now.getMinutes().toString().padStart(2, "0")}`;

    // Check if it's a working day
    if (!preferences.workSchedule.workingDays.includes(currentDay)) {
      return false;
    }

    // Check if it's within working hours
    const { start, end } = preferences.workSchedule.workingHours;
    return currentTime >= start && currentTime < end;
  }

  /**
   * Check if user should receive notification
   */
  static shouldNotify(
    preferences: AIPreferences,
    priority: "high" | "medium" | "low"
  ): boolean {
    // Don't notify if proactive notifications are disabled
    if (!preferences.notifications.proactiveEnabled) {
      return false;
    }

    // Don't notify during quiet hours (unless high priority)
    if (this.isInQuietHours(preferences) && priority !== "high") {
      return false;
    }

    // If urgent only, only notify for high priority
    if (preferences.notifications.urgentOnly && priority !== "high") {
      return false;
    }

    return true;
  }

  /**
   * Get suggestion frequency multiplier
   */
  static getSuggestionFrequency(preferences: AIPreferences): number {
    switch (preferences.aiBehavior.suggestionFrequency) {
      case "rarely":
        return 0.5; // Half as many suggestions
      case "often":
        return 1.5; // 50% more suggestions
      default:
        return 1.0; // Normal frequency
    }
  }

  /**
   * Get proactiveness check interval
   */
  static getProactiveInterval(preferences: AIPreferences): number {
    switch (preferences.aiBehavior.proactiveness) {
      case "low":
        return 15 * 60 * 1000; // 15 minutes
      case "high":
        return 3 * 60 * 1000; // 3 minutes
      default:
        return 5 * 60 * 1000; // 5 minutes (default)
    }
  }

  /**
   * Sync preferences to backend (TODO: implement API)
   */
  static async syncToBackend(preferences: AIPreferences): Promise<void> {
    try {
      // TODO: Implement API call to save preferences to database
      console.log("[UserPreferences] Syncing to backend:", preferences.userId);

      // const response = await fetch("/api/user-preferences", {
      //   method: "POST",
      //   headers: { "Content-Type": "application/json" },
      //   body: JSON.stringify(preferences),
      // });

      // if (!response.ok) {
      //   throw new Error("Failed to sync preferences");
      // }
    } catch (error) {
      console.error("[UserPreferences] Failed to sync to backend:", error);
      throw error;
    }
  }

  /**
   * Load preferences from backend (TODO: implement API)
   */
  static async loadFromBackend(userId: string): Promise<AIPreferences> {
    try {
      // TODO: Implement API call to load preferences from database
      console.log("[UserPreferences] Loading from backend:", userId);

      // const response = await fetch(`/api/user-preferences?userId=${userId}`);
      // if (!response.ok) {
      //   throw new Error("Failed to load preferences");
      // }
      // return await response.json();

      // Fallback to localStorage for now
      return this.getPreferences(userId);
    } catch (error) {
      console.error("[UserPreferences] Failed to load from backend:", error);
      return this.getPreferences(userId);
    }
  }
}
