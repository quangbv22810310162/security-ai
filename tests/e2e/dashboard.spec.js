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


test('admin draws restricted, safe lying and climbing zones', async ({ page }) => {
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

  let zones = await page.request.get('/cameras/camera-a/zones');
  expect(zones.ok()).toBeTruthy();
  let savedZones = (await zones.json()).zones;
  expect(savedZones).toHaveLength(1);
  expect(savedZones[0].type).toBe('restricted');
  expect(savedZones[0].points).toHaveLength(4);

  await page.locator('#zone_type_select').selectOption('safe_lying');
  await page.locator('#zone_draw_button').click();
  await canvas.click({ position: { x: box.width * 0.55, y: box.height * 0.55 } });
  await canvas.click({ position: { x: box.width * 0.9, y: box.height * 0.55 } });
  await canvas.click({ position: { x: box.width * 0.9, y: box.height * 0.9 } });
  await canvas.click({ position: { x: box.width * 0.55, y: box.height * 0.9 } });
  await page.locator('#zone_finish_button').click();
  await page.locator('#zone_save_button').click();

  zones = await page.request.get('/cameras/camera-a/zones');
  expect(zones.ok()).toBeTruthy();
  savedZones = (await zones.json()).zones;
  expect(savedZones).toHaveLength(2);
  expect(savedZones.map(zone => zone.type).sort()).toEqual([
    'restricted',
    'safe_lying'
  ]);

  const safeZone = savedZones.find(zone => zone.type === 'safe_lying');
  expect(safeZone.points).toHaveLength(4);

  await page.locator('#zone_type_select').selectOption('climb');
  await page.locator('#zone_draw_button').click();
  await canvas.click({ position: { x: box.width * 0.05, y: box.height * 0.1 } });
  await canvas.click({ position: { x: box.width * 0.18, y: box.height * 0.1 } });
  await canvas.click({ position: { x: box.width * 0.18, y: box.height * 0.9 } });
  await canvas.click({ position: { x: box.width * 0.05, y: box.height * 0.9 } });
  await page.locator('#zone_finish_button').click();
  await page.locator('#zone_save_button').click();

  zones = await page.request.get('/cameras/camera-a/zones');
  savedZones = (await zones.json()).zones;
  expect(savedZones).toHaveLength(3);
  expect(savedZones.map(zone => zone.type).sort()).toEqual([
    'climb',
    'restricted',
    'safe_lying'
  ]);

  page.once('dialog', dialog => dialog.accept());
  await page.locator('#zone_delete_button').click();
  zones = await page.request.get('/cameras/camera-a/zones');
  savedZones = (await zones.json()).zones;
  expect(savedZones).toHaveLength(2);
  expect(savedZones.map(zone => zone.type).sort()).toEqual([
    'restricted',
    'safe_lying'
  ]);
});


test('admin configures Telegram notifications', async ({ page }) => {
  await login(page, 'admin');

  const telegram = page.locator('.notification-row[data-channel="telegram"]');
  await expect(page.locator('.notification-row[data-channel="sms"]')).toHaveCount(0);
  await expect(page.locator('.notification-row[data-channel="zalo"]')).toHaveCount(1);
  await expect(page.locator('.notification-row[data-channel="push"]')).toHaveCount(1);
  await expect(page.locator('.push-save')).toBeDisabled();
  await telegram.locator('.notification-destination').fill('123456789');
  await telegram.locator('.notification-active').check();
  await telegram.locator('.notification-save').click();
  await expect(page.locator('#notification_status')).toContainText('Đã lưu kênh Telegram');
  await expect(page.locator('#operations_metrics')).toContainText('Camera hoạt động');
  await expect(page.locator('#ai_quality_metrics')).toContainText('Mẫu đã phân loại');
});


test('admin calibrates camera and records a missed incident', async ({ page }) => {
  await login(page, 'admin');
  await expect(page.locator('#camera-calibration')).toBeVisible();
  const confidence = page.locator('[data-calibration="confidence"]');
  await expect(confidence).toHaveValue('0.6');
  await confidence.fill('0.72');
  await page.locator('#save_calibration').click();
  await expect(page.locator('#calibration_status')).toContainText('admin');

  const saved = await page.request.get('/cameras/camera-a/calibration');
  expect((await saved.json()).thresholds.confidence).toBe(0.72);

  await page.locator('#missed_event_type').selectOption('person_fall_detected');
  await page.locator('#missed_note').fill('Người ngã ngoài khung cảnh báo');
  await page.locator('#missed_incident_form button[type="submit"]').click();
  await expect(page.locator('#ai_quality_metrics')).toContainText('Sự cố bị bỏ sót');
  await expect(page.locator('#ai_quality_metrics')).toContainText('1');
});


test('viewer cannot see admin or zone operation controls', async ({ page }) => {
  await login(page, 'viewer');
  await expect(page.locator('#user-management')).toBeHidden();
  await expect(page.locator('#camera-calibration')).toBeHidden();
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
  await expect(page.locator('#objects')).toContainText('Tư thế: Có');
  await expect(page.locator('#officer')).toContainText('NGHIÊM TRỌNG');
  await expect(page.locator('#officer')).toContainText('Phát hiện người nằm bất động');
  await expect(page.locator('#officer')).not.toContainText('Person');
});


test('mobile dashboard uses compatible camera frames', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const frameRequest = page.waitForRequest(request => (
    new URL(request.url()).pathname === '/cameras/camera-a/frame.jpg'
  ));

  await login(page, 'viewer');
  await frameRequest;
  await expect(page.locator('#live_camera_image')).toHaveAttribute(
    'src',
    /\/cameras\/camera-a\/frame\.jpg\?t=\d+/
  );
});
