import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright-core';

const baseURL = process.env.BASE_URL || 'http://127.0.0.1:8085';

function findBrowser() {
  const env = process.env;
  if (env.CHROME_PATH) return env.CHROME_PATH;
  const candidates = [
    ...[env.ProgramFiles, env['ProgramFiles(x86)'], env.LOCALAPPDATA]
      .filter(Boolean)
      .flatMap((dir) => [
        join(dir, 'Google/Chrome/Application/chrome.exe'),
        join(dir, 'Microsoft/Edge/Application/msedge.exe'),
      ]),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/usr/bin/microsoft-edge',
    '/snap/bin/chromium',
  ];
  const executable = candidates.find((path) => existsSync(path));
  assert.ok(executable, 'Set CHROME_PATH to a Chrome, Edge or Chromium executable');
  return executable;
}

let browser;
before(async () => {
  browser = await chromium.launch({ executablePath: findBrowser(), headless: true });
});
after(async () => {
  await browser?.close();
});

async function checkWidth(page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  assert.ok(overflow <= 1, `Page overflows horizontally by ${overflow}px`);
}

async function submit(page, selector, method, path) {
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.request().method() === method && new URL(r.url()).pathname === path),
    page.locator(selector).click(),
  ]);
  assert.equal(response.status(), 200, `${method} ${path} failed`);
}

async function resetWorkspace(page) {
  await page.locator('#demo').click();
  await page.locator('#reset').click();
  await submit(page, '#confirm-reset', 'POST', '/api/reset');
}

for (const width of [360, 768, 1440]) {
  test(`filter, enroll, reload and reset at ${width}px`, async (t) => {
    // Each context gets its own workspace, including when testing the public demo.
    const page = await browser.newPage({ viewport: { width, height: 850 }, locale: 'ru-RU' });
    t.after(() => page.close());
    page.setDefaultTimeout(15_000);
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));

    const course = page.locator('.course[data-course="python"]');
    const application = page.locator('[data-id="1042"]:visible');
    const design = page.locator('[data-id="1041"]:visible');
    const otherPython = page.locator('[data-id="1039"]:visible');
    const search = page.locator('#search');
    const detail = page.locator('dialog#detail');

    await page.goto(baseURL);
    await application.filter({ hasText: 'Новая' }).waitFor();
    await design.waitFor();
    await page.evaluate(() => document.fonts.ready.then(() => true));
    await checkWidth(page);

    await course.click();
    await design.waitFor({ state: 'hidden' });
    await otherPython.waitFor();
    assert.ok(await application.isVisible());
    await course.click();
    await design.waitFor();

    assert.equal(await search.getAttribute('placeholder'), 'Поиск по имени или №');
    await search.fill('1042');
    await otherPython.waitFor({ state: 'hidden' });
    assert.ok(await design.isHidden());
    await application.click();
    await detail.waitFor();
    await checkWidth(page);
    const radio = detail.locator('input[value="enrolled"]');
    const label = detail.locator('label:has(input[value="enrolled"])');
    if (await label.count()) {
      await label.click();
    } else {
      const id = await radio.getAttribute('id');
      assert.ok(id, 'The enrollment option must have a label');
      await detail.locator(`label[for="${id}"]`).click();
    }
    assert.ok(await radio.isChecked());
    await submit(page, '#save', 'PATCH', '/api/applications/1042');
    await detail.waitFor({ state: 'hidden' });

    await page.reload();
    await application.filter({ hasText: 'Зачислена' }).waitFor();
    await checkWidth(page);
    await resetWorkspace(page);
    await application.filter({ hasText: 'Новая' }).waitFor();
    await checkWidth(page);
    assert.deepEqual(errors, []);
  });
}

for (const width of [360, 1440]) {
  test(`waitlist survives reload and fills a released seat at ${width}px`, async (t) => {
    const page = await browser.newPage({ viewport: { width, height: 850 }, locale: 'ru-RU' });
    t.after(() => page.close());
    page.setDefaultTimeout(15_000);

    const row = (id) => page.locator(`#rows [data-id="${id}"]`);
    const occupancy = page.locator('.course[data-course="python"] .occupancy');
    const detail = page.locator('#detail');
    async function setStatus(id, status) {
      await row(id).click();
      await detail.locator(`label:has(input[value="${status}"])`).click();
      if (status === 'declined') {
        assert.match(await detail.locator('#feedback').textContent(), /Артём Белов/);
      }
      if (status === 'waitlisted') {
        assert.ok(await detail.locator('input[value="enrolled"]').isDisabled());
        await checkWidth(page);
      }
      await submit(page, '#save', 'PATCH', `/api/applications/${id}`);
      await detail.waitFor({ state: 'hidden' });
    }

    await page.goto(baseURL);
    await setStatus(1042, 'enrolled');
    assert.match(await occupancy.textContent(), /5 из 5/);
    await setStatus(1039, 'waitlisted');

    await page.reload();
    await row(1039).locator('.pill').filter({ hasText: '№1' }).waitFor();
    assert.match(await page.locator('[data-course="python"] .queue-count').textContent(), /1/);
    await page.locator('#tabs [data-status="waitlisted"]').click();
    await row(1042).waitFor({ state: 'hidden' });
    assert.ok(await row(1039).isVisible());
    await checkWidth(page);

    await page.locator('#tabs [data-status=""]').click();
    await setStatus(1042, 'declined');
    await page.locator('#toast').filter({ hasText: 'Артём Белов' }).waitFor();
    await row(1039).locator('.pill').filter({ hasText: 'Зачислена' }).waitFor();
    assert.equal(await page.locator('.queue-count').count(), 0);
    assert.match(await occupancy.textContent(), /5 из 5/);

    await resetWorkspace(page);
    await row(1039).filter({ hasText: 'Новая' }).waitFor();
    assert.match(await occupancy.textContent(), /4 из 5/);
  });
}
