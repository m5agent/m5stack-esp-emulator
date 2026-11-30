// Exact stock UIFlow2 readiness follows the guest-rendered Home and Settings screens.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright';
import {STOPWATCH_STOCK_FIXTURES} from './public_stopwatch_fixtures.mjs';
import {stopwatchRedCircleOracle} from './public_qemu_stopwatch_frame_oracle.mjs';

const site = new URL(process.env.M5_BROWSER_SITE);
const out = resolve(process.env.M5_BROWSER_EVIDENCE || '.work/public-esp32sim-stopwatch');
const timeout = 90000;
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
async function get(url) {
  const response = await fetch(url, {signal: AbortSignal.timeout(timeout)});
  assert(response.ok, `${url}: HTTP ${response.status}`);
  return Buffer.from(await response.arrayBuffer());
}
const manifestSha256 = sha(await get(new URL('public-site-manifest.json', site)));
const runtimeUrl = new URL('platform/runtime/esp32sim/runtime.json', site);
const runtime = JSON.parse(await get(runtimeUrl));
assert.equal(sha(await get(new URL(runtime.wasm.path, runtimeUrl))), runtime.wasm.sha256);
const registry = JSON.parse(await get(new URL('platform/web/uiflow-workbench-profiles.json', site)));
const editorSha256 = registry.profiles.find(row => row.deviceId === 'stopwatch').firmwareSHA256;
const browser = await chromium.launch({channel:'chrome', headless:true});
const cdp = await browser.newBrowserCDPSession();
const workerCount = async () => (await cdp.send('Target.getTargets')).targetInfos.filter(target =>
  target.type === 'worker' && target.url.includes('/vendor/esp32sim/worker.js')).length;
const report = {manifestSha256, runtime, scriptSha256:sha(await readFile(fileURLToPath(import.meta.url))),
  browser:browser.version(), cases:[]};
await mkdir(out, {recursive:true});

async function stock(page, row, fixture) {
  const local = process.env.M5_STOPWATCH_FIRMWARE_DIR;
  const bytes = local ? await readFile(join(local, fixture.example + '.bin')) : await get(fixture.url);
  assert.equal(sha(bytes), row.firmwareSha256, 'StopWatch stock image SHA mismatch');
  await page.locator('[name=firmwareSource][value=local]').evaluate(input => input.click());
  await page.locator('#firmwareFile').setInputFiles({
    name:fixture.example + '.bin', mimeType:'application/octet-stream', buffer:bytes,
  });
  await page.locator('#startBtn').click({timeout});
  await page.waitForFunction(() => stockGuest.frames > 0, null, {timeout});
  assert.equal(await page.locator('#firmwareInputSha256').textContent(), row.firmwareSha256);
  const screen = page.locator('#rawFrameCanvas');
  if (!await screen.isVisible()) await page.locator('#nativeScreenBtn').click();
  assert.deepEqual(await screen.evaluate(canvas => [canvas.width, canvas.height]), [466,466]);

  async function rendered(label, accept) {
    const path = join(out, `${fixture.example}-${label}.png`);
    const deadline = Date.now() + timeout;
    let previous;
    while (Date.now() < deadline) {
      const encoded = await screen.evaluate(canvas => {
        const masked = document.createElement('canvas');
        masked.width = canvas.width;
        masked.height = canvas.height;
        const context = masked.getContext('2d');
        context.fillRect(0,0,466,466);
        context.beginPath();
        context.arc(233,233,233,0,2*Math.PI);
        context.clip();
        context.drawImage(canvas,0,0);
        return masked.toDataURL().split(',')[1];
      });
      if (encoded !== previous) {
        previous = encoded;
        const bytes = Buffer.from(encoded, 'base64');
        await writeFile(path, bytes);
        const text = execFileSync(resolve(process.env.M5_STOPWATCH_OCR), [path], {encoding:'utf8', timeout:10000});
        if (accept(text)) {
          row.screenSha256[label] = sha(bytes);
          return text;
        }
      }
      await page.waitForTimeout(350);
    }
    throw new Error(`StopWatch did not render stock ${label} before the deadline`);
  }

  const hold = async (down, up) => {
    const start = await page.evaluate(() => stockGuest.seconds);
    await down();
    try {
      await page.waitForFunction(before => stockGuest.seconds >= before + 0.24, start, {timeout:15000});
    } finally {
      await up();
    }
  };

  row.screenSha256 = {};
  await rendered('home', text => /OFFLINE/i.test(text) && /DEVELOP/i.test(text));
  await page.locator('#deviceMount canvas').first().focus();
  await hold(() => page.keyboard.down('a'), () => page.keyboard.up('a'));
  const brightness = text => /BRIGHTNESS/i.test(text) && text.match(/\b(25|50|75|100)\s*%/)?.[1];
  const before = brightness(await rendered('settings', brightness));
  await screen.scrollIntoViewIfNeeded();
  const box = await screen.boundingBox();
  assert(box, 'Visible StopWatch touch surface');
  await page.mouse.move(box.x + box.width * 340/466, box.y + box.height * 242/466);
  await hold(() => page.mouse.down(), () => page.mouse.up());
  const after = brightness(await rendered('brightness', text => brightness(text) && brightness(text) !== before));
  row.brightness = [Number(before), Number(after)];
  row.inputs = await page.evaluate(() => stockGuest.inputs);
  assert.deepEqual(row.inputs.filter(event => event.t === 'btn').map(({pin,v}) => [pin,v]), [[2,1],[2,0]]);
  assert.deepEqual(row.inputs.filter(event => event.t === 'touch').map(event => event.down), [1,0]);
}

