/**
 * CommentDialog component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { CommentDialog } from '../../app/components/studio/agent-creation/CommentDialog';

describe('CommentDialog', () => {
  const mockOnClose = jest.fn();
  const mockOnSubmit = jest.fn();

  const defaultProps = {
    targetId: 'test-target',
    targetLabel: 'Test Target',
    isOpen: true,
    onClose: mockOnClose,
    onSubmit: mockOnSubmit,
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('does not render when isOpen is false', () => {
    render(<CommentDialog {...defaultProps} isOpen={false} />);

    expect(screen.queryByText(/leave a comment/i)).not.toBeInTheDocument();
  });

  it('renders when isOpen is true', () => {
    render(<CommentDialog {...defaultProps} />);

    expect(screen.getByText(/leave a comment/i)).toBeInTheDocument();
    expect(screen.getByText('Test Target')).toBeInTheDocument();
  });

  it('displays target label', () => {
    render(<CommentDialog {...defaultProps} targetLabel="Custom Label" />);

    expect(screen.getByText('Custom Label')).toBeInTheDocument();
  });

  it('renders textarea for comment input', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);
    expect(textarea).toBeInTheDocument();
  });

  it('renders cancel button', () => {
    render(<CommentDialog {...defaultProps} />);

    expect(screen.getByText(/cancel/i)).toBeInTheDocument();
  });

  it('renders submit button', () => {
    render(<CommentDialog {...defaultProps} />);

    expect(screen.getByText(/add comment/i)).toBeInTheDocument();
  });

  it('disables submit button when textarea is empty', () => {
    render(<CommentDialog {...defaultProps} />);

    const submitButton = screen.getByText(/add comment/i);
    expect(submitButton).toBeDisabled();
  });

  it('enables submit button when textarea has content', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);
    const submitButton = screen.getByText(/add comment/i);

    fireEvent.change(textarea, { target: { value: 'Test comment' } });

    expect(submitButton).not.toBeDisabled();
  });

  it('calls onSubmit with trimmed comment when submit button is clicked', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);
    const submitButton = screen.getByText(/add comment/i);

    fireEvent.change(textarea, { target: { value: '  Test comment  ' } });
    fireEvent.click(submitButton);

    expect(mockOnSubmit).toHaveBeenCalledWith('Test comment');
    expect(mockOnClose).toHaveBeenCalled();
    expect(textarea).toHaveValue('');
  });

  it('calls onClose when cancel button is clicked', () => {
    render(<CommentDialog {...defaultProps} />);

    const cancelButton = screen.getByText(/cancel/i);
    fireEvent.click(cancelButton);

    expect(mockOnClose).toHaveBeenCalled();
  });

  it('clears textarea when cancel is clicked', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);
    const cancelButton = screen.getByText(/cancel/i);

    fireEvent.change(textarea, { target: { value: 'Test comment' } });
    fireEvent.click(cancelButton);

    expect(textarea).toHaveValue('');
  });

  it('submits comment when Cmd/Ctrl+Enter is pressed', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);

    fireEvent.change(textarea, { target: { value: 'Test comment' } });
    fireEvent.keyDown(textarea, { key: 'Enter', metaKey: true });

    expect(mockOnSubmit).toHaveBeenCalledWith('Test comment');
    expect(mockOnClose).toHaveBeenCalled();
  });

  it('closes dialog when Escape key is pressed', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);

    fireEvent.keyDown(textarea, { key: 'Escape' });

    expect(mockOnClose).toHaveBeenCalled();
  });

  it('does not submit empty comment', () => {
    render(<CommentDialog {...defaultProps} />);

    const submitButton = screen.getByText(/add comment/i);
    fireEvent.click(submitButton);

    expect(mockOnSubmit).not.toHaveBeenCalled();
  });

  it('auto-focuses textarea when dialog opens', () => {
    render(<CommentDialog {...defaultProps} />);

    const textarea = screen.getByPlaceholderText(/add your feedback/i);
    expect(textarea).toHaveFocus();
  });
});

