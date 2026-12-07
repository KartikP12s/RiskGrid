import { expect, test } from '@playwright/test';

test('explores portfolios, horizon, and scenario details', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Global Macro', exact: true })).toBeVisible();
  await expect(page.getByRole('img', { name: /10,000 scenarios/ })).toBeVisible();
  await page.getByRole('combobox', { name: 'Portfolio', exact: true }).selectOption('defensive');
  await page.getByRole('combobox', { name: 'Horizon', exact: true }).selectOption('5');
  await page.getByRole('combobox', { name: 'Confidence', exact: true }).selectOption('95');
  await page.getByRole('combobox', { name: 'Scenarios', exact: true }).selectOption('50000');
  await expect(page.getByText('Settings changed.', { exact: false })).toBeVisible();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('heading', { name: 'Defensive Allocation', exact: true })).toBeVisible();
  await expect(page.getByText('95% confidence · 5d horizon')).toBeVisible();
  await expect(page.getByRole('img', { name: /50,000 scenarios/ })).toBeVisible();
  await page.getByText('Inflation resurgence', { exact: true }).click();
  await expect(page.getByText('75 bp', { exact: true })).toBeVisible();
  await page.getByText('Position sensitivities', { exact: true }).click();
  await expect(page.getByRole('rowheader', { name: 'US Treasury 30Y' })).toBeVisible();
});

test('keeps the last result visible through an API error on a narrow screen', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Global Macro', exact: true })).toBeVisible();
  await page.route('**/api/v1/analysis', route =>
    route.fulfill({ status: 503, json: { detail: 'Risk engine unavailable.' } }), { times: 1 });
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('alert')).toHaveText('Risk engine unavailable.');
  await expect(page.getByRole('img', { name: /10,000 scenarios/ })).toBeVisible();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Run analysis' })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
