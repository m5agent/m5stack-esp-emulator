import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
const site = new URL(process.env.M5_BROWSER_SITE);
const out = process.env.M5_BROWSER_EVIDENCE || '.work/chain-browser';
const file = process.env.M5_CHAIN_CAPTAIN_FIRMWARE;
const sha = data => createHash('sha256').update(data).digest('hex');
async function asset(path) {
  const response = await fetch(new URL(path,site));
  assert(response.ok, `HTTP ${response.status} for ${path}`);
  return Buffer.from(await response.arrayBuffer());
}
const runtime = JSON.parse(await asset('platform/runtime/esp32sim/runtime.json'));
assert.equal(sha(await asset('platform/runtime/esp32sim/esp32sim.wasm')),runtime.wasm.sha256);
assert.equal(sha(await asset('platform/runtime/esp32sim/'+runtime.rom.path)),runtime.rom.sha256);
const report = {execution:'virtual-device validation',lane:'browser-wasm',runtime,
  manifestSha256:sha(await asset('public-site-manifest.json')),
  firmwareSha256:sha(await readFile(file)),frames:{}};
await mkdir(out,{recursive:true});
assert.equal(report.firmwareSha256,'fe8404adc64c12638eeec92be6fd545ec456a257bd784509b6c269ee6edc67b0');
const browser = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const cdp = await browser.newBrowserCDPSession();
const workers = async () => (await cdp.send('Target.getTargets')).targetInfos.filter(x=>x.type==='worker'&&x.url.includes('/vendor/esp32sim/'));
report.browser = browser.version();
const page = await browser.newPage({viewport:{width:1380,height:1000}});
report.errors = [];
page.on('pageerror',e=>report.errors.push(e.message));
await page.addInitScript(() => {
  window.guest = {serial:'',time:0,inputs:[]};
  window.Worker = class extends Worker {
    constructor(url,options) {
      super(url,options);
      this.addEventListener('message',({data})=>{
        if(data.log) guest.log = data.log;
        if(!data.text)return;
        const row = JSON.parse(data.text);
        if(row.t==='serial')guest.serial=(guest.serial+row.data).slice(-16000);
        if(row.t==='stat')guest.time=row.time;
      });
    }
    postMessage(m,t) {
      if(m.op==='text')guest.inputs.push(JSON.parse(m.data));
      return super.postMessage(m,t);
    }
  };
});
const canvas = page.locator('#rawFrameCanvas');
const capture = async name => {
  const url = await canvas.evaluate(c=>c.toDataURL());
  const bytes = Buffer.from(url.split(',')[1],'base64');
  report.frames[name] = {sha256:sha(bytes),dimensions:[bytes.readUInt32BE(16),bytes.readUInt32BE(20)]};
  assert.deepEqual(report.frames[name].dimensions,[240,240]);
  await writeFile(join(out,name+'.png'),bytes);
};
const waitTime = async (seconds=1) => {
  const start = await page.evaluate(()=>guest.time);
  await page.waitForFunction(t=>guest.time>=t,start+seconds,{timeout:90000});
};
const button = async key => {
  await page.locator('#deviceMount canvas').first().focus();
  await page.keyboard.down(key);
  try {await page.waitForTimeout(160);} finally {await page.keyboard.up(key);}
};
try {
  await page.goto(new URL('?device=chain-captain&mode=browser&autostart=0',site).href);
  await page.waitForFunction(()=>document.querySelector('#deviceMount')?.dataset.deviceId==='chain-captain');
  await page.evaluate(async moduleUrl => {
    const {PublicBrowserRuntime} = await import(moduleUrl);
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
  report.workerBefore = (await workers()).map(w=>w.targetId);
  assert.equal(report.workerBefore.length,1);
  await waitTime(5);
  await capture('boot');
  await button('a');
  await waitTime(4);
  await capture('enumeration');
  await button('c');
  await waitTime();
  await button('a');
  await waitTime(2);
  await capture('before');
  const panel = page.locator('#chainPanel');
  await panel.locator('[name=count]').fill('192');
  await panel.locator('[name=delta]').fill('192');
  await page.locator('#chainSend').click();
  await waitTime(2);
  await capture('after');
  assert.deepEqual(await page.evaluate(()=>guest.inputs.find(row=>row.t==='chain-input')),
    {t:'chain-input',accessory:'encoder',count:192,delta:192,button:0});
  assert.notEqual(report.frames.before.sha256,report.frames.after.sha256);
  assert.equal(await page.locator('#firmwareInputSha256').textContent(),report.firmwareSha256);
  report.runtimeFlashSha256 = await page.locator('#firmwareRuntimeSha256').textContent();
} finally {
  if (await page.locator('#stopBtn').isEnabled().catch(()=>false)) await page.locator('#stopBtn').click().catch(()=>{});
  const deadline=Date.now()+10000;
  while((await workers()).length && Date.now()<deadline) await page.waitForTimeout(100);
  report.workerAfter = (await workers()).map(w=>w.targetId);
  report.guest = await page.evaluate(()=>guest).catch(()=>null);
  await writeFile(join(out,'report.json'),JSON.stringify(report,null,2)+'\n');
  await browser.close();
}
assert.equal(report.workerAfter.length,0);
assert.match(report.guest.sessionId,/^[a-f0-9-]{36}$/);
assert.deepEqual(report.errors,[]);
