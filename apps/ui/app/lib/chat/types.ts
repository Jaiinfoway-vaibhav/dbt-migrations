export interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string; // ISO string format for Redux serialization
  metadata?: {
    audioFileId?: string;
    processingResult?: any;
    system?: boolean;
    event?: string;
    error?: boolean;
    code?: string;
    suggested_followups?: string[];  // Array of suggested follow-up questions/actions
    [key: string]: unknown;
  };
  approvalRequest?: {
    approval_id: string;
    agent_id: string;
    tool_name: string;
    tool_arguments: Record<string, any>;
    expires_at: string;
    timeout_seconds: number;
    metadata?: Record<string, any>;
  };
}

export interface ChatSession {
  id: string;
  title: string;
  messages: Message[];
  createdAt: Date;
  updatedAt: Date;
  sharedId?: string;
}

export interface ChatState {
  messages: Message[];
  isLoading: boolean;
  error: string | null;
}

