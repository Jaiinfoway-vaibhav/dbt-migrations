/**
 * Middleware for Express/FastAPI integration
 *
 * Provides request tracing, logging, and metrics collection
 */

import { captureException, addBreadcrumb, setUser, Sentry } from './sentry.js';
import { createRequestLogger, logger } from './logger.js';
import { metrics, startTimer } from './metrics.js';
import type { Request, Response, NextFunction } from 'express';
import { randomUUID } from 'crypto';

/**
 * Express middleware for request tracing and logging
 */
export function requestTracingMiddleware() {
  return (req: Request, res: Response, next: NextFunction) => {
    // Generate or extract request ID
    const requestId = (req.headers['x-request-id'] as string) || randomUUID();
    req.headers['x-request-id'] = requestId;
    res.setHeader('x-request-id', requestId);

    // Create request-scoped logger
    const reqLogger = createRequestLogger(
      logger,
      requestId,
      (req as unknown as { user?: { id: string } }).user?.id
    );

    // Attach to request
    (req as unknown as { log: typeof reqLogger }).log = reqLogger;

    // Start timing
    const endTimer = startTimer();

    // Log request start
    reqLogger.info({
      msg: 'Request started',
      method: req.method,
      path: req.path,
      query: req.query,
    });

    // Add breadcrumb
    addBreadcrumb({
      message: `${req.method} ${req.path}`,
      category: 'http',
      level: 'info',
      data: {
        requestId,
        method: req.method,
        url: req.url,
      },
    });

    // Handle response finish
    res.on('finish', () => {
      const duration = endTimer();

      // Record metrics
      metrics.incCounter('http_requests_total', {
        method: req.method,
        path: normalizePath(req.path),
        status: String(res.statusCode),
      });

      metrics.observeHistogram('http_request_duration_seconds', duration, {
        method: req.method,
        path: normalizePath(req.path),
      });

      // Log request completion
      const level = res.statusCode >= 500 ? 'error' : res.statusCode >= 400 ? 'warn' : 'info';
      reqLogger[level]({
        msg: 'Request completed',
        method: req.method,
        path: req.path,
        statusCode: res.statusCode,
        duration: `${(duration * 1000).toFixed(2)}ms`,
      });
    });

    next();
  };
}

/**
 * Express error handling middleware
 */
export function errorHandlingMiddleware() {
  return (err: Error, req: Request, res: Response, next: NextFunction) => {
    const requestId = req.headers['x-request-id'] as string;
    const reqLogger = (req as unknown as { log: typeof logger }).log || logger;

    // Log error
    reqLogger.error({
      msg: 'Request error',
      error: err.message,
      stack: err.stack,
      method: req.method,
      path: req.path,
    });

    // Capture in Sentry
    captureException(err, {
      tags: {
        requestId,
        method: req.method,
        path: req.path,
      },
      extra: {
        query: req.query,
        body: req.body,
      },
      user: (req as unknown as { user?: { id: string; email: string } }).user,
    });

    // Record error metric
    metrics.incCounter('errors_total', {
      type: err.name || 'Error',
      service: process.env.SERVICE_NAME || 'unknown',
    });

    // Send error response
    if (!res.headersSent) {
      res.status(500).json({
        error: 'Internal Server Error',
        requestId,
        message: process.env.NODE_ENV === 'development' ? err.message : undefined,
      });
    }

    next(err);
  };
}

/**
 * Sentry request handler for Express
 */
export function sentryRequestHandler() {
  return Sentry.Handlers?.requestHandler?.() || ((req: Request, res: Response, next: NextFunction) => next());
}

/**
 * Sentry tracing handler for Express
 */
export function sentryTracingHandler() {
  return Sentry.Handlers?.tracingHandler?.() || ((req: Request, res: Response, next: NextFunction) => next());
}

/**
 * Sentry error handler for Express
 */
export function sentryErrorHandler() {
  return Sentry.Handlers?.errorHandler?.() || ((err: Error, req: Request, res: Response, next: NextFunction) => next(err));
}

/**
 * Helper to normalize paths for metrics (replace IDs with placeholders)
 */
function normalizePath(path: string): string {
  return path
    .replace(/\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi, '/:id') // UUIDs
    .replace(/\/\d+/g, '/:id') // Numeric IDs
    .replace(/\/[0-9a-f]{24}/gi, '/:id'); // MongoDB ObjectIds
}

/**
 * User context middleware - sets Sentry user from request
 */
export function userContextMiddleware() {
  return (req: Request, res: Response, next: NextFunction) => {
    const user = (req as unknown as { user?: { id: string; email: string; username: string } }).user;
    if (user) {
      setUser({
        id: user.id,
        email: user.email,
        username: user.username,
      });
    }
    next();
  };
}

/**
 * Health check endpoint handler
 */
export function healthCheckHandler() {
  return (req: Request, res: Response) => {
    res.json({
      status: 'healthy',
      timestamp: new Date().toISOString(),
      uptime: process.uptime(),
      memory: process.memoryUsage(),
    });
  };
}

/**
 * Metrics endpoint handler
 */
export function metricsHandler() {
  return (req: Request, res: Response) => {
    res.json(metrics.getMetrics());
  };
}
