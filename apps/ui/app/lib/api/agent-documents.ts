/**
 * API client for agent-specific document operations.
 * Handles uploading and managing documents for agent knowledge bases.
 */

import { RAG_SERVICE_URL } from "../config/api-urls";

const RAG_API_URL = RAG_SERVICE_URL;

export interface AgentDocument {
  document_id: string;
  filename: string;
  file_type: string;
  file_size_bytes?: number;
  chunks_count: number;
  status: "processing" | "ready" | "error";
  created_at: string | null;
}

/**
 * Upload a document to an agent's knowledge base
 */
export async function uploadAgentDocument(
  file: File,
  agentId: string,
  documentId?: string,
  sessionId?: string,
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
  formData.append("agent_id", agentId);
  if (documentId) {
    formData.append("document_id", documentId);
  }
  if (sessionId) {
    formData.append("session_id", sessionId);
  }
  if (userId) {
    formData.append("user_id", userId);
  }

  const response = await fetch(`${RAG_API_URL}/api/rag/upload`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Failed to upload document: ${errorText || response.statusText}`);
  }

  return response.json();
}

/**
 * List documents for an agent's knowledge base
 */
export async function listAgentDocuments(agentId: string): Promise<AgentDocument[]> {
  const response = await fetch(
    `${RAG_API_URL}/api/rag/documents?agent_id=${encodeURIComponent(agentId)}`
  );

  if (!response.ok) {
    throw new Error(`Failed to list agent documents: ${response.statusText}`);
  }

  const data = await response.json();
  return data.documents || [];
}

/**
 * Delete a document from an agent's knowledge base
 */
export async function deleteAgentDocument(documentId: string): Promise<void> {
  const response = await fetch(`${RAG_API_URL}/api/rag/document/${documentId}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(`Failed to delete document: ${response.statusText}`);
  }
}

