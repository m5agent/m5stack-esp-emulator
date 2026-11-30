// Exact composed UIFlow2 guest on each default esp32sim Paper workbench.
import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
import {getBrowserProfile} from '../web/public-browser-runtime.js';
import {PM1_BUTTON_OBSERVER_SETUP,PUBLIC_QEMU_BUTTON_CASES} from './public_qemu_button_cases.mjs';

const site = new URL(process.env.M5_BROWSER_SITE);
const out = process.env.M5_BROWSER_EVIDENCE || '.work/public-esp32sim-paper';
const timeout = 90000;
const buttonKeys = {
  papermono: {key1:'ArrowUp',key2:'ArrowDown'},
  papercolor: {key1:'a',key2:'b',key3:'c'},
};
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
async function asset(path) {
  const response = await fetch(new URL(path,site),{signal:AbortSignal.timeout(timeout)});
  assert(response.ok,`HTTP ${response.status} for ${path}`);
  return Buffer.from(await response.arrayBuffer());
}
const manifestSha256 = digest(await asset('public-site-manifest.json'));
const runtime = JSON.parse(await asset('platform/runtime/esp32sim/runtime.json'));
assert.equal(digest(await asset(`platform/runtime/esp32sim/${runtime.wasm.path}`)),runtime.wasm.sha256);
const registry = JSON.parse(await asset('platform/web/uiflow-workbench-profiles.json'));
const rtcProbe = await readFile(new URL('../../tests/uiflow2/lib/rtc_probe.py',import.meta.url),'utf8');
const observer = await readFile(new URL('../../tests/browser-qemu/uiflow_workbench/button_observer.py',import.meta.url),'utf8');
const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:['--enable-webgl','--use-gl=angle','--use-angle=metal','--ignore-gpu-blocklist']});
const cdp = await browser.newBrowserCDPSession();
const workers = async () => (await cdp.send('Target.getTargets')).targetInfos
  .filter(target=>target.type==='worker' && target.url.includes('/vendor/esp32sim/')).length;
const report = {kind:'browser virtual-device validation',browser:browser.version(),manifestSha256,runtime,
  scriptSha256:digest(await readFile(new URL(import.meta.url))),cases:[]};
await mkdir(out,{recursive:true});

const run=page=>page.locator('#pythonRunBtn');
const output=page=>page.locator('#pythonOutput');
const waitText=(page,marker,ms=timeout)=>page.waitForFunction(value=>
  document.querySelector('#pythonOutput').textContent.includes(value),marker,{timeout:ms});
