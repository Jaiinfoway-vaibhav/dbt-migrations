/**
 * CommentableSubAgentItem component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { CommentableSubAgentItem } from '../../app/components/studio/agent-creation/CommentableSubAgentItem';

describe('CommentableSubAgentItem', () => {
  const mockOnComment = jest.fn();

  const defaultSubAgent = {
    name: 'Test SubAgent',
    description: 'Test sub-agent description',
    system_prompt: 'You are a helpful assistant',
    tools: ['tool1', 'tool2'],
    justification: 'This sub-agent is needed for testing',
  };

  const defaultProps = {
    subAgent: defaultSubAgent,
    onComment: mockOnComment,
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders sub-agent name and description', () => {
    render(<CommentableSubAgentItem {...defaultProps} />);

    expect(screen.getByText('Test SubAgent')).toBeInTheDocument();
    expect(screen.getByText('Test sub-agent description')).toBeInTheDocument();
  });

  it('renders sub-agent justification when provided', () => {
    render(<CommentableSubAgentItem {...defaultProps} />);

    expect(screen.getByText('This sub-agent is needed for testing')).toBeInTheDocument();
  });

  it('does not render justification when not provided', () => {
    const subAgentWithoutJustification = {
      ...defaultSubAgent,
      justification: undefined,
    };

    render(<CommentableSubAgentItem {...defaultProps} subAgent={subAgentWithoutJustification} />);

    expect(screen.queryByText(/justification/i)).not.toBeInTheDocument();
  });

  it('shows plus icon on hover', () => {
    render(<CommentableSubAgentItem {...defaultProps} />);

    const item = screen.getByText('Test SubAgent').closest('.group');
    if (item) {
      fireEvent.mouseEnter(item);

      expect(screen.getByLabelText(/add comment/i)).toBeInTheDocument();
    }
  });

  it('shows comment count badge when comments exist', () => {
    const comments = [
      { text: 'Comment 1', timestamp: '2024-01-01T00:00:00Z' },
    ];

    render(<CommentableSubAgentItem {...defaultProps} comments={comments} />);

    expect(screen.getByText('1')).toBeInTheDocument();
  });

  it('highlights item when comments exist', () => {
    const comments = [{ text: 'Comment 1', timestamp: '2024-01-01T00:00:00Z' }];

    render(<CommentableSubAgentItem {...defaultProps} comments={comments} />);

    // Find the div with rounded-lg border that contains the background color
    const subAgentName = screen.getByText('Test SubAgent');
    const contentDiv = subAgentName.closest('[class*="rounded-lg"]') || subAgentName.closest('[class*="border"]');
    // The highlighted class should be 'bg-blue-50' in the className
    expect(contentDiv?.className).toContain('bg-blue-50');
  });

  it('opens comment dialog when plus icon is clicked', () => {
    render(<CommentableSubAgentItem {...defaultProps} />);

    const item = screen.getByText('Test SubAgent').closest('.group');
    if (item) {
      fireEvent.mouseEnter(item);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      expect(screen.getByText(/leave a comment/i)).toBeInTheDocument();
    }
  });

  it('calls onComment with correct targetId when comment is submitted', () => {
    render(<CommentableSubAgentItem {...defaultProps} />);

    const item = screen.getByText('Test SubAgent').closest('.group');
    if (item) {
      fireEvent.mouseEnter(item);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      const textarea = screen.getByPlaceholderText(/add your feedback/i);
      fireEvent.change(textarea, { target: { value: 'Test comment' } });

      const submitButton = screen.getByText(/add comment/i);
      fireEvent.click(submitButton);

      expect(mockOnComment).toHaveBeenCalledWith('subagent:Test SubAgent', 'Test comment');
    }
  });

  it('renders users icon', () => {
    render(<CommentableSubAgentItem {...defaultProps} />);

    // Check for the icon container with purple background - it should be in the sub-agent item
    const subAgentItem = screen.getByText('Test SubAgent').closest('[class*="rounded-lg"]');
    const iconContainer = subAgentItem?.querySelector('[class*="bg-purple-100"]');
    expect(iconContainer).toBeInTheDocument();
  });

  it('handles sub-agent without system_prompt', () => {
    const subAgentWithoutPrompt = {
      ...defaultSubAgent,
      system_prompt: undefined,
    };

    render(<CommentableSubAgentItem {...defaultProps} subAgent={subAgentWithoutPrompt} />);

    expect(screen.getByText('Test SubAgent')).toBeInTheDocument();
  });

  it('handles sub-agent without tools', () => {
    const subAgentWithoutTools = {
      ...defaultSubAgent,
      tools: undefined,
    };

    render(<CommentableSubAgentItem {...defaultProps} subAgent={subAgentWithoutTools} />);

    expect(screen.getByText('Test SubAgent')).toBeInTheDocument();
  });
});

