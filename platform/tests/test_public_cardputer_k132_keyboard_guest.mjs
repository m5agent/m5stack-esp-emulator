// Full K132 GPIO matrix scan on the exact browser MicroPython workbench image.
import assert from 'node:assert/strict';
import {selectPublicDevice} from './public_device_picker.mjs';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {chromium} from 'playwright';
import {findPublicButtonPointerTarget} from './public_qemu_button_pointer.mjs';

const site=new URL(process.env.M5_BROWSER_SITE);
const out=process.env.M5_BROWSER_EVIDENCE || '.work/cardputer-k132-keyboard';
const engines=process.argv.slice(2);
if (!engines.length) engines.push('esp32sim','qemu-wasm');
assert(engines.every(engine=>['esp32sim','qemu-wasm'].includes(engine)));
const hash=data=>createHash('sha256').update(data).digest('hex');
const asset=async name=>{
  const response=await fetch(new URL(name,site));
  assert(response.ok,name);
  return Buffer.from(await response.arrayBuffer());
};
const workbench=JSON.parse(await asset('platform/web/uiflow-workbench-profiles.json')).profiles.find(row=>row.deviceId==='cardputer');
const source=`
import M5, time
from hardware import Keyboard
M5.begin()
assert M5.getBoard() == M5.BOARD.M5Cardputer
keyboard = Keyboard()
print('K132_MATRIX_READY', M5.getBoard())
seq = 0
last = ()
while True:
    keyboard.update_key_list()
    keys = tuple((point.y, point.x) for point in keyboard.key_list())
    if keys != last:
        seq += 1
        print('K132_MATRIX', seq, keys)
        last = keys
    time.sleep_ms(12)
`;
const report={kind:'browser-WASM virtual-device validation',
  manifestSha256:hash(await asset('public-site-manifest.json')),
  scriptSha256:hash(await readFile(new URL(import.meta.url))),cases:[]};
await mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:['--enable-webgl','--use-gl=angle','--use-angle=metal','--ignore-gpu-blocklist']});
report.browser=browser.version();
const cdp=await browser.newBrowserCDPSession();
const targets=async ()=>(await cdp.send('Target.getTargets')).targetInfos.filter(t=>t.type==='worker');
try {
  for(const engine of engines){
    const lane={engine,device:'cardputer',example:'full-keyboard',errors:[],keys:[]}; report.cases.push(lane);
    const runtimePath='platform/runtime/'+(engine==='esp32sim'?'esp32sim':'qemu')+'/';
    const manifest=JSON.parse(await asset(runtimePath+'runtime.json'));
    const wasm=manifest.wasm||manifest.assets.wasm;
    if (engine==='esp32sim') report.runtime=manifest;
    lane.wasmSha256=hash(await asset(runtimePath+wasm.path));
    assert.equal(lane.wasmSha256,wasm.sha256);
    const page=await browser.newPage({viewport:{width:1440,height:1100}});
    const inputCdp=await page.context().newCDPSession(page);
    page.on('pageerror',error=>lane.errors.push(error.message));
    const url=new URL(site);
    url.search=new URLSearchParams({device:'cores3',mode:'browser',autostart:'0'});
    if(engine==='qemu-wasm'||process.env.M5_BROWSER_USE_DEFAULT!=='1')url.searchParams.set('engine',engine);
    await page.goto(url.href);
    await page.waitForFunction(()=>document.querySelector('#deviceMount')?.dataset.deviceId==='cores3');
    await page.evaluate(async origin=>{
      const {ModelDeviceShell}=await import(new URL('platform/web/model-shell.js?v=20261026h',origin));
      const create=ModelDeviceShell.create;
      ModelDeviceShell.create=async function(...args){
        const shell=await create.apply(this,args);
        if(args[1].id==='cardputer')globalThis.keyboardShell=shell;
        return shell;
      };
    },site.href);
    try {
      await selectPublicDevice(page, 'cardputer');
      await page.waitForFunction(()=>globalThis.keyboardShell?.device.id==='cardputer');
      assert.equal(await page.locator('#browserEngine').inputValue(),engine);
      await page.locator('#referenceExample').selectOption('uiflow');
      await page.locator('#startBtn').click();
      await page.waitForFunction(()=>document.querySelector('#runtimeStatus').dataset.status==='running',null,{timeout:240000});
      lane.firmwareSha256=await page.locator('#firmwareRuntimeSha256').textContent();
      assert.equal(lane.firmwareSha256,workbench.firmwareSHA256);
      lane.workersBefore=(await targets()).length;
      assert(lane.workersBefore>0);
      await page.locator('#pythonSource').fill(source);
      await page.locator('#pythonRunBtn').click();
      await page.waitForFunction(() => document.querySelector('#pythonOutput').textContent.includes('K132_MATRIX_READY'),null,{timeout:30000});
      const canvas=page.locator('#deviceMount canvas').first();
      await canvas.focus();
      const waitLine=(seq,state)=>page.waitForFunction(([seq,state])=>
        document.querySelector('#pythonOutput').textContent.includes(`K132_MATRIX ${seq} ${state}`),[seq,state],{timeout:10000});
      let seq=0;
      const keys=await page.evaluate(async base=>{
        const module=await import(new URL('platform/web/vendor/m5stack-models/src/devices/cardputer/keyboard.js',base));
        return module.KEYS;
      },site.href);
      assert(keys.length===4&&keys.every(row=>row.length===14));
      assert.equal(new Set(keys.flat().map(([code])=>code)).size,56);

      for(const method of ['keyboard','pointer']){
        for(const [r,row] of keys.entries())for(const [c,[code]] of row.entries()){
          const key={method,row:r,col:c,code,holdMs:250}; lane.keys.push(key);
          if(method==='pointer'){
            const point=await page.evaluate(findPublicButtonPointerTarget,
              {origin:site.href,componentId:'key-'+code,shellGlobal:'keyboardShell'});
            key.raycast=point.observed_hit.component;
            await page.mouse.move(point.clientX,point.clientY);
          }
          const edge=async down=>{
            if(method==='pointer')return page.mouse[down?'down':'up']();
            if(code==='Fn')return inputCdp.send('Input.dispatchKeyEvent',{type:down?'keyDown':'keyUp',key:code,code});
            return page.keyboard[down?'down':'up'](code);
          };
          await edge(true);
          try { await page.waitForTimeout(250); } finally { await edge(false); }
          await waitLine(++seq,`((${r}, ${c}),)`);
          await waitLine(++seq,'()');
          key.pressed=true; key.released=true;
        }
      }
      await page.locator('#pythonInterruptBtn').click();
      await page.waitForFunction(() => document.querySelector('#pythonOutput').textContent.includes('KeyboardInterrupt'),null,{timeout:20000});
      assert.deepEqual(lane.errors,[]);
      lane.result='PASS';
    } catch(error){lane.result='FAIL';lane.failure=error.message;}
    finally {
      lane.serial=await page.locator('#pythonOutput').textContent();
      if(await page.locator('#stopBtn').isVisible())await page.locator('#stopBtn').click();
      for(let i=0;i<300&&(await targets()).length;i++)await page.waitForTimeout(50);
      lane.workersAfter=(await targets()).length;
      if(lane.workersAfter)lane.result='FAIL';
      await writeFile(join(out,'report.json'),JSON.stringify(report,null,2));
      console.log(engine,lane.result,lane.keys.filter(k=>k.released).length,lane.failure||'');
      await page.close();
    }
  }
} finally {await browser.close();}
assert(report.cases.every(lane=>lane.result==='PASS'));
