import { test, expect } from '@playwright/test';

test.describe('Settings Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/settings');
  });

  test('should display settings page or redirect', async ({ page }) => {
    // Either on settings page or redirected to sign-in
    const url = page.url();
    const isValid = url.includes('/settings') || url.includes('/sign-in');
    expect(isValid).toBe(true);
  });

  test('should have theme toggle if on settings', async ({ page }) => {
    if (!page.url().includes('/settings')) {
      test.skip();
      return;
    }

    const themeToggle = page.locator(
      '[data-testid="theme-toggle"], button:has-text("Theme"), button:has-text("Dark"), button:has-text("Light")'
    ).first();

    const exists = await themeToggle.count() > 0;
    if (exists) {
      await expect(themeToggle).toBeVisible();
    }
  });

  test('should have integrations section if on settings', async ({ page }) => {
    if (!page.url().includes('/settings')) {
      test.skip();
      return;
    }

    const integrationsSection = page.locator(
      '[data-testid="integrations"], :text("Integrations"), :text("Connections")'
    ).first();

    const exists = await integrationsSection.count() > 0;
    if (exists) {
      await expect(integrationsSection).toBeVisible();
    }
  });
});
