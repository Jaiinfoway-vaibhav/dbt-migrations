// This file configures the initialization of Sentry on the client.
// https://docs.sentry.io/platforms/javascript/guides/nextjs/

import * as Sentry from "@sentry/nextjs";

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,

  // Enable based on environment (set NEXT_PUBLIC_SENTRY_ENABLED=true to test in dev)
  enabled: process.env.NODE_ENV === "production" ||
           process.env.NEXT_PUBLIC_ENVIRONMENT === "staging" ||
           process.env.NEXT_PUBLIC_SENTRY_ENABLED === "true",

  // Adjust this value in production, or use tracesSampler for greater control
  tracesSampleRate: 0.1,

  // Setting this option to true will print useful information to the console while you're setting up Sentry.
  debug: false,

  // Replay configuration for session recording
  replaysOnErrorSampleRate: 1.0,
  replaysSessionSampleRate: 0.1,

  integrations: [
    Sentry.replayIntegration({
      // Additional Replay configuration goes here
      maskAllText: true,
      blockAllMedia: true,
    }),
  ],

  // Filter out certain errors
  beforeSend(event, hint) {
    const error = hint.originalException;

    // Ignore network errors
    if (error instanceof TypeError && error.message.includes("fetch")) {
      return null;
    }

    // Ignore cancelled requests
    if (error instanceof Error && error.name === "AbortError") {
      return null;
    }

    return event;
  },

  // Filter breadcrumbs
  beforeBreadcrumb(breadcrumb) {
    // Don't capture console breadcrumbs in production
    if (breadcrumb.category === "console" && process.env.NODE_ENV === "production") {
      return null;
    }
    return breadcrumb;
  },
});
