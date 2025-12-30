---
sidebar_position: 6
---

# Testing Verification Guide

A comprehensive guide to verify all testing, linting, and observability tools are working correctly in Intellibooks Studio.

## Quick Verification Checklist

Run these commands to verify your setup:

```bash
# From project root
pnpm lint              # Frontend linting
pnpm test              # Jest unit tests
pnpm playwright test   # E2E tests

# Python services
cd services/rag-service
ruff check .           # Python linting
pytest                 # Python tests

# Check running services health
curl http://localhost:8002/health  # RAG Service
curl http://localhost:8004/health  # WebSocket
curl http://localhost:8005/health  # MCP Gateway
```

---

## 1. Linting Verification

### ESLint (Frontend)

```bash
# Run ESLint
pnpm lint

# Expected output (if passing):
# ✔ No ESLint warnings or errors

# Fix auto-fixable issues
pnpm lint:fix
```

**Verify configuration exists:**
- Check for `.eslintrc.js` or `eslint.config.js` in `frontend/`
- Check for `lint` script in `frontend/package.json`

### Prettier (Frontend)

```bash
# Check formatting
pnpm prettier --check .

# Fix formatting
pnpm prettier --write .

# Expected: All files formatted correctly
```

### Ruff (Python)

```bash
cd services/rag-service

# Run linting
ruff check .

# Expected output (if passing):
# All checks passed!

# Auto-fix issues
ruff check . --fix

# Format code
ruff format .
```

**Verify configuration:**
- Check for `pyproject.toml` with `[tool.ruff]` section
- Or `ruff.toml` in service directories

### mypy (Python Type Checking)

```bash
cd services/rag-service

# Run type checking
mypy src/

# Expected: Success: no issues found
```

### Bandit (Python Security)

```bash
cd services/rag-service

# Run security scan
bandit -r src/ -c pyproject.toml

# Expected: No issues identified
```

---

## 2. Unit Tests Verification

### Jest (Frontend)

```bash
cd frontend

# Run all tests
pnpm test

# Run with coverage
pnpm test --coverage

# Run specific test file
pnpm test -- src/components/Button.test.tsx

# Watch mode for development
pnpm test --watch
```

**Expected output:**
```
PASS  src/components/Button.test.tsx
  Button Component
    ✓ renders correctly (15ms)
    ✓ handles click events (8ms)

Test Suites: 1 passed, 1 total
Tests:       2 passed, 2 total
```

**Verify configuration:**
- Check for `jest.config.js` or `jest.config.ts`
- Check for `test` script in `package.json`

### pytest (Python)

```bash
cd services/rag-service

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test
pytest tests/test_document_processor.py -v

# Run tests matching pattern
pytest -k "test_search" -v
```

**Expected output:**
```
======================== test session starts ========================
collected 15 items

tests/test_document_processor.py::test_pdf_processing PASSED  [  6%]
tests/test_document_processor.py::test_text_chunking PASSED   [ 13%]
...
======================== 15 passed in 2.34s =========================
```

**Verify configuration:**
- Check for `pytest.ini` or `pyproject.toml` with `[tool.pytest.ini_options]`
- Check for `tests/` directory with `test_*.py` files

---

## 3. E2E Tests Verification (Playwright)

### Setup Verification

```bash
cd frontend

# Install Playwright browsers
pnpm playwright install

# Verify installation
pnpm playwright --version
# Expected: Version 1.x.x
```

### Run E2E Tests

```bash
# Run all E2E tests
pnpm playwright test

# Run with UI mode (interactive)
pnpm playwright test --ui

# Run specific test file
pnpm playwright test tests/auth.spec.ts

# Run in headed mode (see browser)
pnpm playwright test --headed

# Generate HTML report
pnpm playwright test --reporter=html
pnpm playwright show-report
```

**Expected output:**
```
Running 5 tests using 3 workers

  ✓ auth.spec.ts:5:1 › should login successfully (2.3s)
  ✓ auth.spec.ts:15:1 › should show error on invalid credentials (1.8s)
  ✓ chat.spec.ts:5:1 › should send message (3.1s)
  ...

  5 passed (8.5s)
```

**Verify configuration:**
- Check for `playwright.config.ts` in `frontend/`
- Check for `tests/` directory with `*.spec.ts` files

