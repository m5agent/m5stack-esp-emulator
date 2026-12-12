// StackChan on the public default engine, with the original UIFlow2 observers.
import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright';
import {findPublicButtonPointerTarget} from './public_qemu_button_pointer.mjs';

const site = new URL(process.env.M5_BROWSER_SITE);
const out = process.env.M5_BROWSER_EVIDENCE || '.work/public-esp32sim-stackchan';
const timeout = 90000;
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
async function asset(path) {
  const response = await fetch(new URL(path,site),{signal:AbortSignal.timeout(timeout)});
  assert(response.ok,`HTTP ${response.status} for ${path}`);
  return Buffer.from(await response.arrayBuffer());
}
const manifestSha256 = sha(await asset('public-site-manifest.json'));
const runtime = JSON.parse(await asset('platform/runtime/esp32sim/runtime.json'));
assert.equal(sha(await asset(`platform/runtime/esp32sim/${runtime.wasm.path}`)),runtime.wasm.sha256);
const registry = JSON.parse(await asset('platform/web/uiflow-workbench-profiles.json'));
const firmwareSha256 = registry.profiles.find(row=>row.deviceId==='stackchan').firmwareSHA256;
const observer = async path => (await readFile(new URL(`../../tests/browser-qemu/${path}`,import.meta.url),'utf8'));
const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:['--enable-webgl','--use-gl=angle','--use-angle=metal','--ignore-gpu-blocklist']});
const cdp = await browser.newBrowserCDPSession();
const workers = async () => (await cdp.send('Target.getTargets')).targetInfos
  .filter(target=>target.type==='worker' && target.url.includes('/vendor/esp32sim/')).length;
const report = {kind:'browser virtual-device validation',browser:browser.version(),manifestSha256,runtime,
  scriptSha256:sha(await readFile(fileURLToPath(import.meta.url))),cases:[]};
await mkdir(out,{recursive:true});

const run = page => page.locator('#pythonRunBtn');
const output = page => page.locator('#pythonOutput');
const waitOutput = (page,marker) => page.waitForFunction(text=>
  document.querySelector('#pythonOutput').textContent.includes(text),marker,{timeout});
async function startScript(page,source) {
  await page.locator('#pythonSource').fill(source);
  await run(page).click({timeout});
}
async function interrupt(page) {
  await page.locator('#pythonInterruptBtn').click({timeout});
  await waitOutput(page,'KeyboardInterrupt');
  await run(page).waitFor({state:'visible',timeout});
}
async function editor(page,row) {
  async function trial(source,marker) {
    await startScript(page,source);
    await waitOutput(page,marker);
    await page.waitForFunction(()=>!document.querySelector('#pythonRunBtn').disabled,null,{timeout});
  }
  await trial('print("M5_SUM", sum(range(10)))','M5_SUM 45');
  await trial('text = '+JSON.stringify('界'.repeat(1500))+'\nprint("M5_LONG ✓", len(text))','M5_LONG ✓ 1500');
  await trial('if True print("invalid")','SyntaxError');
  await trial('raise RuntimeError("M5_STACKCHAN_EXPECTED_ERROR")','M5_STACKCHAN_EXPECTED_ERROR');
  await page.locator('#pythonFile').setInputFiles({name:'probe.py',mimeType:'text/x-python',
    buffer:Buffer.from('print("M5_STACKCHAN_IMPORTED")\n')});
  await run(page).click({timeout});
  await waitOutput(page,'M5_STACKCHAN_IMPORTED');
  await trial('import M5\nM5.Display.setRotation(1)\nM5.Display.fillScreen(0xFF0000)\nprint("M5_STACKCHAN_RED")',
    'M5_STACKCHAN_RED');
  const frame = await page.waitForFunction(()=>{
    const canvas = document.querySelector('#rawFrameCanvas');
    if (canvas.width!==320 || canvas.height!==240) return false;
    const context=canvas.getContext('2d');
    const red=[ [10,10], [160,120], [310,230] ].every(([x,y])=>
      String(context.getImageData(x,y,1,1).data)==='255,0,0,255');
    return red && canvas.toDataURL();
  },null,{timeout});
  const png = Buffer.from((await frame.jsonValue()).split(',')[1],'base64');
  row.frameSha256 = sha(png);
  await writeFile(join(out,'editor-red.png'),png);
  await startScript(page,'import time\nprint("M5_STACKCHAN_LOOP")\nwhile True:\n    time.sleep_ms(25)');
  await waitOutput(page,'M5_STACKCHAN_LOOP');
  await page.locator('#pauseBtn').click();
  await page.locator('#runtimeStatus[data-status=paused]').waitFor({timeout});
  assert(await page.locator('#pythonInterruptBtn').isDisabled());
  await page.locator('#pauseBtn').click();
  await page.locator('#runtimeStatus[data-status=running]').waitFor({timeout});
  await interrupt(page);
  row.interrupted = true;
  await trial('print("M5_STACKCHAN_RERUN")','M5_STACKCHAN_RERUN');
  row.rerun = (await output(page).textContent()).trim();
}

