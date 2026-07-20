const { test, expect } = require('@playwright/test');


async function login(page, username) {
  await page.goto('/dashboard');
  await page.locator('#login_username').fill(username);
  await page.locator('#login_password').fill('123456');
  await page.locator('#login_form button[type="submit"]').click();
  await expect(page.locator('#auth_overlay')).toBeHidden();
  await expect(page.locator('#camera_badge')).toContainText('Camera kiểm thử');
}


test.beforeEach(async ({ request }) => {
  await request.post('/e2e/reset');
});


test('admin logs in, draws a zone and configures Telegram', async ({ page }) => {
  await login(page, 'admin');
  await expect(page.locator('#user-management')).toBeVisible();
  await page.locator('#zone_draw_button').click();
  const canvas = page.locator('#zone_canvas');
  await expect(canvas).toBeVisible();
  const box = await canvas.boundingBox();
  expect(box).not.toBeNull();
  await canvas.click({ position: { x: box.width * 0.25, y: box.height * 0.25 } });
  await canvas.click({ position: { x: box.width * 0.75, y: box.height * 0.25 } });
  await canvas.click({ position: { x: box.width * 0.75, y: box.height * 0.75 } });
  await canvas.click({ position: { x: box.width * 0.25, y: box.height * 0.75 } });
  await page.locator('#zone_finish_button').click();
  await page.locator('#zone_save_button').click();
  await expect(page.locator('#zone_instruction')).toContainText('Đã lưu');

  const zones = await page.request.get('/cameras/camera-a/zones');
  expect(zones.ok()).toBeTruthy();
  expect((await zones.json()).zones[0].points).toHaveLength(4);

  const telegram = page.locator('.notification-row[data-channel="telegram"]');
  await telegram.locator('.notification-destination').fill('123456789');
  await telegram.locator('.notification-active').check();
  await telegram.locator('.notification-save').click();
  await expect(page.locator('#notification_status')).toContainText('Đã lưu kênh Telegram');
  await expect(page.locator('#operations_metrics')).toContainText('Camera hoạt động');
  await expect(page.locator('#ai_quality_metrics')).toContainText('Mẫu đã phân loại');
});


test('viewer cannot see admin or zone operation controls', async ({ page }) => {
  await login(page, 'viewer');
  await expect(page.locator('#user-management')).toBeHidden();
  await expect(page.locator('#restart_camera_button')).toBeHidden();
  await expect(page.locator('#zone_tools')).toBeHidden();
});


test('operator can edit zones but cannot restart cameras', async ({ page }) => {
  await login(page, 'operator');
  await expect(page.locator('#user-management')).toBeHidden();
  await expect(page.locator('#zone_tools')).toBeVisible();
  await expect(page.locator('#restart_camera_button')).toBeHidden();
});


test('dashboard renders critical fall-analysis state', async ({ page }) => {
  await login(page, 'viewer');
  await expect(page.locator('#objects')).toContainText('Nằm bất động');
  await expect(page.locator('#objects')).toContainText('NGHIÊM TRỌNG');
  await expect(page.locator('#objects')).toContainText('Pose: Có');
  await expect(page.locator('#officer')).toContainText('NGHIÊM TRỌNG');
});
