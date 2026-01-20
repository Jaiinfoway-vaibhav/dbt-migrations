/**
 * API client for session and document persistence.
 * Provides functions to interact with the WebSocket and RAG services.
 */

import { WEBSOCKET_HTTP_URL, RAG_SERVICE_URL } from "../config/api-urls";

const WS_API_URL = WEBSOCKET_HTTP_URL;
const RAG_API_URL = RAG_SERVICE_URL;

// Types
export interface Session {
    session_id: string;
    user_id?: string;
    title: string;
    document_count: number;
    message_count: number;
    message_count_global?: number; // Global chat message count (agent_id = null)
    is_active: boolean;
    connections: number;
    created_at: string | null;
    updated_at: string | null;
    last_message_at: string | null;
    last_message_preview?: string | null; // Preview of last global chat message
    documents?: Document[];
    messages?: Message[];
    // Shared session fields
    is_public?: boolean;
    share_token?: string | null;
    user_role?: "owner" | "editor" | "viewer"; // User's role for this session
}

export interface Document {
    document_id: string;
    filename: string;
    file_type: string;
    file_size_bytes?: number;
    chunks_count: number;
    status: "processing" | "ready" | "error";
    created_at: string | null;
}

export interface Message {
    message_id: string;
    role: "user" | "assistant" | "system";
    content: string;
    sources?: Array<{
        id: string;
        content_preview: string;
        score: number;
        metadata: Record<string, unknown>;
    }>;
    intent?: string;
    rag_used?: boolean;
    processing_time_ms?: number;
    created_at: string | null;
    // Message attribution fields (for shared sessions)
    user_id?: string; // User who sent the message
    metadata?: {
        requesting_user_id?: string; // For AI responses: which user's message triggered this
        user_id?: string; // Redundant but useful for WebSocket messages
        [key: string]: any;
    };
}

export interface SessionsResponse {
    sessions: Session[];
    persistence_enabled: boolean;
}

// Session API functions

/**
 * List all sessions, optionally filtered by user
 */
export async function listSessions(userId?: string): Promise<SessionsResponse> {
    const url = `${WS_API_URL}/api/sessions`;
    
    const headers: Record<string, string> = {};
    if (userId) {
        headers["X-User-Id"] = userId;
    }

    try {
        const response = await fetch(url, { headers });
        if (!response.ok) {
            console.warn(`[listSessions] Failed to list sessions: ${response.status} ${response.statusText}`);
            // Return empty result instead of throwing
            return { sessions: [], persistence_enabled: false };
        }
        return response.json();
    } catch (error) {
        console.warn(`[listSessions] Error fetching sessions:`, error);
        // Return empty result instead of throwing to prevent UI crashes
        return { sessions: [], persistence_enabled: false };
    }
}

/**
 * Create a new session (notebook)
 */
export async function createSession(
    title: string = "New Notebook",
    sessionId?: string,
    userId?: string
): Promise<Session> {
    try {
        const response = await fetch(`${WS_API_URL}/api/sessions`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                title,
                session_id: sessionId,
                user_id: userId,
            }),
        });
        
        if (!response.ok) {
            const errorText = await response.text();
            console.error(`[createSession] HTTP ${response.status}: ${errorText}`);
            throw new Error(`Failed to create session: ${response.status} ${response.statusText}`);
        }
        
        const data = await response.json();
        // Handle both response formats (with/without success wrapper)
        if (data.success !== undefined) {
            return {
                session_id: data.session_id,
                title: data.title,
                user_id: userId,
                document_count: 0,
                message_count: 0,
                is_active: true,
                connections: 0,
                created_at: data.created_at || new Date().toISOString(),
                updated_at: null,
                last_message_at: null,
            };
        }
        return data;
    } catch (error) {
        if (error instanceof TypeError && error.message.includes("Failed to fetch")) {
            console.error(`[createSession] Network error - WebSocket service may not be running at ${WS_API_URL}`);
            console.error(`[createSession] Please ensure the WebSocket service is running on port 8004`);
            throw new Error(`Cannot connect to WebSocket service at ${WS_API_URL}. Is the service running?`);
        }
        throw error;
    }
}