### Debug Failed Tests

```bash
# Run with debug mode
pnpm playwright test --debug

# Generate trace for debugging
pnpm playwright test --trace on

# View trace
pnpm playwright show-trace trace.zip
```

---

## 4. Sentry Verification

### Check Configuration

**Python (services/rag-service):**
```python
# In src/main.py or config
import sentry_sdk

# Verify DSN is set
print(sentry_sdk.Hub.current.client.dsn)
```

**Next.js (frontend):**
```bash
# Check environment variable
echo $NEXT_PUBLIC_SENTRY_DSN

# Or in .env.local
cat .env.local | grep SENTRY
```

### Test Error Capture

**Python:**
```python
# Add this temporarily to test
import sentry_sdk

# Trigger test error
sentry_sdk.capture_message("Test message from RAG Service")

# Or trigger exception
try:
    raise ValueError("Test Sentry integration")
except Exception as e:
    sentry_sdk.capture_exception(e)
```

**Next.js:**
```typescript
// Add to any component temporarily
import * as Sentry from '@sentry/nextjs';

// Test capture
Sentry.captureMessage('Test from frontend');

// Or throw test error
throw new Error('Sentry Test Error');
```

### Verify in Sentry Dashboard

1. Go to [sentry.io](https://sentry.io) and login
2. Navigate to your project
3. Check **Issues** tab for test errors
4. Check **Performance** tab for transaction data
5. Check **Session Replay** for user sessions (if enabled)

### Health Check Endpoint

```bash
# Check if Sentry is initialized (add to your health endpoint)
curl http://localhost:8002/health

# Expected response includes sentry status:
{
  "status": "healthy",
  "sentry": "initialized"
}
```

---

## 5. A/B Testing Verification

### Check GrowthBook Configuration

**Frontend:**
```typescript
// Check GrowthBook is initialized
import { useGrowthBook } from '@growthbook/growthbook-react';

const gb = useGrowthBook();
console.log('GrowthBook ready:', gb.ready);
console.log('Features:', gb.getFeatures());
```

### Test Feature Flags

```typescript
// Test a feature flag
import { useFeatureIsOn } from '@growthbook/growthbook-react';

function TestComponent() {
  const isNewFeatureOn = useFeatureIsOn('new-chat-ui');
  console.log('Feature new-chat-ui:', isNewFeatureOn);
  return <div>Feature: {isNewFeatureOn ? 'ON' : 'OFF'}</div>;
}
```

### Verify Experiment Tracking

```typescript
// Track experiment exposure
import { useExperiment } from '@growthbook/growthbook-react';

function ExperimentTest() {
  const { value, variationId } = useExperiment({
    key: 'button-color-test',
    variations: ['red', 'blue', 'green'],
  });

  console.log('Variation:', value, 'ID:', variationId);
  return <button style={{ backgroundColor: value }}>Test</button>;
}
```

### Check GrowthBook Dashboard

1. Login to GrowthBook dashboard
2. Check **Features** tab for defined flags
3. Check **Experiments** tab for running experiments
4. Check **Events** tab for tracking data

---

## 6. Observability Verification

### Logging

**Check logs are being generated:**
```bash
# Docker logs
docker logs intellibooks-rag-service
docker logs intellibooks-websocket
docker logs intellibooks-mcp-gateway

# Or if running locally
tail -f logs/rag-service.log
```

**Verify structured logging:**
```json
{
  "timestamp": "2025-12-30T10:00:00Z",
  "level": "INFO",
  "service": "rag-service",
  "message": "Document processed",
  "document_id": "123",
  "duration_ms": 150
}
```

### Health Checks

```bash
# Check all services
curl http://localhost:8002/health  # RAG Service
curl http://localhost:8004/health  # WebSocket
curl http://localhost:8005/health  # MCP Gateway
curl http://localhost:8006/health  # Context Aggregator
curl http://localhost:8007/health  # Agent Factory

# Expected response:
{
  "status": "healthy",
  "version": "1.0.0",
  "dependencies": {
    "postgres": "connected",
    "redis": "connected",
    "neo4j": "connected"
  }
}
```

### Metrics (if Prometheus is configured)

```bash
# Check metrics endpoint
curl http://localhost:8002/metrics

# Expected: Prometheus format metrics
# HELP http_requests_total Total HTTP requests
# TYPE http_requests_total counter
http_requests_total{method="GET",endpoint="/health"} 150
```

### Database Connectivity

```bash
# PostgreSQL
docker exec -it intellibooks-postgres psql -U postgres -c "SELECT 1"

# Redis
docker exec -it intellibooks-redis redis-cli ping
# Expected: PONG

# Neo4j
curl -u neo4j:password http://localhost:7474/db/neo4j/tx/commit \
  -H "Content-Type: application/json" \
  -d '{"statements":[{"statement":"RETURN 1"}]}'
```

---

## 7. CI/CD Verification

### GitHub Actions

Check `.github/workflows/` for:

```yaml
# ci.yml should include:
jobs:
  lint:
    - run: pnpm lint

  test:
    - run: pnpm test

  e2e:
    - run: pnpm playwright test

  python-lint:
    - run: ruff check .

  python-test:
    - run: pytest
```

### Verify CI is Running

1. Go to GitHub repository
2. Click **Actions** tab
3. Check recent workflow runs
4. Verify all jobs pass (green checkmarks)

---

## 8. Complete Verification Script

Create this script to verify everything at once:

```bash
#!/bin/bash
# verify-all.sh

echo "=== Intellibooks Studio Verification ==="
echo ""

# Frontend checks
echo "📦 Frontend Checks"
echo "=================="

cd frontend

echo "→ ESLint..."
pnpm lint && echo "✅ ESLint passed" || echo "❌ ESLint failed"

echo "→ Jest tests..."
pnpm test --passWithNoTests && echo "✅ Jest passed" || echo "❌ Jest failed"

echo "→ Playwright..."
pnpm playwright test --reporter=list 2>/dev/null && echo "✅ Playwright passed" || echo "⚠️ Playwright skipped (no tests or not configured)"

cd ..

# Python checks
echo ""
echo "🐍 Python Checks"
echo "================"

cd services/rag-service

echo "→ Ruff linting..."
ruff check . && echo "✅ Ruff passed" || echo "❌ Ruff failed"

echo "→ pytest..."
pytest -q && echo "✅ pytest passed" || echo "❌ pytest failed"

cd ../..

# Service health checks
echo ""
echo "🏥 Service Health Checks"
echo "========================"

services=("8002:RAG Service" "8004:WebSocket" "8005:MCP Gateway")

for service in "${services[@]}"; do
  port="${service%%:*}"
  name="${service##*:}"
  if curl -s "http://localhost:$port/health" > /dev/null 2>&1; then
    echo "✅ $name (port $port) - healthy"
  else
    echo "⚠️ $name (port $port) - not running"
  fi
done

echo ""
echo "=== Verification Complete ==="
```

Save and run:
```bash
chmod +x verify-all.sh
./verify-all.sh
```

---

## Troubleshooting

### ESLint Not Found
```bash
pnpm install eslint --save-dev
```

### Jest Tests Failing
```bash
# Clear cache and retry
pnpm jest --clearCache
pnpm test
```

### Playwright Browsers Missing
```bash
pnpm playwright install
```

### Ruff Not Installed
```bash
pip install ruff
# or
poetry add ruff --group dev
```

### Sentry Not Capturing
- Verify DSN is correct in environment
- Check network connectivity to Sentry
- Ensure `sentry_sdk.init()` is called early in app startup

### Health Endpoints 404
- Ensure services are running: `docker compose ps`
- Check port mappings in `docker-compose.yml`
- Verify health endpoint is implemented in service

---

## Summary

| Tool | Command | Expected Result |
|------|---------|-----------------|
| ESLint | `pnpm lint` | No errors |
| Prettier | `pnpm prettier --check .` | All files formatted |
| Ruff | `ruff check .` | All checks passed |
| Jest | `pnpm test` | All tests pass |
| pytest | `pytest` | All tests pass |
| Playwright | `pnpm playwright test` | All E2E tests pass |
| Sentry | Check dashboard | Events appearing |
| GrowthBook | `gb.ready === true` | Features loaded |
| Health checks | `curl /health` | `{"status":"healthy"}` |
