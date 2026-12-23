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
    await page.waitForFunction(() => document.querySelector('#connection').textContent.includes('Live'));
    await page.locator('#tasks').getByText('No tasks. Create a plan to get started.').waitFor();
    await page.click('#newTask');
    await page.fill('#ttitle', 'Browser task');
    await page.click('#saveModal');
    await page.locator('#tasks').getByText('Browser task').waitFor();
    await page.click('#addWorker');
    await page.click('#saveModal');
    await page.locator('#workers').getByText('Local simulated worker').waitFor();
    await page.locator('#events').getByText('worker.registered').waitFor();
    const project = await page.inputValue('#project');
    const workers = await (await fetch(url + '/api/projects/' + project + '/workers', {
      headers: { Authorization: 'Bearer ' + token }
    })).json();
    execFileSync(python, ['-m', 'agentmesh.worker', '--project', project, '--worker', workers.workers[0].id,
      '--provider', 'simulated', '--repository', repo, '--worktrees', path.join(root, 'worktrees'),
      '--server', url, '--once'], { env: { ...process.env, AGENTMESH_TOKEN: token }, timeout: 45000 });
    await page.locator('[data-check]').waitFor();
    await page.locator('[data-check]').click();
    await page.locator('#modal pre').getByText('agentmesh-simulation.md', { exact: false }).waitFor();
    await page.click('#closeModal');
    page.once('dialog', dialog => dialog.accept());
    await page.locator('[data-restore]').click();
    await page.locator('#restorations').getByText('No restorations.').waitFor({ state: 'hidden' });
    assert.deepEqual(errors, []);
    console.log('Dashboard project, task, worker and live activity verified');
  } finally {
    if (browser) await browser.close();
    server.kill();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
