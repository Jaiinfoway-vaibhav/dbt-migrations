/**
 * Local FileSystem MCP Server
 *
 * Provides local filesystem operations through MCP protocol.
 * Allows AI agents to read, search, and browse local files.
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import * as fs from 'fs/promises';
import * as path from 'path';
import { glob } from 'glob';
import * as mimeTypes from 'mime-types';

// Configuration
const BASE_PATH = process.env.FS_BASE_PATH || process.cwd();
const MAX_FILE_SIZE = parseInt(process.env.FS_MAX_FILE_SIZE || '10485760'); // 10MB default
const ALLOWED_EXTENSIONS = (process.env.FS_ALLOWED_EXTENSIONS || '').split(',').filter(Boolean);

// Security: Ensure path is within base path
function securePath(inputPath: string): string {
  const resolved = path.resolve(BASE_PATH, inputPath);
  if (!resolved.startsWith(path.resolve(BASE_PATH))) {
    throw new Error('Access denied: Path outside base directory');
  }
  return resolved;
}

// Tool definitions
const tools = [
  {
    name: 'list_directory',
    description: 'List files and directories in a given path',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: 'Directory path (relative to base)' },
        recursive: { type: 'boolean', default: false, description: 'List recursively' },
        includeHidden: { type: 'boolean', default: false, description: 'Include hidden files' },
      },
    },
  },
  {
    name: 'read_file',
    description: 'Read the contents of a file',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: 'File path (relative to base)' },
        encoding: { type: 'string', default: 'utf-8', description: 'File encoding' },
        maxLines: { type: 'number', description: 'Maximum lines to read (for large files)' },
      },
      required: ['path'],
    },
  },
  {
    name: 'search_files',
    description: 'Search for files matching a glob pattern',
    inputSchema: {
      type: 'object',
      properties: {
        pattern: { type: 'string', description: 'Glob pattern (e.g., "**/*.ts")' },
        path: { type: 'string', description: 'Base path for search (relative to base)' },
      },
      required: ['pattern'],
    },
  },
  {
    name: 'search_content',
    description: 'Search for text content within files',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', description: 'Text to search for' },
        pattern: { type: 'string', default: '**/*', description: 'Glob pattern for files to search' },
        path: { type: 'string', description: 'Base path for search' },
        caseSensitive: { type: 'boolean', default: false },
        maxResults: { type: 'number', default: 50 },
      },
      required: ['query'],
    },
  },
  {
    name: 'get_file_info',
    description: 'Get metadata about a file or directory',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: 'File or directory path' },
      },
      required: ['path'],
    },
  },
  {
    name: 'write_file',
    description: 'Write content to a file (creates if not exists)',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: 'File path (relative to base)' },
        content: { type: 'string', description: 'Content to write' },
        append: { type: 'boolean', default: false, description: 'Append instead of overwrite' },
      },
      required: ['path', 'content'],
    },
  },
  {
    name: 'create_directory',
    description: 'Create a new directory',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: 'Directory path to create' },
        recursive: { type: 'boolean', default: true, description: 'Create parent directories' },
      },
      required: ['path'],
    },
  },
  {
    name: 'delete_file',
    description: 'Delete a file or empty directory',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: 'Path to delete' },
      },
      required: ['path'],
    },
  },
  {
    name: 'copy_file',
    description: 'Copy a file to a new location',
    inputSchema: {
      type: 'object',
      properties: {
        source: { type: 'string', description: 'Source file path' },
        destination: { type: 'string', description: 'Destination path' },
      },
      required: ['source', 'destination'],
    },
  },
  {
    name: 'move_file',
    description: 'Move or rename a file',
    inputSchema: {
      type: 'object',
      properties: {
        source: { type: 'string', description: 'Source file path' },
        destination: { type: 'string', description: 'Destination path' },
      },
      required: ['source', 'destination'],
    },
  },
];

