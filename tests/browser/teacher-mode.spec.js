import { test, expect } from '@playwright/test';
import { isolateRemoteData } from './fixtures/network.js';
import { StorageKeys, progressStorageKey } from '../../src/shared/storage-keys.ts';

test('buluttan öğretmen rolü gelince zorunlu kurulum kapanır', async ({ page }) => {
  await isolateRemoteData(page, { responsibleCourses: false });
  await page.route('**/rest/v1/user_profiles**', route => route.fulfill({ json: [{ account_role: 'teacher' }] }));
  await page.route('**/auth/v1/**', route => route.fulfill({ json: {
    access_token: 'token', refresh_token: 'refresh', expires_in: 86400,
    user: { id: 'cloud-teacher', email: 'hoca@example.test', user_metadata: { username: 'hoca' } },
  } }));
  await page.goto('/');
  await page.locator('#authEmailInput').fill('hoca@example.test');
  await page.locator('#authPasswordInput').fill('password123');
  await page.locator('[data-action="welcome-submit-auth"]').click();
  await expect(page.locator('#welcomeArenaReport')).toContainText('Hoca Modu');
  await expect(page.locator('#profileScreen')).toBeHidden();
  await expect(page.locator('.bottom-navigation')).toBeVisible();
});

test('Hoca Modu ders kapısını kaldırır, kısayolları gösterir ve profili günceller', async ({ page }) => {
  await isolateRemoteData(page, { responsibleCourses: false });
  await page.addInitScript(key => localStorage.setItem(key, JSON.stringify({ AOIHL: ['TÜRK DİLİ VE EDEBİYATI – 1'] })),
    progressStorageKey(StorageKeys.RESPONSIBLE_COURSES, 'account:teacher-test'));
  const updates = [];
  await page.route('**/rest/v1/user_profiles**', async route => {
    if (route.request().method() === 'PATCH') {
      updates.push(route.request().postDataJSON());
      await route.fulfill({ status: 204 });
    } else await route.fulfill({ json: [{ account_role: 'student' }] });
  });
  await page.route('**/auth/v1/**', route => route.fulfill({ json: {
    access_token: 'token', refresh_token: 'refresh', expires_in: 86400,
    user: { id: 'teacher-test', email: 'hoca@example.test', user_metadata: { username: 'hoca' } },
  } }));
  await page.goto('/');
  await page.locator('#authEmailInput').fill('hoca@example.test');
  await page.locator('#authPasswordInput').fill('password123');
  await page.locator('[data-action="welcome-submit-auth"]').click();
  await expect(page.locator('#authUserNameDisplay')).toHaveText('hoca');
  await page.locator('#btnMasterConsole').click();
  const toggle = page.locator('[data-action="toggle-teacher-mode"]');
  await expect(toggle.locator('svg[viewBox="0 0 24 24"][aria-hidden="true"]')).toBeVisible();
  const status = toggle.locator('[data-role="teacher-mode-status"]');
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await expect(status).toHaveText('Kapalı');
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await expect(status).toHaveText('Açık');
  await expect.poll(() => updates).toContainEqual({ account_role: 'teacher' });
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await expect(status).toHaveText('Kapalı');
  await toggle.click();
  await expect(status).toHaveText('Açık');
  const report = page.locator('#welcomeArenaReport');
  await expect(report.getByText('Hoca Modu')).toBeVisible();
  await expect(report.getByRole('button', { name: 'Sınıf / Oda Başlat' })).toBeVisible();
  await expect(report.getByRole('button', { name: 'Soru Kitapçığına Geç' })).toBeVisible();
  await expect(report.getByText('SORUMLU BAŞARI')).toHaveCount(0);
  await page.locator('#btnMasterConsole').click();
  await report.getByRole('button', { name: 'Soru Kitapçığına Geç' }).click();
  await expect(page.locator('#profileScreen')).toBeHidden();
  await expect(page.locator('.booklet-question').first()).toBeVisible();
});
