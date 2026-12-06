// Optional browser smoke test against the offline build. Never opens live data.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
  try {
    const page = await browser.newPage({ viewport: { width: 1160, height: 800 } });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.setDefaultTimeout(5500);
    await page.goto(pathToFileURL(resolve('dist/Review-Desk.html')).href);
    assert.equal(await page.locator('aside').count(), 0);
    await page.locator('.unit>summary').first().click();
    await page.locator('.path>summary').nth(1).click();
    await page.locator('.criterion .source:visible').first().click();
    assert.match(await page.locator('#detail').innerText(), /artifactDigest/);
    await page.locator('#close').click();
    await page.locator('#second').click();
    assert.match(await page.locator('#units').innerText(), /Hand injury/);
    await page.locator('#first').click();
    assert(await page.locator('.criterion .source:visible').count());
    await page.selectOption('#view', '');
    await page.locator('#global').check();
    await page.fill('#q', 'cookware');
    assert.equal(await page.locator('#rows .row').count(), 1);
    await page.selectOption('#view', 'matrix');
    await page.setViewportSize({ width: 360, height: 770 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 360);
    await page.selectOption('#snapshot', '1');
    assert.equal(await page.locator('.unit:visible').count(), 48);
    await page.locator('#second').click();
    assert.equal(await page.locator('.unit:visible').count(), 12);
    await page.fill('#units input', 'psychisme');
    assert.match(await page.locator('#units').innerText(), /Titre X : Psychisme/);
    assert.equal(await page.locator('.path').count(), 0);
    await page.selectOption('#snapshot', '0');
    assert.equal(await page.locator('.unit:visible').count(), 1);
    assert.deepEqual(errors, []);
    console.log('Passed both schedules, source navigation, search, mobile and snapshot switching.');
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