async function runText(page,source,marker) {
  await page.locator('#pythonSource').fill(source);
  await run(page).click({timeout});
  await waitText(page,marker);
  await page.waitForFunction(()=>!document.querySelector('#pythonRunBtn').disabled,null,{timeout});
  return (await output(page).textContent()).trim();
}
async function interrupt(page) {
  await page.locator('#pythonInterruptBtn').click({timeout:10000});
  await waitText(page,'KeyboardInterrupt',15000);
}
async function editor(page) {
  for (const [source,marker] of [
    ['print("PAPER_SUM", sum(range(10)))','PAPER_SUM 45'],
    ['text = '+JSON.stringify('纸'.repeat(1500))+'\nprint("PAPER_UTF8",len(text))','PAPER_UTF8 1500'],
    ['if True print(0)','SyntaxError'],
    ['raise ValueError("PAPER_EXPECTED")','PAPER_EXPECTED'],
  ]) await runText(page,source,marker);
  await page.locator('#pythonFile').setInputFiles({name:'paper_probe.py',mimeType:'text/x-python',
    buffer:Buffer.from('print("PAPER_IMPORTED")\n')});
  await run(page).click({timeout});
  await waitText(page,'PAPER_IMPORTED');
  await page.locator('#pythonSource').fill('import time\nprint("PAPER_LOOP")\nwhile True:\n    time.sleep_ms(25)');
  await run(page).click({timeout});
  await waitText(page,'PAPER_LOOP');
  await interrupt(page);
  const rerun = await runText(page,'print("PAPER_RERUN")','PAPER_RERUN');
  return {rerun,interrupted:true};
}
async function refresh(page,device,display) {
  const checks=[];
  const white = [0xFFFFFF,[255,255,255]], black = [0x000000,[0,0,0]];
  const last = device==='papercolor' ? [0xFF0000,[191,0,0]] : white;
  for (const [index,[color,expected]] of [white,black,last].entries()) {
    const text=await runText(page,`import M5\nd=M5.Display\nd.setRotation(0)\nd.fillScreen(${color})\nprint("PAPER_FRAME", d.isEPD(), d.width(), d.height())`,'PAPER_FRAME True ');
    const still=await page.waitForFunction(({height,width,expected})=>{
      const canvas=document.querySelector('#rawFrameCanvas');
      if (canvas.width!==width||canvas.height!==height) return false;
      const context=canvas.getContext('2d');
      const samples=[[10,10],[width>>1,height>>1],[width-10,height-10]].map(
        ([x,y])=>Array.from(context.getImageData(x,y,1,1).data.slice(0,3)));
      if (samples.every(rgb=>rgb.every((value,axis)=>Math.abs(value-expected[axis])<=8))) {
        return {samples,url:canvas.toDataURL()};
      }
      return false;
    },{...display,expected},{timeout:40000}).catch(async cause=>{
      const actual=await page.locator('#rawFrameCanvas').evaluate(canvas=>{
        const {width,height}=canvas;
        return {width,height,center:Array.from(canvas.getContext('2d').getImageData(width>>1,height>>1,1,1).data)};
      });
      throw new Error(`Refresh ${index} target ${expected.join(',')} observed ${JSON.stringify(actual)}: ${cause.message.split('\n')[0]}`);
    });
    const frame=await still.jsonValue();
    const png=Buffer.from(frame.url.split(',')[1],'base64');
    await writeFile(join(out,`${device}-refresh-${index}.png`),png);
    checks.push({color,samples:frame.samples,sha256:digest(png),guest:text});
  }
  assert.notEqual(checks[0].sha256,checks[1].sha256);
  return checks;
}
async function guestRow(page,nonce,after,fields,ms=12000) {
  const row=await page.waitForFunction(({nonce,after,fields})=>{
    const prefix='M5_BUTTON_OBSERVER ';
    for (const line of document.querySelector('#pythonOutput').textContent.split('\n')) {
      if (!line.startsWith(prefix)) continue;
      try {
        const row=JSON.parse(line.slice(prefix.length));
        if(row.nonce===nonce&&row.seq>after&&Object.entries(fields).every(([name,value])=>
          row[name]===value)) return row;
      } catch {}
    }
    return false;
  },{nonce,after,fields},{timeout:ms});
  return row.jsonValue();
}
async function inputs(page,device,display) {
  const specs = PUBLIC_QEMU_BUTTON_CASES[device];
  const nonce = randomUUID();
  const bindings = JSON.stringify(specs.map(item=>[item.id,item.owner]));
  const setup = PM1_BUTTON_OBSERVER_SETUP[device];
  await page.locator('#pythonSource').fill(`RUN_NONCE="${nonce}"
BUTTON_SPECS=${bindings}
BUTTON_PM1_SETUP=${setup ? JSON.stringify(setup) : 'None'}
${observer}`);
  await run(page).click({timeout});
  const inputs = [];
  try {
    let previous = await guestRow(page,nonce,0,{kind:'ready'},45000);
    for (const spec of specs) {
      if (spec.mode==='pmic-event') {
        // The pre-input heartbeat establishes the idle guest PM1 path.
        const idle = await guestRow(page,nonce,previous.seq,{kind:'heartbeat'});
        assert.equal(idle.states.power,false);
        await page.locator('#deviceMount canvas').first().focus();
        await page.keyboard.press('p');
        const press = await guestRow(page,nonce,idle.seq,{kind:'event',button:spec.id});
        assert(['wasPressed','wasClicked','wasHold'].includes(press.method));
        previous = await guestRow(page,nonce,press.seq,{kind:'heartbeat'});
        assert.equal(previous.states.power,false);
        inputs.push({id:spec.id,press,release:previous});
        continue;
      }
      const expected = {kind:'state',button:spec.id};
      const touch = spec.mode === 'touch-edges';
      const key = buttonKeys[device]?.[spec.id] || spec.id;
      if (touch) {
        const raw = page.locator('#rawFrameCanvas');
        if (!await raw.isVisible()) await page.locator('#nativeScreenBtn').click();
        await raw.scrollIntoViewIfNeeded();
        const bounds = await raw.boundingBox();
        const {x,y} = spec.point;
        await page.mouse.move(bounds.x+(x+.5)*bounds.width/display.width,bounds.y+(y+.5)*bounds.height/display.height);
        await page.mouse.down();
      } else {
        await page.locator('#deviceMount canvas').first().focus();
        await page.keyboard.down(key);
      }
      let press;
      try {
        press = await guestRow(page,nonce,previous.seq,{...expected,pressed:true});
        if (touch) {
          const {x,y}=spec.point;
          assert(Math.abs(press.x-x)<=2 && Math.abs(press.y-y)<=2,'guest touch point mismatch');
        }
      } finally {
        if (touch) await page.mouse.up();
        else await page.keyboard.up(key);
      }
      previous = await guestRow(page,nonce,press.seq,{...expected,pressed:false});
      inputs.push({id:spec.id,press,release:previous});
    }
  } finally {
    await interrupt(page);
  }
  return {inputs,observerSha256:digest(observer)};
}

