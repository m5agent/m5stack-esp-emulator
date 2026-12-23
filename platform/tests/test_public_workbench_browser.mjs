// Default: browser contracts only. --real-browser-runtime explicitly runs the
// official PaperS3 guest in the exported WASM. --embedding-isolation uses a
// WASM export to exercise the blocked-iframe UI without running a guest.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {resolve, dirname, extname} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const {chromium} = await import(process.env.M5_WASM_NODE_MODULES
  ? pathToFileURL(resolve(process.env.M5_WASM_NODE_MODULES, 'playwright/index.mjs')).href : 'playwright');

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const site = resolve(process.env.M5_PUBLIC_SITE || resolve(repo, '.work/public-ux-contract-site'));
const out = process.env.M5_PUBLIC_UI_OUT || '/tmp/m5-public-workbench-browser';
const realBrowser = process.argv.includes('--real-browser-runtime');
const embeddingIsolation = process.argv.includes('--embedding-isolation');
const pickerOnly = process.argv.includes('--device-picker-only');
assert.ok(!(realBrowser && embeddingIsolation), 'select one browser regression');
assert.ok(!pickerOnly || (!realBrowser && !embeddingIsolation), 'picker contracts require a host-only export');
const runtimeArgument = process.argv.indexOf('--runtime');
const runtimePath = resolve(
  runtimeArgument >= 0 ? process.argv[runtimeArgument + 1] : resolve(repo, '.work/browser-runtime'),
);
const firmwarePath = resolve(
  process.env.M5_PUBLIC_FIRMWARE || resolve(repo, '.work/public-firmware-fixtures/papers3-factory-v0.5.bin'),
);
const realFirmwareSha = 'd6733a0ca378f95335fa5fba4d4d992fb1dd97c17557b20e9aebfca08ba6d624';
const checkpoints = [];
const executedSourcePaths = [
  'platform/web/index.html',
  'platform/web/public.js',
  'platform/web/public.css',
  'platform/web/public-unit-assembly.js',
  'platform/web/unit-panel.js',
  'platform/web/public-session-controller.js',
  'platform/web/serial-channel-state.js',
  'platform/web/public-service-program.js',
  'platform/web/public-service.js',
  'platform/web/uiflow-cloud-status.js',
  'platform/web/model-shell.js',
  'platform/tests/test_public_workbench_browser.mjs',
];
const executedSourceHashes = Object.fromEntries(
  await Promise.all(
    executedSourcePaths.map(async (path) => [
      path,
      createHash('sha256')
        .update(await readFile(resolve(repo, path)))
        .digest('hex'),
    ]),
  ),
);
const exportedSourceHashes = Object.fromEntries(
  await Promise.all(
    executedSourcePaths.slice(0, -1).map(async (path) => [
      path,
      createHash('sha256')
        .update(await readFile(resolve(site, path)))
        .digest('hex'),
    ]),
  ),
);
const siteManifest = JSON.parse(await readFile(resolve(site, 'public-site-manifest.json'), 'utf8'));
const exportedAssets = new Set(siteManifest.assets.map(asset => asset.path));
for (const path of ['platform/units/catalog.json', 'platform/units/host-ports.json', 'platform/units/runtime-profiles.json'])
  assert.ok(exportedAssets.has(path), 'offline wiring contract must be part of the export closed set: ' + path);
let runtimeManifest;
if (realBrowser) {
  runtimeManifest = JSON.parse(await readFile(resolve(runtimePath, 'runtime.json'), 'utf8'));
  assert.equal(runtimeManifest.build.kind, 'source-build');
  assert.equal(
    createHash('sha256')
      .update(await readFile(firmwarePath))
      .digest('hex'),
    realFirmwareSha,
  );
}
await mkdir(out, {recursive: true});
const checks = [],
  pageErrors = [],
  requests = [], workers = [];