/**
 * Get session details with messages and documents
 */
export async function getSession(sessionId: string, includeMessages: boolean = true, userId?: string): Promise<Session> {
    const headers: Record<string, string> = {
        "Content-Type": "application/json",
    };
    if (userId) {
        headers["X-User-Id"] = userId;
    }
    
    const response = await fetch(
        `${WS_API_URL}/api/sessions/${sessionId}?include_messages=${includeMessages}`,
        { headers }
    );
    if (!response.ok) {
        if (response.status === 404) {
            throw new Error("Session not found");
        }
        throw new Error(`Failed to get session: ${response.statusText}`);
    }
    return response.json();
}

/**
 * Update session title
 */
export async function updateSessionTitle(sessionId: string, title: string): Promise<void> {
    const response = await fetch(`${WS_API_URL}/api/sessions/${sessionId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title }),
    });
    if (!response.ok) {
        throw new Error(`Failed to update session: ${response.statusText}`);
    }
}

/**
 * Delete a session
 */
export async function deleteSession(sessionId: string, userId?: string): Promise<void> {
    const headers: Record<string, string> = {};
    if (userId) {
        headers["X-User-Id"] = userId;
    }
    
    const response = await fetch(`${WS_API_URL}/api/sessions/${sessionId}`, {
        method: "DELETE",
        headers,
    });
    
    if (!response.ok) {
        if (response.status === 403) {
            throw new Error("You don't have permission to delete this session");
        }
        if (response.status === 404) {
            throw new Error("Session not found");
        }
        const errorText = await response.text();
        throw new Error(`Failed to delete session: ${errorText || response.statusText}`);
    }
}

/**
 * Get messages for a session
 */
export async function getSessionMessages(
    sessionId: string,
    limit: number = 100,
    offset: number = 0,
    agentId?: string | null
): Promise<Message[]> {
    const url = new URL(`${WS_API_URL}/api/sessions/${sessionId}/messages`);
    url.searchParams.set('limit', limit.toString());
    url.searchParams.set('offset', offset.toString());
    if (agentId) {
        url.searchParams.set('agent_id', agentId);
    }
    
    const response = await fetch(url.toString());
    if (!response.ok) {
        throw new Error(`Failed to get messages: ${response.statusText}`);
    }
    const data = await response.json();
    return data.messages || [];
}

/**
 * Get messages for a specific agent in a session
 */
export async function getSessionMessagesForAgent(
    sessionId: string,
    agentId: string | null,
    limit: number = 100,
    offset: number = 0
): Promise<Message[]> {
    return getSessionMessages(sessionId, limit, offset, agentId || undefined);
}

/**
 * Get global chat messages for a session (agent_id = null)
 * Wrapper for getting global chat messages only
 */
export async function getGlobalChatMessages(
    sessionId: string,
    limit: number = 100
): Promise<Message[]> {
    // Pass null explicitly to get global chat messages
    return getSessionMessages(sessionId, limit, 0, null);
}

/**
 * Create a new session (backend generates session_id)
 */
export async function createNewSession(
    userId: string,
    title: string = "New Notebook"
): Promise<Session> {
    // Don't pass session_id - let backend generate it
    return createSession(title, undefined, userId);
}

// Document API functions

/**
 * List documents, optionally filtered by session
 */
export async function listDocuments(sessionId?: string): Promise<Document[]> {
    const url = sessionId
        ? `${RAG_API_URL}/api/rag/documents?session_id=${sessionId}`
        : `${RAG_API_URL}/api/rag/documents`;

    const response = await fetch(url);
    if (!response.ok) {
        throw new Error(`Failed to list documents: ${response.statusText}`);
    }
    const data = await response.json();
    return data.documents || [];
}

/**
 * Upload a document to a session
 */
export async function uploadDocument(
    file: File,
    sessionId: string,
    documentId?: string,
    userId?: string
): Promise<{
    success: boolean;
    document_id: string;
    filename: string;
    chunks_created: number;
    error?: string;
}> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("session_id", sessionId);
    if (documentId) {
        formData.append("document_id", documentId);
    }
    if (userId) {
        formData.append("user_id", userId);
    }

    const response = await fetch(`${RAG_API_URL}/api/rag/upload`, {
        method: "POST",
        body: formData,
    });

    if (!response.ok) {
        throw new Error(`Failed to upload document: ${response.statusText}`);
    }

    return response.json();
}

/**
 * Delete a document
 */
export async function deleteDocument(documentId: string): Promise<void> {
    const response = await fetch(`${RAG_API_URL}/api/rag/document/${documentId}`, {
        method: "DELETE",
    });
    if (!response.ok) {
        throw new Error(`Failed to delete document: ${response.statusText}`);
    }
}

/**
 * Get document details
 */
export async function getDocument(documentId: string): Promise<Document> {
    const response = await fetch(`${RAG_API_URL}/api/rag/documents/${documentId}`);
    if (!response.ok) {
        throw new Error(`Failed to get document: ${response.statusText}`);
    }
    return response.json();
}

// Helper to generate a session ID
export function generateSessionId(): string {
    return `session-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * Fetch documents for a session (alias for listDocuments)
 */
export const fetchDocuments = listDocuments;

// Shared Session API functions

/**
 * Get a public session by share token
 */
export async function getPublicSession(shareToken: string, userId?: string): Promise<Session> {
    const headers: Record<string, string> = {
        "Content-Type": "application/json",
    };
    if (userId) {
        headers["X-User-Id"] = userId;
    }
    
    const response = await fetch(`${WS_API_URL}/api/sessions/public/${shareToken}`, { headers });
    
    if (!response.ok) {
        if (response.status === 404) {
            throw new Error("Session not found or not public");
        }
        throw new Error(`Failed to get public session: ${response.statusText}`);
    }
    
    const data = await response.json();
    return {
        session_id: data.session_id,
        user_id: data.user_id,
        title: data.title || "Shared Conversation",
        document_count: 0,
        message_count: data.messages?.length || 0,
        is_active: true,
        connections: 0,
        created_at: data.created_at,
        updated_at: data.updated_at,
        last_message_at: data.updated_at,
        messages: data.messages || [],
        is_public: data.is_public || false,
        share_token: data.share_token,
        user_role: data.user_role || "viewer",
    };
}

/**
 * Publish a session (create public share link)
 */
export async function publishSession(
    sessionId: string,
    userId: string
): Promise<{ share_token: string; share_url: string }> {
    const response = await fetch(`${WS_API_URL}/api/sessions/${sessionId}/publish`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-User-Id": userId,
        },
    });
    
    if (!response.ok) {
        if (response.status === 403) {
            throw new Error("Only owners can publish sessions");
        }
        if (response.status === 404) {
            throw new Error("Session not found");
        }
        const errorText = await response.text();
        throw new Error(`Failed to publish session: ${errorText || response.statusText}`);
    }
    
    return response.json();
}

/**
 * Get session with user role information
 */
export async function getSessionWithRole(
    sessionId: string,
    userId: string
): Promise<Session & { user_role: "owner" | "editor" | "viewer" }> {
    const headers: Record<string, string> = {
        "Content-Type": "application/json",
        "X-User-Id": userId,
    };
    
    const response = await fetch(`${WS_API_URL}/api/sessions/${sessionId}`, { headers });
    
    if (!response.ok) {
        if (response.status === 404) {
            throw new Error("Session not found");
        }
        if (response.status === 403) {
            throw new Error("Access denied");
        }
        throw new Error(`Failed to get session: ${response.statusText}`);
    }
    
    const data = await response.json();
    return {
        session_id: data.session_id,
        user_id: data.user_id,
        title: data.title || "Untitled",
        document_count: data.document_count || 0,
        message_count: data.messages?.length || 0,
        is_active: data.is_active !== false,
        connections: data.connections || 0,
        created_at: data.created_at,
        updated_at: data.updated_at,
        last_message_at: data.updated_at,
        messages: data.messages || [],
        is_public: data.is_public || false,
        share_token: data.share_token,
        user_role: data.user_role || "owner",
    };
}