const clocks = {
  papers3:{pins:[42,41],probe:'check_pcf8563',readback:'PAPER_RTC (2026, 10, 22, 6, 7, 8)'},
  papermono:{pins:[48,47],probe:'check_rx8130',readback:'PAPER_RTC (2026, 10, 22, 7, 8, 9)'},
  papercolor:{pins:[2,3],probe:'check_rx8130',readback:'PAPER_RTC (2026, 10, 22, 7, 8, 9)'},
};
async function rtc(page,{pins:[scl,sda],probe,readback}) {
  const text = await runText(page,`from machine import I2C, Pin
${rtcProbe}
i2c=I2C(1,scl=Pin(${scl}),sda=Pin(${sda}),freq=100000)
print("PAPER_RTC", ${probe}(i2c))`,'PAPER_RTC');
  assert.equal(text,readback);
  return {rtcOutput:text,observerSha256:digest(rtcProbe)};
}

async function board(device) {
  const profile = getBrowserProfile(device,runtime.profiles);
  assert(profile && !profile.preferQemu,`Invalid default for ${device}`);
  const {firmwareSHA256} = registry.profiles.find(row=>row.deviceId===device);
  const tests = [
    ['uiflow-editor',async page=>({...await editor(page),refresh:await refresh(page,device,profile.display)})],
    ['uiflow-buttons',page=>inputs(page,device,profile.display)],
  ];
  if (clocks[device]) tests.push(['rtc',page=>rtc(page,clocks[device])]);
  const rows = tests.map(([example])=>({device,example,firmwareSha256:firmwareSHA256,result:'FAIL'}));
  report.cases.push(...rows);
  const page = await browser.newPage({viewport:{width:1350,height:1000}});
  const errors = [];
  page.on('pageerror',error=>errors.push(error.message));
  let workersBefore;
  try {
    await page.route(url=>[8787,8830,18853].includes(Number(url.port))||/\/api\/v1(?:\/|$)/.test(url.pathname),route=>route.abort());
    const launch = new URL(site);
    launch.search = new URLSearchParams({device,mode:'browser',sha256:firmwareSHA256});
    await page.goto(launch.href,{waitUntil:'domcontentloaded'});
    await page.locator('#runtimeStatus[data-status=running]').waitFor({timeout});
    await page.waitForFunction(()=>document.querySelector('#serialOutput').textContent.includes('M5_UIFLOW_WORKBENCH_READY'),null,{timeout});
    assert.equal(await page.locator('#browserEngine').inputValue(),'esp32sim');
    assert.equal(await page.locator('#firmwareRuntimeSha256').textContent(),firmwareSHA256);
    workersBefore = await workers();
    assert.equal(workersBefore,1);
    for (const [index,[,operation]] of tests.entries()) {
      const row = rows[index];
      try {
        Object.assign(row,await operation(page),{result:'PASS'});
      } catch (error) {
        row.failure = error.message;
        row.output = (await output(page).textContent({timeout:1000}).catch(()=>''))?.slice(-800);
      }
    }
    assert.deepEqual(errors,[]);
  } catch (error) {
    for (const row of rows) Object.assign(row,{result:'FAIL',failure:row.failure||error.message});
  } finally {
    if (await page.locator('#stopBtn').isEnabled().catch(()=>false)) {
      await page.locator('#stopBtn').click().catch(()=>{});
      await page.locator('#runtimeStatus[data-status=stopped]').waitFor({timeout:15000}).catch(()=>{});
    }
    for (let attempt=0;attempt<100 && await workers();attempt++) await page.waitForTimeout(50);
    const workersAfter = await workers();
    for (const row of rows) {
      Object.assign(row,{workersBefore,workersAfter});
      if (workersAfter) Object.assign(row,{result:'FAIL',failure:row.failure||'Worker survived Stop'});
    }
    await page.close();
    await writeFile(join(out,'report.json'),JSON.stringify(report,null,2)+'\n');
  }
}

try {
  for (const device of ['paperdiy','papers3','papermono','papercolor']) await board(device);
} finally { await browser.close(); }
for (const {device,example,result,failure} of report.cases) console.log(device,example,result,failure||'');
if (report.cases.some(row=>row.result!=='PASS')) process.exitCode=1;
