// Finish the selected program using its first available subject and term.
export async function saveSelectedProgram(page) {
  await page.locator('[data-action="setup-next-step"]').click();
  await page.locator('[data-action="toggle-setup-subject"]').first().click();
  const next = page.locator('[data-action="setup-next-step"]');
  if (await next.count()) {
    await next.click();
    await page.locator('[data-action="toggle-responsible-course"]').first().click();
  }
  await page.locator('#btnSaveResponsibleCourses').click();
}
