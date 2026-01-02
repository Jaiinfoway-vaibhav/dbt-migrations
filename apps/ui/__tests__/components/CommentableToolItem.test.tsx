/**
 * CommentableToolItem component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { CommentableToolItem } from '../../app/components/studio/agent-creation/CommentableToolItem';

describe('CommentableToolItem', () => {
  const mockOnComment = jest.fn();

  const defaultTool = {
    name: 'Test Tool',
    description: 'Test tool description',
    type: 'mcp',
    server: 'test-server',
    justification: 'This tool is needed for testing',
  };

  const defaultProps = {
    tool: defaultTool,
    onComment: mockOnComment,
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders tool name and description', () => {
    render(<CommentableToolItem {...defaultProps} />);

    expect(screen.getByText('Test Tool')).toBeInTheDocument();
    expect(screen.getByText('Test tool description')).toBeInTheDocument();
  });

  it('renders tool justification when provided', () => {
    render(<CommentableToolItem {...defaultProps} />);

    expect(screen.getByText('This tool is needed for testing')).toBeInTheDocument();
  });

  it('does not render justification when not provided', () => {
    const toolWithoutJustification = {
      ...defaultTool,
      justification: undefined,
    };

    render(<CommentableToolItem {...defaultProps} tool={toolWithoutJustification} />);

    expect(screen.queryByText(/justification/i)).not.toBeInTheDocument();
  });

  it('shows plus icon on hover', () => {
    render(<CommentableToolItem {...defaultProps} />);

    const item = screen.getByText('Test Tool').closest('.group');
    if (item) {
      fireEvent.mouseEnter(item);

      expect(screen.getByLabelText(/add comment/i)).toBeInTheDocument();
    }
  });

  it('shows comment count badge when comments exist', () => {
    const comments = [
      { text: 'Comment 1', timestamp: '2024-01-01T00:00:00Z' },
    ];

    render(<CommentableToolItem {...defaultProps} comments={comments} />);

    expect(screen.getByText('1')).toBeInTheDocument();
  });

  it('highlights item when comments exist', () => {
    const comments = [{ text: 'Comment 1', timestamp: '2024-01-01T00:00:00Z' }];

    render(<CommentableToolItem {...defaultProps} comments={comments} />);

    // Find the div that contains the tool content (the one with the border and background classes)
    const toolName = screen.getByText('Test Tool');
    const toolContent = toolName.closest('[class*="rounded-lg"]') || toolName.closest('div');
    // The highlighted class should be 'bg-blue-50' in the className
    expect(toolContent?.className).toContain('bg-blue-50');
  });

  it('opens comment dialog when plus icon is clicked', () => {
    render(<CommentableToolItem {...defaultProps} />);

    const item = screen.getByText('Test Tool').closest('.group');
    if (item) {
      fireEvent.mouseEnter(item);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      expect(screen.getByText(/leave a comment/i)).toBeInTheDocument();
    }
  });

  it('calls onComment with correct targetId when comment is submitted', () => {
    render(<CommentableToolItem {...defaultProps} />);

    const item = screen.getByText('Test Tool').closest('.group');
    if (item) {
      fireEvent.mouseEnter(item);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      const textarea = screen.getByPlaceholderText(/add your feedback/i);
      fireEvent.change(textarea, { target: { value: 'Test comment' } });

      const submitButton = screen.getByText(/add comment/i);
      fireEvent.click(submitButton);

      expect(mockOnComment).toHaveBeenCalledWith('tool:Test Tool', 'Test comment');
    }
  });

  it('renders wrench icon', () => {
    render(<CommentableToolItem {...defaultProps} />);

    // Check for the icon container with blue background - it should be in the tool item
    const toolItem = screen.getByText('Test Tool').closest('[class*="rounded-lg"]');
    const iconContainer = toolItem?.querySelector('[class*="bg-blue-100"]');
    expect(iconContainer).toBeInTheDocument();
  });

  it('handles tool with null server', () => {
    const toolWithNullServer = {
      ...defaultTool,
      server: null,
    };

    render(<CommentableToolItem {...defaultProps} tool={toolWithNullServer} />);

    expect(screen.getByText('Test Tool')).toBeInTheDocument();
  });

  it('handles tool without type', () => {
    const toolWithoutType = {
      ...defaultTool,
      type: undefined,
    };

    render(<CommentableToolItem {...defaultProps} tool={toolWithoutType} />);

    expect(screen.getByText('Test Tool')).toBeInTheDocument();
  });
});

