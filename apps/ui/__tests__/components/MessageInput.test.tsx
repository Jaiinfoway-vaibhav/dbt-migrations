/**
 * MessageInput component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { MessageInput } from '../../app/components/chat/MessageInput';

describe('MessageInput', () => {
  const mockOnSend = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders message input with placeholder', () => {
    render(<MessageInput onSend={mockOnSend} />);

    expect(screen.getByPlaceholderText(/type a message/i)).toBeInTheDocument();
  });

  it('renders custom placeholder', () => {
    const customPlaceholder = 'Ask me anything...';
    render(<MessageInput onSend={mockOnSend} placeholder={customPlaceholder} />);

    expect(screen.getByPlaceholderText(customPlaceholder)).toBeInTheDocument();
  });

  it('renders send button', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const sendButton = screen.getByTitle(/send message/i);
    expect(sendButton).toBeInTheDocument();
  });

  it('renders microphone button', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const micButton = screen.getByTitle(/start recording/i);
    expect(micButton).toBeInTheDocument();
  });

  it('renders attachment button', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const attachButton = screen.getByTitle(/attach file/i);
    expect(attachButton).toBeInTheDocument();
  });

  it('calls onSend when send button is clicked', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const input = screen.getByPlaceholderText(/type a message/i);
    const sendButton = screen.getByTitle(/send message/i);

    fireEvent.change(input, { target: { value: 'Test message' } });
    fireEvent.click(sendButton);

    expect(mockOnSend).toHaveBeenCalledWith('Test message');
    expect(input).toHaveValue('');
  });

  it('calls onSend when Enter key is pressed', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const input = screen.getByPlaceholderText(/type a message/i);

    fireEvent.change(input, { target: { value: 'Test message' } });
    fireEvent.keyDown(input, { key: 'Enter', shiftKey: false });

    expect(mockOnSend).toHaveBeenCalledWith('Test message');
    expect(input).toHaveValue('');
  });

  it('does not send message when Shift+Enter is pressed', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const input = screen.getByPlaceholderText(/type a message/i);

    fireEvent.change(input, { target: { value: 'Test message' } });
    fireEvent.keyDown(input, { key: 'Enter', shiftKey: true });

    expect(mockOnSend).not.toHaveBeenCalled();
    expect(input).toHaveValue('Test message');
  });

  it('does not send empty message', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const sendButton = screen.getByTitle(/send message/i);
    fireEvent.click(sendButton);

    expect(mockOnSend).not.toHaveBeenCalled();
  });

  it('disables send button when input is empty', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const sendButton = screen.getByTitle(/send message/i);
    expect(sendButton).toBeDisabled();
  });

  it('disables input when isLoading is true', () => {
    render(<MessageInput onSend={mockOnSend} isLoading={true} />);

    const input = screen.getByPlaceholderText(/type a message/i);
    expect(input).toBeDisabled();
  });

  it('disables input when disabled prop is true', () => {
    render(<MessageInput onSend={mockOnSend} disabled={true} />);

    const input = screen.getByPlaceholderText(/type a message/i);
    expect(input).toBeDisabled();
  });

  it('shows loading spinner when isLoading is true', () => {
    render(<MessageInput onSend={mockOnSend} isLoading={true} />);

    const sendButton = screen.getByTitle(/send message/i);
    const spinner = sendButton.querySelector('.animate-spin');
    expect(spinner).toBeInTheDocument();
  });

  it('toggles recording state when microphone button is clicked', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const micButton = screen.getByTitle(/start recording/i);
    
    fireEvent.click(micButton);

    expect(screen.getByTitle(/stop recording/i)).toBeInTheDocument();
  });

  it('does not send message when disabled', () => {
    render(<MessageInput onSend={mockOnSend} disabled={true} />);

    const input = screen.getByPlaceholderText(/type a message/i);
    const sendButton = screen.getByTitle(/send message/i);

    fireEvent.change(input, { target: { value: 'Test message' } });
    fireEvent.click(sendButton);

    expect(mockOnSend).not.toHaveBeenCalled();
  });

  it('trims whitespace from message', () => {
    render(<MessageInput onSend={mockOnSend} />);

    const input = screen.getByPlaceholderText(/type a message/i);
    const sendButton = screen.getByTitle(/send message/i);

    fireEvent.change(input, { target: { value: '  Test message  ' } });
    fireEvent.click(sendButton);

    expect(mockOnSend).toHaveBeenCalledWith('Test message');
  });
});

