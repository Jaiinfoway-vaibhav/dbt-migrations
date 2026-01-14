/**
 * AI Orchestrator Hook
 *
 * React hook wrapper for AI Orchestrator service
 */

import { useState, useEffect, useMemo } from "react";
import { AIOrchestrator } from "./orchestrator";
import { useActivityData } from "./useActivityData";
import type { AIFeatureType, AIPrompt, OrchestratorResponse } from "./types";

interface UseAIOrchestratorOptions {
  userId?: string;
  feature: AIFeatureType;
  enabled?: boolean;
  refreshInterval?: number; // Auto-refresh interval in milliseconds (0 = disabled)
}

interface UseAIOrchestratorReturn {
  prompt: AIPrompt | null;
  isLoading: boolean;
  isError: boolean;
  error: Error | null;
  refetch: () => Promise<void>;
}

/**
 * Hook to generate AI prompts using the orchestrator
 */
export function useAIOrchestrator(
  options: UseAIOrchestratorOptions
): UseAIOrchestratorReturn {
  const { userId, feature, enabled = true, refreshInterval = 0 } = options;
  const [prompt, setPrompt] = useState<AIPrompt | null>(null);
  const [orchestratorError, setOrchestratorError] = useState<Error | null>(null);

  // Fetch activity data (with auto-refresh if interval is set)
  const {
    data: activityData,
    isLoading: dataLoading,
    isError: dataError,
    error: dataErrorObj,
    refetch,
  } = useActivityData({
    userId,
    enabled: enabled && !!userId,
    refetchInterval: refreshInterval > 0 ? refreshInterval : undefined,
  });

  // Generate prompt when data is available
  useEffect(() => {
    if (!enabled || !activityData) {
      setPrompt(null);
      return;
    }

    try {
      const generatedPrompt = AIOrchestrator.generateFeaturePrompt(
        feature,
        activityData
      );
      setPrompt(generatedPrompt);
      setOrchestratorError(null);
    } catch (error) {
      console.error("[useAIOrchestrator] Failed to generate prompt:", error);
      setOrchestratorError(
        error instanceof Error ? error : new Error("Failed to generate prompt")
      );
      setPrompt(null);
    }
  }, [activityData, feature, enabled]);

  const isLoading = dataLoading;
  const isError = dataError || !!orchestratorError;
  const error = orchestratorError || dataErrorObj;

  return {
    prompt,
    isLoading,
    isError,
    error,
    refetch,
  };
}

/**
 * Hook to generate AI prompt on-demand (without caching)
 */
export function useGenerateAIPrompt() {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const generatePrompt = async (
    feature: AIFeatureType,
    userId: string
  ): Promise<OrchestratorResponse> => {
    setIsLoading(true);
    setError(null);

    try {
      // Fetch activity data
      const response = await fetch(
        `/api/briefing?user_id=${encodeURIComponent(userId)}`
      );

      if (!response.ok) {
        throw new Error("Failed to fetch activity data");
      }

      const rawData = await response.json();

      // Transform data (simplified - you may want to import transform logic)
      const activityData = {
        emails: rawData.emails || [],
        tasks: rawData.tasks || [],
        meetings: rawData.meetings || [],
        messages: rawData.messages || [],
        documents: rawData.documents || [],
        stats: {
          unreadEmails: 0,
          urgentEmails: 0,
          totalTasks: 0,
          urgentTasks: 0,
          upcomingMeetings: 0,
          todaysMeetings: 0,
          unreadMessages: 0,
          recentDocuments: 0,
        },
        timestamp: Date.now(),
      };

      // Generate prompt
      const prompt = AIOrchestrator.generateFeaturePrompt(feature, activityData);

      setIsLoading(false);

      return {
        success: true,
        prompt,
        activityData,
        timestamp: Date.now(),
      };
    } catch (err) {
      const error =
        err instanceof Error ? err : new Error("Failed to generate prompt");
      setError(error);
      setIsLoading(false);

      return {
        success: false,
        error: error.message,
        timestamp: Date.now(),
      };
    }
  };

  return {
    generatePrompt,
    isLoading,
    error,
  };
}

/**
 * Hook to prefetch AI prompts for multiple features
 */
export function usePrefetchAIPrompts(userId?: string, features?: AIFeatureType[]) {
  const [isPrefetching, setIsPrefetching] = useState(false);

  const prefetch = async () => {
    if (!userId || !features || features.length === 0) {
      return;
    }

    setIsPrefetching(true);

    try {
      // Prefetch activity data once
      const response = await fetch(
        `/api/briefing?user_id=${encodeURIComponent(userId)}`
      );

      if (!response.ok) {
        throw new Error("Failed to prefetch activity data");
      }

      // Data will be cached by React Query
      console.log("[usePrefetchAIPrompts] Successfully prefetched activity data");
    } catch (error) {
      console.error("[usePrefetchAIPrompts] Prefetch failed:", error);
    } finally {
      setIsPrefetching(false);
    }
  };

  return {
    prefetch,
    isPrefetching,
  };
}
