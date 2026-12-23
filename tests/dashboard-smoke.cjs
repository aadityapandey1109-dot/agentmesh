// Optional browser smoke test. Requires Playwright and a Chromium browser.
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');

(async () => {
  const root = path.resolve('.agentmesh', 'browser-' + crypto.randomUUID());
  fs.mkdirSync(path.join(root, 'project'), { recursive: true });
  const repo = path.join(root, 'project');
  const git = (...args) => execFileSync('git', ['-C', repo, ...args], { encoding: 'utf8' });
  git('init');
  fs.writeFileSync(path.join(repo, 'README.md'), 'Disposable dashboard test\n');
  git('add', 'README.md');
  git('-c', 'user.name=Local Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'Initial');
  const token = crypto.randomUUID();
  const port = process.env.AGENTMESH_TEST_PORT || '18741';
  const python = process.env.AGENTMESH_TEST_PYTHON || path.resolve('.venv/Scripts/python.exe');
  const server = spawn(python, ['-m', 'agentmesh'], { env: {
    ...process.env, AGENTMESH_TOKEN: token, AGENTMESH_HOST: '127.0.0.1',
    AGENTMESH_PORT: port, AGENTMESH_DATA: path.join(root, 'data'),
    AGENTMESH_WORKTREES: path.join(root, 'worktrees')
  }, stdio: 'ignore' });
  let browser;
  try {
    const url = 'http://127.0.0.1:' + port;
    for (let i = 0; ; i++) {
      if (i === 100 || server.exitCode !== null) throw Error('Server did not start');
      try { if ((await fetch(url + '/health')).ok) break; } catch {}
      await new Promise(r => setTimeout(r, 100));
    }
    browser = await chromium.launch({ headless: true, executablePath: process.env.PLAYWRIGHT_BROWSER_PATH || undefined });
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url);
    await page.fill('#token', token);
    await page.click('#connect');
    await page.click('#newProject');
    await page.fill('#pname', 'Browser demo');
    await page.fill('#proot', path.join(root, 'project'));
    await page.click('#saveModal');
    await page.waitForFunction(() => document.querySelector('#connection').textContent.includes('Connected'));
    await page.locator('#tasks').getByText('No tasks yet. Create a task to get started.').waitFor();
    await page.click('#newTask');
    await page.fill('#ttitle', 'Browser task');
    await page.click('#saveModal');
    await page.locator('#tasks').getByText('Browser task').waitFor();
    await page.locator('#projectTools summary').click();
    await page.click('#addWorker');
    await page.click('#saveModal');
    await page.locator('#workers').getByText('Local simulated worker').waitFor();
    await page.locator('[data-assign]').click();
    await page.locator('#workerChoice').selectOption({ index: 0 });
    await page.click('#saveModal');
    await page.getByRole('button', { name: 'Review changes' }).waitFor();
    await page.locator('[data-detail]').click();
    await page.locator('#modal').getByText('Worktree location').waitFor();
    await page.click('#detailDiff');
    await page.locator('#modal pre').getByText('agentmesh-simulation.md', { exact: false }).waitFor();
    await page.click('#closeModal');
    page.on('dialog', async dialog => { await dialog.accept(); });
    await page.getByRole('button', { name: 'Review changes' }).click();
    await page.getByRole('button', { name: 'Approve Changes' }).click();
    await page.getByRole('button', { name: 'Apply to Project' }).waitFor();
    await page.click('#closeModal');
    await page.locator('[data-restore]').click();
    await page.locator('#restorations .row').first().waitFor();
    await page.route('**/api/projects/*/workers/*/offline', route =>
      route.fulfill({ status: 409, contentType: 'application/json', body: '{"detail":"Worker is busy"}' }));
    await page.getByRole('button', { name: 'Take offline' }).click();
    await page.locator('#notice').getByText('Worker is busy', { exact: false }).waitFor();
    await page.unroute('**/api/projects/*/workers/*/offline');
    await page.getByRole('button', { name: 'Take offline' }).click();
    await page.getByRole('button', { name: 'Bring online' }).waitFor();
    await page.getByRole('button', { name: 'Bring online' }).click();
    await page.getByRole('button', { name: 'Take offline' }).waitFor();
    await page.getByRole('button', { name: 'Delete', exact: true }).click();
    await page.locator('#workers').getByText('Register a worker to accept tasks.').waitFor();
    const legacy = await browser.newPage();
    await legacy.route('**/health', route => route.fulfill({
      status: 200, contentType: 'application/json', body: '{"status":"ok"}'
    }));
    await legacy.goto(url);
    await legacy.fill('#token', token);
    await legacy.click('#connect');
    await legacy.locator('#notice').getByText('Older or incompatible coordinator', { exact: false }).waitFor();
    await legacy.close();
    assert.deepEqual(errors, []);
    console.log('Dashboard task details, results and project tools verified');
  } finally {
    if (browser) await browser.close();
    server.kill();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