const server = createServer(async (request, response) => {
  const url = new URL(request.url, 'http://localhost');
  if (url.pathname === '/embedding-fixture/' && embeddingIsolation) {
    response.writeHead(200, {'Content-Type': 'text/html'});
    response.end('<!doctype html><title>Unisolated host</title><iframe title="Workbench" width="1200" height="850" allow="cross-origin-isolated" src="/showcase/?device=cores3&mode=browser&autostart=0"></iframe>');
    return;
  }
  if (url.pathname === '/fixture/real.bin' && realBrowser) {
    response.writeHead(200, {'Content-Type': 'application/octet-stream'});
    response.end(await readFile(firmwarePath));
    return;
  }
  if (url.pathname === '/fixture/bad.bin') {
    response.writeHead(200, {'Content-Type': 'application/octet-stream'});
    response.end('THIS IS A BROWSER CONTRACT FIXTURE, NOT FIRMWARE');
    return;
  }
  if (url.pathname === '/fixture/slow.bin') {
    setTimeout(() => {
      response.writeHead(200, {'Content-Type': 'application/octet-stream'});
      response.end('late fixture');
    }, 1000);
    return;
  }
  if (!url.pathname.startsWith('/showcase/')) {
    response.writeHead(404).end();
    return;
  }
  const relative = decodeURIComponent(url.pathname.slice('/showcase/'.length)) || 'index.html';
  if (!exportedAssets.has(relative)) { response.writeHead(404).end(); return; }
  const file = resolve(site, relative);
  if (!file.startsWith(site + '/')) {
    response.writeHead(403).end();
    return;
  }
  try {
    response.setHeader(
      'Content-Type',
      {
        '.html': 'text/html; charset=utf-8',
        '.js': 'text/javascript',
        '.mjs': 'text/javascript',
        '.css': 'text/css',
        '.json': 'application/json',
        '.png': 'image/png',
        '.webp': 'image/webp',
        '.wasm': 'application/wasm',
      }[extname(file)] || 'application/octet-stream',
    );
    let content = await readFile(file);
    // Read-only observability of the actual page's controller; no state or
    // frame injection. Runtime execution and all input still use product UI.
    if (file.endsWith('/platform/web/public.js'))
      content = Buffer.concat([content, Buffer.from('\nwindow.__publicWorkbenchProbe = state;\n')]);
    response.end(content);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch({
  executablePath:
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
});
const context = await browser.newContext({
  viewport: {width: 1440, height: 1000},
  permissions: ['clipboard-read', 'clipboard-write'],
});
const page = await context.newPage();
page.on('pageerror', (e) => pageErrors.push(e.message));
page.on('request', (r) => requests.push(r.url()));
page.on('worker', worker => workers.push(worker.url()));
const test = async (name, run) => {
  await run();
  checks.push(name);
};
async function testEmbeddingIsolation() {
  await test('unisolated-embed-explains-disabled-start-through-device-switch', async () => {
    await page.goto(`${base}/embedding-fixture/`, {waitUntil: 'domcontentloaded'});
    assert.equal(await page.evaluate(() => crossOriginIsolated), false);
    const workbench = page.frameLocator('iframe[title="Workbench"]');
    for (const device of ['cores3', 'cardputer-adv']) {
      if (device !== 'cores3') {
        await workbench.locator('#openDevicePicker').click();
        await workbench.locator(`#deviceNav .device-choice[data-device-id="${device}"]`).click();
      }
      await workbench.locator(`#deviceMount[data-device-id="${device}"]`).waitFor();
      assert.ok(await workbench.locator('body').evaluate(() => !crossOriginIsolated && !!navigator.serviceWorker.controller));
      assert.ok(await workbench.locator('#startBtn').isDisabled());
      assert.equal(await workbench.locator('#capabilityTitle').textContent(), '浏览器运行不可用');
      assert.match(await workbench.locator('#capabilityText').textContent(), /共享内存.*新标签页/);
    }
    await workbench.locator('.advanced-options > summary').click();
    await workbench.locator('#runtimeMode').selectOption('model');
    assert.equal(await workbench.locator('#capabilityTitle').textContent(), '仅浏览模型');
    assert.ok(await workbench.locator('#startBtn').isEnabled());
    assert.ok(!requests.some(url => /qemu-system-xtensa\.wasm|\/api\/v1\//.test(url)));
  });
}

async function testWorkbench() {
  const config = JSON.parse(await readFile(resolve(site, 'platform/web/site-config.json'), 'utf8'));
  if (!realBrowser) assert.equal(config.browser_board_execution, false, 'host contract uses an export without an executable runtime');
  const modelReady = async id => page.waitForFunction(id => document.querySelector('#deviceMount')?.dataset.deviceId === id
    && window.__publicWorkbenchProbe?.picker?.deviceId === id, id);
  const openPicker = async () => {
    if (await page.locator('#openDevicePicker').isVisible()
        && !await page.locator('#devicePickerDialog').isVisible()) await page.locator('#openDevicePicker').click();
  };
  const selectDevice = async id => {
    await openPicker();
    await page.locator(`#deviceNav .device-choice[data-device-id="${id}"]`).click(); await modelReady(id);
  };
  const unitReady = async id => page.waitForFunction(id => document.querySelector('#unitModelMount')?.dataset.unitId === id
    && window.__publicWorkbenchProbe?.unitShell?.device.id === id
    && !window.__publicWorkbenchProbe.unitShell.disposed, id);
  await test('first-visit-and-project-prefix-are-model-only-without-an-implicit-service', async () => {
    await page.goto(`${base}/showcase/?device=cores3&autostart=0`); await modelReady('cores3');
    assert.equal(await page.locator('#runtimeStatus').getAttribute('data-status'), 'model');
    assert.equal(await page.locator('#stageTitle').textContent(), 'CoreS3');
    assert.ok(await page.locator('#deviceNav [data-device-id]').count() >= 18);
    assert.equal(await page.locator('#deviceMount [data-model-source="m5stack-models"]').count(), 1);
    if (!realBrowser) assert.equal(await page.locator('#startBtn').isDisabled(), true);
    assert.equal(requests.some(url => /\/api\/v1(?:\/|\?|$)/.test(url)), false);
    assert.equal(requests.some(url => new URL(url).pathname.startsWith('/platform/')), false);
    for (const name of ['catalog', 'host-ports', 'runtime-profiles'])
      assert.ok(requests.some(url => new URL(url).pathname === `/showcase/platform/units/${name}.json`));
    assert.equal(await page.locator('#pythonRunBtn').isDisabled(), true);
    assert.equal(await page.locator('#pythonInterruptBtn').isDisabled(), true);
    assert.equal(await page.locator('#pythonSource').isDisabled(), false, 'source remains an editable local draft');
    assert.match(await page.locator('#serviceTokenHelp').textContent(), /本机同源连接无需 Token.*服务已配置 Token.*远程连接/);
    assert.equal(await page.locator('#serviceToken').getAttribute('aria-describedby'), 'serviceTokenHelp');
  });
  await test('desktop-picker-collapses-traps-focus-and-restores-preference', async () => {
    const picker = page.locator('#devicePickerDialog');
    const opener = page.locator('#openDevicePicker');
    const activeId = () => page.evaluate(() => document.activeElement.id);
    const stageWidth = () => page.locator('.simulator-stage').evaluate(el => el.getBoundingClientRect().width);
    for (const [width, height] of [[1440, 900], [1280, 800], [1024, 768]]) {
      await page.setViewportSize({width, height});
      assert.equal(await page.locator('#deviceLibrary').isHidden(), true);
      assert.match(await page.locator('#desktopDeviceSelection').textContent(), /CoreS3.*ESP32-S3.*UIFlow2/);
      assert.equal(await page.locator('#desktopDeviceSelection img').count(), 1);
      assert.equal(await picker.isVisible(), false);
      const beforeWidth = await stageWidth();
      const beforeScroll = await page.evaluate(() => scrollY);
      await page.keyboard.press('/');
      assert.equal(await picker.evaluate(el => el.matches(':modal')), true);
      assert.equal(await opener.getAttribute('aria-expanded'), 'true');
      assert.equal(await activeId(), 'search');
      assert.equal(await stageWidth(), beforeWidth);
      const columns = await picker.locator('.device-group-items').evaluate(el => getComputedStyle(el).gridTemplateColumns.split(' '));
      assert.ok(columns.length >= 2);
      await page.keyboard.press('Shift+Tab');
      assert.equal(await activeId(), 'closeDevicePicker');
      await page.keyboard.press('Shift+Tab');
      const last = picker.locator('#deviceNav button').last();
      assert.equal(await last.evaluate(el => document.activeElement === el), true);
      await page.keyboard.press('Tab');
      assert.equal(await activeId(), 'closeDevicePicker');
      await page.keyboard.press('Escape');
      assert.equal(await picker.isVisible(), false);
      assert.equal(await activeId(), 'openDevicePicker');
      assert.equal(await opener.getAttribute('aria-expanded'), 'false');
      assert.equal(await page.evaluate(() => scrollY), beforeScroll);
      await opener.click();
      await page.mouse.click(2, 2);
      assert.equal(await picker.isVisible(), false);
      assert.equal(await activeId(), 'openDevicePicker');
    }
    await page.setViewportSize({width: 1440, height: 1000});
    await opener.click();
    await page.reload();
    await modelReady('cores3');
    assert.equal(await picker.evaluate(el => el.matches(':modal')), true);
    assert.equal(await activeId(), 'search');
    await page.locator('#deviceNav button[data-device-id="cores3"]').click();
    await page.waitForFunction(() => !document.querySelector('#devicePickerDialog').open);
    assert.equal(await activeId(), 'openDevicePicker');
    await page.reload();
    await modelReady('cores3');
    assert.equal(await picker.isVisible(), false);
  });
  await test('device-picker-escape-closes-without-clearing-search', async () => {
    const picker = page.locator('#devicePickerDialog');
    const search = picker.getByRole('searchbox');
    await openPicker();
    await search.fill('CoreS3');
    await page.keyboard.press('Escape');
    assert.equal(await picker.isVisible(), false);
    await openPicker();
    assert.equal(await search.inputValue(), 'CoreS3');
    await search.clear();
    await page.keyboard.press('Escape');
  });
  await test('device-picker-shortcut-ignores-serial-and-returns-visible-focus', async () => {
    const opener = page.locator('#openDevicePicker');
    const picker = page.locator('#devicePickerDialog');
    const serial = page.locator('#serialOutput');
    const openerInView = () => opener.evaluate(el => {
      const {top, bottom} = el.getBoundingClientRect();
      return top >= 0 && bottom <= innerHeight;
    });
    await page.locator('#serialDrawer').evaluate(el => el.open = true);
    await serial.focus();
    assert.equal(await openerInView(), false, 'serial is below the device summary');
    const before = await page.evaluate(() => scrollY);
    await page.keyboard.press('/');
    assert.equal(await picker.isVisible(), false);
    assert.equal(await serial.evaluate(el => document.activeElement === el), true);
    assert.equal(await page.evaluate(() => scrollY), before);
    await page.locator('#workbench').evaluate(el => el.focus({preventScroll: true}));
    await page.keyboard.press('/');
    assert.equal(await picker.isVisible(), true);
    await page.keyboard.press('Escape');
    assert.equal(await opener.evaluate(el => document.activeElement === el), true);
    assert.equal(await openerInView(), true);
    await page.locator('#serialDrawer').evaluate(el => el.open = false);
  });
  await test('device-picker-still-works-without-local-storage', async () => {
    const blocked = await browser.newPage({viewport: {width: 1280, height: 800}});
    try {
      await blocked.addInitScript(() => {
        Object.defineProperty(window, 'localStorage', {get() { throw new Error('storage unavailable'); }});
      });
      await blocked.goto(`${base}/showcase/?device=cores3&mode=model&autostart=0`);
      await blocked.locator('#openDevicePicker').click();
      await blocked.locator('#deviceNav button[data-device-id="cardputer-adv"]').click();
      await blocked.locator('#deviceMount[data-device-id="cardputer-adv"]').waitFor();
      assert.equal(await blocked.locator('#devicePickerDialog').isVisible(), false);
      assert.match(await blocked.locator('#desktopDeviceSelection').textContent(), /Cardputer-Adv/i);
    } finally {
      await blocked.close();
    }
  });
  await test('device-series-filters-in-place-and-search-finds-devices-across-series', async () => {
    await openPicker();
    const all = page.locator('#deviceGroupChips [data-device-group=""]');
    const chip = page.locator('#deviceGroupChips [data-device-group="cardputer"]');
    await all.focus();
    for (let i = 0; i < 4; i++) await page.keyboard.press('ArrowRight');
    assert.equal(await chip.evaluate(el => document.activeElement === el), true);
    await page.keyboard.press('Enter');
    assert.equal(await chip.getAttribute('aria-pressed'), 'true');
    assert.equal(await chip.evaluate(el => document.activeElement === el), true);
    assert.equal(await page.locator('#deviceNav [data-device-id="cores3"]').count(), 0);
    assert.equal(await page.locator('#deviceCurrent [data-device-id="cores3"]').getAttribute('aria-pressed'), 'true');
    const result = page.locator('#deviceNav .device-choice').first();
    await page.keyboard.press('Tab');
    assert.equal(await result.evaluate(el => document.activeElement === el), true);
    assert.equal(await result.evaluate(el => {
      const card = el.getBoundingClientRect(), list = el.closest('#deviceNav').getBoundingClientRect();
      return card.top >= list.top && card.bottom <= Math.min(list.bottom, innerHeight);
    }), true);
    await page.locator('#search').fill('ESP32-S3 Core');
    assert.ok(await page.locator('#deviceNav [data-device-id="cores3"]').isVisible());
    assert.equal(await page.locator('#deviceNav [data-device-id="cardputer-adv"]').count(), 0);
    await page.locator('#search').clear();
    await page.keyboard.press('Escape');
  });
  await test('desktop-with-no-selection-keeps-the-list-inline-until-the-first-pick', async () => {
    const first = await browser.newPage({viewport: {width: 1280, height: 800}});
    try {
      await first.goto(`${base}/showcase/?device=unknown-test-device&mode=model&autostart=0`);
      const card = first.locator('#deviceNav button[data-device-id="cores3"]');
      await card.waitFor();
      assert.equal(await first.locator('#desktopDeviceSummary').isVisible(), false);
      const stage = first.locator('.simulator-stage');
      const widthBefore = (await stage.boundingBox()).width;
      await card.focus();
      await first.keyboard.press('Enter');
      await first.locator('#deviceMount[data-device-id="cores3"]').waitFor();
      assert.equal(await first.locator('#deviceLibrary').isHidden(), true);
      assert.equal(await first.locator('#desktopDeviceSummary').isVisible(), true);
      assert.equal(await first.evaluate(() => document.activeElement.id), 'openDevicePicker');
      assert.ok((await stage.boundingBox()).width > widthBefore);
    } finally {
      await first.close();
    }
  });
  await test('phone-series-selection-with-five-recent-devices-resets-only-the-result-list', async () => {
    const phone = await browser.newPage({viewport: {width: 390, height: 844}, hasTouch: true});
    try {
      await phone.addInitScript(() => {
        localStorage.setItem('m5stack-device-picker-v1', JSON.stringify({
          mode: 'series',
          recent: ['atoms3r-cam-ai-chatbot', 'atoms3r-m12-volcengine-kit', 'atoms3r-ai-chatbot', 'cardputer-adv', 'chain-captain'],
        }));
      });
      await phone.goto(`${base}/showcase/?device=cores3&mode=model&autostart=0`);
      await phone.locator('#deviceMount[data-device-id="cores3"]').waitFor();
      await phone.locator('#deviceLibrarySummary').click();
      assert.equal(await phone.locator('#deviceRecent button').count(), 5);
      const list = phone.locator('#deviceNav');
      const listScroll = await list.evaluate(el => {
        el.scrollTop = 172;
        return el.scrollTop;
      });
      assert.ok(listScroll > 0);
      const scrollY = await phone.evaluate(() => { window.scrollTo(0, 0); return window.scrollY; });
      await phone.locator('#deviceGroupSelect').selectOption('other');
      assert.equal(await list.evaluate(el => el.scrollTop), 0);
      assert.equal(await phone.evaluate(() => window.scrollY), scrollY);
      const media = await list.locator('.device-choice-media').first().boundingBox();
      assert.equal(media.width, 56);
      assert.equal(media.height, 56);
      assert.ok(await list.locator('.device-choice').first().evaluate(el => el.getBoundingClientRect().bottom <= innerHeight));
      await phone.locator('#search').fill('CoreS3');
      await list.locator('[data-device-id="cores3"]').click();
      await phone.waitForFunction(() => !document.querySelector('#deviceLibrary').open
        && document.querySelector('#deviceMount[data-device-id="cores3"] canvas'));
      assert.equal(await phone.locator('#deviceLibrarySummary').evaluate(el => el === document.activeElement), true);
      const canvasTop = (await phone.locator('#deviceMount canvas').boundingBox()).y;
      assert.ok(Math.abs(canvasTop - 405) <= 5, `phone canvas starts at y=${canvasTop}`);
    } finally {
      await phone.close();
    }
  });
  if (pickerOnly) {
    assert.deepEqual(workers, []);
    assert.equal(requests.some(url => /\.wasm(?:\?|$)|\/api\/v1(?:\/|\?|$)/.test(url)), false);
    return;
  }
  await test('one-page-navigation-never-opens-a-separate-console', async () => {
    const targets = ['#pythonHeading', '#unitAssemblyPanel', '#serviceSessions', '#firmwareHeading'];
    for (const href of targets) {
      const link = page.locator(`nav a[href="${href}"]`); assert.equal(await link.count(), 1);
      assert.equal(await link.getAttribute('target'), null); await link.click();
      assert.equal(new URL(page.url()).pathname, '/showcase/'); assert.equal(new URL(page.url()).hash, href);
    }
    assert.equal(await page.locator('nav [data-service-console]').count(), 0);
    assert.equal(requests.some(url => /\/api\/v1(?:\/|\?|$)/.test(url)), false);
  });
  await test('offline-unit-adds-to-main-host-and-retains-an-honest-capability-boundary', async () => {
    await page.locator('#unitExplorer').evaluate(node => node.open = true);
    await page.locator('#unitSearch').fill('U027');
    await page.locator('[data-unit-model="button"]').click();
    await unitReady('button');
    assert.equal(await page.locator('#unitDetails').getAttribute('open'), null);
    assert.equal(await page.locator('#unitModelMount canvas').count(), 1, 'Unit selection previews the real catalog model');
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.unitShell !== window.__publicWorkbenchProbe.shell), true);
    assert.equal(await page.locator('#unitModelMount [data-visual-only="true"]').count(), 1);
    assert.match(await page.locator('#unitPreviewNote').textContent(), /主机模型.*后端/);
    await page.locator('#addSelectedUnitBtn').click();
    await page.waitForFunction(() => window.__publicWorkbenchProbe.picker.attachments('cores3').some(row => row.unit_id === 'button')
      && window.__publicWorkbenchProbe.shell.model.port('grove').module?.meta.id === 'm5stack.unit.button.grove');
    assert.equal(await page.locator('#deviceMount canvas').count(), 1);
    assert.equal(await page.locator('#unitModelSelect').inputValue(), 'button');
    const port = page.locator('#unitAssemblyPanel [data-unit-port="port-a"]');
    assert.match(await port.locator('.unit-port-heading').textContent(), /PORT\.A/);
    assert.match(await port.locator('.unit-interface').textContent(), /GPIO/);
    assert.equal(await port.locator('.unit-connection-status').textContent(), '接线草稿');
    assert.match(await page.locator('.public-unit-assembly .unit-wiring-editor > p[role="status"]').textContent(), /草稿.*另行确认/);
    assert.equal(await page.locator('#startBtn').isDisabled(), true, 'offline wiring does not grant browser Unit execution');
    assert.equal(await page.locator('#capabilityTitle').textContent(),'所选 Unit 需要服务运行','auto/offline explains the actual Unit execution boundary');
    assert.equal(await page.locator('#pythonRunBtn').isDisabled(), true);
    await page.locator('#addSelectedUnitBtn').click();
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.picker.attachments().length), 1, 'Add locates an existing Unit without duplicating it');
    await page.locator('#unitDetails > summary').click(); assert.equal(await page.locator('#unitDetailBody').isVisible(), true);
    await page.locator('#unitDetails > summary').click();
    await page.locator('#unitSearch').fill('');
    await page.locator('[data-unit-filter="runtime"]').click();
    assert.equal(await page.locator('[data-unit-model]').count(), 0); assert.match(await page.locator('#unitResults').textContent(), /先连接服务/);
    await page.locator('[data-unit-filter="all"]').click();
  });
  await test('catalog-preview-disposal-and-reopen-never-change-the-host-draft', async () => {
    await page.evaluate(() => window.__previousUnitPreview = window.__publicWorkbenchProbe.unitShell);
    await page.locator('[data-unit-model="angle"]').click(); await unitReady('angle');
    assert.equal(await page.evaluate(() => window.__previousUnitPreview.disposed), true);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.picker.attachments()[0].unit_id), 'button');
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.shell.model.port('grove').module.meta.id), 'm5stack.unit.button.grove');
    await page.evaluate(() => window.__previousUnitPreview = window.__publicWorkbenchProbe.unitShell);
    await page.locator('#unitExplorer').evaluate(node => node.open = false);
    await page.waitForFunction(() => window.__publicWorkbenchProbe.unitShell === null);
    assert.equal(await page.evaluate(() => window.__previousUnitPreview.disposed), true);
    assert.equal(await page.locator('#unitModelMount canvas').count(), 0);
    await page.locator('#unitExplorer').evaluate(node => node.open = true); await unitReady('angle');
    assert.equal(await page.evaluate(() => window.__previousUnitPreview !== window.__publicWorkbenchProbe.unitShell), true);
    assert.equal(await page.locator('#deviceMount canvas').count(), 1);
  });
  await test('late-catalog-model-load-cannot-replace-a-newer-unit-preview', async () => {
    let release, seen;
    const gate = new Promise(resolve => release = resolve), observed = new Promise(resolve => seen = resolve);
    const pattern = '**/vendor/m5stack-models/src/units/relay/index.js';
    await page.route(pattern, async route => { seen(); await gate; await route.continue(); });
    await page.evaluate(() => {
      const prototype = Object.getPrototypeOf(window.__publicWorkbenchProbe.unitShell), original = prototype.dispose;
      window.__staleRelayDisposed = 0;
      prototype.dispose = function(...args) {
        if (this.device.id === 'relay' && !this.disposed) window.__staleRelayDisposed++;
        return original.apply(this, args);
      };
    });
    await page.locator('[data-unit-model="relay"]').click();
    let timer;
    try {
      await Promise.race([observed, new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('Relay model request was not observed')), 10000); })]);
    } finally { clearTimeout(timer); }
    await page.locator('[data-unit-model="button"]').click(); await unitReady('button');
    release(); await page.waitForFunction(() => window.__staleRelayDisposed === 1);
    await page.unroute(pattern);
    assert.equal(await page.locator('#unitModelMount').getAttribute('data-unit-id'), 'button');
    assert.equal(await page.locator('#unitModelMount canvas').count(), 1);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.unitShell.device.id), 'button');
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.picker.attachments()[0].unit_id), 'button');
    assert.equal(requests.some(url => /\/api\/v1(?:\/|\?|$)/.test(url)), false);
  });
  await test('device-selection-preserves-only-its-own-unit-draft', async () => {
    await page.evaluate(() => window.__sameCatalogPreview = window.__publicWorkbenchProbe.unitShell);
    await selectDevice('atoms3-lite'); assert.deepEqual(await page.evaluate(() => window.__publicWorkbenchProbe.picker.attachments()), []);
    assert.equal(await page.evaluate(() => window.__sameCatalogPreview === window.__publicWorkbenchProbe.unitShell), true);
    assert.match(await page.locator('#unitPreviewNote').textContent(), /AtomS3 Lite/);
    assert.equal(await page.locator('#unitCapability').textContent(), '本机未接入');
    if (!realBrowser) assert.equal(await page.locator('#startBtn').isDisabled(), true);
    await selectDevice('cores3');
    await page.waitForFunction(() => window.__publicWorkbenchProbe.shell.model.port('grove').module?.meta.id === 'm5stack.unit.button.grove');
    assert.equal(await page.locator('#unitModelSelect').inputValue(), 'button');
    assert.match(await page.locator('#unitPreviewNote').textContent(), /CoreS3/);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run), null);
  });
  await test('responsive-main-host-assembly-has-no-overflow-at-four-widths', async () => {
    await page.locator('#unitExplorer').evaluate(node => node.open = true); await unitReady('button');
    for (const width of [1440, 1024, 768, 390]) {
      await page.setViewportSize({width, height:1000}); await page.waitForTimeout(150);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `no horizontal overflow at ${width}`);
      assert.equal(await page.locator('#startBtn').count(), 1);
      assert.equal(await page.locator('#deviceMount canvas').count(), 1);
      assert.equal(await page.locator('#unitModelMount canvas').count(), 1);
      const bounds = await page.locator('#unitModelMount canvas').boundingBox();
      assert.ok(bounds.width > 100 && bounds.height > 100, `independent Unit preview remains visible at ${width}`);
      await page.screenshot({path:`${out}/public-${width}.png`, fullPage:true});
      await page.locator('#unitModelMount').screenshot({path:`${out}/unit-preview-${width}.png`});
    }
    await page.setViewportSize({width:1440, height:1000});
  });
  await test('device-alias-and-share-never-forward-credentials', async () => {
    await page.evaluate(() => {
      const preview = window.__publicWorkbenchProbe.unitShell, original = preview.dispose.bind(preview);
      localStorage.removeItem('unit-preview-pagehide-disposed');
      preview.dispose = (...args) => { const result = original(...args); localStorage.setItem('unit-preview-pagehide-disposed', String(preview.disposed)); return result; };
    });
    await page.goto(`${base}/showcase/?device=m5papers3&autostart=0&token=ignored-secret`); await modelReady('papers3');
    assert.equal(await page.evaluate(() => localStorage.getItem('unit-preview-pagehide-disposed')), 'true');
    assert.equal(await page.locator('#stageTitle').textContent(), 'PaperS3');
    assert.match(await page.locator('#launchNotice').textContent(), /凭据参数已忽略/);
    if (!realBrowser) assert.equal(await page.locator('#startBtn').isDisabled(), true);
    await page.locator('#shareBtn').click(); const url = new URL(await page.evaluate(() => navigator.clipboard.readText()));
    assert.equal(url.pathname, '/showcase/'); assert.equal(url.searchParams.get('device'), 'papers3');
    assert.equal(url.searchParams.has('token'), false); assert.equal(url.href.includes('ignored-secret'), false);
  });
  await test('share-shows-a-manual-link-without-clipboard', async () => {
    await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true}));
    try {
      await page.locator('#shareBtn').click();
      const status = await page.locator('#shareStatus').textContent();
      assert.match(status, /^分享链接：/);
      const url = new URL(status.slice('分享链接：'.length));
      assert.equal(url.pathname, '/showcase/');
      assert.equal(url.searchParams.get('device'), 'papers3');
      assert.equal(url.searchParams.has('token'), false);
      assert.equal(await page.locator('#errorBanner').isHidden(), true);
      console.log('SHARE_FALLBACK_OK clipboard absent; manual link without credentials or error');
    } finally {
      await page.evaluate(() => delete navigator.clipboard);
    }
  });
  await test('four-controller-model-links-use-the-pinned-3d-shells', async () => {
    for (const id of ['paperdiy','papers3','cardputer','corematrix']) {
      await page.goto(`${base}/showcase/?device=${id}&mode=model&autostart=0`);
      await modelReady(id);
      assert.equal(await page.locator(`#deviceMount [data-renderer="${id}-three"]`).count(), 1);
      assert.match(await page.locator('#startBtn').textContent(), /浏览设备模型/);
      assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run), null);
    }
  });
  const [unitCatalog, hostPorts, runtimeProfiles] = await Promise.all(['catalog','host-ports','runtime-profiles'].map(name =>
    readFile(resolve(site, `platform/units/${name}.json`), 'utf8').then(JSON.parse)));
  const serviceFixture = {units:unitCatalog.units.map(unit => ({...unit, runtime:runtimeProfiles.units[unit.id] || {}})), hosts:hostPorts.hosts};
  const originalService = 'https://original-service.public.invalid/device-center',
    candidateService = 'https://candidate-service.public.invalid/replacement';
  let candidateMode = 'invalid', candidateUnitReads = 0, fixtureSessions = [], serviceCalls = [], delayedSession = null, fixtureSerial = null, delayedSessionList = null, sessionListFailure = false;
  const serialPageGates = new Map();
  let emptySerialPageAt = null, serialEpochMismatchAt = null, fixtureCaptureEpoch = 0;
  let fixtureCloudStartup = false, fixtureIdentityCapability = true, fixtureCreates = [];
  const cloudStatusFixture = {source:'guest-pcap',state:'observed',pairing:{state:'code_received'},
    webrepl:{state:'identity_rejected',reason:'mac_not_bound',handshakes:1,disconnects:1},observation:{status:'complete'}};
  const fixtureResponse = async (route, candidate = false) => {
    const url = new URL(route.request().url()), method = route.request().method();
    serviceCalls.push({candidate, method, path:url.pathname});
    if (candidate && !url.pathname.endsWith('/devices')) candidateUnitReads++;
    if(delayedSession && url.pathname.endsWith('/sessions/'+delayedSession.id)) {
      const gate=delayedSession; delayedSession=null; gate.seen(); await gate.promise;
    }
    let sessionList;
    if(delayedSessionList && url.pathname.endsWith('/sessions')) {
      const gate=delayedSessionList; delayedSessionList=null; sessionList=gate.sessions; gate.seen(); await gate.promise;
    }
    let body;
    if (candidate && candidateMode === 'offline') body = {error:{message:'fixture offline'}};
    else if (url.pathname.endsWith('/devices')) body = {devices:candidate && candidateMode === 'invalid' ? {} : [{device_id:'cores3', runtime:'esp32sim', creatable:true, runtimes:{esp32sim:{backend_ready:true}}, program_modes:[],
      ...(fixtureCloudStartup?{uiflow_startup:{modes:['cloud'],runtime:'esp32sim',reference_sha256:'f'.repeat(64)},
        ...(fixtureIdentityCapability?{device_identity:{schema_version:1,selectors:['key','mac'],runtimes:['esp32sim'],cloud_default:'persistent-key'}}:{})}:{})}]};
    else if (url.pathname.endsWith('/units')) body = serviceFixture;
    else if (fixtureCloudStartup && url.pathname.endsWith('/sessions') && method === 'POST') {
      const request=route.request().postDataJSON();fixtureCreates.push(request);
      body={session_id:`cloud-fixture-${fixtureCreates.length}`,device_id:'cores3',state:'running',display:null,units:[],device_state_supported:false,
        uiflow_startup:request.uiflow_startup,uiflow_cloud_status:structuredClone(cloudStatusFixture),
        ...(request.device_identity?{device_identity:request.device_identity.mac?{source:'explicit-mac',mac:request.device_identity.mac.match(/../g).join(':')}
          :{source:'persistent-fixture',key:request.device_identity.key,mac:'02:00:00:00:00:02'}}:{})};
      fixtureSessions=[body];
    }
    else if (url.pathname.endsWith('/sessions')) body = sessionListFailure ? {error:{message:'session list unavailable'}} : {sessions:sessionList || fixtureSessions};
    else if (url.pathname.endsWith('/serial')) {
      const channel=url.searchParams.get('channel')||'console', offset=Number(url.searchParams.get('offset')||0), text=fixtureSerial?.[channel]||'';
      const gate = channel === 'usb-serial-jtag' && serialPageGates.get(offset);
      if (gate) await gate;
      const raw=Buffer.from(text), clamped=Math.min(offset,raw.length),
        chunk=raw.subarray(clamped, emptySerialPageAt === offset ? clamped : clamped+65536);
      body={session_id:url.pathname.split('/').at(-2),channel,data:chunk.toString(),offset:clamped,next_offset:clamped+chunk.length,
        serial_epoch:offset===serialEpochMismatchAt ? fixtureCaptureEpoch+1 : fixtureCaptureEpoch,
        ...(url.searchParams.get('raw')==='1'?{data_base64:chunk.toString('base64')}:{})};
    }
    else if (method === 'POST' && url.pathname.endsWith('/uiflow-push-download')) {
      const id = url.pathname.split('/').at(-2);
      const session = fixtureSessions.find(row => row.session_id === id);
      const {enabled} = route.request().postDataJSON();
      assert.equal(typeof enabled, 'boolean');
      session.uiflow_push_download = enabled;
      session.uiflow_push_download_blocked = !enabled;
      body = {session_id:id, uiflow_push_download:enabled};
    }
    else if (/\/sessions\/[^/]+$/.test(url.pathname)) {
      body = fixtureSessions.find(row=>row.session_id===url.pathname.split('/').at(-1)) || {};
      if (fixtureCloudStartup && method === 'DELETE') {body.state='stopped';body.worker={lease_active:false};}
    }
    else if (fixtureCloudStartup && url.pathname.endsWith('/evidence')) body={fixture:'HTTP UI contract only; no guest evidence'};
    else body = {error:{message:'unexpected host-fixture route'}};
    return route.fulfill({status:(candidate && candidateMode === 'offline') || (sessionListFailure && url.pathname.endsWith('/sessions')) ? 503 : 200, contentType:'application/json', body:JSON.stringify(body)});
  };
  await page.route(`${originalService}/**`, route => fixtureResponse(route));
  await page.route(`${candidateService}/**`, route => fixtureResponse(route, true));
  await test('first-service-failure-preserves-offline-unit-catalog-and-draft-ui-fixture', async () => {
    await page.goto(`${base}/showcase/?device=cores3&autostart=0`); await modelReady('cores3');
    await page.locator('#unitModelSelect').selectOption('button');
    await page.locator('#serviceConnection').evaluate(node => node.open = true);
    await page.locator('#serviceUrl').fill(candidateService); await page.locator('#connectServiceBtn').click();
    await page.waitForFunction(() => document.querySelector('#serviceStatus').textContent.includes('设备目录无效'));
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.service), null);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.inventory === window.__publicWorkbenchProbe.localUnitInventory), true);
    assert.equal(await page.locator('#unitModelSelect').inputValue(), 'button'); assert.equal(candidateUnitReads, 0);
  });
  await test('service-connect-keeps-navigation-local-and-does-not-create-a-guest-ui-fixture', async () => {
    await page.locator('#serviceUrl').fill(originalService); await page.locator('#serviceToken').fill('original-fixture-token');
    await page.locator('#connectServiceBtn').click();
    await page.waitForFunction(url => window.__publicWorkbenchProbe.service?.url === url, originalService);
    await page.waitForFunction(() => document.querySelector('#sessionsStatus').textContent.includes('0 个会话'));
    assert.equal(await page.locator('#unitModelSelect').inputValue(), 'button');
    assert.equal(await page.locator('#startBtn').isEnabled(), true);
    assert.equal(await page.locator('nav a[href="#serviceSessions"]').getAttribute('target'), null);
    assert.equal(serviceCalls.some(row => row.method === 'POST' || row.method === 'DELETE'), false);
  });
  await test('configured-units-are-not-silently-dropped-by-browser-mode-ui-fixture', async () => {
    await page.locator('.advanced-options').evaluate(node => node.open = true); await page.locator('#runtimeMode').selectOption('browser');
    assert.equal(await page.locator('#startBtn').isDisabled(), true); assert.match(await page.locator('#capabilityText').textContent(), /尚未接入这些 Unit/);
    await page.locator('#runtimeMode').selectOption('auto'); assert.equal(await page.locator('#startBtn').isEnabled(), true);
  });
  await test('failed-reconnect-preserves-original-service-and-unit-owner-ui-fixture', async () => {
    await page.evaluate(() => {const s=window.__publicWorkbenchProbe;window.__originalServiceFixture={service:s.service,picker:s.picker};});
    candidateMode='offline'; await page.locator('#serviceUrl').fill(candidateService); await page.locator('#serviceToken').fill('candidate-fixture-token');
    await page.locator('#connectServiceBtn').click(); await page.waitForFunction(() => document.querySelector('#serviceStatus').textContent.includes('fixture offline'));
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.service === window.__originalServiceFixture.service), true);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.picker === window.__originalServiceFixture.picker), true);
    assert.equal(await page.locator('#unitModelSelect').inputValue(), 'button'); assert.equal(await page.locator('#serviceToken').inputValue(), 'original-fixture-token');
    assert.equal(candidateUnitReads, 0);
  });
  await test('catalog-change-keeps-invalid-draft-and-blocks-auto-browser-and-programmatic-start-ui-fixture', async () => {
    const before=serviceCalls.length, requestOffset=requests.length;
    await page.evaluate(async()=>{
      const state=window.__publicWorkbenchProbe,changed=structuredClone(state.inventory);
      changed.units.find(unit=>unit.id==='button').runtime.status='planned';
      await state.picker.updateInventory(changed);
    });
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.picker.snapshot().valid),false);
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.picker.snapshot().attachments[0].unit_id),'button','invalid wiring remains visible as a draft instead of disappearing');
    assert.equal(await page.locator('#startBtn').isDisabled(),true,'auto/service cannot treat invalid wiring as an empty configuration');
    assert.equal(await page.locator('#capabilityTitle').textContent(),'请调整 Unit 连线');
    await page.locator('#runtimeMode').selectOption('browser');assert.equal(await page.locator('#startBtn').isDisabled(),true);
    // Deliberately invoke the real handler past the disabled button: the start
    // admission guard must independently reject, before firmware or allocation.
    await page.locator('#startBtn').dispatchEvent('click');
    await page.waitForFunction(()=>document.querySelector('#errorBanner').textContent.includes('合同不兼容'));
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.run),null);
    assert.equal(serviceCalls.slice(before).some(row=>row.method==='POST'||row.method==='DELETE'),false);
    assert.equal(requests.slice(requestOffset).some(url=>/\.wasm(?:\?|$)|m5burner-cdn/.test(url)),false);
    assert.equal(workers.length,0);
    await page.evaluate(async()=>{const s=window.__publicWorkbenchProbe;await s.picker.updateInventory(s.inventory);});
    await page.locator('#runtimeMode').selectOption('auto');assert.equal(await page.locator('#startBtn').isEnabled(),true);
  });
  await test('sha-mismatch-fails-before-any-native-session-allocation-ui-fixture', async () => {
    await page.locator('[name="firmwareSource"][value="local"]').check();
    await page.locator('#firmwareFile').setInputFiles({name:'fixture.bin',mimeType:'application/octet-stream',buffer:Buffer.from('invalid browser fixture')});
    await page.locator('#firmwareSha').fill('0'.repeat(64)); await page.locator('#startBtn').click();
    await page.waitForFunction(() => document.querySelector('#errorBanner').textContent.includes('SHA-256'));
    assert.equal(await page.locator('#unitAssemblyPanel fieldset').evaluate(node=>node.disabled), false);
    assert.equal(serviceCalls.some(row => row.method === 'POST'), false); assert.equal(await page.locator('#startBtn').isEnabled(), true);
  });
  await test('firmware-load-locks-unit-draft-and-cancel-releases-it-without-a-guest-ui-fixture', async () => {
    await page.locator('[name="firmwareSource"][value="url"]').check(); await page.locator('#firmwareUrl').fill(base + '/fixture/slow.bin');
    await page.locator('#firmwareSha').fill(''); await page.locator('#startBtn').click();
    await page.locator('#cancelLoadBtn').waitFor({state:'visible'}); assert.equal(await page.locator('#unitAssemblyPanel fieldset').evaluate(node=>node.disabled), true);
    assert.equal(await page.locator('#unitModelSelect').isDisabled(),true,'the locked fieldset disables its actual picker control');
    await page.locator('#cancelLoadBtn').click(); await page.waitForTimeout(1200);
    assert.equal(await page.locator('#runtimeStatus').getAttribute('data-status'), 'stopped');
    assert.equal(await page.locator('#unitAssemblyPanel fieldset').evaluate(node=>node.disabled), false);
    assert.equal(await page.locator('#unitModelSelect').inputValue(), 'button'); assert.equal(await page.locator('#stopBtn').isHidden(), true);
  });
  await test('unconfirmed-stop-blocks-device-and-service-replacement-ui-fixture', async () => {
    await page.evaluate(async () => {
      const s=window.__publicWorkbenchProbe;window.__stopFault={allow:false,calls:0};
      const controller={current:{session_id:'host-only-fixture'},input:async()=>{},stop:async()=>{window.__stopFault.calls++;if(!window.__stopFault.allow)throw Error('fixture stop unavailable');controller.current=null;}};
      s.run={kind:'service',generation:s.runGeneration,controller}; await s.picker.setLocked(true); document.querySelector('#stopBtn').hidden=false;
    });
    await page.locator('#stopBtn').click(); await page.waitForFunction(() => document.querySelector('#runtimeStatus').dataset.status === 'stop_pending');
    assert.equal(await page.locator('#unitAssemblyPanel fieldset').evaluate(node=>node.disabled), true); assert.equal(await page.locator('#startBtn').isDisabled(), true);
    const picker = page.getByRole('dialog', {name: '选择设备'});
    const alert = picker.getByRole('alert');
    const retry = picker.getByRole('button', {name: '重试', exact: true});
    const stopwatch = picker.locator('#deviceNav .device-choice[data-device-id="stopwatch"]');
    await openPicker(); await stopwatch.click();
    await alert.waitFor();
    assert.match(await alert.textContent(), /fixture stop unavailable/);
    assert.equal(await stopwatch.getAttribute('aria-pressed'), 'false');
    assert.equal(await page.locator('#stageTitle').textContent(), 'CoreS3');
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run.controller.current.session_id), 'host-only-fixture');
    await page.keyboard.press('Escape');
    candidateMode='valid'; await page.locator('#serviceUrl').fill(candidateService); await page.locator('#connectServiceBtn').click();
    await page.waitForFunction(() => window.__stopFault.calls === 3);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.service === window.__originalServiceFixture.service), true);
    assert.equal(candidateUnitReads, 0);
    await openPicker();
    assert.equal(await alert.isVisible(), false, 'dismissed failures do not leak into the next dialog');
    await stopwatch.click();
    await alert.waitFor();
    await page.evaluate(() => window.__stopFault.allow = true);
    await retry.click();
    await modelReady('stopwatch');
    assert.equal(await picker.isVisible(), false);
    assert.equal(await page.evaluate(() => window.__stopFault.calls), 5);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run), null);
    assert.equal(await page.locator('#unitAssemblyPanel fieldset').evaluate(node=>node.disabled), false);
    await selectDevice('cores3');
  });
  await test('concurrent-session-list-refresh-replaces-only-newest-deduplicated-batch', async () => {
    const old={session_id:'c'.repeat(32),device_id:'cores3',state:'running'},latest={...old,session_id:'d'.repeat(32)};
    let release,seen;const promise=new Promise(resolve=>release=resolve),observed=new Promise(resolve=>seen=resolve);
    delayedSessionList={sessions:[old],promise,seen};fixtureSessions=[latest,latest];
    await page.locator('#serviceSessions').evaluate(node=>node.open=true);
    await page.locator('#refreshSessionsBtn').click();await observed;
    await page.locator('#refreshSessionsBtn').click();
    await page.waitForFunction(()=>document.querySelector('#serviceSessionList').textContent.includes('dddddddd'));
    assert.equal(await page.locator('#serviceSessionList .workbench-session').count(),1);
    const stale=page.waitForResponse(r=>r.url()===originalService+'/api/v1/sessions');release();await (await stale).finished();
    await page.waitForTimeout(100);
    assert.equal(await page.locator('#serviceSessionList .workbench-session').count(),1);
    assert.ok((await page.locator('#serviceSessionList').textContent()).includes('dddddddd'));
    assert.ok(!(await page.locator('#serviceSessionList').textContent()).includes('cccccccc'));
    fixtureSessions=[];await page.locator('#refreshSessionsBtn').click();
    await page.waitForFunction(()=>!document.querySelector('#serviceSessionList').children.length);
  });
  await test('borrowed-live-session-opens-in-place-without-create-or-delete-ui-fixture', async () => {
    fixtureSessions=[{session_id:'a'.repeat(32),device_id:'cores3',created_at:'2026-11-05T00:00:00Z',state:'running',
      firmware_sha256:'1'.repeat(64),units:[],display:null,serial_bytes:0,serial_epoch:0,device_state_supported:false}];
    const before=serviceCalls.length; await page.locator('#serviceSessions').evaluate(node=>node.open=true);
    await page.locator('#refreshSessionsBtn').click(); await page.getByRole('button',{name:'在工作台打开',exact:true}).click();
    await page.waitForFunction(() => window.__publicWorkbenchProbe.run?.controller.current?.session_id === 'a'.repeat(32));
    assert.equal(await page.locator('#stopBtn').textContent(), '停止查看'); assert.equal(await page.locator('#unitAssemblyPanel fieldset').evaluate(node=>node.disabled), true);
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.shell.model.port('grove').module), null, 'a borrowed empty topology must not display the unrelated draft Unit');
    await page.locator('#unitExplorer').evaluate(node=>node.open=true);
    await page.locator('[data-unit-model="button"]').click(); await unitReady('button');
    assert.equal(await page.locator('#addSelectedUnitBtn').isDisabled(), true);
    await page.locator('#unitModelMount canvas').click();
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run.controller.current.session_id), 'a'.repeat(32));
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.shell.model.port('grove').module), null, 'catalog preview cannot attach to the borrowed guest');
    assert.equal(serviceCalls.slice(before).some(row=>row.method==='POST'||row.method==='DELETE'), false, 'opening never creates or destroys another owner session');
  });
  await test('failed-list-refresh-keeps-same-service-retained-row-attachable', async () => {
    await page.locator('#stopBtn').click();await page.waitForFunction(()=>window.__publicWorkbenchProbe.run===null);
    sessionListFailure=true;const before=serviceCalls.length;
    await page.locator('#refreshSessionsBtn').click();
    await page.waitForFunction(()=>document.querySelector('#sessionsStatus').textContent.includes('会话读取失败'));
    assert.equal(await page.locator('#serviceSessionList .workbench-session').count(),1);
    await page.getByRole('button',{name:'在工作台打开',exact:true}).click();
    await page.waitForFunction(()=>window.__publicWorkbenchProbe.run?.controller.current?.session_id==='a'.repeat(32));
    assert.equal(serviceCalls.slice(before).some(row=>row.method==='POST'||row.method==='DELETE'),false);
    sessionListFailure=false;
  });
  await test('native-serial-channel-selection-keeps-independent-text-and-cursors-ui-fixture', async () => {
    // Chain Captain S3 ROM header and the USB-first order seen at cold boot.
    const banner = 'ESP-ROM:esp32s3-20210327\r\n';
    const uart0 = banner + 'same\r\nsame\r\n>>> ';
    const usb = banner + 'same\r\nUSB only\r\n';
    const merged = banner + banner + 'same\r\nsame\r\nsame\r\nUSB only\r\n>>> ';
    fixtureSerial={console:merged,uart0,'usb-serial-jtag':usb};
    fixtureSessions[0].serial_channels=Object.entries(fixtureSerial).map(([channel, text]) =>
      ({channel, transport:channel, bytes:Buffer.byteLength(text), ...(channel==='console'?{merged:true}:{})}));
    const drawer = page.locator('#serialDrawer'), selector = page.locator('#serialChannel');
    await drawer.evaluate(node=>node.open=true);
    await page.waitForFunction(()=>!document.querySelector('#serialChannel').disabled);
    assert.deepEqual(await selector.locator('option').allTextContents(), ['合并输出','UART0','USB Serial/JTAG']);
    const waitForText = text => page.waitForFunction(expected=>document.querySelector('#serialOutput').textContent===expected,text);
    const serialClipboard = async () => {
      for (let attempt = 0; attempt < 50; attempt++) {
        let value;
        try {
          value = await page.evaluate(async () => {
            const items = await navigator.clipboard.read();
            let bytes = null;
            for (const item of items) if (item.types.includes('web application/octet-stream'))
              bytes = Array.from(new Uint8Array(await (await item.getType('web application/octet-stream')).arrayBuffer()));
            return {text: await navigator.clipboard.readText(), bytes};
          });
        } catch {
          await page.waitForTimeout(10);
          continue;
        }
        if (value.bytes !== null) return {text: value.text, bytes: Buffer.from(value.bytes)};
        await page.waitForTimeout(10);
      }
      throw new Error('binary serial clipboard flavor was not written');
    };
    for (const [channel, text] of Object.entries(fixtureSerial)) {
      await selector.selectOption(channel);
      await waitForText(text);
      const selection = await page.locator('#serialOutput').evaluate(node=>{
        const range=document.createRange();
        range.selectNodeContents(node);
        const selection=window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        if (!document.execCommand('copy')) throw new Error('copy command was rejected');
        return selection.getRangeAt(0).toString();
      });
      assert.equal(selection,text);
      const selectionClipboard = await serialClipboard();
      assert.equal(selectionClipboard.text,text);
      assert.deepEqual(selectionClipboard.bytes,Buffer.from(text));
      await page.locator('#serialCopy').click();
      const buttonClipboard = await serialClipboard();
      assert.equal(buttonClipboard.text,text);
      assert.deepEqual(buttonClipboard.bytes,Buffer.from(text));
      const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#serialDownload').click()]);
      assert.equal(download.suggestedFilename(),channel+'.log');
      assert.deepEqual(await readFile(await download.path()),Buffer.from(text));
    }
    await selector.selectOption('uart0');
    await waitForText(uart0);
    for (const char of '1+2') {
      fixtureSerial.uart0+=char;
      fixtureSessions[0].serial_channels[1].bytes++;
      await waitForText(fixtureSerial.uart0);
    }
    await drawer.screenshot({path:resolve(out,'serial-channel-uart0.png')});
    await selector.selectOption('console');
    await waitForText(merged);
    assert.equal(await page.locator('#serialCount').textContent(),Buffer.byteLength(merged)+' B');

    const capture = Buffer.concat([
      Buffer.from(usb), Buffer.from([0xff, 0, 0xc0, 0xaf, 0xe2]),
      Buffer.from('<b>中😀ÿ�⟦FF⟧</b>\x1b[31m\r\n'), Buffer.alloc(135000, 97),
    ]);
    const expected = usb + '⟦FF⟧⟦00⟧⟦C0⟧⟦AF⟧⟦E2⟧<b>中😀ÿ�⟦⟦FF⟧</b>\x1b[31m\r\n';
    const pollOffset = Buffer.byteLength(usb) + 65536;
    const holdSerialPage = offset => {
      const gate = Promise.withResolvers();
      serialPageGates.set(offset, gate.promise);
      return () => {serialPageGates.delete(offset); gate.resolve();};
    };
    const requestForPage = offset => page.waitForRequest(request => {
      const url = new URL(request.url());
      return url.pathname.endsWith('/serial') && url.searchParams.get('channel') === 'usb-serial-jtag'
        && Number(url.searchParams.get('offset')) === offset;
    });
    const releasePollPage = holdSerialPage(pollOffset), releaseDownloadPage = holdSerialPage(65536);
    const button = page.locator('#serialDownload'), output = page.locator('#serialOutput');
    const downloads = [], noteDownload = download => downloads.push(download);
    page.on('download', noteDownload);
    try {
      fixtureSerial['usb-serial-jtag'] = capture;
      fixtureSessions[0].serial_channels[2].bytes = capture.length;
      await Promise.all([requestForPage(pollOffset), selector.selectOption('usb-serial-jtag')]);
      const prefix = capture.subarray(0, pollOffset);
      const expectedPrefix = expected + 'a'.repeat(pollOffset - (capture.length - 135000));
      await waitForText(expectedPrefix);
      assert.equal(await output.locator('b').count(), 0);
      assert.ok(await page.locator('#serialByteFormat').isVisible());
      const selected = await output.evaluate(node => {
        const range = document.createRange();
        range.selectNodeContents(node);
        const selection = document.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        if (!document.execCommand('copy')) throw new Error('copy command was rejected');
        return selection.getRangeAt(0).toString();
      });
      const assertBytes = text => {
        assert.equal(text, expectedPrefix);
        const parts = [...text.matchAll(/⟦⟦|⟦([0-9A-F]{2})⟧|[^⟦]+/gu)];
        assert.equal(parts.map(([part]) => part).join(''), text);
        const recovered = Buffer.concat(parts.map(([part, hex]) => hex
          ? Buffer.from(hex, 'hex') : Buffer.from(part === '⟦⟦' ? '⟦' : part)));
        assert.deepEqual(recovered, prefix);
        assert.equal(recovered[Buffer.byteLength(usb)], 0xff);
      };
      assertBytes(selected);
      const selectionBytes = await serialClipboard();
      assert.equal(selectionBytes.text, expectedPrefix);
      assert.deepEqual(selectionBytes.bytes, prefix);
      await page.evaluate(() => navigator.clipboard.writeText('clipboard sentinel'));
      await page.locator('#serialCopy').click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()) !== 'clipboard sentinel');
      const buttonBytes = await serialClipboard();
      assert.equal(buttonBytes.text, expectedPrefix);
      assert.deepEqual(buttonBytes.bytes, prefix);
      for (const [method, value] of Object.entries({selection: selectionBytes, button: buttonBytes})) {
        assert.equal(value.bytes.subarray(Buffer.byteLength(usb), Buffer.byteLength(usb) + 8).toString('hex'), 'ff00c0afe23c623e');
        assert.ok(value.text.includes('\x1b[31m\r\n'));
        assert.ok(value.text.includes('⟦⟦FF⟧</b>'));
        console.log('REVIEW_CLIPBOARD', method, 'byte-exact raw capture', value.bytes.length, 'bytes', 'mixed ANSI/CRLF preserved', 'literal bracket doubled');
      }
      const copySelection = async (needle, begin, end) => {
        return output.evaluate((node, {needle, begin, end}) => {
          const text = node.firstChild;
          const start = text.data.indexOf(needle);
          if (start < 0) throw new Error('selection sample missing');
          const range = document.createRange();
          range.setStart(text, start + begin);
          range.setEnd(text, start + end);
          window.getSelection().removeAllRanges();
          window.getSelection().addRange(range);
          if (!document.execCommand('copy')) throw new Error('copy rejected');
          return range.toString();
        }, {needle, begin, end});
      };
      const selectedClipboard = await copySelection('⟦FF⟧', 0, 4);
      const selectedRaw = await serialClipboard();
      assert.equal(selectedClipboard, '⟦FF⟧');
      assert.equal(selectedRaw.text, '⟦FF⟧');
      assert.deepEqual(selectedRaw.bytes, Buffer.from([0xff]));
      const partial = await copySelection('⟦FF⟧', 1, 3);
      const partialClipboard = await serialClipboard();
      assert.equal(partial, 'FF');
      assert.equal(partialClipboard.text, '⟦FF⟧');
      assert.deepEqual(partialClipboard.bytes, Buffer.from([0xff]));
      const halfEmoji = await copySelection('😀', 0, 1);
      const halfEmojiClipboard = await serialClipboard();
      assert.equal(halfEmoji, '\ud83d');
      assert.equal(halfEmojiClipboard.text, '😀');
      assert.deepEqual(halfEmojiClipboard.bytes, Buffer.from('😀', 'utf8'));
      console.log('REVIEW_PARTIAL_SELECTION', 'escape interior and surrogate half copy byte-exact raw tokens');

      const copyStatus = page.locator('#serialCopyStatus');
      await page.evaluate(async () => {
        await navigator.clipboard.writeText('clipboard sentinel');
        const write = navigator.clipboard.write.bind(navigator.clipboard);
        navigator.clipboard.write = items => items.some(item => item.types.includes('web application/octet-stream'))
          ? Promise.reject(new DOMException('Binary clipboard denied by fixture', 'NotAllowedError'))
          : write(items);
      });
      try {
        await copySelection('⟦FF⟧', 1, 3);
        await copyStatus.waitFor({state:'visible'});
        assert.match(await copyStatus.textContent(), /无法复制原始字节.*下载原始日志/);
        assert.equal(await page.evaluate(() => navigator.clipboard.readText()), 'clipboard sentinel');
        // Clear the error before testing the other entry point independently.
        await page.evaluate(() => {document.querySelector('#serialCopyStatus').hidden = true;});
        await page.locator('#serialCopy').click();
        await copyStatus.waitFor({state:'visible'});
        assert.match(await copyStatus.textContent(), /无法复制原始字节.*下载原始日志/);
        assert.equal(await page.evaluate(() => navigator.clipboard.readText()), 'clipboard sentinel');
        assert.equal(await button.isVisible(), true);
      } finally {
        await page.evaluate(() => {delete navigator.clipboard.write;});
      }
      console.log('SERIAL_CLIPBOARD_DENIED_OK selection and Copy leave clipboard unchanged; visible error offers raw download');

      await Promise.all([requestForPage(65536), button.click()]);
      assert.equal(await button.isDisabled(), true);
      assert.match(await page.locator('#serialDownloadStatus').textContent(), /正在读取完整/);
      assert.equal(downloads.length, 0);
      const completed = page.waitForEvent('download');
      releaseDownloadPage();
      const download = await completed;
      assert.equal(download.suggestedFilename(), 'usb-serial-jtag.log');
      assert.deepEqual(await readFile(await download.path()), capture);
      assert.equal(await output.textContent(), expectedPrefix, 'polling was still blocked when the whole capture downloaded');
      console.log(`SERIAL_BINARY_OK selection and both copies recover FF and all ${prefix.length} visible bytes; downloaded all ${capture.length} bytes while polling was blocked`);

      emptySerialPageAt = 65536;
      await button.click();
      await page.waitForFunction(() => document.querySelector('#serialDownloadStatus').textContent.includes('串口日志不完整'));
      assert.equal(downloads.length, 1, 'an incomplete export must emit no download');
      console.log('SERIAL_INCOMPLETE_OK visible error; no partial file');
    } finally {
      page.off('download', noteDownload);
      emptySerialPageAt = null;
      releasePollPage();
      releaseDownloadPage();
    }
    await waitForText(expected + 'a'.repeat(135000));
    const eofBytes = Buffer.concat([capture, Buffer.from([0xe2, 0x82])]);
    const liveEofText = expected + 'a'.repeat(135000) + '⟦E2⟧⟦82⟧';
    fixtureSerial['usb-serial-jtag'] = eofBytes;
    fixtureSessions[0].serial_channels[2].bytes = eofBytes.length;
    await page.waitForFunction(size => window.__publicWorkbenchProbe.serialBytes === size, eofBytes.length);
    await waitForText(liveEofText);
    await page.evaluate(() => navigator.clipboard.writeText('truncated tail sentinel'));
    await page.locator('#serialCopy').click();
    await page.waitForFunction(async () => (await navigator.clipboard.readText()) !== 'truncated tail sentinel');
    const eofClipboard = await serialClipboard();
    assert.equal(eofClipboard.text, liveEofText);
    assert.deepEqual(eofClipboard.bytes, eofBytes);
    const [eofDownload] = await Promise.all([page.waitForEvent('download'), button.click()]);
    assert.deepEqual(await readFile(await eofDownload.path()), eofBytes);
    console.log('REVIEW_LIVE_EOF', 'cursor', eofBytes.length, 'live view and Copy keep the truncated e282 suffix as bytes');
    fixtureSessions[0].state = 'stopped';
    await page.waitForFunction(() => window.__publicWorkbenchProbe.run?.controller?.current?.state === 'stopped');
    await waitForText(liveEofText);
    console.log('REVIEW_FINAL_EOF', 'terminal poll renders both truncated bytes');
    fixtureSessions[0].state = 'running';

    // A capture reset between pages must abort the export instead of mixing bytes.
    await selector.selectOption('console');
    await waitForText(merged);
    const resetCapture = Buffer.concat([Buffer.from(usb), Buffer.alloc(2 * 65536, 0x7a)]);
    fixtureSerial['usb-serial-jtag'] = resetCapture;
    fixtureSessions[0].serial_channels[2].bytes = resetCapture.length;
    await selector.selectOption('usb-serial-jtag');
    await page.waitForFunction(size => window.__publicWorkbenchProbe.serialBytes === size, resetCapture.length);
    await waitForText(usb + 'z'.repeat(2 * 65536));
    const resetDownloads = [], noteResetDownload = download => resetDownloads.push(download);
    page.on('download', noteResetDownload);
    try {
      serialEpochMismatchAt = 65536;
      await button.click();
      await page.waitForFunction(() => document.querySelector('#serialDownloadStatus').textContent.includes('已重置'));
      assert.equal(resetDownloads.length, 0, 'a mixed capture must not emit a download');
      console.log('SERIAL_RESET_OK reset between pages aborts with visible error and no file');
    } finally {
      page.off('download', noteResetDownload);
      serialEpochMismatchAt = null;
    }
    await selector.selectOption('console');
    await waitForText(merged);
    const fresh = 'new capture\r\n' + 'regrown\r\n'.repeat(merged.length);
    const staleOffsetRead = page.waitForRequest(request => {
      const url = new URL(request.url());
      return url.pathname.endsWith('/serial') && url.searchParams.get('channel') === 'console'
        && Number(url.searchParams.get('offset')) === Buffer.byteLength(merged);
    });
    fixtureSerial.console = fresh;
    fixtureSessions[0].serial_channels[0].bytes = Buffer.byteLength(fresh);
    fixtureCaptureEpoch++;
    // The page observes the new epoch before the snapshot has caught up.
    await staleOffsetRead;
    await waitForText(fresh);
    fixtureSessions[0].serial_epoch = fixtureCaptureEpoch;
    await page.locator('#serialCopy').click();
    await page.waitForFunction(async expected => (await navigator.clipboard.readText()) === expected, fresh);
    assert.deepEqual((await serialClipboard()).bytes, Buffer.from(fresh));
    console.log('SERIAL_LIVE_RESET_OK regrown capture starts at its first line in Live and Copy');

    const restored = 'restored capture\r\n' + fresh;
    const rewind = page.waitForRequest(request => {
      const url = new URL(request.url());
      return url.pathname.endsWith('/serial') && url.searchParams.get('channel') === 'console'
        && url.searchParams.get('offset') === '0';
    });
    fixtureCaptureEpoch = 0;
    fixtureSerial.console = restored;
    Object.assign(fixtureSessions[0], {state:'failed', restored:true, serial_epoch:fixtureCaptureEpoch});
    fixtureSessions[0].serial_channels[0].bytes = Buffer.byteLength(restored);
    await rewind;
    await waitForText(restored);
    await page.locator('#serialCopy').click();
    await page.waitForFunction(async expected => (await navigator.clipboard.readText()) === expected, restored);
    assert.deepEqual((await serialClipboard()).bytes, Buffer.from(restored));
    assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run.controller.current.state), 'failed');
    console.log('SERIAL_RESTORED_TERMINAL_OK lower legacy epoch rewinds to byte zero and replaces Live and Copy');

    fixtureSessions[0].state = 'running';
    delete fixtureSessions[0].restored;
    // The terminal poll has stopped. Selecting another source resumes it for the following checks.
    await selector.selectOption('uart0');
    await page.waitForFunction(() => window.__publicWorkbenchProbe.run.controller.current.state === 'running');
    fixtureSerial=null;delete fixtureSessions[0].serial_channels;
  });
  await test('same-epoch-terminal-restore-keeps-serial-visible-through-one-aborted-read-ui-fixture', async () => {
    await page.locator('#stopBtn').click();
    await page.waitForFunction(() => window.__publicWorkbenchProbe.run === null);
    const capture = 'old log\r\nnext\r\n';
    fixtureSerial = {console: capture, uart0: ''};
    Object.assign(fixtureSessions[0], {serial_epoch: fixtureCaptureEpoch, serial_channels: [
      {channel:'console', transport:'console', bytes:Buffer.byteLength(capture)},
      {channel:'uart0', transport:'uart0', bytes:0},
    ]});
    await page.getByRole('button',{name:'在工作台打开',exact:true}).click();
    await page.locator('#serialDrawer').evaluate(node => {node.open = true;});
    const output = page.locator('#serialOutput'), copy = page.locator('#serialCopy'), download = page.locator('#serialDownload');
    await page.waitForFunction(expected => document.querySelector('#serialOutput').textContent === expected, capture);
    const retry = Promise.withResolvers();
    let offsetZeroReads = 0;
    const matchesRewind = url => url.origin === new URL(originalService).origin && url.pathname.endsWith('/serial')
      && url.searchParams.get('channel') === 'console' && url.searchParams.get('offset') === '0';
    const abortThenHoldRetry = async route => {
      offsetZeroReads++;
      if (offsetZeroReads === 1) return route.abort('failed');
      if (offsetZeroReads === 2) await retry.promise;
      return route.fallback();
    };
    await page.route(matchesRewind, abortThenHoldRetry);
    try {
      const retryRequested = page.waitForRequest(request => offsetZeroReads === 1 && matchesRewind(new URL(request.url())));
      Object.assign(fixtureSessions[0], {state:'failed', restored:true});
      await retryRequested;
      assert.equal(await output.textContent(), capture);
      assert.equal(await page.locator('#serialCount').textContent(), '15 B');
      assert.ok(await copy.isVisible());
      assert.ok(await download.isVisible());
      await page.evaluate(() => navigator.clipboard.writeText('restore clipboard sentinel'));
      await copy.click();
      await page.waitForFunction(async expected => (await navigator.clipboard.readText()) === expected, capture);
      const raw = await page.evaluate(async () => {
        const mime = 'web application/octet-stream';
        const item = (await navigator.clipboard.read()).find(item => item.types.includes(mime));
        return Array.from(new Uint8Array(await (await item.getType(mime)).arrayBuffer()));
      });
      assert.deepEqual(Buffer.from(raw), Buffer.from(capture));

      const recovered = page.waitForResponse(response => matchesRewind(new URL(response.url())));
      retry.resolve();
      await (await recovered).finished();
      await page.waitForFunction(() => {
        const controller = window.__publicWorkbenchProbe.run.controller;
        return controller.current.state === 'failed' && !controller.metadataFlight;
      });
      assert.equal(offsetZeroReads, 2);
      assert.equal(await output.textContent(), capture);
      const [file] = await Promise.all([page.waitForEvent('download'), download.click()]);
      assert.deepEqual(await readFile(await file.path()), Buffer.from(capture));
      console.log('SERIAL_RESTORED_FAULT_OK 15 bytes stayed visible and copyable; one offset-zero retry recovered, download byte-exact');
    } finally {
      retry.resolve();
      await page.unroute(matchesRewind, abortThenHoldRetry);
    }
    fixtureSessions[0].state = 'running';
    delete fixtureSessions[0].restored;
    await page.locator('#serialChannel').selectOption('uart0');
    await page.waitForFunction(() => window.__publicWorkbenchProbe.run.controller.current.state === 'running');
    fixtureSerial = null;
    delete fixtureSessions[0].serial_channels;
  });
  for (const [grew, retrySucceeds] of [[false, false], [false, true], [true, false], [true, true]]) {
    await test(`same-epoch-${grew ? 'growing' : 'unchanged'}-multipage-restore-keeps-full-serial-when-retry-${retrySucceeds ? 'succeeds' : 'fails'}-ui-fixture`, async () => {
      await page.locator('#stopBtn').click();
      await page.waitForFunction(() => window.__publicWorkbenchProbe.run === null);
      const pageSize = 65536;
      const capture = 'A\r\n'.repeat(grew ? 23250 : 21845) + '\ntail on page two\r\n';
      const restored = grew ? capture + 'G'.repeat(43) + '\r\n' : capture;
      const raw = Buffer.from(capture);
      assert.equal(raw.length, grew ? 69769 : 65554);
      assert.equal(Buffer.byteLength(restored), grew ? 69814 : 65554);
      fixtureSerial = {console: capture, uart0: ''};
      Object.assign(fixtureSessions[0], {serial_epoch: fixtureCaptureEpoch, serial_channels: [
        {channel:'console', transport:'console', bytes:raw.length},
        {channel:'uart0', transport:'uart0', bytes:0},
      ]});
      await page.getByRole('button',{name:'在工作台打开',exact:true}).click();
      await page.locator('#serialDrawer').evaluate(node => {node.open = true;});
      const output = page.locator('#serialOutput'), copy = page.locator('#serialCopy'), download = page.locator('#serialDownload');
      await page.waitForFunction(expected => document.querySelector('#serialOutput').textContent === expected, capture);
      const assertFullCapture = async expected => {
        assert.equal(await output.textContent(), expected);
        assert.equal(await page.locator('#serialCount').textContent(), `${Buffer.byteLength(expected)} B`);
        assert.ok(await download.isVisible());
        await page.evaluate(() => navigator.clipboard.writeText('restore clipboard sentinel'));
        await copy.click();
        await page.waitForFunction(async () => (await navigator.clipboard.readText()) !== 'restore clipboard sentinel');
        const copied = await page.evaluate(async () => {
          const mime = 'web application/octet-stream';
          const item = (await navigator.clipboard.read()).find(item => item.types.includes(mime));
          return Array.from(new Uint8Array(await (await item.getType(mime)).arrayBuffer()));
        });
        assert.deepEqual(Buffer.from(copied), Buffer.from(expected));
      };
      await assertFullCapture(capture);

      const serialRoute = url => url.origin === new URL(originalService).origin && url.pathname.endsWith('/serial')
        && url.searchParams.get('channel') === 'console';
      const offsets = [], retry = Promise.withResolvers();
      const readPage = async route => {
        const offset = Number(new URL(route.request().url()).searchParams.get('offset'));
        if (!offsets.length && offset !== 0) return route.fallback();
        offsets.push(offset);
        if (offsets.length === 2) return route.abort('failed');
        if (offsets.length === 3) {
          await retry.promise;
          if (!retrySucceeds) return route.abort('failed');
        }
        return route.fallback();
      };
      await page.route(serialRoute, readPage);
      const expected = retrySucceeds ? restored : capture;
      try {
        const retryRequested = page.waitForRequest(request => {
          const url = new URL(request.url());
          return offsets.length === 2 && serialRoute(url) && Number(url.searchParams.get('offset')) === pageSize;
        });
        fixtureSerial.console = restored;
        fixtureSessions[0].serial_channels[0].bytes = Buffer.byteLength(restored);
        Object.assign(fixtureSessions[0], {state:'failed', restored:true});
        await retryRequested;
        await assertFullCapture(capture);
        retry.resolve();
        await page.waitForFunction(() => {
          const controller = window.__publicWorkbenchProbe.run.controller;
          return controller.current.state === 'failed' && !controller.metadataFlight;
        });
        assert.deepEqual(offsets, [0, pageSize, pageSize]);
        await assertFullCapture(expected);
      } finally {
        retry.resolve();
        await page.unroute(serialRoute, readPage);
      }

      const [file] = await Promise.all([page.waitForEvent('download'), download.click()]);
      assert.deepEqual(await readFile(await file.path()), Buffer.from(restored));
      console.log(`SERIAL_MULTIPAGE_RESTORE_OK growth=${grew} retry=${retrySucceeds ? 'success' : 'failure'} offsets=${offsets.join(',')} visible=${Buffer.byteLength(expected)} copied=${Buffer.byteLength(expected)} downloaded=${Buffer.byteLength(restored)}`);
      fixtureSessions[0].state = 'running';
      delete fixtureSessions[0].restored;
      await page.locator('#serialChannel').selectOption('uart0');
      await page.waitForFunction(() => window.__publicWorkbenchProbe.run.controller.current.state === 'running');
      fixtureSerial = null;
      delete fixtureSessions[0].serial_channels;
    });
  }
  await test('cloud-observations-stay-independent-of-pairing-and-running-ui-fixture', async () => {
    fixtureSessions[0].uiflow_startup={mode:'cloud'};
    fixtureSessions[0].uiflow_cloud_status=structuredClone(cloudStatusFixture);
    await page.waitForFunction(()=>document.querySelector('#uiflowCloudStatus').textContent.includes('设备尚未绑定'));
    assert.match(await page.locator('#uiflowCloudStatus').textContent(),/已收到配对码（不代表已完成绑定）/);
    assert.equal(await page.locator('#runtimeStatus').getAttribute('data-status'),'running');
    fixtureSessions[0].uiflow_cloud_status.webrepl={state:'heartbeat_observed',reason:null,handshakes:1,disconnects:0,heartbeat_roundtrips:2,device_registered:true};
    await page.waitForFunction(()=>document.querySelector('#uiflowCloudStatus').textContent.includes('心跳往返 2 次'));
    assert.match(await page.locator('#uiflowCloudStatus').textContent(),/尚未验证远程代码执行/);
    fixtureSessions[0].uiflow_cloud_status={...structuredClone(cloudStatusFixture),state:'unavailable'};
    await page.waitForFunction(()=>document.querySelector('#uiflowCloudStatus').textContent.includes('暂无法判断'));
    assert.doesNotMatch(await page.locator('#uiflowCloudStatus').textContent(),/已收到配对码|尚未绑定/);
    delete fixtureSessions[0].uiflow_startup;delete fixtureSessions[0].uiflow_cloud_status;
    await page.waitForFunction(()=>document.querySelector('#uiflowCloudStatus').hidden);
  });
  await test('push-download-switch-and-denial-action-use-the-live-session-ui-fixture', async () => {
    const session = fixtureSessions[0];
    const toggle = page.getByRole('switch', {name:'允许 UIFlow 推送代码下载'});
    const enable = page.getByRole('button', {name:'允许本会话下载'});
    assert.equal(await toggle.isVisible(), false);
    session.uiflow_push_download = false;
    session.uiflow_push_download_blocked = true;
    await enable.waitFor();
    assert.equal(await toggle.isChecked(), false);
    assert.match(await page.locator('#uiflowPushDownloadDisclosure').textContent(),
      /OSS 按 HTTP Host 区分存储桶，开启期间本会话内运行的代码理论上可访问该区域其他公开存储桶。/);
    assert.match(await page.locator('#uiflowPushDownloadDisclosure').textContent(),
      /仅对本会话有效：设备重启后保持开启，停止会话、改写固件或手动关闭后失效。/);
    const before = serviceCalls.length;
    await enable.click();
    await page.locator('#uiflowPushDownloadRetry').waitFor();
    assert.match(await page.locator('#uiflowPushDownloadRetry').textContent(), /等待约一分钟再重试/);
    assert.equal(await toggle.isChecked(), true);
    assert.equal(await enable.isVisible(), false);
    await toggle.click();
    await enable.waitFor();
    assert.equal(session.uiflow_push_download, false);
    assert.equal(await toggle.isChecked(), false);
    const servicePath = new URL(originalService).pathname;
    assert.deepEqual(serviceCalls.slice(before).filter(row => row.method === 'POST').map(row => row.path),
      Array(2).fill(`${servicePath}/api/v1/sessions/${session.session_id}/uiflow-push-download`));
    delete session.uiflow_push_download;
    delete session.uiflow_push_download_blocked;
    await toggle.waitFor({state:'hidden'});
  });
  await test('pending-borrowed-B-cannot-replace-current-A-after-A-is-reselected-ui-fixture', async () => {
    fixtureSessions.push({...fixtureSessions[0],session_id:'b'.repeat(32),firmware_sha256:'2'.repeat(64)});
    await page.locator('#refreshSessionsBtn').click(); await page.getByRole('button',{name:'在工作台打开',exact:true}).nth(1).waitFor();
    await page.evaluate(()=>window.__borrowedControllerA=window.__publicWorkbenchProbe.run.controller);
    let release,seen; const promise=new Promise(resolve=>release=resolve), observed=new Promise(resolve=>seen=resolve);
    delayedSession={id:'b'.repeat(32),promise,seen}; const before=serviceCalls.length;
    await page.getByRole('button',{name:'在工作台打开',exact:true}).nth(1).click(); await observed;
    await page.getByRole('button',{name:'在工作台打开',exact:true}).nth(0).click();
    const response=page.waitForResponse(r=>r.url()===originalService+'/api/v1/sessions/'+'b'.repeat(32));release();
    await (await response).finished(); await page.waitForTimeout(200);
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.run.controller===window.__borrowedControllerA),true);
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.run.controller.current.session_id),'a'.repeat(32));
    assert.equal(await page.locator('#stageTitle').textContent(),'CoreS3');
    await page.locator('#stopBtn').click(); await page.waitForFunction(() => window.__publicWorkbenchProbe.run === null);
    await page.waitForFunction(() => window.__publicWorkbenchProbe.shell.model.port('grove').module?.meta.id === 'm5stack.unit.button.grove');
    assert.equal(serviceCalls.slice(before).some(row=>row.method==='POST'||row.method==='DELETE'),false,'neither pending B nor leaving A writes a session');
  });
  await test('late-picker-device-A-return-cannot-overwrite-current-device-B', async () => {
    await page.evaluate(()=>{
      const picker=window.__publicWorkbenchProbe.picker,original=picker.setDevice.bind(picker);
      window.__pickerRace={entered:false,released:false};
      picker.setDevice=async id=>{const result=await original(id);if(id==='stopwatch'&&!window.__pickerRace.entered){
        window.__pickerRace.entered=true;await new Promise(resolve=>window.__pickerRace.release=resolve);
      }return result;};
    });
    await openPicker();
    await page.locator(`#deviceNav .device-choice[data-device-id="stopwatch"]`).click();await page.waitForFunction(()=>window.__pickerRace.entered);
    await page.locator(`#deviceNav .device-choice[data-device-id="cores3"]`).click();await modelReady('cores3');
    await page.evaluate(()=>{window.__pickerRace.release();window.__pickerRace.released=true;});await page.waitForTimeout(200);
    assert.equal(await page.locator('#stageTitle').textContent(),'CoreS3');
    assert.equal(await page.locator('#deviceMount').getAttribute('data-device-id'),'cores3');
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.picker.deviceId),'cores3');
    assert.equal(await page.evaluate(()=>window.__publicWorkbenchProbe.shell.device.id),'cores3');
  });
  await test('unknown-device-fails-closed-and-no-runtime-is-started-by-host-contracts', async () => {
    await page.goto(`${base}/showcase/?device=unknown-test-device&autostart=0`);
    await page.waitForFunction(() => document.querySelector('#errorBanner').textContent.includes('尚未收录'));
    assert.equal(await page.locator('#startBtn').isDisabled(), true); assert.equal(await page.locator('#stageTitle').textContent(), '请选择设备');
    await selectDevice('cores3'); assert.equal(await page.locator('#errorBanner').isHidden(), true);
    if(!realBrowser){assert.equal(workers.length,0);assert.equal(requests.some(url=>/\.wasm(?:\?|$)/.test(url)),false);}
  });
  await test('cloud-identity-is-optional-ephemeral-and-sent-only-on-explicit-cloud-start-ui-fixture', async () => {
    fixtureCloudStartup=true;fixtureSessions=[];
    await page.locator('#serviceConnection').evaluate(node=>node.open=true);
    await page.locator('#serviceUrl').fill(originalService);await page.locator('#connectServiceBtn').click();
    await page.waitForFunction(()=>!document.querySelector('#cloudIdentityFields').hidden);
    await page.locator('input[name="firmwareSource"][value="local"]').check();
    await page.locator('.advanced-options').evaluate(node=>node.open=true);
    await page.locator('#runtimeMode').selectOption('service');await page.locator('#runtimeMode').selectOption('auto');
    assert.equal(await page.locator('#cloudIdentityFields').isHidden(),true);
    await page.locator('input[name="firmwareSource"][value="reference"]').check();
    assert.equal(await page.locator('#cloudIdentityFields').isVisible(),true,'source changes must restore the selected cloud identity field after details were rerendered');
    assert.equal(await page.locator('#cloudIdentityMac').inputValue(),'');
    assert.equal(await page.locator('#cloudIdentityMac').getAttribute('autocomplete'),'off');
    await page.locator('#cloudIdentityMac').fill('020000000001');
    await page.locator('#startBtn').click();
    await page.waitForFunction(()=>window.__publicWorkbenchProbe.run?.controller.current?.session_id==='cloud-fixture-1');
    assert.deepEqual(fixtureCreates[0].device_identity,{mac:'020000000001'});
    assert.equal(fixtureCreates[0].uiflow_startup.mode,'cloud');
    assert.equal(await page.locator('#cloudIdentityMac').isDisabled(),true);
    assert.equal(await page.evaluate(()=>[localStorage,sessionStorage].some(storage=>Object.values(storage).some(value=>value.includes('020000000001')))),false);
    await page.locator('#uiflowCloudStatus').screenshot({path:resolve(out,'cloud-identity-rejection-host-fixture.png')});
    await page.locator('#stopBtn').click();await page.waitForFunction(()=>window.__publicWorkbenchProbe.run===null);
    assert.match(await page.locator('#uiflowCloudStatus').textContent(),/末次观测/);
    await page.locator('#cloudIdentityMac').fill('');await page.locator('#startBtn').click();
    await page.waitForFunction(()=>window.__publicWorkbenchProbe.run?.controller.current?.session_id==='cloud-fixture-2');
    assert.deepEqual(fixtureCreates[1].device_identity,{key:'uiflow-cloud-cores3'},'the default persistent identity is explicit and receipt-checked');
    await page.locator('#stopBtn').click();await page.waitForFunction(()=>window.__publicWorkbenchProbe.run===null);
    await page.locator('#referenceExample').selectOption('uiflow');
    assert.equal(await page.locator('#cloudIdentityFields').isHidden(),true);
    fixtureCloudStartup=false;
  });
  await test('legacy-cloud-service-does-not-advertise-persistent-or-explicit-identity-ui-fixture', async () => {
    fixtureCloudStartup=true;fixtureIdentityCapability=false;fixtureSessions=[];
    await page.locator('#serviceConnection').evaluate(node=>node.open=true);
    await page.locator('#connectServiceBtn').click();
    await page.waitForFunction(()=>window.__publicWorkbenchProbe.serviceDevices[0]?.uiflow_startup&&!window.__publicWorkbenchProbe.serviceDevices[0]?.device_identity);
    await page.locator('#referenceExample').selectOption('uiflow-cloud');
    assert.equal(await page.locator('#cloudIdentityFields').isHidden(),true);
    assert.equal(await page.locator('#cloudIdentityMac').isDisabled(),true);
    const before=fixtureCreates.length;
    await page.locator('#startBtn').click();
    await page.waitForFunction(()=>window.__publicWorkbenchProbe.run?.controller.current?.session_id);
    assert.equal(Object.hasOwn(fixtureCreates[before],'device_identity'),false);
    await page.locator('#stopBtn').click();await page.waitForFunction(()=>window.__publicWorkbenchProbe.run===null);
    fixtureCloudStartup=false;fixtureIdentityCapability=true;
  });
  if (realBrowser)
    await test('real-papers3-url-autostart-serial-screen-touch-pause-and-stop', async () => {
      const firstRealRequest = requests.length;
      await page.setViewportSize({width: 1440, height: 1000});
      const started = Date.now();
      await page.goto(
        `${base}/showcase/?device=m5papers3&firmware=${encodeURIComponent(base + '/fixture/real.bin')}&sha256=${realFirmwareSha}`,
      );
      await page.waitForFunction(
        () => {
          const error = document.querySelector('#errorBanner');
          if (!error.hidden && error.textContent) throw new Error(error.textContent);
          return (
            document.querySelector('#serialOutput').textContent.includes('AppWifi') &&
            window.__publicWorkbenchProbe?.run?.controller.observe().stats.time > 14 &&
            Number(document.querySelector('#deviceMount').dataset.frameSequence) > 0
          );
        },
        null,
        {timeout: 120000},
      );
      assert.equal(await page.locator('[data-view="shell"]').textContent(), '3D');
      assert.equal(await page.locator('#deviceMount [data-renderer="papers3-three"]').count(), 1);
      const firstApplicationMs = Date.now() - started;
      const canvas = page.locator('#deviceMount .three-device-stage canvas');
      const cdp = await context.newCDPSession(page);
      const guestTargets = async () => (await cdp.send('Target.getTargets')).targetInfos
        .filter(target => target.type === 'worker' && target.url.includes('/vendor/esp32sim/worker.js'))
        .map(target => target.targetId);
      const startedWorkers = await guestTargets();
      assert.ok(startedWorkers.length > 0, 'CDP sees the actual guest Worker');
      await page.evaluate(() => {
        window.__paperTouches = [];
        window.__publicWorkbenchProbe.shell.on('touch', ({action, x, y}) => window.__paperTouches.push({action, x, y}));
      });
      async function advance(seconds) {
        const target =
          (await page.evaluate(() => window.__publicWorkbenchProbe.run.controller.observe().stats.time)) + seconds;
        await page.waitForFunction(
          (target) => window.__publicWorkbenchProbe.run.controller.observe().stats.time >= target,
          target,
          {timeout: 120000},
        );
      }
      async function checkpoint(name) {
        if ((await page.locator('#runtimeStatus').getAttribute('data-status')) !== 'paused')
          await page.locator('#pauseBtn').click();
        await page.waitForFunction(() => document.querySelector('#runtimeStatus').dataset.status === 'paused');
        const result = await page.evaluate(async () => {
          const {display} = window.__publicWorkbenchProbe.shell;
          const {width, height, buffer:all} = display;
          const region = new Uint8Array(160 * 160 * 4);
          for (let row = 0; row < 160; row++) {
            const offset = ((270 + row) * width + 30) * 4;
            region.set(all.subarray(offset, offset + 160 * 4), row * 160 * 4);
          }
          const hash = (data) =>
            crypto.subtle
              .digest('SHA-256', data)
              .then((bytes) => Array.from(new Uint8Array(bytes), (b) => b.toString(16).padStart(2, '0')).join(''));
          let dark = 0,
            light = 0;
          for (let i = 0; i < all.length; i += 4) {
            if (all[i] < 32 && all[i + 1] < 32 && all[i + 2] < 32) dark++;
            if (all[i] > 224 && all[i + 1] > 224 && all[i + 2] > 224) light++;
          }
          return {
            width,
            height,
            rgba_sha256: await hash(all),
            region_sha256: await hash(region),
            dark_pixels: dark,
            light_pixels: light,
            observe: window.__publicWorkbenchProbe.run.controller.observe(),
          };
        });
        assert.equal(result.width, 540);
        assert.equal(result.height, 960);
        assert.ok(result.dark_pixels > 100 && result.light_pixels > 100);
        assert.equal(result.observe.runtime.firmwareSha256, realFirmwareSha);
        assert.equal(result.observe.runtime.wasmSha256, runtimeManifest.wasm.sha256);
        checkpoints.push({name, ...result});
        await page.screenshot({path: `${out}/${name}.png`, fullPage: true});
        await canvas.screenshot({path: `${out}/${name}-screen.png`});
        return result;
      }
      async function tap() {
        await page.locator('#pauseBtn').click();
        await page.waitForFunction(() => document.querySelector('#runtimeStatus').dataset.status === 'running');
        await canvas.scrollIntoViewIfNeeded();
        const point = await page.evaluate(async () => {
          const {Vector3} = await import('three');
          const {display, viewer} = window.__publicWorkbenchProbe.shell;
          const screenPoint = display.panel.localToWorld(new Vector3(
            (116.5 / display.width - 0.5) * display.size[0],
            (0.5 - 330.5 / display.height) * display.size[1], 0,
          )).project(viewer.camera);
          const rect = viewer.renderer.domElement.getBoundingClientRect();
          return [rect.left + (screenPoint.x + 1) * rect.width / 2,
            rect.top + (1 - screenPoint.y) * rect.height / 2];
        });
        await page.mouse.move(...point);
        await page.mouse.down();
        await advance(0.15);
        await page.mouse.up();
        await advance(4.5);
        const events = await page.evaluate(() => window.__paperTouches.slice(-2));
        assert.deepEqual(events.map(event => event.action), ['start','end']);
        for (const event of events) assert.ok(Math.abs(event.x - 116) <= 2 && Math.abs(event.y - 330) <= 2);
        checkpoints.push({name:'papers3-3d-pointer', events});
      }
      const boot = await checkpoint('homepage-official-boot');
      await tap();
      const changed = await checkpoint('homepage-touch-toggle');
      assert.notEqual(
        changed.region_sha256,
        boot.region_sha256,
        'actual page GT911 touch changes the official application icon',
      );
      await tap();
      await checkpoint('homepage-touch-return');
      for (const width of [1440, 1024, 768, 390]) {
        await page.setViewportSize({width, height: 1000});
        // Let Chromium paint the resized viewport before full-page capture;
        // layout bounds alone can precede compositor tile updates.
        await page.waitForTimeout(150);
        const bounds = await page.evaluate(() => {
          const stage = document.querySelector('#deviceMount').getBoundingClientRect();
          const body = document.querySelector('[data-renderer="papers3-three"]').getBoundingClientRect();
          return {
            stage: {x: stage.x, y: stage.y, width: stage.width, height: stage.height},
            body: {x: body.x, y: body.y, width: body.width, height: body.height},
            within:
              body.left >= stage.left - 1 &&
              body.right <= stage.right + 1 &&
              body.top >= stage.top - 1 &&
              body.bottom <= stage.bottom + 1,
            noOverflow: document.documentElement.scrollWidth <= innerWidth,
          };
        });
        checkpoints.push({name: `papers3-layout-${width}`, ...bounds});
        assert.ok(bounds.within, `PaperS3 screen shell stays inside its stage at ${width}: ${JSON.stringify(bounds)}`);
        assert.ok(bounds.noOverflow, `PaperS3 page has no horizontal overflow at ${width}`);
        await page.screenshot({path: `${out}/papers3-page-${width}.png`, fullPage: true});
      }
      const controller = await page.evaluateHandle(() => window.__publicWorkbenchProbe.run.controller);
      await page.locator('#stopBtn').click();
      await page.waitForFunction(() => document.querySelector('#runtimeStatus').dataset.status === 'stopped');
      assert.equal(await page.evaluate(() => window.__publicWorkbenchProbe.run), null);
      assert.equal(await controller.evaluate((controller) => controller.worker === null), true);
      const deadline = Date.now() + 5000;
      while ((await guestTargets()).some(target => startedWorkers.includes(target))) {
        assert.ok(Date.now() < deadline, 'guest Worker must disappear before browser closure');
        await page.waitForTimeout(50);
      }
      await cdp.detach();
      await controller.dispose();
      assert.equal(
        requests.slice(firstRealRequest).some((url) => /\/api\/v1\//.test(url)),
        false,
        'real guest remains entirely in browser',
      );
      checkpoints.push({
        name: 'stopped',
        first_application_wall_ms: firstApplicationMs,
        api_requests: 0,
        worker_terminated: true,
      });
    });
}

