/**
 * Centralized API URL configuration for UI
 * All backend service URLs loaded from environment variables
 *
 * In production: Uses full URLs with proxy paths (e.g., https://studio.intellibooks.ai/rag/api/*)
 * In local dev: Uses Next.js rewrites to proxy to localhost services
 */

// Determine if we're in production or local development
const isProduction = process.env.NODE_ENV === 'production';
const BASE_URL = isProduction
  ? (process.env.NEXT_PUBLIC_BASE_URL || 'https://studio.intellibooks.ai')
  : (process.env.NEXT_PUBLIC_BASE_URL || 'http://localhost:3000');

// WebSocket Service
export const WEBSOCKET_URL = process.env.NEXT_PUBLIC_WEBSOCKET_URL
  || (isProduction ? `${BASE_URL.replace('https://', 'wss://').replace('http://', 'ws://')}/ws` : "ws://localhost:8004");
export const WEBSOCKET_HTTP_URL = WEBSOCKET_URL.replace(/^ws:\/\//, "http://").replace(/^wss:\/\//, "https://");

// Agent Service - uses /agents/api/* pattern
export const AGENT_SERVICE_URL = process.env.NEXT_PUBLIC_AGENT_SERVICE_URL
  || process.env.NEXT_PUBLIC_API_URL
  || `${BASE_URL}/agents`;

// RAG Service - uses /rag/api/* pattern
export const RAG_SERVICE_URL = process.env.NEXT_PUBLIC_RAG_SERVICE_URL
  || `${BASE_URL}/rag`;

// Agent Factory Service - uses /factory/api/* pattern
export const AGENT_FACTORY_URL = process.env.NEXT_PUBLIC_AGENT_FACTORY_URL
  || `${BASE_URL}/factory`;

// MCP Gateway Service - uses /mcp/api/* pattern
export const MCP_GATEWAY_URL = process.env.NEXT_PUBLIC_MCP_GATEWAY_URL
  || `${BASE_URL}/mcp`;

// Context Aggregator Service
export const CONTEXT_AGGREGATOR_URL = process.env.NEXT_PUBLIC_CONTEXT_AGGREGATOR_URL
  || `${BASE_URL}/context`;

// Daily Briefing Service - uses /daily/api/* pattern
export const DAILY_BRIEFING_URL = process.env.NEXT_PUBLIC_DAILY_BRIEFING_URL
  || `${BASE_URL}/daily`;

// Intelligence Service - uses /intelligence/api/* pattern
export const INTELLIGENCE_SERVICE_URL = process.env.NEXT_PUBLIC_INTELLIGENCE_SERVICE_URL
  || `${BASE_URL}/intelligence`;

// Knowledge Graph Service - uses /kg/api/* or /graph/api/* pattern
export const KNOWLEDGE_GRAPH_SERVICE_URL = process.env.NEXT_PUBLIC_KNOWLEDGE_GRAPH_SERVICE_URL
  || `${BASE_URL}/kg`;

// Graph Service (alias for Knowledge Graph)
export const GRAPH_SERVICE_URL = process.env.NEXT_PUBLIC_GRAPH_SERVICE_URL
  || `${BASE_URL}/graph`;

// Email Service
export const EMAIL_SERVICE_URL = process.env.NEXT_PUBLIC_EMAIL_SERVICE_URL
  || `${BASE_URL}/email`;

// Message Service
export const MESSAGE_SERVICE_URL = process.env.NEXT_PUBLIC_MESSAGE_SERVICE_URL
  || `${BASE_URL}/message`;

// Task Service
export const TASK_SERVICE_URL = process.env.NEXT_PUBLIC_TASK_SERVICE_URL
  || `${BASE_URL}/task`;

// Calendar Service
export const CALENDAR_SERVICE_URL = process.env.NEXT_PUBLIC_CALENDAR_SERVICE_URL
  || `${BASE_URL}/calendar`;

// Migration Service - uses /migration/api/* pattern
export const MIGRATION_SERVICE_URL = process.env.NEXT_PUBLIC_MIGRATION_SERVICE_URL
  || `${BASE_URL}/migration`;

// API Base URL (for Next.js API routes)
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:3000";
