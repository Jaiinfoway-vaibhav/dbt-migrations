---
sidebar_position: 3
---

# Unit Tests

Guide to running unit tests for all services in Intellibooks Studio.

## Overview

| Service | Framework | Location |
|---------|-----------|----------|
| UI (Next.js) | Jest + React Testing Library | `apps/ui/__tests__/` |
| RAG Service | pytest | `services/rag/tests/` |
| WebSocket | pytest | `services/websocket/tests/` |
| Agents | pytest | `services/agents/tests/` |
| MCP Servers | Jest | `mcp-servers/*/tests/` |

## Quick Commands

```bash
# Run all tests
pnpm test

# Run Python tests only
pytest

# Run TypeScript tests only
pnpm test:ts

# Run with coverage
pnpm test:coverage
```

## Python Tests (pytest)

### Setup

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov httpx

# Or install all dev dependencies
pip install -e "services/rag[dev]"
```

### Running Tests

```bash
# Run all RAG tests
pytest services/rag/tests/

# Run specific test file
pytest services/rag/tests/test_api.py

# Run specific test
pytest services/rag/tests/test_api.py::test_health_check

# Run with verbose output
pytest -v services/rag/tests/

# Run with coverage
pytest --cov=services/rag/src services/rag/tests/

# Generate HTML coverage report
pytest --cov=services/rag/src --cov-report=html services/rag/tests/
```

### Test Structure

```python
# services/rag/tests/test_api.py
import pytest
from httpx import AsyncClient
from services.rag.src.api.main import app

@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client

@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

@pytest.mark.asyncio
async def test_upload_document(client, tmp_path):
    # Create test file
    test_file = tmp_path / "test.txt"
    test_file.write_text("This is test content")

    # Upload
    with open(test_file, "rb") as f:
        response = await client.post(
            "/api/rag/upload",
            files={"file": ("test.txt", f, "text/plain")},
            data={"session_id": "test-session"}
        )

    assert response.status_code == 200
    assert "document_id" in response.json()
```

### Fixtures

Common fixtures in `conftest.py`:

```python
# services/rag/tests/conftest.py
import pytest
from unittest.mock import AsyncMock, MagicMock

@pytest.fixture
def mock_redis():
    redis = MagicMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock(return_value=True)
    return redis

@pytest.fixture
def mock_db():
    db = MagicMock()
    db.execute = AsyncMock()
    return db

@pytest.fixture
def sample_document():
    return {
        "id": "doc_123",
        "filename": "test.pdf",
        "chunks": 10,
        "status": "processed"
    }
```

## TypeScript Tests (Jest)

### Setup

```bash
# Install test dependencies
pnpm add -D jest @types/jest ts-jest @testing-library/react @testing-library/jest-dom
```

### Configuration

```javascript
// jest.config.js
module.exports = {
  preset: 'ts-jest',
  testEnvironment: 'jsdom',
  setupFilesAfterEnv: ['<rootDir>/jest.setup.ts'],
  moduleNameMapper: {
    '^@/(.*)$': '<rootDir>/src/$1',
  },
  testMatch: ['**/__tests__/**/*.test.ts?(x)'],
  collectCoverageFrom: ['src/**/*.{ts,tsx}', '!src/**/*.d.ts'],
};
```

### Running Tests

```bash
# Run all Jest tests
pnpm jest

# Run specific test file
pnpm jest apps/ui/__tests__/components/Chat.test.tsx

# Run with watch mode
pnpm jest --watch

# Run with coverage
pnpm jest --coverage
```

### Test Structure

```typescript
// apps/ui/__tests__/components/Chat.test.tsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { Chat } from '@/components/Chat';

describe('Chat Component', () => {
  it('renders chat input', () => {
    render(<Chat sessionId="test" />);
    expect(screen.getByPlaceholderText(/type a message/i)).toBeInTheDocument();
  });

  it('sends message on submit', async () => {
    const onSend = jest.fn();
    render(<Chat sessionId="test" onSend={onSend} />);

    const input = screen.getByPlaceholderText(/type a message/i);
    fireEvent.change(input, { target: { value: 'Hello' } });
    fireEvent.submit(input.closest('form')!);

    await waitFor(() => {
      expect(onSend).toHaveBeenCalledWith('Hello');
    });
  });

  it('displays messages', () => {
    const messages = [
      { role: 'user', content: 'Hello' },
      { role: 'assistant', content: 'Hi there!' },
    ];

    render(<Chat sessionId="test" messages={messages} />);

    expect(screen.getByText('Hello')).toBeInTheDocument();
    expect(screen.getByText('Hi there!')).toBeInTheDocument();
  });
});
```

## MCP Server Tests

```bash
# Test specific MCP server
cd mcp-servers/github-mcp
pnpm test

# Test all MCP servers
for dir in mcp-servers/*/; do
  (cd "$dir" && pnpm test)
done
```

### Example MCP Test

```typescript
// mcp-servers/github-mcp/tests/index.test.ts
import { GitHubMCP } from '../src/index';

describe('GitHub MCP', () => {
  let server: GitHubMCP;

  beforeEach(() => {
    server = new GitHubMCP({ token: 'test-token' });
  });

  it('lists tools', async () => {
    const tools = await server.listTools();
    expect(tools).toContainEqual(
      expect.objectContaining({ name: 'list_issues' })
    );
  });

  it('calls list_issues tool', async () => {
    const result = await server.callTool('list_issues', {
      owner: 'test',
      repo: 'repo',
    });
    expect(result).toBeDefined();
  });
});
```

## Running All Tests

```bash
# Complete test suite
pnpm test:all

# Or manually
pytest services/ && pnpm jest
```

## Coverage Reports

### Python Coverage

```bash
# Generate coverage
pytest --cov=services --cov-report=html

# View report
open htmlcov/index.html
```

### TypeScript Coverage

```bash
# Generate coverage
pnpm jest --coverage

# View report
open coverage/lcov-report/index.html
```

## CI Integration

```yaml
# .github/workflows/ci.yml
test:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4

    - name: Setup Python
      uses: actions/setup-python@v5
      with:
        python-version: '3.12'

    - name: Install Python deps
      run: |
        pip install pytest pytest-asyncio pytest-cov httpx
        pip install -e services/rag[dev]

    - name: Run Python tests
      run: pytest --cov=services --cov-report=xml

    - name: Setup Node.js
      uses: actions/setup-node@v4
      with:
        node-version: '20'

    - name: Install Node deps
      run: pnpm install

    - name: Run TypeScript tests
      run: pnpm jest --coverage

    - name: Upload coverage to Codecov
      uses: codecov/codecov-action@v4
      with:
        files: ./coverage.xml,./coverage/lcov.info
```

## Best Practices

1. **Test naming**: Use descriptive names like `test_upload_document_returns_document_id`
2. **Isolation**: Each test should be independent
3. **Fixtures**: Use fixtures for common setup
4. **Mocking**: Mock external services (databases, APIs)
5. **Coverage**: Aim for 80%+ coverage on critical paths
6. **Fast tests**: Keep unit tests fast (< 1s each)
