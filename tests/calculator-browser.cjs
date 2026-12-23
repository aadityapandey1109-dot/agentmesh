const { chromium } = require('playwright');
const assert = require('node:assert/strict');

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.PLAYWRIGHT_BROWSER_PATH });
  try {
    const page = await browser.newPage();
    await page.goto(process.argv[2]);
    const display = () => page.locator('#display').textContent();
    await page.getByRole('button', { name: '2', exact: true }).click();
    await page.getByRole('button', { name: 'Add' }).click();
    await page.getByRole('button', { name: '3', exact: true }).click();
    await page.getByRole('button', { name: 'Equals' }).click();
    assert.equal(await display(), '5');
    await page.keyboard.press('Escape');
    await page.keyboard.type('8*7');
    await page.keyboard.press('Enter');
    assert.equal(await display(), '56');
    await page.keyboard.press('c');
    assert.equal(await display(), '0');
    await page.keyboard.type('8/0');
    await page.keyboard.press('Enter');
    assert.equal(await display(), 'Error');
    console.log('Calculator browser checks passed');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
