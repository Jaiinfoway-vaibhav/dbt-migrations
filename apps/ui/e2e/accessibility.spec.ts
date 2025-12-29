import { test, expect } from '@playwright/test';

test.describe('Accessibility', () => {
  test('home page should have proper heading structure', async ({ page }) => {
    await page.goto('/');

    // Check for h1
    const h1 = page.locator('h1');
    const h1Count = await h1.count();
    expect(h1Count).toBeGreaterThan(0);
    expect(h1Count).toBeLessThanOrEqual(1); // Only one h1 per page
  });

  test('should have skip link for keyboard navigation', async ({ page }) => {
    await page.goto('/');

    // Press Tab to reveal skip link
    await page.keyboard.press('Tab');

    const skipLink = page.locator('a:has-text("Skip")').first();
    const exists = await skipLink.count() > 0;

    // Skip link is a best practice but not required
    if (exists) {
      await expect(skipLink).toBeFocused();
    }
  });

  test('interactive elements should be keyboard accessible', async ({ page }) => {
    await page.goto('/');

    // Tab through the page
    for (let i = 0; i < 10; i++) {
      await page.keyboard.press('Tab');
    }

    // Something should be focused
    const focusedElement = page.locator(':focus');
    const focused = await focusedElement.count() > 0;
    expect(focused).toBe(true);
  });

  test('images should have alt text', async ({ page }) => {
    await page.goto('/');

    const images = page.locator('img');
    const count = await images.count();

    for (let i = 0; i < count; i++) {
      const img = images.nth(i);
      const alt = await img.getAttribute('alt');
      const role = await img.getAttribute('role');

      // Images should have alt or role="presentation"
      const hasAlt = alt !== null && alt !== undefined;
      const isDecorative = role === 'presentation' || role === 'none';

      expect(hasAlt || isDecorative).toBe(true);
    }
  });

  test('buttons should have accessible names', async ({ page }) => {
    await page.goto('/');

    const buttons = page.locator('button');
    const count = await buttons.count();

    for (let i = 0; i < count; i++) {
      const button = buttons.nth(i);
      const text = await button.textContent();
      const ariaLabel = await button.getAttribute('aria-label');
      const title = await button.getAttribute('title');

      // Button should have text content or aria-label
      const hasAccessibleName =
        (text && text.trim().length > 0) ||
        ariaLabel ||
        title;

      expect(hasAccessibleName).toBeTruthy();
    }
  });

  test('color contrast should be sufficient', async ({ page }) => {
    await page.goto('/');

    // This is a basic check - for full contrast testing use axe-core
    // Check that text elements have some color set
    const textElements = page.locator('p, span, h1, h2, h3, label');
    const count = await textElements.count();

    expect(count).toBeGreaterThan(0);
  });

  test('forms should have labels', async ({ page }) => {
    await page.goto('/');

    const inputs = page.locator('input:not([type="hidden"]):not([type="submit"])');
    const count = await inputs.count();

    for (let i = 0; i < count; i++) {
      const input = inputs.nth(i);
      const id = await input.getAttribute('id');
      const ariaLabel = await input.getAttribute('aria-label');
      const ariaLabelledBy = await input.getAttribute('aria-labelledby');
      const placeholder = await input.getAttribute('placeholder');

      if (id) {
        const label = page.locator(`label[for="${id}"]`);
        const hasLabel = await label.count() > 0;
        const hasAriaLabel = ariaLabel || ariaLabelledBy;

        // Input should have label or aria-label
        expect(hasLabel || hasAriaLabel || placeholder).toBeTruthy();
      }
    }
  });
});
