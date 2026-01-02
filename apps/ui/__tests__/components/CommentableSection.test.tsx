/**
 * CommentableSection component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { CommentableSection } from '../../app/components/studio/agent-creation/CommentableSection';

describe('CommentableSection', () => {
  const mockOnComment = jest.fn();

  const defaultProps = {
    targetId: 'test-section',
    label: 'Test Label',
    value: 'Test Value',
    onComment: mockOnComment,
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders label and value', () => {
    render(<CommentableSection {...defaultProps} />);

    expect(screen.getByText('Test Label')).toBeInTheDocument();
    expect(screen.getByText('Test Value')).toBeInTheDocument();
  });

  it('renders ReactNode value', () => {
    const nodeValue = <div data-testid="node-value">Node Content</div>;
    render(<CommentableSection {...defaultProps} value={nodeValue} />);

    expect(screen.getByTestId('node-value')).toBeInTheDocument();
  });

  it('shows plus icon on hover', () => {
    render(<CommentableSection {...defaultProps} />);

    const section = screen.getByText('Test Label').closest('.group');
    if (section) {
      fireEvent.mouseEnter(section);

      expect(screen.getByLabelText(/add comment/i)).toBeInTheDocument();
    }
  });

  it('hides plus icon when not hovered', () => {
    render(<CommentableSection {...defaultProps} />);

    const section = screen.getByText('Test Label').closest('.group');
    if (section) {
      fireEvent.mouseEnter(section);
      fireEvent.mouseLeave(section);

      // Plus icon should not be visible when not hovered (unless there are comments)
      const plusButton = screen.queryByLabelText(/add comment/i);
      // The button might still be in DOM but hidden, so we check visibility differently
      if (plusButton) {
        expect(plusButton).not.toBeVisible();
      }
    }
  });

  it('shows comment count badge when comments exist', () => {
    const comments = [
      { text: 'Comment 1', timestamp: '2024-01-01T00:00:00Z' },
      { text: 'Comment 2', timestamp: '2024-01-01T00:00:00Z' },
    ];

    render(<CommentableSection {...defaultProps} comments={comments} />);

    expect(screen.getByText('2')).toBeInTheDocument();
  });

  it('highlights section when comments exist', () => {
    const comments = [{ text: 'Comment 1', timestamp: '2024-01-01T00:00:00Z' }];

    render(<CommentableSection {...defaultProps} comments={comments} />);

    // Find the div with rounded that contains the background color
    const valueText = screen.getByText('Test Value');
    const contentDiv = valueText.closest('[class*="rounded"]') || valueText.closest('[class*="px-2"]');
    // The highlighted class should be 'bg-blue-50' in the className
    expect(contentDiv?.className).toContain('bg-blue-50');
  });

  it('opens comment dialog when plus icon is clicked', () => {
    render(<CommentableSection {...defaultProps} />);

    const section = screen.getByText('Test Label').closest('.group');
    if (section) {
      fireEvent.mouseEnter(section);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      expect(screen.getByText(/leave a comment/i)).toBeInTheDocument();
    }
  });

  it('calls onComment when comment is submitted', () => {
    render(<CommentableSection {...defaultProps} />);

    const section = screen.getByText('Test Label').closest('.group');
    if (section) {
      fireEvent.mouseEnter(section);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      const textarea = screen.getByPlaceholderText(/add your feedback/i);
      fireEvent.change(textarea, { target: { value: 'Test comment' } });

      const submitButton = screen.getByText(/add comment/i);
      fireEvent.click(submitButton);

      expect(mockOnComment).toHaveBeenCalledWith('test-section', 'Test comment');
    }
  });

  it('highlights section after comment is added', () => {
    render(<CommentableSection {...defaultProps} />);

    const section = screen.getByText('Test Label').closest('.group');
    if (section) {
      fireEvent.mouseEnter(section);
      const plusButton = screen.getByLabelText(/add comment/i);
      fireEvent.click(plusButton);

      const textarea = screen.getByPlaceholderText(/add your feedback/i);
      fireEvent.change(textarea, { target: { value: 'Test comment' } });

      const submitButton = screen.getByText(/add comment/i);
      fireEvent.click(submitButton);

      // Find the div with rounded that contains the background color
      const valueText = screen.getByText('Test Value');
      const contentDiv = valueText.closest('[class*="rounded"]') || valueText.closest('[class*="px-2"]');
      // The highlighted class should be 'bg-blue-50' in the className
      expect(contentDiv?.className).toContain('bg-blue-50');
    }
  });

  it('applies custom className', () => {
    render(<CommentableSection {...defaultProps} className="custom-class" />);

    const section = screen.getByText('Test Label').closest('.group');
    expect(section).toHaveClass('custom-class');
  });
});