try {
  if (embeddingIsolation) {
    const config = JSON.parse(await readFile(resolve(site, 'platform/web/site-config.json'), 'utf8'));
    assert.equal(config.browser_runtime_engine, 'qemu-wasm', 'embedding contract needs the WASM-enabled export');
    await testEmbeddingIsolation();
  } else await testWorkbench();
  assert.deepEqual(pageErrors, []);
  await writeFile(
    `${out}/report.json`,
    JSON.stringify(
      {
        status: 'PASS',
        category: 'public-page-browser-contract',
        checks,
        source_sha256: executedSourceHashes,
        exported_source_sha256: exportedSourceHashes,
        browser: browser.version(),
        guest_execution: realBrowser ? 'PaperS3 official factory v0.5, browser virtual-device' : 'NOT RUN',
        firmware_sha256: realBrowser ? realFirmwareSha : null,
        runtime: runtimeManifest || null,
        checkpoints,
        hardware_execution: 'NOT RUN',
        service_fixture_scope: 'HTTP/model/lifecycle host contracts only; no native guest, program output or framebuffer is fabricated.',
        runtime_workers_observed: workers,
        manifest_sha256: createHash('sha256').update(await readFile(resolve(site, 'public-site-manifest.json'))).digest('hex'),
        errors: pageErrors,
      },
      null,
      2,
    ) + '\n',
  );
  console.log(`PUBLIC_WORKBENCH_BROWSER_OK ${checks.length} checks`);
} catch (error) {
  const pageState = await page
    .evaluate(() => ({
      status: document.querySelector('#runtimeStatus')?.textContent,
      error: document.querySelector('#errorBanner')?.textContent,
      progress: document.querySelector('#runProgress')?.textContent,
      frame: document.querySelector('#deviceMount')?.dataset.frameSequence,
      serial: document.querySelector('#serialOutput')?.textContent.slice(-8000),
      observe: window.__publicWorkbenchProbe?.run?.controller.observe?.(),
    }))
    .catch(() => null);
  await page.screenshot({path: `${out}/failure.png`, fullPage: true}).catch(() => {});
  await writeFile(
    `${out}/report.json`,
    JSON.stringify(
      {
        status: 'FAIL',
        checks,
        error: error.stack,
        pageErrors,
        pageState,
        checkpoints,
        guest_execution: realBrowser ? 'ATTEMPTED' : 'NOT RUN',
      },
      null,
      2,
    ) + '\n',
  );
  throw error;
} finally {
  await browser.close();
  await new Promise((done) => server.close(done));
}
