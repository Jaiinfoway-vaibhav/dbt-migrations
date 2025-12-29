/**
 * Notion MCP Server
 *
 * Provides Notion operations through MCP protocol
 *
 * Environment variables:
 * - NOTION_API_KEY: Notion integration token
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { Client } from '@notionhq/client';

// Initialize Notion client
const notion = new Client({
  auth: process.env.NOTION_API_KEY,
});

// Tool definitions
const tools = [
  {
    name: 'search',
    description: 'Search across all pages and databases in Notion',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', description: 'Search query' },
        filter: {
          type: 'object',
          properties: {
            property: { type: 'string', enum: ['object'] },
            value: { type: 'string', enum: ['page', 'database'] },
          },
          description: 'Filter by object type',
        },
        sort: {
          type: 'object',
          properties: {
            direction: { type: 'string', enum: ['ascending', 'descending'] },
            timestamp: { type: 'string', enum: ['last_edited_time'] },
          },
        },
        pageSize: { type: 'number', description: 'Number of results', default: 10 },
      },
      required: ['query'],
    },
  },
  {
    name: 'get_page',
    description: 'Get a Notion page by ID',
    inputSchema: {
      type: 'object',
      properties: {
        pageId: { type: 'string', description: 'Page ID' },
      },
      required: ['pageId'],
    },
  },
  {
    name: 'get_page_content',
    description: 'Get the block content of a Notion page',
    inputSchema: {
      type: 'object',
      properties: {
        pageId: { type: 'string', description: 'Page ID' },
        pageSize: { type: 'number', description: 'Number of blocks to fetch', default: 100 },
      },
      required: ['pageId'],
    },
  },
  {
    name: 'create_page',
    description: 'Create a new Notion page',
    inputSchema: {
      type: 'object',
      properties: {
        parentPageId: { type: 'string', description: 'Parent page ID' },
        parentDatabaseId: { type: 'string', description: 'Parent database ID (alternative to parentPageId)' },
        title: { type: 'string', description: 'Page title' },
        content: { type: 'string', description: 'Page content (plain text, will be converted to blocks)' },
        properties: { type: 'object', description: 'Database properties (if creating in a database)' },
      },
      required: ['title'],
    },
  },
  {
    name: 'update_page',
    description: 'Update a Notion page properties',
    inputSchema: {
      type: 'object',
      properties: {
        pageId: { type: 'string', description: 'Page ID' },
        properties: { type: 'object', description: 'Properties to update' },
        archived: { type: 'boolean', description: 'Archive or unarchive the page' },
      },
      required: ['pageId'],
    },
  },
  {
    name: 'append_blocks',
    description: 'Append content blocks to a page',
    inputSchema: {
      type: 'object',
      properties: {
        pageId: { type: 'string', description: 'Page ID' },
        content: { type: 'string', description: 'Content to append (plain text)' },
      },
      required: ['pageId', 'content'],
    },
  },
  {
    name: 'get_database',
    description: 'Get a Notion database by ID',
    inputSchema: {
      type: 'object',
      properties: {
        databaseId: { type: 'string', description: 'Database ID' },
      },
      required: ['databaseId'],
    },
  },
  {
    name: 'query_database',
    description: 'Query a Notion database with optional filters',
    inputSchema: {
      type: 'object',
      properties: {
        databaseId: { type: 'string', description: 'Database ID' },
        filter: { type: 'object', description: 'Filter conditions' },
        sorts: { type: 'array', items: { type: 'object' }, description: 'Sort conditions' },
        pageSize: { type: 'number', description: 'Number of results', default: 100 },
      },
      required: ['databaseId'],
    },
  },
  {
    name: 'create_database',
    description: 'Create a new database',
    inputSchema: {
      type: 'object',
      properties: {
        parentPageId: { type: 'string', description: 'Parent page ID' },
        title: { type: 'string', description: 'Database title' },
        properties: {
          type: 'object',
          description: 'Database properties schema',
          additionalProperties: {
            type: 'object',
          },
        },
      },
      required: ['parentPageId', 'title', 'properties'],
    },
  },
  {
    name: 'list_users',
    description: 'List all users in the workspace',
    inputSchema: {
      type: 'object',
      properties: {
        pageSize: { type: 'number', description: 'Number of results', default: 100 },
      },
    },
  },
  {
    name: 'get_user',
    description: 'Get a user by ID',
    inputSchema: {
      type: 'object',
      properties: {
        userId: { type: 'string', description: 'User ID' },
      },
      required: ['userId'],
    },
  },
  {
    name: 'get_comments',
    description: 'Get comments on a page or block',
    inputSchema: {
      type: 'object',
      properties: {
        blockId: { type: 'string', description: 'Block or page ID' },
        pageSize: { type: 'number', description: 'Number of results', default: 100 },
      },
      required: ['blockId'],
    },
  },
  {
    name: 'add_comment',
    description: 'Add a comment to a page',
    inputSchema: {
      type: 'object',
      properties: {
        pageId: { type: 'string', description: 'Page ID' },
        text: { type: 'string', description: 'Comment text' },
      },
      required: ['pageId', 'text'],
    },
  },
];

// Helper function to convert plain text to Notion blocks
function textToBlocks(text: string): Array<{
  object: 'block';
  type: 'paragraph';
  paragraph: {
    rich_text: Array<{
      type: 'text';
      text: { content: string };
    }>;
  };
}> {
  const paragraphs = text.split('\n\n');
  return paragraphs.map((p) => ({
    object: 'block' as const,
    type: 'paragraph' as const,
    paragraph: {
      rich_text: [
        {
          type: 'text' as const,
          text: { content: p },
        },
      ],
    },
  }));
}

// Helper to extract plain text from rich text
function extractPlainText(richText: Array<{ plain_text?: string }>): string {
  return richText.map((rt) => rt.plain_text || '').join('');
}

// Create MCP Server
const server = new Server(
  {
    name: 'notion-mcp',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
      resources: {},
    },
  }
);

// List resources handler
server.setRequestHandler(ListResourcesRequestSchema, async () => {
  return {
    resources: [
      {
        uri: 'notion://me',
        name: 'Current Bot User',
        description: 'Information about the integration bot user',
        mimeType: 'application/json',
      },
    ],
  };
});

// Read resource handler
server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  const { uri } = request.params;

  if (uri === 'notion://me') {
    const me = await notion.users.me({});
    return {
      contents: [
        {
          uri,
          mimeType: 'application/json',
          text: JSON.stringify(me, null, 2),
        },
      ],
    };
  }

  throw new Error(`Unknown resource: ${uri}`);
});

// List tools handler
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return { tools };
});

// Call tool handler
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case 'search': {
        const response = await notion.search({
          query: args?.query as string,
          filter: args?.filter as { property: 'object'; value: 'page' | 'database' } | undefined,
          sort: args?.sort as { direction: 'ascending' | 'descending'; timestamp: 'last_edited_time' } | undefined,
          page_size: (args?.pageSize as number) || 10,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  results: response.results.map((result) => {
                    if ('title' in result) {
                      // Database
                      return {
                        id: result.id,
                        type: 'database',
                        title: result.title.map((t) => t.plain_text).join(''),
                        url: result.url,
                      };
                    } else if ('properties' in result) {
                      // Page
                      const titleProp = Object.values(result.properties).find(
                        (p) => p.type === 'title'
                      );
                      return {
                        id: result.id,
                        type: 'page',
                        title: titleProp && 'title' in titleProp
                          ? titleProp.title.map((t) => t.plain_text).join('')
                          : 'Untitled',
                        url: result.url,
                      };
                    }
                    return { id: (result as { id: string }).id, type: 'unknown' };
                  }),
                  hasMore: response.has_more,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_page': {
        const page = await notion.pages.retrieve({
          page_id: args?.pageId as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(page, null, 2),
            },
          ],
        };
      }

      case 'get_page_content': {
        const blocks = await notion.blocks.children.list({
          block_id: args?.pageId as string,
          page_size: (args?.pageSize as number) || 100,
        });

        // Extract text content from blocks
        const content = blocks.results.map((block) => {
          const b = block as { type: string; [key: string]: unknown };
          const blockContent = b[b.type] as { rich_text?: Array<{ plain_text?: string }> } | undefined;
          if (blockContent?.rich_text) {
            return {
              type: b.type,
              text: extractPlainText(blockContent.rich_text),
            };
          }
          return { type: b.type, text: '' };
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  blocks: content,
                  hasMore: blocks.has_more,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'create_page': {
        let parent: { page_id: string } | { database_id: string };

        if (args?.parentDatabaseId) {
          parent = { database_id: args.parentDatabaseId as string };
        } else if (args?.parentPageId) {
          parent = { page_id: args.parentPageId as string };
        } else {
          throw new Error('Either parentPageId or parentDatabaseId is required');
        }

        const properties = args?.properties as Record<string, unknown> || {};

        // Add title property
        if (args?.parentDatabaseId) {
          // For database pages, use the title property name (usually 'Name' or 'Title')
          properties['Name'] = {
            title: [{ text: { content: args?.title as string } }],
          };
        }

        const page = await notion.pages.create({
          parent,
          properties: args?.parentDatabaseId
            ? properties
            : {
                title: {
                  title: [{ text: { content: args?.title as string } }],
                },
              },
          children: args?.content ? textToBlocks(args.content as string) : undefined,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  id: page.id,
                  url: page.url,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'update_page': {
        const page = await notion.pages.update({
          page_id: args?.pageId as string,
          properties: args?.properties as Record<string, unknown> || {},
          archived: args?.archived as boolean | undefined,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  id: page.id,
                  url: page.url,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'append_blocks': {
        const blocks = textToBlocks(args?.content as string);

        await notion.blocks.children.append({
          block_id: args?.pageId as string,
          children: blocks,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, blocksAdded: blocks.length }, null, 2),
            },
          ],
        };
      }

      case 'get_database': {
        const database = await notion.databases.retrieve({
          database_id: args?.databaseId as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(database, null, 2),
            },
          ],
        };
      }

      case 'query_database': {
        const response = await notion.databases.query({
          database_id: args?.databaseId as string,
          filter: args?.filter as Parameters<typeof notion.databases.query>[0]['filter'],
          sorts: args?.sorts as Parameters<typeof notion.databases.query>[0]['sorts'],
          page_size: (args?.pageSize as number) || 100,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  results: response.results.map((page) => {
                    if ('properties' in page) {
                      return {
                        id: page.id,
                        url: page.url,
                        properties: page.properties,
                      };
                    }
                    return { id: page.id };
                  }),
                  hasMore: response.has_more,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'create_database': {
        const database = await notion.databases.create({
          parent: { page_id: args?.parentPageId as string },
          title: [{ type: 'text', text: { content: args?.title as string } }],
          properties: args?.properties as Record<string, Parameters<typeof notion.databases.create>[0]['properties'][string]>,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  id: database.id,
                  url: database.url,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'list_users': {
        const response = await notion.users.list({
          page_size: (args?.pageSize as number) || 100,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  users: response.results.map((user) => ({
                    id: user.id,
                    name: user.name,
                    type: user.type,
                    avatarUrl: user.avatar_url,
                  })),
                  hasMore: response.has_more,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_user': {
        const user = await notion.users.retrieve({
          user_id: args?.userId as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  id: user.id,
                  name: user.name,
                  type: user.type,
                  avatarUrl: user.avatar_url,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_comments': {
        const response = await notion.comments.list({
          block_id: args?.blockId as string,
          page_size: (args?.pageSize as number) || 100,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  comments: response.results.map((comment) => ({
                    id: comment.id,
                    text: comment.rich_text.map((rt) => rt.plain_text).join(''),
                    createdTime: comment.created_time,
                    createdBy: comment.created_by,
                  })),
                  hasMore: response.has_more,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'add_comment': {
        const comment = await notion.comments.create({
          parent: { page_id: args?.pageId as string },
          rich_text: [{ type: 'text', text: { content: args?.text as string } }],
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  id: comment.id,
                  createdTime: comment.created_time,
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
    const errorMessage = error instanceof Error ? error.message : String(error);
    return {
      content: [{ type: 'text', text: `Error: ${errorMessage}` }],
      isError: true,
    };
  }
});

// Start server
async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('Notion MCP Server running on stdio');
}

main().catch(console.error);
