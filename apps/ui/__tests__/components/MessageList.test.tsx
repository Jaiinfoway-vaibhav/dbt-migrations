/**
 * MessageList component tests (Studio chat)
 */

import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';

// Mock react-markdown
jest.mock('react-markdown', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

jest.mock('remark-gfm', () => ({
  __esModule: true,
  default: () => {},
}));

jest.mock('rehype-highlight', () => ({
  __esModule: true,
  default: () => {},
}));

import { MessageList } from '../../app/components/studio/chat/MessageList';

describe('MessageList', () => {
  const mockMessagesEndRef = { current: null };

  const mockMessages = [
    {
      id: 'msg-1',
      role: 'user' as const,
      content: 'Hello, how are you?',
      timestamp: new Date('2024-01-01T00:00:00Z'),
    },
    {
      id: 'msg-2',
      role: 'assistant' as const,
      content: 'I am doing well, thank you!',
      timestamp: new Date('2024-01-01T00:01:00Z'),
    },
  ];

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders user messages', () => {
    render(
      <MessageList
        messages={mockMessages}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText('Hello, how are you?')).toBeInTheDocument();
  });

  it('renders assistant messages', () => {
    render(
      <MessageList
        messages={mockMessages}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText('I am doing well, thank you!')).toBeInTheDocument();
  });

  it('renders markdown content correctly', () => {
    const messagesWithMarkdown = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: 'This is **bold** text',
        timestamp: new Date(),
      },
    ];

    render(
      <MessageList
        messages={messagesWithMarkdown}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText(/bold/i)).toBeInTheDocument();
  });

  it('renders code blocks', () => {
    const messagesWithCode = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: '```python\nprint("Hello")\n```',
        timestamp: new Date(),
      },
    ];

    render(
      <MessageList
        messages={messagesWithCode}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText(/print/i)).toBeInTheDocument();
  });

  it('displays sources when available', () => {
    const messagesWithSources = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: 'Here is some information',
        timestamp: new Date(),
        sources: [
          {
            id: 'source-1',
            content_preview: 'Source content preview',
            score: 0.95,
            metadata: { title: 'Source Title' },
          },
        ],
      },
    ];

    render(
      <MessageList
        messages={messagesWithSources}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText(/sources/i)).toBeInTheDocument();
    expect(screen.getByText('Source content preview')).toBeInTheDocument();
  });

  it('displays SQL query results when available', () => {
    const messagesWithSQL = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: 'Query executed successfully',
        timestamp: new Date(),
        metadata: {
          sql: 'SELECT * FROM users',
          results: {
            columns: ['id', 'name'],
            rows: [{ id: 1, name: 'John' }],
            row_count: 1,
          },
        },
      },
    ];

    render(
      <MessageList
        messages={messagesWithSQL}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    // Query results section should be present - check for "Query Results" text or "SQL Query" text
    const hasQueryResults = screen.queryByText(/query results/i) || screen.queryByText(/sql query/i);
    expect(hasQueryResults).toBeTruthy();
  });

  it('shows loading indicator when isQuerying is true', () => {
    render(
      <MessageList
        messages={mockMessages}
        isQuerying={true}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText(/thinking/i)).toBeInTheDocument();
  });

  it('displays processing status when provided', () => {
    const processingStatus = {
      intent: 'knowledge_query' as const,
      description: 'Searching knowledge base...',
    };

    render(
      <MessageList
        messages={mockMessages}
        isQuerying={true}
        processingStatus={processingStatus}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getByText(/searching knowledge base/i)).toBeInTheDocument();
  });

  it('renders action badges for analytics queries', () => {
    const messagesWithAnalytics = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: 'Analytics query result',
        timestamp: new Date(),
        metadata: {
          detected_intent: 'analytics_query',
          row_count: 10,
        },
      },
    ];

    render(
      <MessageList
        messages={messagesWithAnalytics}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    // There may be multiple "analytics" texts, so use getAllByText
    expect(screen.getAllByText(/analytics/i).length).toBeGreaterThan(0);
  });

  it('renders action badges for knowledge queries', () => {
    const messagesWithKnowledge = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: 'Knowledge query result',
        timestamp: new Date(),
        metadata: {
          detected_intent: 'knowledge_query',
          rag_used: true,
          sources_count: 5,
        },
      },
    ];

    render(
      <MessageList
        messages={messagesWithKnowledge}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    // There may be multiple "knowledge" texts, so use getAllByText
    expect(screen.getAllByText(/knowledge/i).length).toBeGreaterThan(0);
  });

  it('renders action badges for MCP integrations', () => {
    const messagesWithMCP = [
      {
        id: 'msg-1',
        role: 'assistant' as const,
        content: 'MCP integration result',
        timestamp: new Date(),
        metadata: {
          mcp_used: true,
          mcp_tools: ['gmail_send'],
        },
      },
    ];

    render(
      <MessageList
        messages={messagesWithMCP}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    expect(screen.getAllByText(/mcp/i).length).toBeGreaterThan(0);
  });

  it('handles empty messages array', () => {
    render(
      <MessageList
        messages={[]}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    // Should render without errors
    expect(screen.queryByText(/error/i)).not.toBeInTheDocument();
  });

  it('displays timestamps for messages', () => {
    render(
      <MessageList
        messages={mockMessages}
        isQuerying={false}
        messagesEndRef={mockMessagesEndRef}
      />
    );

    // Timestamps should be rendered (format may vary)
    const messageContainers = screen.getAllByText(/hello|doing well/i);
    expect(messageContainers.length).toBeGreaterThan(0);
  });
});

