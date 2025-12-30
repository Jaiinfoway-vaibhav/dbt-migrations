---
sidebar_position: 2
---

# RAG Service API

The RAG (Retrieval-Augmented Generation) service handles document processing, vector storage, and semantic search.

**Base URL:** `http://localhost:8002`

## Health Endpoints

### GET /health

Basic health check.

```bash
curl http://localhost:8002/health
```

### GET /api/health

Detailed health with dependency status.

### GET /api/rag/stats

Get RAG pipeline statistics.

```json
{
  "total_documents": 150,
  "total_chunks": 4500,
  "index_size_mb": 256,
  "last_processed": "2025-12-30T10:00:00Z"
}
```

## Document Endpoints

### POST /api/rag/upload

Upload a document for processing.

**Request:**
```bash
curl -X POST http://localhost:8002/api/rag/upload \
  -H "Authorization: Bearer TOKEN" \
  -F "file=@document.pdf" \
  -F "session_id=SESSION_ID"
```

**Supported Formats:** PDF, DOCX, TXT, MD, HTML, JSON, CSV

**Response:**
```json
{
  "document_id": "doc_abc123",
  "filename": "document.pdf",
  "chunks": 45,
  "status": "processed"
}
```

### GET /api/rag/documents

List documents for a session.

**Query Parameters:**
- `session_id` (required): Session identifier

```bash
curl "http://localhost:8002/api/rag/documents?session_id=SESSION_ID"
```

### GET /api/rag/documents/:id

Get document details.

### DELETE /api/rag/documents/:id

Delete a document and its chunks.

## Query Endpoints

### POST /api/rag/search

Search for relevant document chunks.

**Request:**
```json
{
  "query": "What is machine learning?",
  "session_id": "SESSION_ID",
  "top_k": 5
}
```

**Response:**
```json
{
  "results": [
    {
      "chunk_id": "chunk_123",
      "content": "Machine learning is...",
      "document_id": "doc_abc",
      "score": 0.92,
      "metadata": {
        "page": 5,
        "source": "ml_guide.pdf"
      }
    }
  ]
}
```

### POST /api/rag/query

Query with AI-generated answer.

**Request:**
```json
{
  "query": "Explain the key concepts of machine learning",
  "session_id": "SESSION_ID",
  "top_k": 5,
  "include_sources": true
}
```

**Response:**
```json
{
  "answer": "Machine learning involves...",
  "sources": [
    {
      "document": "ml_guide.pdf",
      "page": 5,
      "snippet": "..."
    }
  ],
  "confidence": 0.85
}
```

## Session Endpoints

### GET /api/rag/sessions

List all document sessions.

### DELETE /api/rag/sessions/:id

Delete a session and all its documents.

## Error Codes

| Code | Description |
|------|-------------|
| `DOCUMENT_NOT_FOUND` | Document ID does not exist |
| `INVALID_FORMAT` | Unsupported file format |
| `PROCESSING_FAILED` | Document processing error |
| `SESSION_NOT_FOUND` | Session ID does not exist |
| `RATE_LIMITED` | Too many requests |
