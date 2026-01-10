/**
 * Structured Logging Module using Pino
 *
 * Environment variables:
 * - LOG_LEVEL: Logging level (trace, debug, info, warn, error, fatal)
 * - LOG_PRETTY: Enable pretty printing (development only)
 * - SERVICE_NAME: Service name for log context
 */

import pino from 'pino';

export interface LoggerConfig {
  serviceName: string;
  level?: string;
  pretty?: boolean;
}

/**
 * Create a configured logger instance
 */
export function createLogger(config: LoggerConfig): pino.Logger {
  const level = config.level || process.env.LOG_LEVEL || 'info';
  const pretty = config.pretty ?? process.env.LOG_PRETTY === 'true' ?? process.env.NODE_ENV === 'development';

  const transport = pretty
    ? {
        target: 'pino-pretty',
        options: {
          colorize: true,
          translateTime: 'SYS:standard',
          ignore: 'pid,hostname',
        },
      }
    : undefined;

  return pino({
    level,
    transport,
    base: {
      service: config.serviceName,
      env: process.env.NODE_ENV || 'development',
    },
    timestamp: pino.stdTimeFunctions.isoTime,
    formatters: {
      level: (label) => ({ level: label }),
    },
    serializers: {
      err: pino.stdSerializers.err,
      error: pino.stdSerializers.err,
      req: (req) => ({
        method: req.method,
        url: req.url,
        headers: {
          host: req.headers?.host,
          'user-agent': req.headers?.['user-agent'],
          'x-request-id': req.headers?.['x-request-id'],
        },
      }),
      res: (res) => ({
        statusCode: res.statusCode,
      }),
    },
  });
}

/**
 * Default logger instance
 */
export const logger = createLogger({
  serviceName: process.env.SERVICE_NAME || 'intellibooks',
});

/**
 * Create a child logger with additional context
 */
export function createChildLogger(
  parentLogger: pino.Logger,
  bindings: Record<string, unknown>
): pino.Logger {
  return parentLogger.child(bindings);
}

/**
 * Log levels enum
 */
export enum LogLevel {
  TRACE = 'trace',
  DEBUG = 'debug',
  INFO = 'info',
  WARN = 'warn',
  ERROR = 'error',
  FATAL = 'fatal',
}

/**
 * Helper to create request-scoped logger
 */
export function createRequestLogger(
  parentLogger: pino.Logger,
  requestId: string,
  userId?: string
): pino.Logger {
  return parentLogger.child({
    requestId,
    userId,
  });
}

// Re-export pino for advanced usage
export { pino };
