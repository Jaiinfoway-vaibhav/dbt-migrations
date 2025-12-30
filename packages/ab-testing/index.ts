/**
 * A/B Testing Framework for Intellibooks Studio
 *
 * A lightweight, self-hosted A/B testing solution that doesn't require external services.
 * Supports feature flags, experiments, and analytics tracking.
 */

export interface Experiment {
  id: string;
  name: string;
  description?: string;
  variants: Variant[];
  allocation: number[]; // Percentage allocation for each variant (must sum to 100)
  status: "draft" | "running" | "paused" | "completed";
  startDate?: Date;
  endDate?: Date;
  targetingRules?: TargetingRule[];
}

export interface Variant {
  id: string;
  name: string;
  description?: string;
  config?: Record<string, unknown>;
}

export interface TargetingRule {
  field: string;
  operator: "equals" | "contains" | "startsWith" | "endsWith" | "in" | "notIn";
  value: string | string[];
}

export interface UserContext {
  userId: string;
  email?: string;
  attributes?: Record<string, string | number | boolean>;
}

export interface ExperimentResult {
  experimentId: string;
  variantId: string;
  variant: Variant;
}

// Simple hash function for consistent variant assignment
function hashCode(str: string): number {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = (hash << 5) - hash + char;
    hash = hash & hash; // Convert to 32bit integer
  }
  return Math.abs(hash);
}

/**
 * A/B Testing Client
 */
export class ABTestingClient {
  private experiments: Map<string, Experiment> = new Map();
  private overrides: Map<string, string> = new Map(); // experimentId -> variantId

  constructor(experiments: Experiment[] = []) {
    experiments.forEach((exp) => this.registerExperiment(exp));
  }

  /**
   * Register an experiment
   */
  registerExperiment(experiment: Experiment): void {
    // Validate allocation sums to 100
    const total = experiment.allocation.reduce((sum, val) => sum + val, 0);
    if (total !== 100) {
      throw new Error(`Experiment ${experiment.id}: allocation must sum to 100 (got ${total})`);
    }

    // Validate variant count matches allocation
    if (experiment.variants.length !== experiment.allocation.length) {
      throw new Error(
        `Experiment ${experiment.id}: variants count must match allocation count`
      );
    }

    this.experiments.set(experiment.id, experiment);
  }

  /**
   * Get all registered experiments
   */
  getExperiments(): Experiment[] {
    return Array.from(this.experiments.values());
  }

  /**
   * Get a specific experiment
   */
  getExperiment(experimentId: string): Experiment | undefined {
    return this.experiments.get(experimentId);
  }

  /**
   * Set a variant override for testing
   */
  setOverride(experimentId: string, variantId: string): void {
    this.overrides.set(experimentId, variantId);
  }

  /**
   * Clear an override
   */
  clearOverride(experimentId: string): void {
    this.overrides.delete(experimentId);
  }

  /**
   * Clear all overrides
   */
  clearAllOverrides(): void {
    this.overrides.clear();
  }

  /**
   * Check if user matches targeting rules
   */
  private matchesTargeting(user: UserContext, rules?: TargetingRule[]): boolean {
    if (!rules || rules.length === 0) return true;

    return rules.every((rule) => {
      const fieldValue = user.attributes?.[rule.field];
      if (fieldValue === undefined) return false;

      const strValue = String(fieldValue);

      switch (rule.operator) {
        case "equals":
          return strValue === rule.value;
        case "contains":
          return strValue.includes(rule.value as string);
        case "startsWith":
          return strValue.startsWith(rule.value as string);
        case "endsWith":
          return strValue.endsWith(rule.value as string);
        case "in":
          return (rule.value as string[]).includes(strValue);
        case "notIn":
          return !(rule.value as string[]).includes(strValue);
        default:
          return false;
      }
    });
  }

  /**
   * Get variant assignment for a user
   */
  getVariant(experimentId: string, user: UserContext): ExperimentResult | null {
    const experiment = this.experiments.get(experimentId);
    if (!experiment) {
      console.warn(`Experiment ${experimentId} not found`);
      return null;
    }

    // Check if experiment is running
    if (experiment.status !== "running") {
      return null;
    }

    // Check date constraints
    const now = new Date();
    if (experiment.startDate && now < experiment.startDate) {
      return null;
    }
    if (experiment.endDate && now > experiment.endDate) {
      return null;
    }

    // Check targeting rules
    if (!this.matchesTargeting(user, experiment.targetingRules)) {
      return null;
    }

    // Check for override
    const override = this.overrides.get(experimentId);
    if (override) {
      const variant = experiment.variants.find((v) => v.id === override);
      if (variant) {
        return {
          experimentId,
          variantId: variant.id,
          variant,
        };
      }
    }

    // Deterministic variant assignment based on user ID + experiment ID
    const hashInput = `${user.userId}-${experimentId}`;
    const hash = hashCode(hashInput);
    const bucket = hash % 100;

    // Find which variant the bucket falls into
    let cumulative = 0;
    for (let i = 0; i < experiment.variants.length; i++) {
      cumulative += experiment.allocation[i];
      if (bucket < cumulative) {
        return {
          experimentId,
          variantId: experiment.variants[i].id,
          variant: experiment.variants[i],
        };
      }
    }

    // Fallback to first variant (shouldn't happen if allocation is valid)
    return {
      experimentId,
      variantId: experiment.variants[0].id,
      variant: experiment.variants[0],
    };
  }

  /**
   * Check if a feature flag is enabled for a user
   */
  isFeatureEnabled(featureId: string, user: UserContext): boolean {
    const result = this.getVariant(featureId, user);
    if (!result) return false;

    // Convention: variant with id "enabled" or "on" means feature is enabled
    return result.variantId === "enabled" || result.variantId === "on";
  }

  /**
   * Get feature flag config value
   */
  getFeatureConfig<T>(
    featureId: string,
    user: UserContext,
    defaultValue: T
  ): T {
    const result = this.getVariant(featureId, user);
    if (!result || !result.variant.config) {
      return defaultValue;
    }
    return result.variant.config as T;
  }
}

/**
 * React hook for A/B testing (client-side)
 */
export function createUseExperiment(client: ABTestingClient) {
  return function useExperiment(experimentId: string, userId: string) {
    return client.getVariant(experimentId, { userId });
  };
}

/**
 * React hook for feature flags (client-side)
 */
export function createUseFeatureFlag(client: ABTestingClient) {
  return function useFeatureFlag(featureId: string, userId: string): boolean {
    return client.isFeatureEnabled(featureId, { userId });
  };
}

// Default export
export default ABTestingClient;
