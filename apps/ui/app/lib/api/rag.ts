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

// Chunking strategies available
export type ChunkingStrategy = "semantic" | "recursive" | "paragraph" | "structure" | "sentence";

// Types
export interface RAGStats {
  total_chunks: number;
  status: string;
}

export interface QueryOptions {
  query: string;
  sessionId?: string;
  documentId?: string;
  agentId?: string;
  topK?: number;
  useHybrid?: boolean;
  useReranking?: boolean;
  skipLlm?: boolean;
}

export interface QueryResponse {
  answer: string;
  sources: Array<{
    id: string;
    content_preview: string;
    score: number;
    metadata: Record<string, unknown>;
  }>;
  query: string;
  processing_time_ms: number;
  confidence: number;
  retrieval_stats: {
    chunks_found: number;
    avg_score: number;
    max_score: number;
    min_score: number;
    retrieval_method?: string;
    use_hybrid?: boolean;
    use_reranking?: boolean;
  };
  retrieval_method?: string;
  use_hybrid?: boolean;
  use_reranking?: boolean;
}

export interface EvaluationMetrics {
  faithfulness?: number;
  answer_relevancy?: number;
  context_precision?: number;
  context_recall?: number;
  context_utilization?: number;
  response_time_ms?: number;
}

export interface EvaluationResult {
  success: boolean;
  sample_count: number;
  successful_evaluations: number;
  aggregate_metrics: Record<string, number>;
  total_time_seconds: number;
  individual_results: Array<{
    question: string;
    metrics: EvaluationMetrics;
    success: boolean;
    error?: string;
  }>;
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

/**
 * Upload document with chunking strategy selection
 */
export interface UploadDocumentOptions {
  file: File;
  sessionId?: string;
  documentId?: string;
  agentId?: string;
  userId?: string;
  chunkingStrategy?: ChunkingStrategy;
}

export interface UploadDocumentResponse {
  success: boolean;
  document_id: string;
  filename: string;
  chunks_created: number;
  processing_time_ms: number;
  session_id?: string;
  persisted: boolean;
  chunking_strategy: string;
  parser_used: string;
  error?: string;
}

export async function uploadDocument(options: UploadDocumentOptions): Promise<UploadDocumentResponse> {
  const formData = new FormData();
  formData.append("file", options.file);
  
  if (options.sessionId) {
    formData.append("session_id", options.sessionId);
  }
  if (options.documentId) {
    formData.append("document_id", options.documentId);
  }
  if (options.agentId) {
    formData.append("agent_id", options.agentId);
  }
  if (options.userId) {
    formData.append("user_id", options.userId);
  }
  if (options.chunkingStrategy) {
    formData.append("chunking_strategy", options.chunkingStrategy);
  }

  const response = await ragApiClient.post("/api/rag/upload", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
    timeout: 120000, // 2 minutes for document processing
  });

  return response.data;
}

/**
 * Query knowledge base with hybrid search and reranking options
 */
export async function queryKnowledgeBase(options: QueryOptions): Promise<QueryResponse> {
  const response = await ragApiClient.post("/api/rag/query", {
    query: options.query,
    session_id: options.sessionId,
    document_id: options.documentId,
    agent_id: options.agentId,
    top_k: options.topK || 5,
    use_hybrid: options.useHybrid ?? true,
    use_reranking: options.useReranking ?? true,
    skip_llm: options.skipLlm || false,
  });

  return response.data;
}

/**
 * Evaluate RAG quality on test questions
 */
export interface EvaluateOptions {
  questions: string[];
  sessionId?: string;
  documentId?: string;
  agentId?: string;
}

export async function evaluateRAGQuality(options: EvaluateOptions): Promise<EvaluationResult> {
  const response = await ragApiClient.post("/api/rag/evaluate", {
    questions: options.questions,
    session_id: options.sessionId,
    document_id: options.documentId,
    agent_id: options.agentId,
  }, {
    timeout: 120000, // 2 minutes for evaluation
  });

  return response.data;
}

/**
 * Evaluate a single RAG response
 */
export interface SingleEvaluationOptions {
  question: string;
  answer: string;
  contexts: string[];
  groundTruth?: string;
}

export interface SingleEvaluationResult {
  success: boolean;
  metrics: EvaluationMetrics;
  avg_score: number;
  error?: string;
}

export async function evaluateSingleResponse(options: SingleEvaluationOptions): Promise<SingleEvaluationResult> {
  const response = await ragApiClient.post("/api/rag/evaluate/single", {
    question: options.question,
    answer: options.answer,
    contexts: options.contexts,
    ground_truth: options.groundTruth,
  });

  return response.data;
}

/**
 * Get available evaluation metrics
 */
export interface AvailableMetrics {
  success: boolean;
  available_metrics: Array<{
    name: string;
    description: string;
    range?: string;
    note?: string;
  }>;
  ragas_available: boolean;
  note?: string;
}

export async function getAvailableMetrics(): Promise<AvailableMetrics> {
  const response = await ragApiClient.get("/api/rag/evaluation/metrics");
  return response.data;
}

