/**
 * Centralized API URL configuration for UI
 * All backend service URLs loaded from environment variables
 */

// WebSocket Service
export const WEBSOCKET_URL = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "ws://localhost:8004";
export const WEBSOCKET_HTTP_URL = WEBSOCKET_URL.replace(/^ws:\/\//, "http://").replace(/^wss:\/\//, "https://");

// Agent Service
export const AGENT_SERVICE_URL = process.env.NEXT_PUBLIC_AGENT_SERVICE_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";

// RAG Service
export const RAG_SERVICE_URL = process.env.NEXT_PUBLIC_RAG_SERVICE_URL || "http://localhost:8002";

// Agent Factory Service
export const AGENT_FACTORY_URL = process.env.NEXT_PUBLIC_AGENT_FACTORY_URL || "http://localhost:8007";

// MCP Gateway Service
export const MCP_GATEWAY_URL = process.env.NEXT_PUBLIC_MCP_GATEWAY_URL || "http://localhost:8005";

// Context Aggregator Service
export const CONTEXT_AGGREGATOR_URL = process.env.NEXT_PUBLIC_CONTEXT_AGGREGATOR_URL || "http://localhost:8006";

// Daily Briefing Service
export const DAILY_BRIEFING_URL = process.env.NEXT_PUBLIC_DAILY_BRIEFING_URL || "http://localhost:8015";

// Intelligence Service
export const INTELLIGENCE_SERVICE_URL = process.env.NEXT_PUBLIC_INTELLIGENCE_SERVICE_URL || "http://localhost:8009";

// Email Service
export const EMAIL_SERVICE_URL = process.env.NEXT_PUBLIC_EMAIL_SERVICE_URL || "http://localhost:8010";

// Message Service
export const MESSAGE_SERVICE_URL = process.env.NEXT_PUBLIC_MESSAGE_SERVICE_URL || "http://localhost:8011";

// Task Service
export const TASK_SERVICE_URL = process.env.NEXT_PUBLIC_TASK_SERVICE_URL || "http://localhost:8012";

// Calendar Service
export const CALENDAR_SERVICE_URL = process.env.NEXT_PUBLIC_CALENDAR_SERVICE_URL || "http://localhost:8013";

// Graph Service
export const GRAPH_SERVICE_URL = process.env.NEXT_PUBLIC_GRAPH_SERVICE_URL || "http://localhost:8020";

// API Base URL (for Next.js API routes)
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:3000";
