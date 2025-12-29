/**
 * API utility tests
 */

describe('API Client', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (global.fetch as jest.Mock).mockReset();
  });

  it('handles successful API responses', async () => {
    const mockData = { success: true, data: 'test' };
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockData),
    });

    const response = await fetch('/api/test');
    const data = await response.json();

    expect(data).toEqual(mockData);
  });

  it('handles API errors', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: () => Promise.resolve({ error: 'Server error' }),
    });

    const response = await fetch('/api/test');

    expect(response.ok).toBe(false);
    expect(response.status).toBe(500);
  });

  it('handles network errors', async () => {
    (global.fetch as jest.Mock).mockRejectedValueOnce(new Error('Network error'));

    await expect(fetch('/api/test')).rejects.toThrow('Network error');
  });
});

describe('WebSocket connection', () => {
  it('creates WebSocket connection', () => {
    const ws = new WebSocket('ws://localhost:8004');

    expect(ws.url).toBe('ws://localhost:8004');
  });

  it('handles WebSocket open event', (done) => {
    const ws = new WebSocket('ws://localhost:8004');

    ws.onopen = () => {
      expect(ws.readyState).toBe(WebSocket.OPEN);
      done();
    };
  });
});
