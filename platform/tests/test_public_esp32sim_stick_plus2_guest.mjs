// Run the exact stock and composed UIFlow2 images in the public workbench.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';

const site=new URL(process.env.M5_BROWSER_SITE);
const out=process.env.M5_BROWSER_EVIDENCE || '.work/public-esp32sim-stick-plus2';
const engines=process.argv.slice(2);
if(!engines.length)engines.push('esp32sim');
assert(engines.every(engine=>['esp32sim','qemu-wasm'].includes(engine)));
const device='stickc-plus2', timeout=150000;
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
async function asset(path){
  const response=await fetch(new URL(path,site),{signal:AbortSignal.timeout(timeout)});
  assert(response.ok,`HTTP ${response.status} for ${path}`);
  return Buffer.from(await response.arrayBuffer());
}
const registry=JSON.parse(await asset('platform/web/qemu-browser-profiles.json'));
const profile=registry.profiles.find(row=>row.deviceId===device);
const workbench=JSON.parse(await asset('platform/web/uiflow-workbench-profiles.json')).profiles.find(row=>row.deviceId===device);
const stock=await asset(profile.reference.url);
assert.equal(digest(stock),profile.reference.sha256);
const stockFlash=Buffer.alloc(profile.flashMb*1048576,0xff);
stock.copy(stockFlash);
const rtc=await readFile(new URL('../../tests/uiflow2/lib/rtc_probe.py',import.meta.url),'utf8');
const guest=`
import M5, time
from machine import I2C, Pin
M5.begin()
assert M5.getBoard() == M5.BOARD.M5StickCPlus2, M5.getBoard()
display = M5.Display
display.fillScreen(0x102030)
print("PLUS2_DISPLAY", display.width(), display.height())
accel = M5.Imu.getAccel()
gyro = M5.Imu.getGyro()
print("PLUS2_IMU", tuple(round(x, 3) for x in accel), tuple(round(x, 3) for x in gyro))
assert 0.8 < abs(accel[2]) < 1.2, accel
`+rtc+`
rtc = I2C(1, scl=Pin(22), sda=Pin(21), freq=100000)
print("PLUS2_RTC", check_pcf8563(rtc), tuple(rtc.readfrom_mem(0x51, 0x02, 7)))
assert M5.Speaker.begin()
M5.Speaker.setVolumePercentage(0.6)
M5.Speaker.tone(4000, 400)
print("PLUS2_BUZZER", M5.Speaker.isRunning())
time.sleep_ms(500)
print("PLUS2_READY")
before = [0, 0, 0]
while True:
    M5.update()
    state = [int(button.isPressed()) for button in (M5.BtnA, M5.BtnB, M5.BtnPWR)]
    for index in range(3):
        if state[index] != before[index]:
            print("PLUS2_BUTTON", index, state[index])
            color = 0x00ff00 if state[index] else 0xff0000
            display.fillRect(10 + index * 14, 10, 12, 12, color)
    before = state
    time.sleep_ms(20)
`;
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:['--enable-webgl','--use-gl=angle','--use-angle=metal','--ignore-gpu-blocklist']});
const cdp=await browser.newBrowserCDPSession();
const workers=async ()=>(await cdp.send('Target.getTargets')).targetInfos.filter(row=>row.type==='worker').length;
const report={kind:'browser-WASM virtual-device validation',browser:browser.version(),
  manifestSha256:digest(await asset('public-site-manifest.json')),
  scriptSha256:digest(await readFile(new URL(import.meta.url))),guestSha256:digest(guest),cases:[]};
