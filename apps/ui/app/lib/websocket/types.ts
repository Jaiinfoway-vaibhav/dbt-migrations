// WebSocket Status Constants
export const WebSocketStatus = {
  CONNECTING: "connecting",
  CONNECTED: "connected",
  DISCONNECTED: "disconnected",
  ERROR: "error",
} as const;

export type WebSocketStatus = typeof WebSocketStatus[keyof typeof WebSocketStatus];

// WebSocket Message Type Constants
export const WebSocketMessageType = {
  MESSAGE: "message",
  RESEARCH: "research",
  ERROR: "error",
  SYSTEM: "system",
  STATUS: "status",
  NOTIFICATION: "notification",
} as const;

export type WebSocketMessageType = typeof WebSocketMessageType[keyof typeof WebSocketMessageType];

// WebSocket Message Role Constants
export const WebSocketMessageRole = {
  USER: "user",
  ASSISTANT: "assistant",
  SYSTEM: "system",
} as const;

export type WebSocketMessageRole = typeof WebSocketMessageRole[keyof typeof WebSocketMessageRole];

export interface WebSocketMessage {
  type: WebSocketMessageType;
  content?: string;
  role?: WebSocketMessageRole;
  session_id?: string;
  message_id?: string;
  timestamp?: string;
  metadata?: Record<string, unknown>;
  error?: string;
  code?: string;
  event?: string;
  research_params?: {
    top_k?: number;
    filters?: Record<string, unknown>;
    use_rag?: boolean;
  };
  // Status message fields (from smart handler)
  status?: string;
  intent?: string;
  description?: string;
  // Approval request fields
  approval_id?: string;
  agent_id?: string;
  tool_name?: string;
  tool_arguments?: Record<string, any>;
  expires_at?: string;
  timeout_seconds?: number;
}

export interface WebSocketConfig {
  url: string;
  reconnectInterval?: number;
  maxReconnectAttempts?: number;
  onMessage?: (message: WebSocketMessage) => void;
  onError?: (error: Event) => void;
  onConnect?: () => void;
  onDisconnect?: () => void;
}

