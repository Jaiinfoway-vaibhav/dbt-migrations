/**
 * RAG API client for knowledge base operations.
 * Uses axios for all HTTP requests.
 */

import axios, { AxiosInstance } from "axios";
import { RAG_SERVICE_URL } from "../config/api-urls";

const RAG_API_URL = RAG_SERVICE_URL;

// Create axios instance for RAG API
export const ragApiClient: AxiosInstance = axios.create({
  baseURL: RAG_API_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Types
export interface RAGStats {
  total_chunks: number;
  status: string;
}

export interface DocumentSummary {
  success: boolean;
  summary?: string;
  error?: string;
}

export interface ClearResponse {
  success: boolean;
  message?: string;
  error?: string;
}

/**
 * Get RAG statistics
 */
export async function getRAGStats(): Promise<RAGStats> {
  const response = await ragApiClient.get("/api/rag/stats");
  return response.data;
}

/**
 * Get document summary
 */
export async function getDocumentSummary(documentId: string): Promise<DocumentSummary> {
  const response = await ragApiClient.post("/api/rag/document-summary", {
    document_id: documentId,
  });
  return response.data;
}

/**
 * Delete a document
 */
export async function deleteRAGDocument(documentId: string): Promise<void> {
  await ragApiClient.delete(`/api/rag/document/${documentId}`);
}

/**
 * Clear all documents (session only)
 */
export async function clearRAGDocuments(sessionId?: string): Promise<ClearResponse> {
  const params = sessionId ? { session_id: sessionId } : {};
  const response = await ragApiClient.delete("/api/rag/clear", { params });
  return response.data;
}

/**
 * Clear knowledge base for a specific user (FORCE mode - direct DB truncate)
 * @param userId - User ID to clear documents for (required for safety)
 */
export async function clearKnowledgeBase(userId: string): Promise<ClearResponse> {
  if (!userId) {
    throw new Error("User ID is required to clear knowledge base");
  }
  const response = await ragApiClient.delete("/api/rag/clear", {
    params: { user_id: userId, force: "true" }
  });
  return response.data;
}

/**
 * Upload file for a specific agent
 */
export interface UploadAgentFileResponse {
  success: boolean;
  file_id: string;
  filename: string;
  file_type: string;
  file_size: number;
  extracted_text_preview: string;
  extracted_text_length: number;
  error?: string;
}

export async function uploadAgentFile(
  file: File,
  agentId: string,
  userId: string,
  sessionId?: string
): Promise<UploadAgentFileResponse> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("agent_id", agentId);
  formData.append("user_id", userId);
  if (sessionId) {
    formData.append("session_id", sessionId);
  }

  const response = await ragApiClient.post("/api/rag/upload-agent-file", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
    timeout: 60000, // 60 seconds for file upload
  });

  return response.data;
}

