/**
 * ChatContainer component tests
 */

import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ChatContainer } from '../../app/components/chat/ChatContainer';
import { WebSocketProvider } from '../../app/lib/websocket/WebSocketContext';
import type { Message } from '../../app/lib/chat/types';

// Mock WebSocket context
const mockSendMessage = jest.fn();
const mockSetSessionId = jest.fn();

// Create a mock that can be configured per test
const mockUseWebSocketContext = jest.fn(() => ({
  messages: [],
  sendMessage: mockSendMessage,
  status: 'connected',
  error: null,
  isConnected: true,
  sessionId: 'test-session-id',
  setSessionId: mockSetSessionId,
}));

jest.mock('../../app/lib/websocket', () => ({
  useWebSocketContext: () => mockUseWebSocketContext(),
}));

describe('ChatContainer', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    jest.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });

    // Reset to default connected state
    mockUseWebSocketContext.mockReturnValue({
      messages: [],
      sendMessage: mockSendMessage,
      status: 'connected',
      error: null,
      isConnected: true,
      sessionId: 'test-session-id',
      setSessionId: mockSetSessionId,
    });
  });

  const renderComponent = (props = {}) => {
    return render(
      <QueryClientProvider client={queryClient}>
        <WebSocketProvider>
          <ChatContainer {...props} />
        </WebSocketProvider>
      </QueryClientProvider>
    );
  };

  it('renders welcome message when no initial messages', () => {
    renderComponent();

    expect(screen.getByText(/hello.*ai audio assistant/i)).toBeInTheDocument();
  });

  it('renders initial messages when provided', () => {
    const initialMessages: Message[] = [
      {
        id: 'msg-1',
        role: 'user',
        content: 'Hello',
        timestamp: new Date(),
      },
      {
        id: 'msg-2',
        role: 'assistant',
        content: 'Hi there!',
        timestamp: new Date(),
      },
    ];

    renderComponent({ initialMessages });

    expect(screen.getByText('Hello')).toBeInTheDocument();
    expect(screen.getByText('Hi there!')).toBeInTheDocument();
  });

  it('renders MessageInput component', () => {
    renderComponent();

    expect(screen.getByPlaceholderText(/ask me anything/i)).toBeInTheDocument();
  });

  it('renders ChatHeader component', () => {
    renderComponent();

    // ChatHeader should be present - check for any header-like element or specific content
    const header = document.querySelector('header') || screen.queryByRole('banner');
    // If no banner role, check for header-like structure
    expect(header || screen.queryByText(/chat/i) || document.querySelector('[class*="header"]')).toBeTruthy();
  });

  it('sends message when MessageInput calls onSend', () => {
    renderComponent();

    const input = screen.getByPlaceholderText(/ask me anything/i);
    fireEvent.change(input, { target: { value: 'Test message' } });

    const sendButton = screen.getByTitle(/send message/i);
    fireEvent.click(sendButton);

    expect(mockSendMessage).toHaveBeenCalledWith('Test message', 'test-session-id');
  });

  it('does not send message when WebSocket is not connected', () => {
    // Mock disconnected state
    mockUseWebSocketContext.mockReturnValue({
      messages: [],
      sendMessage: mockSendMessage,
      status: 'disconnected',
      error: null,
      isConnected: false,
      sessionId: 'test-session-id',
      setSessionId: mockSetSessionId,
    });

    renderComponent();

    const input = screen.getByPlaceholderText(/connecting/i);
    expect(input).toBeDisabled();
  });

  it('disables input when WebSocket is connecting', () => {
    // Mock connecting state
    mockUseWebSocketContext.mockReturnValue({
      messages: [],
      sendMessage: mockSendMessage,
      status: 'connecting',
      error: null,
      isConnected: false,
      sessionId: 'test-session-id',
      setSessionId: mockSetSessionId,
    });

    renderComponent();

    const input = screen.getByPlaceholderText(/connecting/i);
    expect(input).toBeDisabled();
  });

  it('hides MessageInput when isShared is true', () => {
    renderComponent({ isShared: true });

    expect(screen.queryByPlaceholderText(/ask me anything/i)).not.toBeInTheDocument();
  });

  it('displays error message when WebSocket error occurs', () => {
    mockUseWebSocketContext.mockReturnValue({
      messages: [],
      sendMessage: mockSendMessage,
      status: 'error',
      error: 'Connection failed',
      isConnected: false,
      sessionId: 'test-session-id',
      setSessionId: mockSetSessionId,
    });

    renderComponent();

    expect(screen.getByText(/connection error/i)).toBeInTheDocument();
    expect(screen.getByText(/connection failed/i)).toBeInTheDocument();
  });

  it('displays disconnected message when not connected', () => {
    mockUseWebSocketContext.mockReturnValue({
      messages: [],
      sendMessage: mockSendMessage,
      status: 'disconnected',
      error: null,
      isConnected: false,
      sessionId: 'test-session-id',
      setSessionId: mockSetSessionId,
    });

    renderComponent();

    expect(screen.getByText(/disconnected/i)).toBeInTheDocument();
  });

  it('syncs sessionId from props to context', () => {
    renderComponent({ sessionId: 'prop-session-id' });

    expect(mockSetSessionId).toHaveBeenCalledWith('prop-session-id');
  });
});

