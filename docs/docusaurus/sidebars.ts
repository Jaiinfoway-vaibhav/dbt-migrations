import type {SidebarsConfig} from '@docusaurus/plugin-content-docs';

const sidebars: SidebarsConfig = {
  tutorialSidebar: [
    'intro',
    {
      type: 'category',
      label: 'Getting Started',
      items: [
        'getting-started/installation',
        'getting-started/configuration',
        'getting-started/quick-start',
      ],
    },
    {
      type: 'category',
      label: 'Architecture',
      items: [
        'architecture/overview',
        'architecture/services',
        'architecture/data-flow',
        'architecture/deployment',
      ],
    },
    {
      type: 'category',
      label: 'RAG Pipeline',
      items: [
        'rag/overview',
        'rag/document-processing',
        'rag/embedding',
        'rag/vector-store',
        'rag/retrieval',
        'rag/evaluation',
      ],
    },
    {
      type: 'category',
      label: 'MCP Servers',
      items: [
        'mcp/overview',
        'mcp/github',
        'mcp/slack',
        'mcp/jira',
        'mcp/notion',
        'mcp/drive',
        'mcp/teams',
        'mcp/neo4j',
        'mcp/pgvector',
        'mcp/huggingface',
        'mcp/kaggle',
        'mcp/testing',
      ],
    },
    {
      type: 'category',
      label: 'API Reference',
      items: [
        'api/rag-api',
        'api/websocket-api',
        'api/mcp-gateway',
      ],
    },
    {
      type: 'category',
      label: 'Deployment',
      items: [
        'deployment/docker',
        'deployment/kubernetes',
        'deployment/air-gapped',
        'deployment/monitoring',
      ],
    },
    {
      type: 'category',
      label: 'Development',
      items: [
        'development/setup',
        'development/testing',
        'development/contributing',
      ],
    },
  ],
};

export default sidebars;