// Resources
const resources = [
  {
    uri: 'fs://config',
    name: 'Filesystem Configuration',
    description: 'Current filesystem MCP configuration',
    mimeType: 'application/json',
  },
  {
    uri: 'fs://base',
    name: 'Base Directory',
    description: 'List of files in the base directory',
    mimeType: 'application/json',
  },
];

// Create MCP Server
const server = new Server(
  {
    name: 'localfs-mcp',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
      resources: {},
    },
  }
);

// List tools handler
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return { tools };
});

// Call tool handler
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case 'list_directory': {
        const dirPath = securePath(args?.path || '.');
        const recursive = args?.recursive || false;
        const includeHidden = args?.includeHidden || false;

        if (recursive) {
          const pattern = includeHidden ? '**/*' : '**/[!.]*';
          const files = await glob(pattern, {
            cwd: dirPath,
            dot: includeHidden,
            nodir: false,
            stat: true,
            withFileTypes: true,
          });

          const results = files.map((f) => ({
            name: f.name,
            path: f.relative(),
            isDirectory: f.isDirectory(),
          }));

          return {
            content: [{ type: 'text', text: JSON.stringify(results, null, 2) }],
          };
        } else {
          const entries = await fs.readdir(dirPath, { withFileTypes: true });
          const results = entries
            .filter((e) => includeHidden || !e.name.startsWith('.'))
            .map((e) => ({
              name: e.name,
              isDirectory: e.isDirectory(),
              isFile: e.isFile(),
              isSymlink: e.isSymbolicLink(),
            }));

          return {
            content: [{ type: 'text', text: JSON.stringify(results, null, 2) }],
          };
        }
      }

      case 'read_file': {
        const filePath = securePath(args?.path);
        const encoding = (args?.encoding || 'utf-8') as BufferEncoding;
        const maxLines = args?.maxLines;

        // Check file size
        const stats = await fs.stat(filePath);
        if (stats.size > MAX_FILE_SIZE) {
          return {
            content: [
              {
                type: 'text',
                text: `File too large (${stats.size} bytes). Max: ${MAX_FILE_SIZE} bytes`,
              },
            ],
            isError: true,
          };
        }

        // Check extension if restrictions are set
        if (ALLOWED_EXTENSIONS.length > 0) {
          const ext = path.extname(filePath).toLowerCase();
          if (!ALLOWED_EXTENSIONS.includes(ext)) {
            return {
              content: [{ type: 'text', text: `File extension not allowed: ${ext}` }],
              isError: true,
            };
          }
        }

        let content = await fs.readFile(filePath, encoding);

        if (maxLines) {
          const lines = content.split('\n').slice(0, maxLines);
          content = lines.join('\n');
          if (lines.length === maxLines) {
            content += `\n... (truncated at ${maxLines} lines)`;
          }
        }

        const mimeType = mimeTypes.lookup(filePath) || 'text/plain';

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  path: args?.path,
                  mimeType,
                  size: stats.size,
                  content,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'search_files': {
        const pattern = args?.pattern as string;
        const basePath = securePath(args?.path || '.');

        const files = await glob(pattern, {
          cwd: basePath,
          nodir: true,
          absolute: false,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  pattern,
                  basePath: args?.path || '.',
                  count: files.length,
                  files: files.slice(0, 100), // Limit results
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'search_content': {
        const query = args?.query as string;
        const pattern = args?.pattern || '**/*';
        const basePath = securePath(args?.path || '.');
        const caseSensitive = args?.caseSensitive || false;
        const maxResults = args?.maxResults || 50;

        const files = await glob(pattern, {
          cwd: basePath,
          nodir: true,
          absolute: true,
        });

        const results: Array<{
          file: string;
          line: number;
          content: string;
        }> = [];

        const searchRegex = caseSensitive
          ? new RegExp(query, 'g')
          : new RegExp(query, 'gi');

        for (const file of files) {
          if (results.length >= maxResults) break;

          try {
            const stats = await fs.stat(file);
            if (stats.size > MAX_FILE_SIZE) continue;

            const content = await fs.readFile(file, 'utf-8');
            const lines = content.split('\n');

            for (let i = 0; i < lines.length && results.length < maxResults; i++) {
              if (searchRegex.test(lines[i])) {
                results.push({
                  file: path.relative(basePath, file),
                  line: i + 1,
                  content: lines[i].trim().substring(0, 200),
                });
              }
              searchRegex.lastIndex = 0; // Reset regex
            }
          } catch {
            // Skip files that can't be read
          }
        }

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  query,
                  pattern,
                  resultCount: results.length,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_file_info': {
        const filePath = securePath(args?.path);
        const stats = await fs.stat(filePath);

        const info = {
          path: args?.path,
          absolutePath: filePath,
          isFile: stats.isFile(),
          isDirectory: stats.isDirectory(),
          isSymlink: stats.isSymbolicLink(),
          size: stats.size,
          created: stats.birthtime.toISOString(),
          modified: stats.mtime.toISOString(),
          accessed: stats.atime.toISOString(),
          mimeType: stats.isFile() ? mimeTypes.lookup(filePath) || 'unknown' : null,
          extension: stats.isFile() ? path.extname(filePath) : null,
        };

        return {
          content: [{ type: 'text', text: JSON.stringify(info, null, 2) }],
        };
      }

      case 'write_file': {
        const filePath = securePath(args?.path);
        const content = args?.content as string;
        const append = args?.append || false;

        // Ensure directory exists
        await fs.mkdir(path.dirname(filePath), { recursive: true });

        if (append) {
          await fs.appendFile(filePath, content, 'utf-8');
        } else {
          await fs.writeFile(filePath, content, 'utf-8');
        }

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                path: args?.path,
                operation: append ? 'appended' : 'written',
                bytes: content.length,
              }),
            },
          ],
        };
      }

      case 'create_directory': {
        const dirPath = securePath(args?.path);
        const recursive = args?.recursive !== false;

        await fs.mkdir(dirPath, { recursive });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                path: args?.path,
                created: true,
              }),
            },
          ],
        };
      }

      case 'delete_file': {
        const filePath = securePath(args?.path);
        const stats = await fs.stat(filePath);

        if (stats.isDirectory()) {
          await fs.rmdir(filePath);
        } else {
          await fs.unlink(filePath);
        }

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                path: args?.path,
                deleted: true,
              }),
            },
          ],
        };
      }

      case 'copy_file': {
        const sourcePath = securePath(args?.source);
        const destPath = securePath(args?.destination);

        // Ensure destination directory exists
        await fs.mkdir(path.dirname(destPath), { recursive: true });
        await fs.copyFile(sourcePath, destPath);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                source: args?.source,
                destination: args?.destination,
                copied: true,
              }),
            },
          ],
        };
      }

      case 'move_file': {
        const sourcePath = securePath(args?.source);
        const destPath = securePath(args?.destination);

        // Ensure destination directory exists
        await fs.mkdir(path.dirname(destPath), { recursive: true });
        await fs.rename(sourcePath, destPath);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                source: args?.source,
                destination: args?.destination,
                moved: true,
              }),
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
      case 'fs://config': {
        return {
          contents: [
            {
              uri,
              mimeType: 'application/json',
              text: JSON.stringify(
                {
                  basePath: BASE_PATH,
                  maxFileSize: MAX_FILE_SIZE,
                  allowedExtensions:
                    ALLOWED_EXTENSIONS.length > 0 ? ALLOWED_EXTENSIONS : 'all',
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'fs://base': {
        const entries = await fs.readdir(BASE_PATH, { withFileTypes: true });
        const files = entries.map((e) => ({
          name: e.name,
          isDirectory: e.isDirectory(),
          isFile: e.isFile(),
        }));

        return {
          contents: [
            {
              uri,
              mimeType: 'application/json',
              text: JSON.stringify(
                {
                  basePath: BASE_PATH,
                  entries: files,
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
  console.error(`Local FileSystem MCP Server running on stdio (base: ${BASE_PATH})`);
}

main().catch(console.error);
