import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
const site = new URL(process.env.M5_BROWSER_SITE);
const out = process.env.M5_BROWSER_EVIDENCE || '.work/corep4x-browser-evidence';
const file = process.env.M5_COREP4X_FIRMWARE;
const kind = process.env.M5_COREP4X_CASE;
const lifecycle = process.env.M5_COREP4X_TOUCH_LIFECYCLE === '1';
const sha = data => createHash('sha256').update(data).digest('hex');
async function asset(path) {
  const response = await fetch(new URL(path,site));
  assert(response.ok, `HTTP ${response.status} for ${path}`);
  return Buffer.from(await response.arrayBuffer());
}
const runtime = JSON.parse(await asset('platform/runtime/esp32sim/runtime.json'));
assert.equal(sha(await asset('platform/runtime/esp32sim/esp32sim.wasm')),runtime.wasm.sha256);
const eco5 = runtime.extra_roms['esp32p4-rev3'];
assert.equal(sha(await asset('platform/runtime/esp32sim/'+eco5.path)),eco5.sha256);
const frontend = {};
for (const path of ['platform/web/public.js','platform/web/public.css','platform/web/public-browser-runtime.js',
  'platform/web/vendor/esp32sim/worker.js']) frontend[path] = sha(await asset(path));
const report = {frontend, execution:'virtual-device validation',lane:'browser-wasm',runtime,
  manifestSha256:sha(await asset('public-site-manifest.json')),
  firmwareSha256:sha(await readFile(file)),frames:{}};
