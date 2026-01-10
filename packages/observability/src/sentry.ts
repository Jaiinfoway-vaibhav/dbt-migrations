/**
 * Sentry Integration Module
 *
 * Environment variables:
 * - SENTRY_DSN: Sentry Data Source Name
 * - SENTRY_ENVIRONMENT: Environment name (development, staging, production)
 * - SENTRY_RELEASE: Release version
 * - SENTRY_TRACES_SAMPLE_RATE: Performance monitoring sample rate (0.0 - 1.0)
 * - SENTRY_PROFILES_SAMPLE_RATE: Profiling sample rate (0.0 - 1.0)
 */

import * as Sentry from '@sentry/node';
import { nodeProfilingIntegration } from '@sentry/profiling-node';

export interface SentryConfig {
  dsn?: string;
  environment?: string;
  release?: string;
  serviceName: string;
  tracesSampleRate?: number;
  profilesSampleRate?: number;
  debug?: boolean;
  enabled?: boolean;
}

let isInitialized = false;

/**
 * Initialize Sentry for a Node.js service
 */
export function initSentry(config: SentryConfig): void {
  if (isInitialized) {
    console.warn('Sentry already initialized');
    return;
  }

  const dsn = config.dsn || process.env.SENTRY_DSN;
  const enabled = config.enabled !== false && !!dsn;

  if (!enabled) {
    console.log('Sentry disabled: No DSN provided');
    return;
  }

  Sentry.init({
    dsn,
    environment: config.environment || process.env.SENTRY_ENVIRONMENT || 'development',
    release: config.release || process.env.SENTRY_RELEASE,
    tracesSampleRate: config.tracesSampleRate ?? parseFloat(process.env.SENTRY_TRACES_SAMPLE_RATE || '0.1'),
    profilesSampleRate: config.profilesSampleRate ?? parseFloat(process.env.SENTRY_PROFILES_SAMPLE_RATE || '0.1'),
    debug: config.debug ?? process.env.NODE_ENV === 'development',
    integrations: [
      nodeProfilingIntegration(),
    ],
    beforeSend(event, hint) {
      // Add service name to tags
      event.tags = {
        ...event.tags,
        service: config.serviceName,
      };
      return event;
    },
    beforeSendTransaction(event) {
      // Add service name to transaction tags
      event.tags = {
        ...event.tags,
        service: config.serviceName,
      };
      return event;
    },
  });

  isInitialized = true;
  console.log(`Sentry initialized for ${config.serviceName} (${config.environment || 'development'})`);
}

/**
 * Capture an exception with optional context
 */
export function captureException(
  error: Error | unknown,
  context?: {
    tags?: Record<string, string>;
    extra?: Record<string, unknown>;
    user?: { id?: string; email?: string; username?: string };
    level?: 'fatal' | 'error' | 'warning' | 'info' | 'debug';
  }
): string {
  return Sentry.captureException(error, {
    tags: context?.tags,
    extra: context?.extra,
    user: context?.user,
    level: context?.level,
  });
}

/**
 * Capture a message with optional context
 */
export function captureMessage(
  message: string,
  level: 'fatal' | 'error' | 'warning' | 'info' | 'debug' = 'info',
  context?: {
    tags?: Record<string, string>;
    extra?: Record<string, unknown>;
  }
): string {
  return Sentry.captureMessage(message, {
    level,
    tags: context?.tags,
    extra: context?.extra,
  });
}

/**
 * Set user context for subsequent events
 */
export function setUser(user: { id?: string; email?: string; username?: string } | null): void {
  Sentry.setUser(user);
}

/**
 * Set a tag for subsequent events
 */
export function setTag(key: string, value: string): void {
  Sentry.setTag(key, value);
}

/**
 * Set extra context for subsequent events
 */
export function setExtra(key: string, value: unknown): void {
  Sentry.setExtra(key, value);
}

/**
 * Create a new scope for isolated context
 */
export function withScope(callback: (scope: Sentry.Scope) => void): void {
  Sentry.withScope(callback);
}

/**
 * Start a new transaction for performance monitoring
 */
export function startTransaction(options: {
  name: string;
  op: string;
  description?: string;
  data?: Record<string, unknown>;
}): Sentry.Span | undefined {
  return Sentry.startInactiveSpan({
    name: options.name,
    op: options.op,
    attributes: options.data,
  });
}

/**
 * Start a child span within the current transaction
 */
export function startSpan<T>(
  options: { name: string; op: string; description?: string },
  callback: (span: Sentry.Span | undefined) => T
): T {
  return Sentry.startSpan(options, callback);
}

/**
 * Add breadcrumb for debugging
 */
export function addBreadcrumb(breadcrumb: {
  message: string;
  category?: string;
  level?: 'fatal' | 'error' | 'warning' | 'info' | 'debug';
  data?: Record<string, unknown>;
}): void {
  Sentry.addBreadcrumb(breadcrumb);
}

/**
 * Flush pending events (useful before shutdown)
 */
export async function flush(timeout = 2000): Promise<boolean> {
  return Sentry.flush(timeout);
}

/**
 * Close Sentry client
 */
export async function close(timeout = 2000): Promise<boolean> {
  return Sentry.close(timeout);
}

// Re-export Sentry for advanced usage
export { Sentry };
