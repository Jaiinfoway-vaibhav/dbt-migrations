import type {SidebarsConfig} from '@docusaurus/plugin-content-docs';

const sidebars: SidebarsConfig = {
  tutorialSidebar: [
    'intro',
    {
      type: 'category',
      label: 'Getting Started',
      link: {
        type: 'generated-index',
        description: 'Get started with Intellibooks Studio',
      },
      items: [
        'getting-started/installation',
        'getting-started/development',
      ],
    },
    {
      type: 'category',
      label: 'Architecture',
      link: {
        type: 'generated-index',
        description: 'System architecture and design documentation',
      },
      items: [
        'architecture/agent-creation',
        'architecture/agent-creation-ux',
      ],
    },
    {
      type: 'category',
      label: 'MCP Servers',
      link: {
        type: 'generated-index',
        description: 'Model Context Protocol servers for external integrations',
      },
      items: [
        'mcp/overview',
        'mcp/servers',
      ],
    },
    {
      type: 'category',
      label: 'API Reference',
      link: {
        type: 'generated-index',
        description: 'API documentation for all Intellibooks Studio services',
      },
      items: [
        'api/overview',
        'api/rag-service',
        'api/mcp-gateway',
        'api/websocket',
      ],
    },
    {
      type: 'category',
      label: 'Deployment',
      link: {
        type: 'generated-index',
        description: 'Deployment guides for Docker, Kubernetes, and more',
      },
      items: [
        'deployment/docker',
        'deployment/production-architecture',
        'deployment/docusaurus',
      ],
    },
    {
      type: 'category',
      label: 'Observability',
      link: {
        type: 'generated-index',
        description: 'Logging, metrics, and error tracking',
      },
      items: [
        'observability/overview',
        'observability/sentry',
      ],
    },
    {
      type: 'category',
      label: 'Testing & Quality',
      link: {
        type: 'generated-index',
        description: 'Testing, linting, and code quality guides',
      },
      items: [
        'testing/overview',
        'testing/verification-guide',
        'testing/linting',
        'testing/unit-tests',
        'testing/e2e-tests',
        'testing/evaluation',
      ],
    },
    {
      type: 'category',
      label: 'Changelog',
      link: {
        type: 'generated-index',
        description: 'Recent updates and changes to Intellibooks Studio',
      },
      items: [
        'changelog/2025-12-30',
        'changelog/2025-12-29',
      ],
    },
  ],
};

export default sidebars;
