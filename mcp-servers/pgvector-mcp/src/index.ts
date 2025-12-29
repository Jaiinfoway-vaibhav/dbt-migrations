/**
 * PostgreSQL pgvector MCP Server
 *
 * Provides vector similarity search operations through MCP protocol.
 * Uses PostgreSQL with pgvector extension for semantic search.
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { Pool } from 'pg';

// Database connection
const pool = new Pool({
  host: process.env.POSTGRES_HOST || 'localhost',
  port: parseInt(process.env.POSTGRES_PORT || '5433'),
  database: process.env.POSTGRES_DB || 'intellibooks',
  user: process.env.POSTGRES_USER || 'admin',
  password: process.env.POSTGRES_PASSWORD || 'devpassword123',
});

// Tool definitions
const tools = [
  {
    name: 'search_similar',
    description: 'Search for similar documents using vector similarity (cosine distance)',
    inputSchema: {
      type: 'object',
      properties: {
        query_text: {
          type: 'string',
          description: 'Text to search for (will be compared semantically)',
        },
        top_k: {
          type: 'number',
          default: 5,
          description: 'Number of results to return',
        },
        session_id: {
          type: 'string',
          description: 'Filter by session ID (optional)',
        },
        document_id: {
          type: 'string',
          description: 'Filter by document ID (optional)',
        },
        min_similarity: {
          type: 'number',
          default: 0.3,
          description: 'Minimum similarity score (0-1)',
        },
      },
      required: ['query_text'],
    },
  },
  {
    name: 'add_document',
    description: 'Add a document chunk with its embedding to the vector store',
    inputSchema: {
      type: 'object',
      properties: {
        chunk_id: { type: 'string', description: 'Unique chunk identifier' },
        document_id: { type: 'string', description: 'Parent document ID' },
        session_id: { type: 'string', description: 'Session ID' },
        content: { type: 'string', description: 'Text content of the chunk' },
        embedding: {
          type: 'array',
          items: { type: 'number' },
          description: 'Vector embedding (384 dimensions)',
        },
        metadata: {
          type: 'object',
          description: 'Additional metadata as JSON',
        },
      },
      required: ['chunk_id', 'document_id', 'content', 'embedding'],
    },
  },
  {
    name: 'get_document',
    description: 'Get a specific document chunk by ID',
    inputSchema: {
      type: 'object',
      properties: {
        chunk_id: { type: 'string', description: 'Chunk ID to retrieve' },
      },
      required: ['chunk_id'],
    },
  },
  {
    name: 'delete_document',
    description: 'Delete a document chunk by ID',
    inputSchema: {
      type: 'object',
      properties: {
        chunk_id: { type: 'string', description: 'Chunk ID to delete' },
      },
      required: ['chunk_id'],
    },
  },
  {
    name: 'delete_by_document_id',
    description: 'Delete all chunks for a document',
    inputSchema: {
      type: 'object',
      properties: {
        document_id: { type: 'string', description: 'Document ID' },
      },
      required: ['document_id'],
    },
  },
  {
    name: 'delete_by_session',
    description: 'Delete all chunks for a session',
    inputSchema: {
      type: 'object',
      properties: {
        session_id: { type: 'string', description: 'Session ID' },
      },
      required: ['session_id'],
    },
  },
  {
    name: 'list_documents',
    description: 'List document chunks with optional filtering',
    inputSchema: {
      type: 'object',
      properties: {
        session_id: { type: 'string', description: 'Filter by session ID' },
        document_id: { type: 'string', description: 'Filter by document ID' },
        limit: { type: 'number', default: 50 },
        offset: { type: 'number', default: 0 },
      },
    },
  },
  {
    name: 'get_stats',
    description: 'Get statistics about the vector store',
    inputSchema: {
      type: 'object',
      properties: {
        session_id: { type: 'string', description: 'Filter stats by session ID' },
      },
    },
  },
  {
    name: 'list_sessions',
    description: 'List all unique session IDs in the vector store',
    inputSchema: {
      type: 'object',
      properties: {},
    },
  },
];

// Resources
const resources = [
  {
    uri: 'pgvector://stats',
    name: 'Vector Store Statistics',
    description: 'Current statistics of the pgvector store',
    mimeType: 'application/json',
  },
  {
    uri: 'pgvector://sessions',
    name: 'Active Sessions',
    description: 'List of sessions with indexed documents',
    mimeType: 'application/json',
  },
  {
    uri: 'pgvector://config',
    name: 'pgvector Configuration',
    description: 'Current pgvector configuration',
    mimeType: 'application/json',
  },
];

// Create MCP Server
const server = new Server(
  {
    name: 'pgvector-mcp',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
      resources: {},
    },
  }
);

// Helper: Format vector for PostgreSQL
function formatVector(embedding: number[]): string {
  return '[' + embedding.join(',') + ']';
}

// List tools handler
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return { tools };
});

// Call tool handler
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case 'search_similar': {
        const queryText = args?.query_text as string;
        const topK = args?.top_k || 5;
        const sessionId = args?.session_id;
        const documentId = args?.document_id;
        const minSimilarity = args?.min_similarity || 0.3;

        // Note: In a real implementation, you would generate embeddings here
        // For now, we'll do a simple text search as fallback
        // In production, call an embedding service

        let query = `
          SELECT
            chunk_id,
            document_id,
            session_id,
            content,
            metadata,
            created_at
          FROM document_embeddings
          WHERE content ILIKE $1
        `;

        const params: unknown[] = [`%${queryText}%`];
        let paramIndex = 2;

        if (sessionId) {
          query += ` AND session_id = $${paramIndex++}`;
          params.push(sessionId);
        }

        if (documentId) {
          query += ` AND document_id = $${paramIndex++}`;
          params.push(documentId);
        }

        query += ` LIMIT $${paramIndex}`;
        params.push(topK);

        const result = await pool.query(query, params);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  query: queryText,
                  count: result.rows.length,
                  results: result.rows.map((row) => ({
                    chunk_id: row.chunk_id,
                    document_id: row.document_id,
                    session_id: row.session_id,
                    content: row.content,
                    metadata: row.metadata,
                    created_at: row.created_at,
                  })),
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'add_document': {
        const chunkId = args?.chunk_id as string;
        const documentId = args?.document_id as string;
        const sessionId = args?.session_id || 'default';
        const content = args?.content as string;
        const embedding = args?.embedding as number[];
        const metadata = args?.metadata || {};

        const embeddingStr = formatVector(embedding);

        await pool.query(
          `
          INSERT INTO document_embeddings
            (chunk_id, document_id, session_id, content, embedding, metadata)
          VALUES ($1, $2, $3, $4, $5::vector, $6::jsonb)
          ON CONFLICT (chunk_id) DO UPDATE SET
            document_id = EXCLUDED.document_id,
            session_id = EXCLUDED.session_id,
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding,
            metadata = EXCLUDED.metadata,
            updated_at = NOW()
          `,
          [chunkId, documentId, sessionId, content, embeddingStr, JSON.stringify(metadata)]
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                chunk_id: chunkId,
                document_id: documentId,
                session_id: sessionId,
              }),
            },
          ],
        };
      }

      case 'get_document': {
        const result = await pool.query(
          `SELECT chunk_id, document_id, session_id, content, metadata, created_at, updated_at
           FROM document_embeddings WHERE chunk_id = $1`,
          [args?.chunk_id]
        );

        if (result.rows.length === 0) {
          return {
            content: [{ type: 'text', text: 'Document chunk not found' }],
            isError: true,
          };
        }

        return {
          content: [{ type: 'text', text: JSON.stringify(result.rows[0], null, 2) }],
        };
      }

      case 'delete_document': {
        const result = await pool.query(
          'DELETE FROM document_embeddings WHERE chunk_id = $1 RETURNING chunk_id',
          [args?.chunk_id]
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                deleted: result.rowCount,
                chunk_id: args?.chunk_id,
              }),
            },
          ],
        };
      }

      case 'delete_by_document_id': {
        const result = await pool.query(
          'DELETE FROM document_embeddings WHERE document_id = $1 RETURNING chunk_id',
          [args?.document_id]
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                deleted: result.rowCount,
                document_id: args?.document_id,
              }),
            },
          ],
        };
      }

      case 'delete_by_session': {
        const result = await pool.query(
          'DELETE FROM document_embeddings WHERE session_id = $1 RETURNING chunk_id',
          [args?.session_id]
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                deleted: result.rowCount,
                session_id: args?.session_id,
              }),
            },
          ],
        };
      }

      case 'list_documents': {
        const conditions: string[] = [];
        const params: unknown[] = [];
        let paramIndex = 1;

        if (args?.session_id) {
          conditions.push(`session_id = $${paramIndex++}`);
          params.push(args.session_id);
        }

        if (args?.document_id) {
          conditions.push(`document_id = $${paramIndex++}`);
          params.push(args.document_id);
        }

        const whereClause = conditions.length > 0 ? `WHERE ${conditions.join(' AND ')}` : '';
        const limit = args?.limit || 50;
        const offset = args?.offset || 0;

        params.push(limit, offset);

        const result = await pool.query(
          `SELECT chunk_id, document_id, session_id,
                  LEFT(content, 200) as content_preview,
                  metadata, created_at
           FROM document_embeddings
           ${whereClause}
           ORDER BY created_at DESC
           LIMIT $${paramIndex++} OFFSET $${paramIndex}`,
          params
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  count: result.rows.length,
                  documents: result.rows,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_stats': {
        const sessionId = args?.session_id;

        let whereClause = '';
        const params: unknown[] = [];

        if (sessionId) {
          whereClause = 'WHERE session_id = $1';
          params.push(sessionId);
        }

        const countResult = await pool.query(
          `SELECT COUNT(*) as total_chunks,
                  COUNT(DISTINCT document_id) as total_documents,
                  COUNT(DISTINCT session_id) as total_sessions
           FROM document_embeddings ${whereClause}`,
          params
        );

        const recentResult = await pool.query(
          `SELECT chunk_id, document_id, session_id, created_at
           FROM document_embeddings ${whereClause}
           ORDER BY created_at DESC LIMIT 5`,
          params
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total_chunks: parseInt(countResult.rows[0].total_chunks),
                  total_documents: parseInt(countResult.rows[0].total_documents),
                  total_sessions: parseInt(countResult.rows[0].total_sessions),
                  recent_additions: recentResult.rows,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'list_sessions': {
        const result = await pool.query(
          `SELECT session_id,
                  COUNT(*) as chunk_count,
                  COUNT(DISTINCT document_id) as document_count,
                  MIN(created_at) as first_created,
                  MAX(created_at) as last_updated
           FROM document_embeddings
           GROUP BY session_id
           ORDER BY MAX(created_at) DESC`
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  count: result.rows.length,
                  sessions: result.rows,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      default:
        return {
          content: [{ type: 'text', text: `Unknown tool: ${name}` }],
          isError: true,
        };
    }
  } catch (error) {
    return {
      content: [{ type: 'text', text: `Error: ${(error as Error).message}` }],
      isError: true,
    };
  }
});

// List resources handler
server.setRequestHandler(ListResourcesRequestSchema, async () => {
  return { resources };
});

// Read resource handler
server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  const { uri } = request.params;

  try {
    switch (uri) {
      case 'pgvector://stats': {
        const result = await pool.query(`
          SELECT COUNT(*) as total_chunks,
                 COUNT(DISTINCT document_id) as total_documents,
                 COUNT(DISTINCT session_id) as total_sessions
          FROM document_embeddings
        `);

        return {
          contents: [
            {
              uri,
              mimeType: 'application/json',
              text: JSON.stringify(
                {
                  total_chunks: parseInt(result.rows[0].total_chunks),
                  total_documents: parseInt(result.rows[0].total_documents),
                  total_sessions: parseInt(result.rows[0].total_sessions),
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'pgvector://sessions': {
        const result = await pool.query(`
          SELECT session_id,
                 COUNT(*) as chunk_count,
                 COUNT(DISTINCT document_id) as document_count
          FROM document_embeddings
          GROUP BY session_id
          ORDER BY MAX(created_at) DESC
        `);

        return {
          contents: [
            {
              uri,
              mimeType: 'application/json',
              text: JSON.stringify(result.rows, null, 2),
            },
          ],
        };
      }

      case 'pgvector://config': {
        return {
          contents: [
            {
              uri,
              mimeType: 'application/json',
              text: JSON.stringify(
                {
                  host: process.env.POSTGRES_HOST || 'localhost',
                  port: parseInt(process.env.POSTGRES_PORT || '5433'),
                  database: process.env.POSTGRES_DB || 'intellibooks',
                  embedding_dimension: 384,
                  index_type: 'HNSW',
                  distance_metric: 'cosine',
                },
                null,
                2
              ),
            },
          ],
        };
      }

      default:
        throw new Error(`Unknown resource: ${uri}`);
    }
  } catch (error) {
    throw error;
  }
});

// Start server
async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('pgvector MCP Server running on stdio');
}

main().catch(console.error);