async function guestEvent(page,prefix,nonce,after,expected) {
  const event = await page.waitForFunction(({prefix,nonce,after,expected})=>{
    for (const line of document.querySelector('#pythonOutput').textContent.split('\n')) {
      if (!line.startsWith(prefix)) continue;
      let row;
      try { row=JSON.parse(line.slice(prefix.length)); } catch { continue; }
      if (row.nonce===nonce && row.seq>after && Object.entries(expected).every(([key,value])=>
        JSON.stringify(row[key])===JSON.stringify(value))) return row;
    }
    return false;
  },{prefix,nonce,after,expected},{timeout:20000});
  return event.jsonValue();
}

async function input(page,method,key,component,hold) {
  const canvas = page.locator('#deviceMount .three-device-stage canvas');
  await canvas.scrollIntoViewIfNeeded();
  if (method==='keyboard') {
    await canvas.focus();
    await page.keyboard.down(key);
    try { return await hold(); } finally { await page.keyboard.up(key); }
  }
  const pointer = await page.evaluate(findPublicButtonPointerTarget,{componentId:component,origin:site.href,
    shellGlobal:'stackchanShell'});
  await page.mouse.move(pointer.clientX,pointer.clientY);
  assert(await page.evaluate(point=>document.elementFromPoint(point.clientX,point.clientY)===
    stackchanShell.viewer.renderer.domElement && stackchanShell.viewer.pick(point)?.component.path===point.component,pointer));
  await page.mouse.down();
  try { return await hold(); } finally { await page.mouse.up(); }
}
async function buttons(page,row) {
  const nonce = randomUUID(), prefix = 'M5_BUTTON_OBSERVER ';
  const code = await observer('uiflow_workbench/button_observer.py');
  row.observerSha256 = sha(code);
  await startScript(page,`RUN_NONCE = "${nonce}"\nBUTTON_SPECS = [("power", "BtnPWR")]\nBUTTON_PM1_SETUP = None\n${code}`);
  let previous = await guestEvent(page,prefix,nonce,0,{kind:'ready',states:{power:false}});
  row.inputs = [];
  for (const method of ['keyboard','pointer']) {
    await input(page,method,'p','power',()=>page.waitForTimeout(180));
    const press = await guestEvent(page,prefix,nonce,previous.seq,{kind:'event',button:'power'});
    assert(['wasPressed','wasClicked','wasHold'].includes(press.method));
    const release = await guestEvent(page,prefix,nonce,press.seq,{kind:'heartbeat',states:{power:false}});
    row.inputs.push({method,press,release});
    previous = release;
  }
  await interrupt(page);
}
async function bodyTouch(page,row) {
  const nonce = randomUUID(), prefix = 'M5_STACKCHAN_TOUCH ', idle = [0,0,0];
  const code = await observer('stackchan_body_touch/main.py');
  row.observerSha256 = sha(code);
  await startScript(page,`RUN_NONCE = "${nonce}"\n${code}`);
  let previous = await guestEvent(page,prefix,nonce,0,{kind:'ready',levels:idle,driver_levels:idle});
  row.inputs = [];
  for (const [zone,key] of ['z','x','c'].entries()) {
    const levels = idle.map((_,index)=>index===zone?3:0);
    for (const method of ['keyboard','pointer']) {
      const press = await input(page,method,key,`touch-${zone+1}`,()=>guestEvent(page,prefix,nonce,previous.seq,
        {kind:'state',levels,driver_levels:[...levels].reverse()}));
      const release = await guestEvent(page,prefix,nonce,press.seq,{kind:'state',levels:idle,driver_levels:idle});
      row.inputs.push({zone:zone+1,method,press,release});
      previous = release;
    }
  }
  await interrupt(page);
}

