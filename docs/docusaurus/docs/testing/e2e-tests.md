---
sidebar_position: 4
---

# End-to-End Tests

Guide to running E2E tests with Playwright for Intellibooks Studio.

## Overview

E2E tests verify complete user flows across the entire application stack.

**Location:** `apps/ui/e2e/`

**Framework:** Playwright

## Setup

### Install Playwright

```bash
cd apps/ui
pnpm add -D @playwright/test
npx playwright install
```

### Configuration

```typescript
// apps/ui/playwright.config.ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: 'html',
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'] },
    },
    {
      name: 'webkit',
      use: { ...devices['Desktop Safari'] },
    },
    {
      name: 'Mobile Chrome',
      use: { ...devices['Pixel 5'] },
    },
  ],
  webServer: {
    command: 'pnpm dev',
    url: 'http://localhost:3000',
    reuseExistingServer: !process.env.CI,
  },
});
```

## Running Tests

```bash
# Run all E2E tests
pnpm e2e

# Run specific test file
pnpm playwright test e2e/chat.spec.ts

# Run in headed mode (see browser)
pnpm playwright test --headed

# Run in debug mode
pnpm playwright test --debug

# Run specific browser
pnpm playwright test --project=chromium

# Generate test report
pnpm playwright show-report
```

## Test Files

### Available Tests

| File | Description |
|------|-------------|
| `home.spec.ts` | Landing page tests |
| `chat.spec.ts` | Chat interface tests |
| `file-upload.spec.ts` | Document upload flow |
| `dashboard.spec.ts` | Dashboard functionality |
| `settings.spec.ts` | Settings page tests |
| `accessibility.spec.ts` | WCAG compliance tests |

### Example Tests

#### Home Page

```typescript
// e2e/home.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Home Page', () => {
  test('has correct title', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/Intellibooks Studio/);
  });

  test('navigates to chat', async ({ page }) => {
    await page.goto('/');
    await page.click('text=Start Chat');
    await expect(page).toHaveURL(/\/chat/);
  });

  test('shows features section', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('text=RAG Pipeline')).toBeVisible();
    await expect(page.locator('text=MCP Integrations')).toBeVisible();
  });
});
```

#### Chat Interface

```typescript
// e2e/chat.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Chat Interface', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/chat');
  });

  test('sends a message', async ({ page }) => {
    const input = page.getByPlaceholder(/type a message/i);
    await input.fill('Hello, how are you?');
    await input.press('Enter');

    // Wait for response
    await expect(page.locator('.message.user')).toContainText('Hello, how are you?');
    await expect(page.locator('.message.assistant')).toBeVisible({ timeout: 10000 });
  });

  test('shows typing indicator', async ({ page }) => {
    const input = page.getByPlaceholder(/type a message/i);
    await input.fill('What is machine learning?');
    await input.press('Enter');

    await expect(page.locator('.typing-indicator')).toBeVisible();
  });

  test('clears chat history', async ({ page }) => {
    // Send a message first
    const input = page.getByPlaceholder(/type a message/i);
    await input.fill('Test message');
    await input.press('Enter');

    // Clear chat
    await page.click('[aria-label="Clear chat"]');
    await page.click('text=Confirm');

    await expect(page.locator('.message')).toHaveCount(0);
  });
});
```

#### File Upload

```typescript
// e2e/file-upload.spec.ts
import { test, expect } from '@playwright/test';
import path from 'path';

test.describe('File Upload', () => {
  test('uploads a PDF document', async ({ page }) => {
    await page.goto('/documents');

    // Upload file
    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(path.join(__dirname, 'fixtures/sample.pdf'));

    // Wait for upload
    await expect(page.locator('text=Upload complete')).toBeVisible({ timeout: 30000 });

    // Verify document appears in list
    await expect(page.locator('text=sample.pdf')).toBeVisible();
  });

  test('shows error for invalid file type', async ({ page }) => {
    await page.goto('/documents');

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(path.join(__dirname, 'fixtures/invalid.exe'));

    await expect(page.locator('text=Invalid file type')).toBeVisible();
  });
});
```

#### Accessibility

```typescript
// e2e/accessibility.spec.ts
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test.describe('Accessibility', () => {
  test('home page has no accessibility violations', async ({ page }) => {
    await page.goto('/');

    const results = await new AxeBuilder({ page }).analyze();
    expect(results.violations).toEqual([]);
  });

  test('chat page has no accessibility violations', async ({ page }) => {
    await page.goto('/chat');

    const results = await new AxeBuilder({ page })
      .exclude('.third-party-widget') // Exclude known issues
      .analyze();

    expect(results.violations).toEqual([]);
  });

  test('keyboard navigation works', async ({ page }) => {
    await page.goto('/');

    // Tab through interactive elements
    await page.keyboard.press('Tab');
    await expect(page.locator(':focus')).toBeVisible();

    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');

    // Should navigate
    await expect(page).not.toHaveURL('/');
  });
});
```

## Test Fixtures

Create test data in `e2e/fixtures/`:

```
e2e/
├── fixtures/
│   ├── sample.pdf
│   ├── sample.docx
│   ├── sample.txt
│   └── test-data.json
├── home.spec.ts
├── chat.spec.ts
└── file-upload.spec.ts
```

## Page Objects

For complex tests, use page objects:

```typescript
// e2e/pages/ChatPage.ts
import { Page, Locator } from '@playwright/test';

export class ChatPage {
  readonly page: Page;
  readonly messageInput: Locator;
  readonly sendButton: Locator;
  readonly messages: Locator;

  constructor(page: Page) {
    this.page = page;
    this.messageInput = page.getByPlaceholder(/type a message/i);
    this.sendButton = page.getByRole('button', { name: /send/i });
    this.messages = page.locator('.message');
  }

  async goto() {
    await this.page.goto('/chat');
  }

  async sendMessage(text: string) {
    await this.messageInput.fill(text);
    await this.sendButton.click();
  }

  async waitForResponse() {
    await this.page.waitForSelector('.message.assistant', { timeout: 10000 });
  }
}

// Usage in test
test('sends message using page object', async ({ page }) => {
  const chatPage = new ChatPage(page);
  await chatPage.goto();
  await chatPage.sendMessage('Hello');
  await chatPage.waitForResponse();
});
```

## CI Integration

```yaml
# .github/workflows/ci.yml
e2e:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4

    - name: Setup Node.js
      uses: actions/setup-node@v4
      with:
        node-version: '20'

    - name: Install dependencies
      run: pnpm install

    - name: Install Playwright browsers
      run: npx playwright install --with-deps

    - name: Start services
      run: |
        docker-compose up -d
        pnpm dev &
        npx wait-on http://localhost:3000

    - name: Run E2E tests
      run: pnpm e2e

    - name: Upload test report
      uses: actions/upload-artifact@v4
      if: always()
      with:
        name: playwright-report
        path: playwright-report/
```

## Best Practices

1. **Test critical user journeys** - Focus on main flows
2. **Use data-testid** - For stable selectors
3. **Wait for elements** - Use proper waits, not sleep
4. **Isolate tests** - Each test should be independent
5. **Use fixtures** - For test data
6. **Parallel execution** - Speed up test runs
7. **Screenshot on failure** - For debugging
8. **Accessibility testing** - Include a11y checks