async function editor(page, row) {
  await page.locator('#runtimeStatus[data-status=running]').waitFor({timeout});
  await page.waitForFunction(() => document.querySelector('#serialOutput').textContent.includes('M5_UIFLOW_WORKBENCH_READY'),
    null, {timeout});
  const run = page.locator('#pythonRunBtn');
  const program = page.locator('#pythonSource');
  const output = page.locator('#pythonOutput');
  const waitOutput = expected => page.waitForFunction(marker =>
    document.querySelector('#pythonOutput').textContent.includes(marker), expected, {timeout});
  async function trial(source, marker) {
    await program.fill(source);
    await run.click({timeout});
    await waitOutput(marker);
    await page.waitForFunction(() => !document.querySelector('#pythonRunBtn').disabled, null, {timeout});
  }
  await run.evaluate(button => button.click());
  await waitOutput('Hello, UIFlow!');
  await trial('total = 0\nfor value in range(10):\n    total += value\nprint("M5_SUM", total)', 'M5_SUM 45');
  await trial('text = '+JSON.stringify('界'.repeat(1500))+'\nprint("M5_LONG ✓", len(text))', 'M5_LONG ✓ 1500');
  await trial('if True print("invalid")', 'SyntaxError');
  await trial('raise RuntimeError("M5_EXPECTED_ERROR")', 'M5_EXPECTED_ERROR');
  await page.locator('#pythonFile').setInputFiles({
    name:'probe.py', mimeType:'text/x-python', buffer:Buffer.from('print("M5_IMPORTED")\n'),
  });
  await run.click({timeout});
  await waitOutput('M5_IMPORTED');
  await trial('import M5\nd = M5.Display\nd.setRotation(0)\nd.setBrightness(255)\nd.fillScreen(0xFF0000)\nprint("M5_RED", d.getBrightness())',
    'M5_RED 255');
  await page.waitForFunction(() => {
    const canvas = document.querySelector('#rawFrameCanvas');
    const [r,g,b] = canvas.getContext('2d').getImageData(233,233,1,1).data;
    return r===255 && g===0 && b===0;
  }, null, {timeout});
  const frame = await page.evaluate(() => {
    const {width,height} = document.querySelector('#rawFrameCanvas');
    return {width,height,pixels:Array.from(stockGuest.rgb565)};
  });
  row.visibleCircle = stopwatchRedCircleOracle({frame,summary:true});
  assert(row.visibleCircle.matches, 'StopWatch physical display circle did not render red');

  await program.fill("import time\nprint('M5_LOOP')\nwhile True:\n    time.sleep_ms(25)");
  await run.click({timeout});
  await waitOutput('M5_LOOP');
  const pause = page.locator('#pauseBtn');
  await pause.click();
  await page.locator('#runtimeStatus[data-status=paused]').waitFor();
  assert(await page.locator('#pythonInterruptBtn').isDisabled());
  await pause.click();
  await page.locator('#runtimeStatus[data-status=running]').waitFor();
  await page.locator('#pythonInterruptBtn').click();
  await waitOutput('KeyboardInterrupt');
  row.interrupted = /KeyboardInterrupt/.test(await output.textContent());
  await trial('print("M5_RERUN")', 'M5_RERUN');
  row.rerun = (await output.textContent()).trim();
}

