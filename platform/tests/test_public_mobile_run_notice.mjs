// Run against a local esp32sim site export. This test owns and kills its Device Service.
// Set M5_BROWSER_SITE, M5_CHAIN_CAPTAIN_FIRMWARE, M5_BROWSER_EVIDENCE and M5_TEST_SERVICE_PORT.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createHash, randomBytes} from 'node:crypto';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright';

const site = new URL(process.env.M5_BROWSER_SITE);
const port = Number(process.env.M5_TEST_SERVICE_PORT);
const testPort = n => Number.isInteger(n) && n >= 19100 && n <= 19299;
assert.equal(site.origin, `http://127.0.0.1:${site.port}`);
assert.ok(testPort(Number(site.port)) && testPort(port) && Number(site.port) !== port);
const service = `http://127.0.0.1:${port}`, api = `${service}/api/v1`;
const output = process.env.M5_BROWSER_EVIDENCE;
const firmware = await readFile(process.env.M5_CHAIN_CAPTAIN_FIRMWARE);
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
assert.equal(hash(firmware), 'd2e554a207dc8cac003af65d1084151760d3a84eedbd47febba3c7ef029f41c6');
const catalog = JSON.parse(await readFile(new URL('../../devices/esp32-s3/chain-captain/firmware.json', import.meta.url)));
const firmwareUrl = catalog.uiflow2.firmware.download_url;
await mkdir(output, {recursive: true});
const state = await mkdtemp(join(tmpdir(), 'm5-phone-notice-'));
const token = randomBytes(32).toString('hex');
let child, exited, browser, serviceLog = '';
const report = {firmwareSha256: hash(firmware)};
const headers = {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'};
async function request(path, body) {
  const response = await fetch(api + path, {headers, signal: AbortSignal.timeout(5000),
    ...(body && {method: 'POST', body: JSON.stringify(body)})});
  assert.ok(response.ok, `${path} HTTP ${response.status}`);
  return response.json();
}
async function pageAt(width, height) {
  const page = await browser.newPage({viewport: {width, height}, hasTouch: width === 390});
  await page.route(firmwareUrl, route => route.fulfill({body: firmware,
    headers: {'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/octet-stream'}}));
  return page;
}
async function openWorkbench(page) {
  await page.goto(new URL('?device=chain-captain&mode=auto&autostart=0', site).href);
  await page.locator('#deviceMount[data-device-id="chain-captain"]').waitFor();
  await page.locator('#serviceConnection').evaluate(node => {node.open = true;});
  await page.locator('#serviceUrl').fill(service);
  await page.locator('#serviceToken').fill(token);
  await page.locator('#connectServiceBtn').click();
  await page.waitForFunction(() => !document.querySelector('#connectServiceBtn').disabled
    && document.querySelector('#serviceStatus').textContent.includes('仿真服务已连接'));
  await page.locator('#serviceConnection').evaluate(node => {node.open = false;});
  await page.evaluate(() => scrollTo(0, 0));
}
async function visibleNotice(page, expectedText, expectedAction) {
  const notice = page.locator('#mobileRunNotice');
  await notice.waitFor({state: 'visible'});
  assert.equal(await notice.getByRole('status').textContent(), expectedText);
  const action = notice.getByRole('button', {name: expectedAction, exact: true});
  const result = {scrollY: await page.evaluate(() => scrollY), chip: await notice.boundingBox(), button: await action.boundingBox()};
  for (const rect of [result.chip, result.button]) {
    assert.ok(rect && rect.x >= 0 && rect.y >= 0 && rect.x + rect.width <= 390 && rect.y + rect.height <= 844,
      `Notice and action must fit in the current viewport: ${JSON.stringify(result)}`);
  }
  return result;
}
async function firstWasmFrame(page) {
  await page.waitForFunction(() => document.querySelector('#runtimeStatus').dataset.status === 'running'
    && Number(document.querySelector('#rawFrameCanvas').dataset.frameSequence) > 0, null, {timeout: 60000});
  return page.locator('#rawFrameCanvas').evaluate(canvas => ({width: canvas.width, height: canvas.height, png: canvas.toDataURL()}));
}

try {
  const root = fileURLToPath(new URL('../..', import.meta.url));
  const tokenFile = join(state, 'control-token');
  await writeFile(tokenFile, token, {mode: 0o600});
  child = spawn(process.env.M5_PYTHON || 'python3', ['platform/tools/serve.py', String(port), '--state-dir', state,
    '--api-token-file', tokenFile, '--max-sessions', '1', '--max-per-device', '1'], {cwd: root, stdio: ['ignore', 'ignore', 'pipe']});
  child.stderr.setEncoding('utf8').on('data', text => {serviceLog = (serviceLog + text).slice(-5000);});
  exited = once(child, 'exit');
  const deadline = Date.now() + 10000;
  for (;;) {
    const health = await request('/health').catch(() => null);
    if (health) {assert.equal(health.capacity.active_sessions, 0); break;}
    assert.ok(child.exitCode === null && Date.now() < deadline, serviceLog);
    await delay(100);
  }
  browser = await chromium.launch({args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  report.browser = browser.version();
  const cdp = await browser.newBrowserCDPSession();
  const workers = async () => (await cdp.send('Target.getTargets')).targetInfos
    .filter(target => target.type === 'worker' && target.url.includes('/vendor/esp32sim/')).length;
  const page = await pageAt(390, 844), creates = [];
  const runRequests = request => {if (request.method() === 'POST' && request.url() === `${api}/sessions`) creates.push(request);};
  page.on('request', runRequests);
  const {workbench_instance_id: instanceId} = await request('/devices');
  const {idempotency_key: key} = await request('/sessions/prepare-create', {instance_id: instanceId});
  const storageKey = 'm5-workbench-native-create-v1';
  await page.addInitScript(({storageKey, record}) => sessionStorage.setItem(storageKey, JSON.stringify([record])),
    {storageKey, record: {url: service, deviceId: 'chain-captain', instanceId, key}});
  const reconcile = `${api}/sessions/reconcile-create`;
  await page.route(reconcile, route => route.request().method() === 'POST'
    ? route.fulfill({status: 409, headers: {'Access-Control-Allow-Origin': site.origin},
      json: {error: {code: 'fixture_unconfirmed', message: '等待确认上次会话'}}}) : route.fallback());
  await openWorkbench(page);
  const recoveryText = '上次原生会话可能仍在运行';
  report.recoveryAtTop = await visibleNotice(page, recoveryText, '重试停止');
  await page.screenshot({path: join(output, 'recovery-390.png')});
  await page.setViewportSize({width: 1440, height: 900});
  assert.equal(await page.locator('#mobileRunNotice').isVisible(), false);
  await page.setViewportSize({width: 390, height: 844});
  await page.locator('#startBtn').click();
  report.recoveryAfterStart = await visibleNotice(page, recoveryText, '重试停止');
  const started = await firstWasmFrame(page);
  assert.deepEqual([started.width, started.height], [240, 240]);
  await page.screenshot({path: join(output, 'recovery-after-start-390.png')});
  await page.unroute(reconcile);
  await page.locator('#mobileRunNoticeAction').click();
  await page.waitForFunction(key => sessionStorage.getItem(key) === null, storageKey);
  assert.equal(await page.locator('#runtimeStatus').getAttribute('data-status'), 'running');
  await page.locator('#stopBtn').click();
  await page.locator('#runtimeStatus[data-status="stopped"]').waitFor();
  await page.close();

  const fallback = await pageAt(390, 844);
  fallback.on('request', runRequests);
  await openWorkbench(fallback);
  assert.match(await fallback.locator('#capabilityTitle').textContent(), /仿真服务/);
  assert.equal((await request('/health')).capacity.active_sessions, 0);
  assert.ok(child.kill('SIGKILL'));
  assert.deepEqual(await exited, [null, 'SIGKILL']);
  const start = fallback.locator('#startBtn');
  await start.scrollIntoViewIfNeeded();
  const launchScroll = await fallback.evaluate(() => scrollY);
  await start.click();
  report.fallbackAfterStart = await visibleNotice(fallback, '已改用浏览器运行', '停止');
  assert.ok(launchScroll > 844 && report.fallbackAfterStart.scrollY > 844);
  await fallback.screenshot({path: join(output, 'fallback-after-start-390.png')});
  const frame = await firstWasmFrame(fallback);
  assert.deepEqual([frame.width, frame.height], [240, 240]);
  assert.equal(await workers(), 1);
  report.wasmFrameSha256 = hash(Buffer.from(frame.png.split(',')[1], 'base64'));
  await fallback.evaluate(() => scrollTo(0, 0));
  report.fallbackAtTop = await visibleNotice(fallback, '已改用浏览器运行', '停止');
  await fallback.screenshot({path: join(output, 'fallback-390.png')});
  await fallback.locator('#mobileRunNoticeAction').click();
  await fallback.locator('#mobileRunNotice').waitFor({state: 'hidden'});
  await fallback.locator('#runtimeStatus[data-status="stopped"]').waitFor();
  const stopDeadline = Date.now() + 5000;
  while (await workers() && Date.now() < stopDeadline) await delay(50);
  assert.equal(await workers(), 0);
  report.wasmWorkers = [1, 0];
  assert.equal(creates.length, 0);
  report.nativeCreatePosts = creates.length;
  await writeFile(join(output, 'mobile-run-notice.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify(report, null, 2));
} finally {
  await browser?.close();
  if (child && child.exitCode === null && child.signalCode === null) child.kill('SIGTERM');
  await exited;
  await rm(state, {recursive: true, force: true});
}
