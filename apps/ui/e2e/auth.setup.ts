import { test as setup, expect } from '@playwright/test';

const authFile = 'playwright/.auth/user.json';

/**
 * Authentication setup for E2E tests
 * This runs before all tests to establish authenticated session
 */
setup('authenticate', async ({ page }) => {
  // Skip auth in CI if using mock auth
  if (process.env.CI && process.env.MOCK_AUTH === 'true') {
    console.log('Using mock authentication in CI');
    return;
  }

  // Navigate to login page
  await page.goto('/sign-in');

  // Wait for Clerk to load
  await page.waitForSelector('[data-clerk-component]', { timeout: 10000 }).catch(() => {
    console.log('Clerk component not found, might be using different auth');
  });

  // For development with test credentials
  if (process.env.TEST_USER_EMAIL && process.env.TEST_USER_PASSWORD) {
    // Fill in email
    await page.fill('input[name="identifier"]', process.env.TEST_USER_EMAIL);
    await page.click('button[type="submit"]');

    // Wait for password field
    await page.waitForSelector('input[name="password"]');
    await page.fill('input[name="password"]', process.env.TEST_USER_PASSWORD);
    await page.click('button[type="submit"]');

    // Wait for redirect to dashboard
    await page.waitForURL('**/dashboard**', { timeout: 30000 });

    // Verify authentication
    await expect(page.locator('[data-testid="user-menu"]')).toBeVisible();
  }

  // Save authenticated state
  await page.context().storageState({ path: authFile });
});