async function runCase(fixture) {
  const row = {device:'stopwatch', example:fixture.example, firmwareSha256:fixture.firmwareSHA256, result:'FAIL'};
  report.cases.push(row);
  const page = await browser.newPage({viewport:{width:1380,height:1000}});
  const url = new URL(site);
  url.search = new URLSearchParams({device:'stopwatch',mode:'browser',
    ...(fixture.url ? {autostart:'0'} : {sha256:row.firmwareSha256})});
  try {
    const editorBase = STOPWATCH_STOCK_FIXTURES[0].url;
    await page.route(target => /\/api\/v1(?:\/|$)/.test(target.pathname)
      || (target.origin !== site.origin && target.href !== editorBase), route => route.abort());
    await page.addInitScript(() => {
      const sample = globalThis.stockGuest = {frames:0, seconds:0, inputs:[], serial:{}};
      globalThis.Worker = class extends Worker {
        constructor(url, options) {
          super(url, options);
          this.observe = String(url).includes('/vendor/esp32sim/worker.js');
          if (!this.observe) return;
          this.addEventListener('message', ({data}) => {
            if (data.bin && new Uint8Array(data.bin)[0] === 1) {
              sample.frames++;
              if (new URLSearchParams(location.search).has('sha256')) {
                sample.rgb565 = new Uint8Array(data.bin).subarray(5);
              }
            }
            if (!data.text) return;
            const event = JSON.parse(data.text);
            if (event.t === 'serial') sample.serial[event.src] =
              ((sample.serial[event.src] || '') + event.data).slice(-12000);
            if (event.t === 'stat') sample.seconds = event.time;
          });
        }
        postMessage(message, transfer) {
          if (this.observe && message.op === 'create') {
            const {board,jit,flash_mb,psram_mb} = message;
            sample.profile = {board,jit,flashMb:flash_mb,psramMb:psram_mb};
          }
          if (this.observe && message.op === 'text') {
            const event = JSON.parse(message.data);
            if (event.t === 'btn' || event.t === 'touch') sample.inputs.push(event);
          }
          return super.postMessage(message, transfer);
        }
      };
    });
    await page.goto(url.href, {waitUntil:'domcontentloaded'});
    await page.waitForFunction(() => document.querySelector('#deviceMount')?.dataset.deviceId==='stopwatch', null, {timeout});
    assert.equal(await page.locator('#browserEngine').inputValue(), 'esp32sim');
    await (fixture.url ? stock(page,row,fixture) : editor(page,row));
    row.runtimeFlashSha256 = await page.locator('#firmwareRuntimeSha256').textContent();
    if (!fixture.url) assert.equal(row.runtimeFlashSha256, row.firmwareSha256);
    row.profile = await page.evaluate(() => stockGuest.profile);
    assert.deepEqual(row.profile, {board:'m5stack-stopwatch', jit:false, flashMb:16, psramMb:8});
    row.guestSeconds = await page.evaluate(() => stockGuest.seconds);
    row.workersBefore = await workerCount();
    assert.equal(row.workersBefore, 1);
    row.result = 'PASS';
  } catch (error) {
    row.failure = error.message;
    row.serialTail = await page.evaluate(() => stockGuest.serial).catch(() => undefined);
  } finally {
    try {
      const stop = page.locator('#stopBtn');
      if (await stop.isEnabled()) await stop.click();
      for (let attempt=0; attempt<100 && await workerCount(); attempt++) await page.waitForTimeout(50);
      row.workersAfter = await workerCount();
      assert.equal(row.workersAfter, 0);
    } catch (error) {
      row.result = 'FAIL';
      row.failure ??= error.message;
    } finally {
      await page.close();
    }
  }
  console.log(row.example, row.result, row.failure || '');
}

try {
  for (const fixture of [...STOPWATCH_STOCK_FIXTURES,{example:'uiflow-editor', firmwareSHA256:editorSha256}]) {
    await runCase(fixture);
  }
} finally {
  await browser.close();
  await writeFile(join(out,'report.json'), JSON.stringify(report,null,2)+'\n');
}
assert(report.cases.every(row => row.result === 'PASS'), 'A required esp32sim StopWatch guest failed');
