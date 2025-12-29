/**
 * Kaggle MCP Server
 *
 * Provides Kaggle operations through MCP protocol using the Kaggle API
 *
 * Environment variables:
 * - KAGGLE_USERNAME: Kaggle username
 * - KAGGLE_KEY: Kaggle API key
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { spawn } from 'child_process';
import { promisify } from 'util';
import * as fs from 'fs/promises';
import * as path from 'path';
import * as os from 'os';

// Configuration
const config = {
  username: process.env.KAGGLE_USERNAME || '',
  key: process.env.KAGGLE_KEY || '',
  downloadPath: process.env.KAGGLE_DOWNLOAD_PATH || path.join(os.tmpdir(), 'kaggle-downloads'),
};

// Helper to run Kaggle CLI commands
async function runKaggleCommand(args: string[]): Promise<{ stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const env = {
      ...process.env,
      KAGGLE_USERNAME: config.username,
      KAGGLE_KEY: config.key,
    };

    const proc = spawn('kaggle', args, { env, shell: true });
    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (data) => {
      stdout += data.toString();
    });

    proc.stderr.on('data', (data) => {
      stderr += data.toString();
    });

    proc.on('close', (code) => {
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject(new Error(`Kaggle command failed: ${stderr || stdout}`));
      }
    });

    proc.on('error', (err) => {
      reject(err);
    });
  });
}

// Helper to make HTTP requests to Kaggle API
async function kaggleApiRequest(
  endpoint: string,
  method: string = 'GET',
  body?: unknown
): Promise<unknown> {
  const baseUrl = 'https://www.kaggle.com/api/v1';
  const auth = Buffer.from(`${config.username}:${config.key}`).toString('base64');

  const response = await fetch(`${baseUrl}${endpoint}`, {
    method,
    headers: {
      Authorization: `Basic ${auth}`,
      'Content-Type': 'application/json',
    },
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Kaggle API error: ${response.status} - ${text}`);
  }

  return response.json();
}

// Tool definitions
const tools = [
  {
    name: 'list_datasets',
    description: 'List Kaggle datasets with optional search',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        sortBy: {
          type: 'string',
          enum: ['hottest', 'votes', 'updated', 'active'],
          default: 'hottest',
        },
        page: { type: 'number', description: 'Page number', default: 1 },
        pageSize: { type: 'number', description: 'Results per page', default: 20 },
        user: { type: 'string', description: 'Filter by user/owner' },
        license: { type: 'string', description: 'Filter by license type' },
        tags: { type: 'array', items: { type: 'string' }, description: 'Filter by tags' },
      },
    },
  },
  {
    name: 'get_dataset',
    description: 'Get details about a specific dataset',
    inputSchema: {
      type: 'object',
      properties: {
        owner: { type: 'string', description: 'Dataset owner username' },
        dataset: { type: 'string', description: 'Dataset name (slug)' },
      },
      required: ['owner', 'dataset'],
    },
  },
  {
    name: 'download_dataset',
    description: 'Download a dataset to local storage',
    inputSchema: {
      type: 'object',
      properties: {
        owner: { type: 'string', description: 'Dataset owner username' },
        dataset: { type: 'string', description: 'Dataset name (slug)' },
        path: { type: 'string', description: 'Download path (optional)' },
        unzip: { type: 'boolean', description: 'Unzip after download', default: true },
      },
      required: ['owner', 'dataset'],
    },
  },
  {
    name: 'list_dataset_files',
    description: 'List files in a dataset',
    inputSchema: {
      type: 'object',
      properties: {
        owner: { type: 'string', description: 'Dataset owner username' },
        dataset: { type: 'string', description: 'Dataset name (slug)' },
      },
      required: ['owner', 'dataset'],
    },
  },
  {
    name: 'list_competitions',
    description: 'List Kaggle competitions',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        category: {
          type: 'string',
          enum: ['all', 'featured', 'research', 'recruitment', 'gettingStarted', 'playground'],
        },
        sortBy: { type: 'string', enum: ['latestDeadline', 'recentlyCreated', 'numberOfTeams', 'prize'] },
        page: { type: 'number', default: 1 },
        pageSize: { type: 'number', default: 20 },
      },
    },
  },
  {
    name: 'get_competition',
    description: 'Get details about a specific competition',
    inputSchema: {
      type: 'object',
      properties: {
        competition: { type: 'string', description: 'Competition ID or slug' },
      },
      required: ['competition'],
    },
  },
  {
    name: 'list_competition_files',
    description: 'List files for a competition',
    inputSchema: {
      type: 'object',
      properties: {
        competition: { type: 'string', description: 'Competition ID or slug' },
      },
      required: ['competition'],
    },
  },
  {
    name: 'download_competition',
    description: 'Download competition files',
    inputSchema: {
      type: 'object',
      properties: {
        competition: { type: 'string', description: 'Competition ID or slug' },
        path: { type: 'string', description: 'Download path (optional)' },
        file: { type: 'string', description: 'Specific file to download (optional)' },
      },
      required: ['competition'],
    },
  },
  {
    name: 'submit_competition',
    description: 'Submit to a competition',
    inputSchema: {
      type: 'object',
      properties: {
        competition: { type: 'string', description: 'Competition ID or slug' },
        file: { type: 'string', description: 'Path to submission file' },
        message: { type: 'string', description: 'Submission message' },
      },
      required: ['competition', 'file', 'message'],
    },
  },
  {
    name: 'list_submissions',
    description: 'List your submissions to a competition',
    inputSchema: {
      type: 'object',
      properties: {
        competition: { type: 'string', description: 'Competition ID or slug' },
      },
      required: ['competition'],
    },
  },
  {
    name: 'list_kernels',
    description: 'List Kaggle notebooks/kernels',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        sortBy: { type: 'string', enum: ['hotness', 'commentCount', 'dateCreated', 'dateRun', 'voteCount'] },
        page: { type: 'number', default: 1 },
        pageSize: { type: 'number', default: 20 },
        language: { type: 'string', enum: ['all', 'python', 'r', 'sqlite', 'julia'] },
        kernelType: { type: 'string', enum: ['all', 'script', 'notebook'] },
        outputType: { type: 'string', enum: ['all', 'visualization', 'data'] },
      },
    },
  },
  {
    name: 'get_kernel',
    description: 'Get kernel/notebook details and source',
    inputSchema: {
      type: 'object',
      properties: {
        owner: { type: 'string', description: 'Kernel owner username' },
        kernel: { type: 'string', description: 'Kernel name (slug)' },
      },
      required: ['owner', 'kernel'],
    },
  },
  {
    name: 'list_leaderboard',
    description: 'Get competition leaderboard',
    inputSchema: {
      type: 'object',
      properties: {
        competition: { type: 'string', description: 'Competition ID or slug' },
      },
      required: ['competition'],
    },
  },
  {
    name: 'list_models',
    description: 'List Kaggle models',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        sortBy: { type: 'string', enum: ['hotness', 'downloadCount', 'voteCount'] },
        owner: { type: 'string', description: 'Filter by owner' },
        page: { type: 'number', default: 1 },
        pageSize: { type: 'number', default: 20 },
      },
    },
  },
];

// Create MCP Server
const server = new Server(
  {
    name: 'kaggle-mcp',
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
        uri: 'kaggle://config',
        name: 'Kaggle Configuration',
        description: 'Current Kaggle configuration (without secrets)',
        mimeType: 'application/json',
      },
    ],
  };
});

// Read resource handler
server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  const { uri } = request.params;

  if (uri === 'kaggle://config') {
    return {
      contents: [
        {
          uri,
          mimeType: 'application/json',
          text: JSON.stringify(
            {
              username: config.username,
              downloadPath: config.downloadPath,
              authenticated: !!(config.username && config.key),
            },
            null,
            2
          ),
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
      case 'list_datasets': {
        const params = new URLSearchParams();
        if (args?.search) params.append('search', args.search as string);
        if (args?.sortBy) params.append('sortBy', args.sortBy as string);
        if (args?.page) params.append('page', String(args.page));
        if (args?.user) params.append('user', args.user as string);

        const data = await kaggleApiRequest(`/datasets/list?${params.toString()}`);
        return {
          content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
        };
      }

      case 'get_dataset': {
        const owner = args?.owner as string;
        const dataset = args?.dataset as string;

        // Try CLI first, fall back to API
        try {
          const { stdout } = await runKaggleCommand([
            'datasets',
            'metadata',
            '-d',
            `${owner}/${dataset}`,
          ]);
          return {
            content: [{ type: 'text', text: stdout }],
          };
        } catch {
          const data = await kaggleApiRequest(`/datasets/view/${owner}/${dataset}`);
          return {
            content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
          };
        }
      }

      case 'download_dataset': {
        const owner = args?.owner as string;
        const dataset = args?.dataset as string;
        const downloadPath = (args?.path as string) || path.join(config.downloadPath, `${owner}-${dataset}`);
        const unzip = args?.unzip !== false;

        // Ensure download directory exists
        await fs.mkdir(downloadPath, { recursive: true });

        const cmdArgs = ['datasets', 'download', '-d', `${owner}/${dataset}`, '-p', downloadPath];
        if (unzip) cmdArgs.push('--unzip');

        const { stdout } = await runKaggleCommand(cmdArgs);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success: true,
                  message: stdout,
                  path: downloadPath,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'list_dataset_files': {
        const owner = args?.owner as string;
        const dataset = args?.dataset as string;

        const { stdout } = await runKaggleCommand(['datasets', 'files', '-d', `${owner}/${dataset}`]);

        return {
          content: [{ type: 'text', text: stdout }],
        };
      }

      case 'list_competitions': {
        const params = new URLSearchParams();
        if (args?.search) params.append('search', args.search as string);
        if (args?.category) params.append('category', args.category as string);
        if (args?.sortBy) params.append('sortBy', args.sortBy as string);
        if (args?.page) params.append('page', String(args.page));

        const data = await kaggleApiRequest(`/competitions/list?${params.toString()}`);
        return {
          content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
        };
      }

      case 'get_competition': {
        const competition = args?.competition as string;
        const data = await kaggleApiRequest(`/competitions/data/view/${competition}`);
        return {
          content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
        };
      }

      case 'list_competition_files': {
        const competition = args?.competition as string;
        const { stdout } = await runKaggleCommand(['competitions', 'files', '-c', competition]);
        return {
          content: [{ type: 'text', text: stdout }],
        };
      }

      case 'download_competition': {
        const competition = args?.competition as string;
        const downloadPath = (args?.path as string) || path.join(config.downloadPath, competition);

        await fs.mkdir(downloadPath, { recursive: true });

        const cmdArgs = ['competitions', 'download', '-c', competition, '-p', downloadPath];
        if (args?.file) cmdArgs.push('-f', args.file as string);

        const { stdout } = await runKaggleCommand(cmdArgs);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success: true,
                  message: stdout,
                  path: downloadPath,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'submit_competition': {
        const competition = args?.competition as string;
        const file = args?.file as string;
        const message = args?.message as string;

        const { stdout } = await runKaggleCommand([
          'competitions',
          'submit',
          '-c',
          competition,
          '-f',
          file,
          '-m',
          message,
        ]);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, message: stdout }, null, 2),
            },
          ],
        };
      }

      case 'list_submissions': {
        const competition = args?.competition as string;
        const { stdout } = await runKaggleCommand(['competitions', 'submissions', '-c', competition]);
        return {
          content: [{ type: 'text', text: stdout }],
        };
      }

      case 'list_kernels': {
        const params = new URLSearchParams();
        if (args?.search) params.append('search', args.search as string);
        if (args?.sortBy) params.append('sortBy', args.sortBy as string);
        if (args?.page) params.append('page', String(args.page));
        if (args?.language) params.append('language', args.language as string);
        if (args?.kernelType) params.append('kernelType', args.kernelType as string);

        const data = await kaggleApiRequest(`/kernels/list?${params.toString()}`);
        return {
          content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
        };
      }

      case 'get_kernel': {
        const owner = args?.owner as string;
        const kernel = args?.kernel as string;

        const { stdout } = await runKaggleCommand(['kernels', 'pull', `${owner}/${kernel}`, '-m']);

        return {
          content: [{ type: 'text', text: stdout }],
        };
      }

      case 'list_leaderboard': {
        const competition = args?.competition as string;
        const { stdout } = await runKaggleCommand(['competitions', 'leaderboard', '-c', competition, '-s']);
        return {
          content: [{ type: 'text', text: stdout }],
        };
      }

      case 'list_models': {
        const params = new URLSearchParams();
        if (args?.search) params.append('search', args.search as string);
        if (args?.sortBy) params.append('sortBy', args.sortBy as string);
        if (args?.owner) params.append('owner', args.owner as string);
        if (args?.page) params.append('page', String(args.page));

        const data = await kaggleApiRequest(`/models/list?${params.toString()}`);
        return {
          content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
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
  console.error('Kaggle MCP Server running on stdio');
}

main().catch(console.error);
