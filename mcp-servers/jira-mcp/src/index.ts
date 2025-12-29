/**
 * Jira MCP Server
 *
 * Provides Jira operations through MCP protocol
 *
 * Environment variables:
 * - JIRA_HOST: Jira instance URL (e.g., https://your-domain.atlassian.net)
 * - JIRA_EMAIL: User email for authentication
 * - JIRA_API_TOKEN: API token for authentication
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { Version3Client } from 'jira.js';

// Configuration
const config = {
  host: process.env.JIRA_HOST || '',
  email: process.env.JIRA_EMAIL || '',
  apiToken: process.env.JIRA_API_TOKEN || '',
};

// Initialize Jira client
const jira = new Version3Client({
  host: config.host,
  authentication: {
    basic: {
      email: config.email,
      apiToken: config.apiToken,
    },
  },
});

// Tool definitions
const tools = [
  {
    name: 'create_issue',
    description: 'Create a new Jira issue',
    inputSchema: {
      type: 'object',
      properties: {
        project: { type: 'string', description: 'Project key (e.g., PROJ)' },
        summary: { type: 'string', description: 'Issue summary/title' },
        description: { type: 'string', description: 'Issue description' },
        issueType: { type: 'string', description: 'Issue type (e.g., Bug, Story, Task)', default: 'Task' },
        priority: { type: 'string', description: 'Priority (e.g., High, Medium, Low)' },
        assignee: { type: 'string', description: 'Assignee account ID' },
        labels: { type: 'array', items: { type: 'string' }, description: 'Labels to add' },
        components: { type: 'array', items: { type: 'string' }, description: 'Component names' },
      },
      required: ['project', 'summary', 'issueType'],
    },
  },
  {
    name: 'get_issue',
    description: 'Get details of a specific Jira issue',
    inputSchema: {
      type: 'object',
      properties: {
        issueKey: { type: 'string', description: 'Issue key (e.g., PROJ-123)' },
        expand: { type: 'string', description: 'Fields to expand (e.g., changelog, comments)' },
      },
      required: ['issueKey'],
    },
  },
  {
    name: 'update_issue',
    description: 'Update an existing Jira issue',
    inputSchema: {
      type: 'object',
      properties: {
        issueKey: { type: 'string', description: 'Issue key (e.g., PROJ-123)' },
        summary: { type: 'string', description: 'New summary' },
        description: { type: 'string', description: 'New description' },
        priority: { type: 'string', description: 'New priority' },
        assignee: { type: 'string', description: 'New assignee account ID' },
        labels: { type: 'array', items: { type: 'string' }, description: 'New labels' },
      },
      required: ['issueKey'],
    },
  },
  {
    name: 'transition_issue',
    description: 'Transition an issue to a new status',
    inputSchema: {
      type: 'object',
      properties: {
        issueKey: { type: 'string', description: 'Issue key (e.g., PROJ-123)' },
        transitionId: { type: 'string', description: 'Transition ID' },
        transitionName: { type: 'string', description: 'Transition name (e.g., "Done", "In Progress")' },
        comment: { type: 'string', description: 'Comment to add with transition' },
      },
      required: ['issueKey'],
    },
  },
  {
    name: 'add_comment',
    description: 'Add a comment to a Jira issue',
    inputSchema: {
      type: 'object',
      properties: {
        issueKey: { type: 'string', description: 'Issue key (e.g., PROJ-123)' },
        body: { type: 'string', description: 'Comment body' },
      },
      required: ['issueKey', 'body'],
    },
  },
  {
    name: 'search_issues',
    description: 'Search for issues using JQL',
    inputSchema: {
      type: 'object',
      properties: {
        jql: { type: 'string', description: 'JQL query string' },
        maxResults: { type: 'number', description: 'Maximum results to return', default: 50 },
        startAt: { type: 'number', description: 'Starting index', default: 0 },
        fields: { type: 'array', items: { type: 'string' }, description: 'Fields to return' },
      },
      required: ['jql'],
    },
  },
  {
    name: 'get_transitions',
    description: 'Get available transitions for an issue',
    inputSchema: {
      type: 'object',
      properties: {
        issueKey: { type: 'string', description: 'Issue key (e.g., PROJ-123)' },
      },
      required: ['issueKey'],
    },
  },
  {
    name: 'list_projects',
    description: 'List all accessible Jira projects',
    inputSchema: {
      type: 'object',
      properties: {
        maxResults: { type: 'number', description: 'Maximum results', default: 50 },
        startAt: { type: 'number', description: 'Starting index', default: 0 },
      },
    },
  },
  {
    name: 'get_project',
    description: 'Get details of a specific project',
    inputSchema: {
      type: 'object',
      properties: {
        projectKey: { type: 'string', description: 'Project key (e.g., PROJ)' },
      },
      required: ['projectKey'],
    },
  },
  {
    name: 'assign_issue',
    description: 'Assign an issue to a user',
    inputSchema: {
      type: 'object',
      properties: {
        issueKey: { type: 'string', description: 'Issue key (e.g., PROJ-123)' },
        accountId: { type: 'string', description: 'User account ID (use "-1" for unassigned)' },
      },
      required: ['issueKey', 'accountId'],
    },
  },
  {
    name: 'get_user',
    description: 'Get user information',
    inputSchema: {
      type: 'object',
      properties: {
        accountId: { type: 'string', description: 'User account ID' },
      },
      required: ['accountId'],
    },
  },
  {
    name: 'search_users',
    description: 'Search for users',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', description: 'Search query (name or email)' },
        maxResults: { type: 'number', description: 'Maximum results', default: 50 },
      },
      required: ['query'],
    },
  },
  {
    name: 'link_issues',
    description: 'Create a link between two issues',
    inputSchema: {
      type: 'object',
      properties: {
        inwardIssue: { type: 'string', description: 'Inward issue key' },
        outwardIssue: { type: 'string', description: 'Outward issue key' },
        linkType: { type: 'string', description: 'Link type name (e.g., "Blocks", "Relates")' },
        comment: { type: 'string', description: 'Comment to add' },
      },
      required: ['inwardIssue', 'outwardIssue', 'linkType'],
    },
  },
  {
    name: 'get_sprint_issues',
    description: 'Get issues in a sprint',
    inputSchema: {
      type: 'object',
      properties: {
        sprintId: { type: 'number', description: 'Sprint ID' },
        maxResults: { type: 'number', description: 'Maximum results', default: 50 },
      },
      required: ['sprintId'],
    },
  },
];

// Create MCP Server
const server = new Server(
  {
    name: 'jira-mcp',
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
        uri: 'jira://projects',
        name: 'Jira Projects',
        description: 'List of all accessible Jira projects',
        mimeType: 'application/json',
      },
      {
        uri: 'jira://myself',
        name: 'Current User',
        description: 'Information about the authenticated user',
        mimeType: 'application/json',
      },
    ],
  };
});

// Read resource handler
server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  const { uri } = request.params;

  if (uri === 'jira://projects') {
    const projects = await jira.projects.getAllProjects();
    return {
      contents: [
        {
          uri,
          mimeType: 'application/json',
          text: JSON.stringify(
            projects.map((p) => ({
              key: p.key,
              name: p.name,
              projectTypeKey: p.projectTypeKey,
            })),
            null,
            2
          ),
        },
      ],
    };
  }

  if (uri === 'jira://myself') {
    const user = await jira.myself.getCurrentUser();
    return {
      contents: [
        {
          uri,
          mimeType: 'application/json',
          text: JSON.stringify(
            {
              accountId: user.accountId,
              displayName: user.displayName,
              emailAddress: user.emailAddress,
              active: user.active,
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
      case 'create_issue': {
        const fields: Record<string, unknown> = {
          project: { key: args?.project as string },
          summary: args?.summary as string,
          issuetype: { name: args?.issueType as string },
        };

        if (args?.description) {
          fields.description = {
            type: 'doc',
            version: 1,
            content: [
              {
                type: 'paragraph',
                content: [{ type: 'text', text: args.description as string }],
              },
            ],
          };
        }

        if (args?.priority) fields.priority = { name: args.priority as string };
        if (args?.assignee) fields.assignee = { accountId: args.assignee as string };
        if (args?.labels) fields.labels = args.labels as string[];
        if (args?.components) {
          fields.components = (args.components as string[]).map((c) => ({ name: c }));
        }

        const issue = await jira.issues.createIssue({ fields });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  key: issue.key,
                  id: issue.id,
                  self: issue.self,
                  url: `${config.host}/browse/${issue.key}`,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_issue': {
        const issue = await jira.issues.getIssue({
          issueIdOrKey: args?.issueKey as string,
          expand: args?.expand as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  key: issue.key,
                  summary: issue.fields.summary,
                  description: issue.fields.description,
                  status: issue.fields.status?.name,
                  priority: issue.fields.priority?.name,
                  assignee: issue.fields.assignee?.displayName,
                  reporter: issue.fields.reporter?.displayName,
                  created: issue.fields.created,
                  updated: issue.fields.updated,
                  labels: issue.fields.labels,
                  issueType: issue.fields.issuetype?.name,
                  url: `${config.host}/browse/${issue.key}`,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'update_issue': {
        const fields: Record<string, unknown> = {};
        if (args?.summary) fields.summary = args.summary as string;
        if (args?.description) {
          fields.description = {
            type: 'doc',
            version: 1,
            content: [
              {
                type: 'paragraph',
                content: [{ type: 'text', text: args.description as string }],
              },
            ],
          };
        }
        if (args?.priority) fields.priority = { name: args.priority as string };
        if (args?.assignee) fields.assignee = { accountId: args.assignee as string };
        if (args?.labels) fields.labels = args.labels as string[];

        await jira.issues.editIssue({
          issueIdOrKey: args?.issueKey as string,
          fields,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, issueKey: args?.issueKey }, null, 2),
            },
          ],
        };
      }

      case 'transition_issue': {
        let transitionId = args?.transitionId as string;

        // If transition name provided, look up the ID
        if (!transitionId && args?.transitionName) {
          const transitions = await jira.issues.getTransitions({
            issueIdOrKey: args?.issueKey as string,
          });
          const transition = transitions.transitions?.find(
            (t) => t.name?.toLowerCase() === (args.transitionName as string).toLowerCase()
          );
          if (transition?.id) {
            transitionId = transition.id;
          } else {
            throw new Error(`Transition "${args.transitionName}" not found`);
          }
        }

        await jira.issues.doTransition({
          issueIdOrKey: args?.issueKey as string,
          transition: { id: transitionId },
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, issueKey: args?.issueKey, transitionId }, null, 2),
            },
          ],
        };
      }

      case 'add_comment': {
        const comment = await jira.issueComments.addComment({
          issueIdOrKey: args?.issueKey as string,
          body: {
            type: 'doc',
            version: 1,
            content: [
              {
                type: 'paragraph',
                content: [{ type: 'text', text: args?.body as string }],
              },
            ],
          },
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  id: comment.id,
                  author: comment.author?.displayName,
                  created: comment.created,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'search_issues': {
        const results = await jira.issueSearch.searchForIssuesUsingJql({
          jql: args?.jql as string,
          maxResults: (args?.maxResults as number) || 50,
          startAt: (args?.startAt as number) || 0,
          fields: args?.fields as string[],
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: results.total,
                  startAt: results.startAt,
                  maxResults: results.maxResults,
                  issues: results.issues?.map((issue) => ({
                    key: issue.key,
                    summary: issue.fields.summary,
                    status: issue.fields.status?.name,
                    priority: issue.fields.priority?.name,
                    assignee: issue.fields.assignee?.displayName,
                    issueType: issue.fields.issuetype?.name,
                    url: `${config.host}/browse/${issue.key}`,
                  })),
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_transitions': {
        const result = await jira.issues.getTransitions({
          issueIdOrKey: args?.issueKey as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  transitions: result.transitions?.map((t) => ({
                    id: t.id,
                    name: t.name,
                    to: t.to?.name,
                  })),
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'list_projects': {
        const projects = await jira.projects.getAllProjects({
          maxResults: (args?.maxResults as number) || 50,
          startAt: (args?.startAt as number) || 0,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                projects.map((p) => ({
                  key: p.key,
                  name: p.name,
                  projectTypeKey: p.projectTypeKey,
                  style: p.style,
                  url: `${config.host}/browse/${p.key}`,
                })),
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_project': {
        const project = await jira.projects.getProject({
          projectIdOrKey: args?.projectKey as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  key: project.key,
                  name: project.name,
                  description: project.description,
                  lead: project.lead?.displayName,
                  projectTypeKey: project.projectTypeKey,
                  url: `${config.host}/browse/${project.key}`,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'assign_issue': {
        await jira.issues.assignIssue({
          issueIdOrKey: args?.issueKey as string,
          accountId: args?.accountId as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, issueKey: args?.issueKey }, null, 2),
            },
          ],
        };
      }

      case 'get_user': {
        const user = await jira.users.getUser({
          accountId: args?.accountId as string,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  accountId: user.accountId,
                  displayName: user.displayName,
                  emailAddress: user.emailAddress,
                  active: user.active,
                  avatarUrls: user.avatarUrls,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'search_users': {
        const users = await jira.userSearch.findUsers({
          query: args?.query as string,
          maxResults: (args?.maxResults as number) || 50,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                users.map((u) => ({
                  accountId: u.accountId,
                  displayName: u.displayName,
                  emailAddress: u.emailAddress,
                  active: u.active,
                })),
                null,
                2
              ),
            },
          ],
        };
      }

      case 'link_issues': {
        await jira.issueLinks.linkIssues({
          type: { name: args?.linkType as string },
          inwardIssue: { key: args?.inwardIssue as string },
          outwardIssue: { key: args?.outwardIssue as string },
          comment: args?.comment
            ? {
                body: {
                  type: 'doc',
                  version: 1,
                  content: [
                    {
                      type: 'paragraph',
                      content: [{ type: 'text', text: args.comment as string }],
                    },
                  ],
                },
              }
            : undefined,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success: true,
                  inwardIssue: args?.inwardIssue,
                  outwardIssue: args?.outwardIssue,
                  linkType: args?.linkType,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_sprint_issues': {
        // Use JQL to get sprint issues
        const jql = `sprint = ${args?.sprintId}`;
        const results = await jira.issueSearch.searchForIssuesUsingJql({
          jql,
          maxResults: (args?.maxResults as number) || 50,
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  sprintId: args?.sprintId,
                  total: results.total,
                  issues: results.issues?.map((issue) => ({
                    key: issue.key,
                    summary: issue.fields.summary,
                    status: issue.fields.status?.name,
                    assignee: issue.fields.assignee?.displayName,
                    storyPoints: issue.fields['customfield_10016'], // Common story points field
                  })),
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
  console.error('Jira MCP Server running on stdio');
}

main().catch(console.error);