await mkdir(out,{recursive:true});
try{
  for(const engine of engines){
    const runtimePath='platform/runtime/'+(engine==='esp32sim'?'esp32sim':'qemu');
    const runtime=JSON.parse(await asset(runtimePath+'/runtime.json'));
    if(engine==='esp32sim')report.runtime=runtime;
    const wasm=runtime.wasm||runtime.assets.wasm;
    assert.equal(digest(await asset(runtimePath+'/'+wasm.path)),wasm.sha256);
    for(const example of ['stock-v2.5.3','peripherals']){
      const row={engine,device,example,wasmSha256:wasm.sha256,errors:[]};
      report.cases.push(row);
      const page=await browser.newPage({viewport:{width:1380,height:1000}});
      page.on('pageerror',error=>row.errors.push(error.message));
      const url=new URL(site);
      url.search=new URLSearchParams({device,mode:'browser',autostart:'0'});
      if(engine!=='esp32sim'||process.env.M5_BROWSER_USE_DEFAULT!=='1')url.searchParams.set('engine',engine);
      const output=marker=>page.waitForFunction(marker=>
        document.querySelector('#pythonOutput').textContent.includes(marker),marker,{timeout:30000});
      await page.addInitScript(()=>{
        globalThis.stickProbe={pcm:{samples:0,nonzero:0}};
        window.Worker=class extends Worker {
          constructor(url,options){
            super(url,options);
            if(!String(url).includes('/vendor/esp32sim/'))return;
            this.addEventListener('message',({data})=>{
              if(!data.bin)return;
              const view=new DataView(data.bin);
              if(view.getUint8(0)!==2)return;
              stickProbe.pcm.rate=view.getUint32(1,true);
              for(let i=5;i+1<view.byteLength;i+=2){
                stickProbe.pcm.samples++;
                stickProbe.pcm.nonzero+=Number(view.getInt16(i,true)!==0);
              }
            });
          }
          postMessage(message,transfer){
            if(message.op==='create')stickProbe.create=message;
            return super.postMessage(message,transfer);
          }
        };
      });
      try{
        await page.goto(url.href);
        await page.waitForFunction(id=>document.querySelector('#deviceMount')?.dataset.deviceId===id,device);
        assert.equal(await page.locator('#browserEngine').inputValue(),engine);
        if(example==='peripherals'){
          await page.locator('#referenceExample').selectOption('uiflow');
        }else{
          await page.locator('input[name=firmwareSource][value=local]').evaluate(input=>input.click());
          await page.locator('#firmwareFile').setInputFiles({name:'stock.bin',mimeType:'application/octet-stream',buffer:stock});
        }
        await page.locator('#startBtn').click();
        await page.waitForFunction(()=>document.querySelector('#runtimeStatus').dataset.status==='running',null,{timeout});
        row.inputSha256=await page.locator('#firmwareInputSha256').textContent();
        row.firmwareSha256=await page.locator('#firmwareRuntimeSha256').textContent();
        assert.equal(row.firmwareSha256,example==='peripherals'?workbench.firmwareSHA256:digest(stockFlash));
        if(example==='stock-v2.5.3')assert.equal(row.inputSha256,profile.reference.sha256);
        row.workersBefore=await workers();
        assert(row.workersBefore>0);
        if(engine==='esp32sim'){
          row.create=await page.evaluate(()=>stickProbe.create);
          assert.equal(row.create.psram_mb,2);
          assert.equal(row.create.flash_mb,8);
        }
        if(example==='peripherals'){
          await page.locator('#pythonSource').fill(guest);
          await page.locator('#pythonRunBtn').click();
          await output('PLUS2_READY');
          await output('PLUS2_BUZZER True');
          if(engine==='esp32sim')await page.waitForFunction(()=>stickProbe.pcm.nonzero>100,null,{timeout:10000});
          row.pcm=await page.evaluate(()=>stickProbe.pcm);
          await page.locator('#deviceMount canvas').first().focus();
          row.buttons=[];
          for(const [index,key] of ['a','b','p'].entries()){
            await page.keyboard.down(key);
            try {await page.waitForTimeout(250);} finally {await page.keyboard.up(key);}
            for(const state of [1,0])await output(`PLUS2_BUTTON ${index} ${state}`);
            row.buttons.push({key,pressed:true,released:true});
          }
          await page.locator('#pythonInterruptBtn').click();
          await output('KeyboardInterrupt');
        }
        await page.waitForFunction(()=>{
          const canvas=document.querySelector('#rawFrameCanvas');
          return canvas.width===135&&canvas.height===240
            &&canvas.getContext('2d').getImageData(0,0,135,240).data.some((value,index)=>index%4!==3&&value!==0);
        },null,{timeout});
        row.frameSha256=digest(await page.locator('#rawFrameCanvas').evaluate(canvas=>canvas.toDataURL()));
        row.output=await page.locator('#pythonOutput').textContent();
        if(example==='peripherals'){
          assert.match(row.output,/PLUS2_IMU \(0\.0, 0\.0, 1\.0\) \(0\.0, 0\.0, 0\.0\)/);
          assert.match(row.output,/PLUS2_RTC \(2026, 10, 22, 6, 7, 8\) \(9, 7, 6, 34, 4, 16, 38\)/);
        }
        assert.equal(await page.locator('#errorBanner').textContent(),'');
        assert.deepEqual(row.errors,[]);
        row.result='PASS';
      }catch(error){row.result='FAIL';row.failure=error.message;}
      finally{
        row.output??=await page.locator('#pythonOutput').textContent().catch(()=>null);
        row.serial=(await page.locator('#serialOutput').textContent().catch(()=>'' )).slice(-3500);
        if(await page.locator('#stopBtn').isVisible())await page.locator('#stopBtn').click();
        for(let i=0;i<300&&await workers();i++)await page.waitForTimeout(50);
        row.workersAfter=await workers();
        if(row.workersAfter)row.result='FAIL';
        await writeFile(join(out,'report.json'),JSON.stringify(report,null,2));
        console.log(engine,example,row.result,row.failure||'');
        await page.close();
      }
    }
  }
}finally{await browser.close();}
assert(report.cases.every(row=>row.result==='PASS'));
