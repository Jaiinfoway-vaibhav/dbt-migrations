import { withSentryConfig } from "@sentry/nextjs";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Normal build (standalone removed for standard Next.js build)
  experimental: {
    // Optimize for production
  },
  // Temporarily ignore TypeScript errors during build
  // This is needed due to react-markdown v10 type compatibility issues with React 19
  typescript: {
    ignoreBuildErrors: true,
  },
  // Skip static page generation for pages using Clerk auth
  // All auth-dependent pages will be rendered at request time
  staticPageGenerationTimeout: 1,

  // Rewrites for local development to match production Nginx patterns
  // In production: Nginx strips the service prefix before proxying
  // Example: /daily/api/stats → http://localhost:8008/api/stats (not /daily/api/stats)
  async rewrites() {
    return [
      // Daily Briefing API: /daily/api/* → localhost:8008/api/* (strip /daily prefix)
      {
        source: '/daily/api/:path*',
        destination: 'http://localhost:8008/api/:path*',
      },
      // Intelligence Engine API: /intelligence/api/* → localhost:8016/api/* (strip /intelligence prefix)
      {
        source: '/intelligence/api/:path*',
        destination: 'http://localhost:8016/api/:path*',
      },
      // RAG Service API: /rag/api/* → localhost:8002/api/* (strip /rag prefix)
      {
        source: '/rag/api/:path*',
        destination: 'http://localhost:8002/api/:path*',
      },
      // Agents Service API: /agents/api/* → localhost:8001/api/* (strip /agents prefix)
      {
        source: '/agents/api/:path*',
        destination: 'http://localhost:8001/api/:path*',
      },
      // Knowledge Graph API: /kg/api/* → localhost:8020/api/* (strip /kg prefix)
      {
        source: '/kg/api/:path*',
        destination: 'http://localhost:8020/api/:path*',
      },
      // Knowledge Graph API (alternative): /graph/api/* → localhost:8020/api/* (strip /graph prefix)
      {
        source: '/graph/api/:path*',
        destination: 'http://localhost:8020/api/:path*',
      },
      // Agent Factory API: /factory/api/* → localhost:8007/api/* (strip /factory prefix)
      {
        source: '/factory/api/:path*',
        destination: 'http://localhost:8007/api/:path*',
      },
      // MCP Gateway API: /mcp/api/* → localhost:8005/api/* (strip /mcp prefix)
      {
        source: '/mcp/api/:path*',
        destination: 'http://localhost:8005/api/:path*',
      },
      // Migration Service API: /migration/api/* → localhost:8011/api/* (strip /migration prefix)
      {
        source: '/migration/api/:path*',
        destination: 'http://localhost:8011/api/:path*',
      },
      // RAG Service API (direct): /api/rag/* → localhost:8002/api/rag/*
      {
        source: '/api/rag/:path*',
        destination: 'http://localhost:8002/api/rag/:path*',
      },
      // WebSocket Service - Sessions API: /api/sessions/* → localhost:8004/api/sessions/*
      {
        source: '/api/sessions/:path*',
        destination: 'http://localhost:8004/api/sessions/:path*',
      },
      // WebSocket Service - Notifications API: /api/notifications/* → localhost:8004/api/notifications/*
      {
        source: '/api/notifications/:path*',
        destination: 'http://localhost:8004/api/notifications/:path*',
      },
    ];
  },
};

export default withSentryConfig(nextConfig, {
  // For all available options, see:
  // https://www.npmjs.com/package/@sentry/webpack-plugin#options

  org: "jaiinfoway-uy",

  project: "javascript-nextjs",

  // Only print logs for uploading source maps in CI
  silent: !process.env.CI,

  // For all available options, see:
  // https://docs.sentry.io/platforms/javascript/guides/nextjs/manual-setup/

  // Upload a larger set of source maps for prettier stack traces (increases build time)
  widenClientFileUpload: true,

  // Uncomment to route browser requests to Sentry through a Next.js rewrite to circumvent ad-blockers.
  // This can increase your server load as well as your hosting bill.
  // Note: Check that the configured route will not match with your Next.js middleware, otherwise reporting of client-
  // side errors will fail.
  // tunnelRoute: "/monitoring",

  webpack: {
    // Enables automatic instrumentation of Vercel Cron Monitors. (Does not yet work with App Router route handlers.)
    // See the following for more information:
    // https://docs.sentry.io/product/crons/
    // https://vercel.com/docs/cron-jobs
    automaticVercelMonitors: true,

    // Tree-shaking options for reducing bundle size
    treeshake: {
      // Automatically tree-shake Sentry logger statements to reduce bundle size
      removeDebugLogging: true,
    },
  },
});
