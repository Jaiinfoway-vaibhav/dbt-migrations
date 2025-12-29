import { test, expect } from '@playwright/test';

test.describe('Chat Functionality', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/dashboard');

    // Skip tests if not on dashboard (not authenticated)
    if (!page.url().includes('/dashboard')) {
      test.skip();
    }
  });

  test('should have message input field', async ({ page }) => {
    const input = page.locator(
      'textarea[placeholder*="message"], input[placeholder*="message"], [data-testid="chat-input"]'
    ).first();

    await expect(input).toBeVisible();
  });

  test('should have send button', async ({ page }) => {
    const sendButton = page.locator(
      'button[type="submit"], button:has-text("Send"), [data-testid="send-button"]'
    ).first();

    await expect(sendButton).toBeVisible();
  });

  test('should display message history area', async ({ page }) => {
    const messageArea = page.locator(
      '[data-testid="message-list"], [role="log"], .messages'
    ).first();

    await expect(messageArea).toBeVisible();
  });

  test('should allow typing a message', async ({ page }) => {
    const input = page.locator(
      'textarea[placeholder*="message"], input[placeholder*="message"], [data-testid="chat-input"]'
    ).first();

    await input.fill('Hello, this is a test message');
    await expect(input).toHaveValue('Hello, this is a test message');
  });
});
