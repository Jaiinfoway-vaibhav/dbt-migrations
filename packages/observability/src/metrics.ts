/**
 * Custom Metrics Module
 *
 * Provides simple in-memory metrics collection.
 * For production, consider integrating with Prometheus, DataDog, etc.
 */

export interface MetricValue {
  value: number;
  timestamp: number;
  labels: Record<string, string>;
}

export interface MetricDefinition {
  name: string;
  help: string;
  type: 'counter' | 'gauge' | 'histogram';
  labelNames?: string[];
}

class MetricsRegistry {
  private counters: Map<string, Map<string, number>> = new Map();
  private gauges: Map<string, Map<string, number>> = new Map();
  private histograms: Map<string, Map<string, number[]>> = new Map();
  private definitions: Map<string, MetricDefinition> = new Map();

  private labelsToKey(labels: Record<string, string>): string {
    return Object.entries(labels)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([k, v]) => `${k}="${v}"`)
      .join(',');
  }

  /**
   * Register a new metric
   */
  register(definition: MetricDefinition): void {
    this.definitions.set(definition.name, definition);

    switch (definition.type) {
      case 'counter':
        this.counters.set(definition.name, new Map());
        break;
      case 'gauge':
        this.gauges.set(definition.name, new Map());
        break;
      case 'histogram':
        this.histograms.set(definition.name, new Map());
        break;
    }
  }

  /**
   * Increment a counter
   */
  incCounter(name: string, labels: Record<string, string> = {}, value = 1): void {
    const counter = this.counters.get(name);
    if (!counter) {
      throw new Error(`Counter ${name} not registered`);
    }

    const key = this.labelsToKey(labels);
    counter.set(key, (counter.get(key) || 0) + value);
  }

  /**
   * Set a gauge value
   */
  setGauge(name: string, value: number, labels: Record<string, string> = {}): void {
    const gauge = this.gauges.get(name);
    if (!gauge) {
      throw new Error(`Gauge ${name} not registered`);
    }

    const key = this.labelsToKey(labels);
    gauge.set(key, value);
  }

  /**
   * Increment a gauge
   */
  incGauge(name: string, labels: Record<string, string> = {}, value = 1): void {
    const gauge = this.gauges.get(name);
    if (!gauge) {
      throw new Error(`Gauge ${name} not registered`);
    }

    const key = this.labelsToKey(labels);
    gauge.set(key, (gauge.get(key) || 0) + value);
  }

  /**
   * Decrement a gauge
   */
  decGauge(name: string, labels: Record<string, string> = {}, value = 1): void {
    this.incGauge(name, labels, -value);
  }

  /**
   * Record a histogram observation
   */
  observeHistogram(name: string, value: number, labels: Record<string, string> = {}): void {
    const histogram = this.histograms.get(name);
    if (!histogram) {
      throw new Error(`Histogram ${name} not registered`);
    }

    const key = this.labelsToKey(labels);
    const values = histogram.get(key) || [];
    values.push(value);
    histogram.set(key, values);
  }

  /**
   * Get all metrics in a format suitable for export
   */
  getMetrics(): Record<string, unknown> {
    const result: Record<string, unknown> = {};

    // Counters
    for (const [name, values] of this.counters) {
      const def = this.definitions.get(name);
      result[name] = {
        type: 'counter',
        help: def?.help,
        values: Object.fromEntries(values),
      };
    }

    // Gauges
    for (const [name, values] of this.gauges) {
      const def = this.definitions.get(name);
      result[name] = {
        type: 'gauge',
        help: def?.help,
        values: Object.fromEntries(values),
      };
    }

    // Histograms
    for (const [name, values] of this.histograms) {
      const def = this.definitions.get(name);
      const histogramData: Record<string, { count: number; sum: number; avg: number; min: number; max: number; p50: number; p95: number; p99: number }> = {};

      for (const [key, observations] of values) {
        if (observations.length === 0) continue;

        const sorted = [...observations].sort((a, b) => a - b);
        const sum = observations.reduce((a, b) => a + b, 0);

        histogramData[key] = {
          count: observations.length,
          sum,
          avg: sum / observations.length,
          min: sorted[0],
          max: sorted[sorted.length - 1],
          p50: sorted[Math.floor(observations.length * 0.5)],
          p95: sorted[Math.floor(observations.length * 0.95)],
          p99: sorted[Math.floor(observations.length * 0.99)],
        };
      }

      result[name] = {
        type: 'histogram',
        help: def?.help,
        values: histogramData,
      };
    }

    return result;
  }

  /**
   * Reset all metrics
   */
  reset(): void {
    for (const counter of this.counters.values()) {
      counter.clear();
    }
    for (const gauge of this.gauges.values()) {
      gauge.clear();
    }
    for (const histogram of this.histograms.values()) {
      histogram.clear();
    }
  }
}

// Global registry instance
export const metrics = new MetricsRegistry();

// Pre-register common metrics
metrics.register({
  name: 'http_requests_total',
  help: 'Total number of HTTP requests',
  type: 'counter',
  labelNames: ['method', 'path', 'status'],
});

metrics.register({
  name: 'http_request_duration_seconds',
  help: 'HTTP request duration in seconds',
  type: 'histogram',
  labelNames: ['method', 'path'],
});

metrics.register({
  name: 'active_connections',
  help: 'Number of active connections',
  type: 'gauge',
  labelNames: ['type'],
});

metrics.register({
  name: 'errors_total',
  help: 'Total number of errors',
  type: 'counter',
  labelNames: ['type', 'service'],
});

metrics.register({
  name: 'rag_queries_total',
  help: 'Total RAG queries',
  type: 'counter',
  labelNames: ['status'],
});

metrics.register({
  name: 'rag_query_duration_seconds',
  help: 'RAG query duration in seconds',
  type: 'histogram',
  labelNames: ['operation'],
});

metrics.register({
  name: 'mcp_tool_calls_total',
  help: 'Total MCP tool calls',
  type: 'counter',
  labelNames: ['server', 'tool', 'status'],
});

metrics.register({
  name: 'cache_hits_total',
  help: 'Cache hit count',
  type: 'counter',
  labelNames: ['cache'],
});

metrics.register({
  name: 'cache_misses_total',
  help: 'Cache miss count',
  type: 'counter',
  labelNames: ['cache'],
});

/**
 * Timer helper for measuring durations
 */
export function startTimer(): () => number {
  const start = process.hrtime.bigint();
  return () => {
    const end = process.hrtime.bigint();
    return Number(end - start) / 1e9; // Convert to seconds
  };
}