try {
  for (const [example,test] of [['uiflow-editor',editor],['uiflow-buttons',buttons],['body-touch',bodyTouch]]) {
    const row = {device:'stackchan',example,firmwareSha256,result:'FAIL',errors:[]};
    report.cases.push(row);
    const page = await browser.newPage({viewport:{width:1380,height:1000}});
    try {
      await page.route(url=>[8787,8830,18853].includes(Number(url.port))||/\/api\/v1(?:\/|$)/.test(url.pathname),
        route=>route.abort());
      page.on('pageerror',error=>row.errors.push(error.message));
      await page.goto(new URL('?device=cores3&mode=browser&autostart=0',site).href,{waitUntil:'domcontentloaded'});
      await page.waitForFunction(()=>document.querySelector('#deviceMount')?.dataset.deviceId==='cores3',null,{timeout});
      await page.evaluate(async base=>{
        const {ModelDeviceShell} = await import(new URL('platform/web/model-shell.js?v=20261026h',base));
        const create = ModelDeviceShell.create;
        ModelDeviceShell.create = async function (...args) {
          const shell = await create.apply(this,args);
          if (args[1].id==='stackchan') globalThis.stackchanShell=shell;
          return shell;
        };
      },site.href);
      await page.locator('#openDevicePicker').click({timeout});
      await page.locator('#deviceNav button[data-device-id=stackchan]').click({timeout});
      await page.waitForFunction(()=>globalThis.stackchanShell?.device.id==='stackchan',null,{timeout});
      assert.equal(await page.locator('#browserEngine').inputValue(),'esp32sim');
      const reference = page.locator('#referenceExample');
      if (!await reference.isVisible()) await page.locator('.advanced-options > summary').click();
      await reference.selectOption('uiflow',{timeout:15000});
      await page.locator('#startBtn').click({timeout});
      await page.locator('#runtimeStatus[data-status=running]').waitFor({timeout});
      await page.waitForFunction(()=>document.querySelector('#serialOutput').textContent.includes('M5_UIFLOW_WORKBENCH_READY'),
        null,{timeout});
      assert.equal(await page.locator('#firmwareRuntimeSha256').textContent(),firmwareSha256);
      row.workersBefore = await workers();
      assert.equal(row.workersBefore,1);
      await test(page,row);
      assert.deepEqual(row.errors,[]);
      row.result='PASS';
    } catch (error) {
      row.failure=error.message;
      row.outputTail=(await output(page).textContent({timeout:1000}).catch(()=>''))?.slice(-2400);
      row.workbench=await page.evaluate(()=>({
        status:document.querySelector('#runtimeStatus')?.dataset.status,
        engine:document.querySelector('#browserEngine')?.value,
        serialTail:document.querySelector('#serialOutput')?.textContent.slice(-2000),
      })).catch(()=>undefined);
    } finally {
      try {
        const stop = page.locator('#stopBtn');
        if (await stop.isEnabled()) {
          await stop.click();
          await page.locator('#runtimeStatus[data-status=stopped]').waitFor({timeout:15000});
        }
        for (let attempt=0; attempt<100 && await workers(); attempt++) await page.waitForTimeout(50);
        row.workersAfter = await workers();
        assert.equal(row.workersAfter,0,'StackChan Worker remained after Stop');
      } catch (error) {
        row.result='FAIL';
        row.failure ??= error.message;
      }
      await page.close();
      await writeFile(join(out,'report.json'),JSON.stringify(report,null,2)+'\n');
    }
    console.log(example,row.result,row.failure || '');
  }
} finally {
  await browser.close();
}
assert(report.cases.every(row=>row.result==='PASS'));