await mkdir(out,{recursive:true});
const cases = JSON.parse(await readFile(new URL('../../tests/firmware/corep4x/cases.json',import.meta.url)));
const fixture = cases.find(row=>row.case===kind);
assert(fixture, `Unsupported Core P4X case: ${kind}`);
assert.equal(report.firmwareSha256,fixture.sha256);
const args = ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'];
// The synthetic CDP path reconciles the active pointer set on touchMove.
if (kind === 'multi-touch') args.push('--enable-features=SyntheticPointerActions');
if (lifecycle) args.push('--disable-webgl');
const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,args});
const cdp = await browser.newBrowserCDPSession();
const workers = async () => (await cdp.send('Target.getTargets')).targetInfos.filter(x=>x.type==='worker'&&x.url.includes('/vendor/esp32sim/'));
report.browser = browser.version();
const page = await browser.newPage({viewport:{width:1380,height:1000}});
report.errors = [];
page.on('pageerror',e=>report.errors.push(e.message));
await page.addInitScript(() => {
  window.guest = {serial:'',time:0,inputs:[],pointer:[],queued:{},lifecycle:[]};
  for (const type of ['pointerdown','pointermove','pointerup']) {
    window.addEventListener(type,event=>guest.pointer.push({type, target:event.target.id, buttons:event.buttons, id:event.pointerId}),true);
  }
  window.Worker = class extends Worker {
    constructor(url,options) {
      super(url,options);
      this.addEventListener('message',({data})=>{
        if(data.inputQueued !== undefined) {
          guest.queued[data.inputQueued] = data.time;
          guest.lifecycle.push({ack:data.inputQueued});
        }
        if(data.log) guest.log = data.log;
        if(!data.text)return;
        const row = JSON.parse(data.text);
        if(row.t==='serial')guest.serial=(guest.serial+row.data).slice(-16000);
        if(row.t==='stat')guest.time=row.time;
      });
    }
    terminate() {
      guest.lifecycle.push({terminate:true});
      return super.terminate();
    }
    postMessage(m,t) {
      if(m.op==='text')guest.inputs.push({...JSON.parse(m.data), wallMs:performance.now(),inputId:m.inputId});
      return super.postMessage(m,t);
    }
  };
});
const canvas = page.locator('#rawFrameCanvas');
const capture = async name => {
  const url = await canvas.evaluate(c=>c.toDataURL());
  const bytes = Buffer.from(url.split(',')[1],'base64');
  report.frames[name] = {sha256:sha(bytes),dimensions:[bytes.readUInt32BE(16),bytes.readUInt32BE(20)],
    pixels:await canvas.evaluate(c=>[[10,50],[300,105],...Array.from({length:6},(_,i)=>[60+66*i,438])]
      .map(([x,y])=>Array.from(c.getContext('2d').getImageData(x,y,1,1).data.slice(0,3))))};
  assert.deepEqual(report.frames[name].dimensions,[480,480]);
  await writeFile(join(out,name+'.png'),bytes);
};
const waitTime = async (seconds=1) => {
  const start = await page.evaluate(()=>guest.time);
  await page.waitForFunction(t=>guest.time>=t,start+seconds,{timeout:90000});
};
try {
  await page.goto(new URL('?device=corep4x&mode=browser&autostart=0',site).href);
  await page.waitForFunction(()=>document.querySelector('#deviceMount')?.dataset.deviceId==='corep4x');
  await page.evaluate(async runtimeUrl=>{
    const {PublicBrowserRuntime} = await import(runtimeUrl);
    const state = PublicBrowserRuntime.prototype.state;
    PublicBrowserRuntime.prototype.state = function(status) {
      guest.sessionId = this.sessionId;
      return state.call(this,status);
    };
  },new URL('platform/web/public-browser-runtime.js',site).href);
  await page.locator('[name=firmwareSource][value=local]').evaluate(el=>el.click());
  await page.locator('#firmwareFile').setInputFiles(file);
  await page.locator('#startBtn').click({timeout:30000});
  await page.waitForFunction(()=>document.querySelector('#runtimeStatus').dataset.status==='running');
  assert.equal((await workers()).length,1);
  await waitTime(kind === 'user-demo' ? 12 : 4);
  await capture('before');
  if (kind === 'multi-touch' && lifecycle) {
    const input = await page.context().newCDPSession(page);
    await input.send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:5});
    const fallback = page.locator('#deviceMount [data-renderer-fallback] canvas');
    // Expose the fallback canvas while the raw frame is the selected display.
    await page.locator('#deviceMount').evaluate(el=>{ el.style.display = 'grid'; });
    await fallback.scrollIntoViewIfNeeded();
    const rect = await fallback.boundingBox();
    const points = [0,1].map(id=>({id,x:Math.round(rect.x+rect.width*(id+1)/3),
      y:Math.round(rect.y+rect.height/2)}));
    await canvas.evaluate(c=>{ guest.idleFrame = c.toDataURL(); });
    await input.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:points.slice(0,1)});
    await page.waitForFunction(()=>guest.serial.includes('Touch points: 1'));
    await input.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:points});
    await page.waitForFunction(()=>guest.serial.includes('Touch points: 2'));
    await page.waitForFunction(()=>document.querySelector('#rawFrameCanvas').toDataURL() !== guest.idleFrame);
    await capture('held');
    const oldSession = await page.evaluate(()=>guest.sessionId);
    await page.locator('#startBtn').evaluate(el=>el.click());
    await page.waitForFunction(old=>guest.sessionId!==old &&
      document.querySelector('#runtimeStatus').dataset.status==='running',oldSession);
    await input.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await waitTime(4);
    await capture('after');
    assert.equal(report.frames.after.sha256,report.frames.before.sha256);
    report.restart = await page.evaluate(()=>({events:guest.lifecycle,inputs:guest.inputs}));
    const terminate = report.restart.events.findIndex(e=>e.terminate);
    assert.ok(terminate >= 0);
    const releases = report.restart.inputs.filter(row=>row.t==='touch-contact' && row.down===0);
    assert.deepEqual(releases.map(row=>row.slot),[0,1]);
    for (const release of releases) assert.ok(report.restart.events.slice(0,terminate)
      .some(e=>e.ack===release.inputId), 'Release was not acknowledged before Worker termination');
  }
  if (kind === 'multi-touch' && !lifecycle) {
    const input = await page.context().newCDPSession(page);
    await input.send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:5});
    await canvas.scrollIntoViewIfNeeded();
    const rect = await canvas.boundingBox();
    const points = [0,1,2].map(id=>({id,x:Math.round(rect.x+rect.width*(id+1)/4),
      y:Math.round(rect.y+rect.height/2)}));
    const frameUrl = () => canvas.evaluate(element=>element.toDataURL());
    const idleFrame = await frameUrl();
    const waitForFrame = previous => page.waitForFunction(
      previous => document.querySelector('#rawFrameCanvas').toDataURL() !== previous,
      previous,{timeout:30000});
    let eventNumber = 0;
    const step = async (type, count) => {
      await input.send('Input.dispatchTouchEvent',{type,touchPoints:points.slice(0,count)});
      await page.waitForFunction(({count, eventNumber}) => {
        const values = [...guest.serial.matchAll(/Touch points: (\d+)/g)].map(row=>Number(row[1]));
        return values.length >= eventNumber && values[eventNumber - 1] === count;
      }, {count,eventNumber:++eventNumber},{timeout:30000});
    };
    await step('touchStart',1);
    await step('touchMove',2);
    await step('touchMove',3);
    await waitForFrame(idleFrame);
    await capture('held');
    const heldFrame = await frameUrl();
    await step('touchMove',2);
    await step('touchMove',1);
    await step('touchEnd',0);
    await waitForFrame(heldFrame);
    await capture('after');
    report.pointer = await page.evaluate(()=>guest.pointer);
    report.inputs = await page.evaluate(()=>guest.inputs.filter(row=>row.t==='touch-contact'));
    assert.equal(new Set(report.pointer.filter(row=>row.type==='pointerdown' &&
      row.target==='rawFrameCanvas').map(row=>row.id)).size,3);
    assert.deepEqual(report.inputs.filter(row=>row.down===0).map(row=>row.slot),[2,1,0]);
  }
  if (kind === 'touch' || kind === 'user-demo') {
    const cdpPage = await page.context().newCDPSession(page);
    await cdpPage.send('Emulation.setCPUThrottlingRate',{rate:2});
    report.cpuThrottle = 2;
    await canvas.evaluate(element=>element.scrollIntoView({block:'center',inline:'center'}));
    await canvas.scrollIntoViewIfNeeded({timeout:5000});
    const rect = await canvas.boundingBox();
    report.hit = await page.evaluate(({x,y})=>document.elementFromPoint(x,y)?.id,
      {x:rect.x+rect.width*390/480,y:rect.y+rect.height*245/480});
    assert.equal(report.hit,'rawFrameCanvas');
    if (kind === 'touch') {
      await page.mouse.click(rect.x+rect.width/2,rect.y+rect.height/2,{delay:120});
      await waitTime(1);
    }
    const x = n => rect.x+n*rect.width/480;
    const y = rect.y+245*rect.height/480;
    await page.mouse.move(x(390),y);
    await page.mouse.down();
    const start = performance.now();
    for (let i=1;i<=60;i++) {
      await new Promise(resolve=>setTimeout(resolve,Math.max(0,start+i*1000/60-performance.now())));
      await page.mouse.move(x(390-i*5),y);
    }
    await page.mouse.up();
    await cdpPage.send('Emulation.setCPUThrottlingRate',{rate:1});
    await waitTime(2);
    await capture('after');
    report.inputs = await page.evaluate(()=>guest.inputs.filter(row=>row.t==='touch-contact')
      .map(row=>({...row,guestTime:guest.queued[row.inputId]})));
    report.pointer = await page.evaluate(()=>guest.pointer);
  }
  if (kind === 'touch' || kind === 'user-demo') assert.ok(report.inputs.length > 2, 'No drag samples reached the Worker');
  if (kind === 'touch') {
    const shell = page.locator('#deviceMount');
    const modelCanvas = shell.locator('.three-device-stage canvas');
    const inputCount = await page.evaluate(() => guest.inputs.length);
    const clickCount = await page.evaluate(() => (guest.serial.match(/Touch clicked at/g) || []).length);
    await modelCanvas.click({delay:120});
    await page.waitForFunction(count => (guest.serial.match(/Touch clicked at/g) || []).length > count, clickCount);
    report.modelInputs = await page.evaluate(count => guest.inputs.slice(count), inputCount);
    assert.deepEqual(report.modelInputs.map(input => input.down), [1,0]);
    report.modelFrame = await page.waitForFunction(() => {
      const sequence = document.querySelector('#deviceMount').dataset.frameSequence;
      return sequence && sequence === document.querySelector('#rawFrameCanvas').dataset.frameSequence
        ? Number(sequence) : false;
    }).then(handle => handle.jsonValue());
    await shell.screenshot({path:join(out,'model-guest.png')});
  }
  report.sessionId = await page.evaluate(()=>guest.sessionId);
  report.serial = await page.evaluate(()=>guest.serial);
  report.iframeBeforeStop = await page.locator('iframe').count();
  await page.locator('#stopBtn').click();
  await page.waitForFunction(()=>document.querySelector('#runtimeStatus').dataset.status==='stopped');
  report.iframeAfterStop = await page.locator('iframe').count();
  for (let attempt=0; attempt<30 && (await workers()).length; attempt++)
    await new Promise(resolve=>setTimeout(resolve,100));
  report.workersAfterStop = (await workers()).length;
  assert.equal(report.workersAfterStop,0);
  assert.equal(report.iframeAfterStop,0);
  if (kind === 'display') {
    assert.match(report.serial,/board:31/);
    assert.deepEqual(report.frames.before.pixels.slice(2),[
      [255,0,0],[255,255,0],[0,255,0],[0,255,255],[0,0,255],[255,0,255],
    ]);
  } else if (kind === 'touch') {
    assert.match(report.serial,/Touch clicked at/);
    assert.notEqual(report.frames.before.sha256,report.frames.after.sha256);
  } else if (kind === 'multi-touch' && !lifecycle) {
    assert.deepEqual([...report.serial.matchAll(/Touch points: (\d+)/g)].map(match=>Number(match[1])),[1,2,3,2,1,0]);
  } else if (kind === 'rtc') {
    assert.match(report.serial,/RTC time set to 2026\/11\/04 12:34:56/);
    assert.doesNotMatch(report.serial,/RTC not found/);
  } else if (kind === 'battery') {
    assert.match(report.serial,/Battery: 3900 mV, level: 75%, state: Not charging/);
  } else if (kind === 'imu') {
    assert.match(report.serial,/IMU enabled: yes/);
    assert.match(report.serial,/A: 0\.000 0\.000 -1\.000 \| G: 0\.000 0\.000 0\.000/);
  } else if (kind === 'user-demo') {
    assert.match(report.serial,/Ethernet initialization failed: ESP_FAIL/);
    const expected = [[230,222,230],[98,93,98]];
    report.frames.after.pixels.slice(0,2).forEach((pixel,index)=>
      pixel.forEach((channel,i)=>assert.ok(Math.abs(channel-expected[index][i])<=1, 'Function screen marker differs')));
  }
} finally {
  if (report.workersAfterStop === undefined) {
    const trace = await page.evaluate(()=>({serial:guest.serial,pointer:guest.pointer,inputs:guest.inputs})).catch(()=>({}));
    Object.assign(report,trace);
    await page.screenshot({path:join(out,'diagnostic.png')}).catch(()=>{});
  }
  await browser.close();
  await writeFile(join(out,'report.json'),JSON.stringify(report,null,2));
}
