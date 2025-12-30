---
sidebar_position: 1
---

# Testing

Intellibooks Studio has a comprehensive testing strategy covering unit tests, integration tests, and end-to-end tests.

## Test Structure

```
├── apps/ui/
│   ├── __tests__/           # Unit tests (Jest)
│   └── e2e/                  # E2E tests (Playwright)
│       ├── accessibility.spec.ts
│       ├── chat.spec.ts
│       ├── dashboard.spec.ts
│       ├── file-upload.spec.ts
│       ├── home.spec.ts
│       └── settings.spec.ts
│
├── services/rag/
│   └── tests/               # Python tests (pytest)
│       ├── conftest.py
│       ├── test_api.py
│       ├── test_document_processor.py
│       └── test_embedding_service.py
│
└── services/rag/src/evaluation/  # RAG evaluation
    ├── metrics.py
    └── evaluator.py
```

## Running Tests

### UI Unit Tests (Jest)

```bash
cd apps/ui

# Run all tests
npm test

# Watch mode
npm run test:watch

# With coverage
npm run test:coverage
```

### E2E Tests (Playwright)

```bash
cd apps/ui

# Run all E2E tests
npm run test:e2e

# Interactive UI mode
npm run test:e2e:ui

# With browser visible
npm run test:e2e:headed

# Debug mode
npm run test:e2e:debug
```

### Python Tests (pytest)

```bash
cd services/rag

# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ -v --cov=src --cov-report=html
```

## E2E Test Files

### `home.spec.ts`
Tests the landing page and navigation.

### `chat.spec.ts`
Tests the chat interface, message sending, and responses.

### `dashboard.spec.ts`
Tests the main dashboard and metrics display.

### `file-upload.spec.ts`
Tests document upload and processing.

### `settings.spec.ts`
Tests user settings and configuration.

### `accessibility.spec.ts`
Tests WCAG compliance and keyboard navigation.

## RAG Evaluation

### Metrics (`services/rag/src/evaluation/metrics.py`)

Available metrics:
- **Relevance Score** - How relevant are retrieved chunks
- **Answer Quality** - Correctness and completeness
- **Faithfulness** - Grounded in source material
- **Latency** - Response time

### Evaluator (`services/rag/src/evaluation/evaluator.py`)

```python
from evaluation.evaluator import RAGEvaluator

evaluator = RAGEvaluator()
results = await evaluator.evaluate(
    query="What is the main topic?",
    response="The main topic is...",
    contexts=["Context 1", "Context 2"],
)
print(results.relevance_score)  # 0.85
print(results.faithfulness_score)  # 0.92
```

## CI/CD Integration

Tests run automatically on:
- Pull requests to `main` or `develop`
- Pushes to `main` or `develop`

### CI Pipeline Jobs

1. **ui-tests** - Jest unit tests with coverage
2. **rag-tests** - Python pytest with coverage
3. **e2e-tests** - Playwright E2E tests
4. **security** - Trivy security scan
5. **codeql** - Static code analysis

## Writing Tests

### Jest Example

```typescript
import { render, screen } from '@testing-library/react';
import { ChatMessage } from './ChatMessage';

describe('ChatMessage', () => {
  it('renders user message correctly', () => {
    render(<ChatMessage role="user" content="Hello" />);
    expect(screen.getByText('Hello')).toBeInTheDocument();
  });
});
```

### Playwright Example

```typescript
import { test, expect } from '@playwright/test';

test('can send a message', async ({ page }) => {
  await page.goto('/studio');
  await page.fill('[data-testid="message-input"]', 'Hello');
  await page.click('[data-testid="send-button"]');
  await expect(page.locator('.assistant-message')).toBeVisible();
});
```

### Python Example

```python
import pytest
from api.main import app
from fastapi.testclient import TestClient

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
```

## Best Practices

1. **Test in isolation** - Mock external dependencies
2. **Use data-testid** - For reliable element selection
3. **Test user flows** - Focus on real user scenarios
4. **Keep tests fast** - Optimize for quick feedback
5. **Maintain coverage** - Aim for 80%+ coverage
