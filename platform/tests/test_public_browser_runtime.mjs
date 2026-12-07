import assert from 'node:assert/strict';
import {mock} from 'node:test';
import {PublicBrowserRuntime,getBrowserProfile,resolveBrowserFirmwareProfile,validateBrowserFirmware,decodeBrowserFrame,ESP32SIM_SOURCE_COMMIT,ESP32SIM_LEGACY_COMMIT} from '../web/public-browser-runtime.js';
import {createBrowserAudioPlayer} from '../web/public-browser-audio.js';
import {parseLaunchConfig} from '../web/public-config.js';
import {sha256Bytes} from '../web/sha256.js';

const romSha = 'c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd';
const manifest = {schema_version:1,source:{commit:ESP32SIM_LEGACY_COMMIT},profiles:['papers3','stopwatch'],build:{kind:'source-build'},wasm:{path:'esp32sim.wasm',sha256:'0'.repeat(64)},rom:{path:'esp32s3_rev0_rom.elf',sha256:romSha}};
function firmware(chip = 9, bootloader = 0) {
  const data = new Uint8Array(0x10100), view = new DataView(data.buffer);
  for (const at of [bootloader,0x10000]) { data[at]=0xe9; data[at+1]=1; view.setUint16(at+12,chip,true); view.setUint32(at+28,4,true); }
  data.fill(0xff,0x8020,0x9000);
  view.setUint16(0x8000,0x50aa,true); view.setUint32(0x8004,0x10000,true); view.setUint32(0x8008,0x1000,true);
  return data.buffer;
}
const profile = getBrowserProfile('m5papers3',manifest.profiles);
assert.equal(profile.board,'papers3');
assert.equal(getBrowserProfile('stopwatch').jit,false);
assert.equal(getBrowserProfile('cores3').board,'m5stack-cores3');
assert.equal(getBrowserProfile('cardputer-adv').flashMb,8);
assert.equal(getBrowserProfile('cardputer-adv').psramMb,0);
assert.equal(getBrowserProfile('papers3').board,'m5stack-papers3');
assert.equal(getBrowserProfile('stopwatch').board,'m5stack-stopwatch');
assert.equal(getBrowserProfile('stopwatch',manifest.profiles).board,'stopwatch');
assert.equal(getBrowserProfile('constructor'),null);
profile.display.width=1;
assert.equal(getBrowserProfile('papers3').display.width,540);
assert.equal(validateBrowserFirmware(firmware(),getBrowserProfile('papers3')),true);
assert.throws(()=>validateBrowserFirmware(new ArrayBuffer(10),getBrowserProfile('papers3')),{code:'merged_firmware_required'});
const mismatch = firmware(); new DataView(mismatch).setUint16(12,13,true);
assert.throws(()=>validateBrowserFirmware(mismatch,getBrowserProfile('papers3')),{code:'firmware_chip_mismatch'});
const larger = firmware(); new Uint8Array(larger)[3] = 0x40;
assert.throws(()=>validateBrowserFirmware(larger,getBrowserProfile('cardputer-adv')),{code:'flash_size_mismatch'});
const overlap = firmware();
new Uint8Array(overlap).copyWithin(0x8020,0x8000,0x8020);
assert.throws(()=>validateBrowserFirmware(overlap,getBrowserProfile('cores3')),{code:'invalid_partition'});
const corrupt = firmware(); new DataView(corrupt).setUint32(0x10000+28,0xfffffff,true);
assert.throws(()=>validateBrowserFirmware(corrupt,getBrowserProfile('papers3')),{code:'truncated_firmware'});
assert.equal(validateBrowserFirmware(firmware(0,0x1000),getBrowserProfile('stickc')),true);
const corep4x = getBrowserProfile('corep4x');
assert.equal(corep4x.board, 'm5stack-corep4x');
assert.equal(corep4x.romChip, 'esp32p4-rev3');
assert.deepEqual(corep4x.display, {width:480, height:480});
const factoryLayout = new Uint8Array(firmware(0x12, 0x2000));
factoryLayout.copyWithin(0x9000, 0x8000, 0x8040);
factoryLayout.fill(0, 0x8000, 0x8040);
assert.throws(()=>validateBrowserFirmware(factoryLayout,corep4x),{code:'merged_firmware_required'});
assert.equal(validateBrowserFirmware(factoryLayout, {
  ...corep4x, factoryFirmwareSha256:sha256Bytes(factoryLayout),
}),true);

const basic = getBrowserProfile('basic-v27');
const classicMerged = new Uint8Array(firmware(0,0x1000));
classicMerged[0x1003] = 0x20;
assert.equal(resolveBrowserFirmwareProfile(classicMerged,basic).flashMb,4);
assert.equal(basic.flashMb,16);
classicMerged[0x1003] = 0x30;
assert.throws(()=>resolveBrowserFirmwareProfile(classicMerged,basic),{code:'flash_size_mismatch'});

assert.equal(validateBrowserFirmware(firmware(13),getBrowserProfile('nanoc6')),true);
assert.throws(()=>validateBrowserFirmware(firmware(0),getBrowserProfile('stickc')),{code:'merged_firmware_required'});
assert.throws(()=>validateBrowserFirmware(firmware(9),getBrowserProfile('nanoc6')),{code:'firmware_chip_mismatch'});
assert.throws(()=>decodeBrowserFrame(new Uint8Array([1,1,0,1,0,0]).buffer,1),{code:'invalid_frame'});
assert.deepEqual(decodeBrowserFrame(new Uint8Array([1,1,0,1,0,0x34,0x12]).buffer,2).pixels,new Uint8Array([0x34,0x12]));

class WorkerFixture {
  constructor({boot=true,replyInit=true}={}) {this.calls=[];this.terminated=false;this.boot=boot;this.replyInit=replyInit;}
  emit(data) {this.onmessage?.({data});}
  postMessage(message) {
    this.calls.push(message);
    queueMicrotask(()=>{
      if(this.terminated)return;
      const result = message.op==='init' ? (this.replyInit ? {ready:true}:null)
        :message.op==='create'?{created:true}:message.op==='load'?{loaded:message.kind,ok:true}
        :message.op==='start'?{started:this.boot}:message.op==='stop'?{stopped:0}
        :message.op==='resume'?{resumed:true}:message.op==='text'?{inputQueued:message.inputId,time:9}
        :message.op==='bin'&&new Uint8Array(message.data)[0]===6?{text:'{"t":"mic-input","ok":true}'}:null;
      if(result)this.emit(result);
    });
  }
  terminate(){this.terminated=true;}
}
function options(overrides={}) {
  return {root:'https://example.test/repo/', availableProfiles:manifest.profiles, fetchImpl:async function(){assert.equal(this,undefined,'fetch must not receive the runtime as its native browser receiver');return new Response(JSON.stringify(manifest));},
    downloadImpl:async(url,{expectedSha256})=>({bytes:new ArrayBuffer(8),sha256:expectedSha256}),...overrides};
}
const worker = new WorkerFixture(), states=[],serial=[],frames=[];
const runtime = new PublicBrowserRuntime(options({workerFactory:url=>{assert.equal(url,'https://example.test/repo/platform/web/vendor/esp32sim/legacy/worker.js');return worker;},onState:state=>states.push(state.status),onSerial:data=>serial.push(data),onFrame:frame=>frames.push(frame)}));
await runtime.start({device:'papers3',firmware:firmware()});
assert.equal(runtime.observe().status,'running');
assert.deepEqual(worker.calls.slice(0,5).map(call=>call.op),['init','create','load','load','start']);
assert.equal(worker.calls[1].board,'papers3');
const pixels = new Uint8Array(5+540*960*2); pixels.set([1,28,2,192,3]);
worker.emit({bin:pixels.buffer,ack:true});
assert.equal(frames[0].source,'emulator');
assert.equal(frames[0].width,540);
assert.equal(worker.calls.at(-1).op,'frame-ack');
worker.emit({text:JSON.stringify({t:'serial',data:'real guest serial'})});
assert.deepEqual(serial,['real guest serial']);
worker.emit({text:JSON.stringify({t:'stat',time:8.25,insns:500})});
worker.emit({pace:{speed:0.5}});
assert.equal(runtime.observe().stats.time,8.25);
assert.equal(runtime.observe().stats.speed,0.5);
assert.equal(runtime.observe().persistentStorage,false);
assert.equal((await runtime.input({type:'touch',x:10,y:20,down:true})).delivery,'queued');
assert.equal(JSON.parse(worker.calls.at(-1).data).down,1);
await assert.rejects(runtime.input({type:'button',id:'power',down:true}),{code:'unsupported_control'});
const originalProfile = runtime.profile;
const indexed = {type:'touch-contact',slot:4,x:10,y:20,down:true};
await assert.rejects(runtime.input(indexed),{code:'unsupported_control'});
runtime.profile = corep4x;
await runtime.input(indexed);
assert.deepEqual(JSON.parse(worker.calls.at(-1).data),{t:'touch-contact',slot:4,x:10,y:20,down:1});
await assert.rejects(runtime.input({...indexed,slot:5}),{code:'invalid_input'});
runtime.profile = originalProfile;

await runtime.pause();
assert.equal(runtime.observe().status,'paused');
await assert.rejects(runtime.input({type:'touch',x:10,y:20,down:true}),{code:'not_running'});
await runtime.input({type:'touch',x:10,y:20,down:false});
await runtime.resume();
assert.equal(runtime.observe().status,'running');
runtime.stop();
assert.equal(worker.terminated,true);
assert.equal(runtime.pending.size,0);
assert.equal(runtime.observe().status,'stopped');

const badWorker = new WorkerFixture({boot:false});
const broken = new PublicBrowserRuntime(options({workerFactory:()=>badWorker}));
await assert.rejects(broken.start({device:'papers3',firmware:firmware()}),{code:'browser_boot_failed'});
assert.equal(badWorker.terminated,true);
assert.equal(broken.observe().status,'error');
const noInit = new WorkerFixture({replyInit:false}), cancel = new AbortController();
const pending = new PublicBrowserRuntime(options({workerFactory:()=>noInit}));
const run = pending.start({device:'papers3',firmware:firmware(),signal:cancel.signal});
await new Promise(resolve=>setImmediate(resolve)); cancel.abort();
await assert.rejects(run,{name:'AbortError'});
assert.equal(noInit.terminated,true);
assert.equal(pending.pending.size,0);
assert.equal(pending.observe().status,'stopped');
const missing = new PublicBrowserRuntime(options({fetchImpl:async()=>new Response('',{status:404})}));
await assert.rejects(missing.start({device:'stopwatch',firmware:firmware()}),{code:'browser_runtime_missing'});
assert.equal(missing.observe().status,'error');
const currentManifest = {...manifest,source:{commit:ESP32SIM_SOURCE_COMMIT},profiles:['m5stack-cores3','m5stack-cardputer-adv']};
const newLane = (worker) => options({availableProfiles:currentManifest.profiles,workerFactory:()=>worker,fetchImpl:async url=>{
  assert.match(url,/runtime\/esp32sim\/runtime.json$/);
  return new Response(JSON.stringify(currentManifest));
}});
const docsFirmware = firmware();
const docsSha = sha256Bytes(docsFirmware);
const docsNetwork = {kind:'wifi-ntp',ssid:'Docs Example',psk:'***********'};
const docsFixture = {device:'cores3',firmwareSha256:docsSha,network:docsNetwork};
function docsRuntime(worker, fixtures, serve = true) {
  const normal = newLane(worker);
  return new PublicBrowserRuntime({...normal,fetchImpl:async (url, init) => {
    if (url.endsWith('/docs-network-fixtures.json')) {
      assert.equal(url,'https://example.test/repo/docs-network-fixtures.json');
      assert.equal(init.redirect,'error');
      return serve ? Response.json({version:1,fixtures}) : new Response('',{status:404});
    }
    return normal.fetchImpl(url);
  }});
}
const docsWorker = new WorkerFixture();
const docs = docsRuntime(docsWorker,[docsFixture]);
const beforeEpoch = Math.floor(Date.now()/1000);
await docs.start({device:'cores3',firmware:docsFirmware,docsNetworkKind:'wifi-ntp'});
const epoch = docs.receipt.networkEpochSeconds;
assert(epoch >= beforeEpoch && epoch <= Math.floor(Date.now()/1000));
assert.equal(docs.receipt.networkFixture,'wifi-ntp');
assert.deepEqual(docsWorker.calls.slice(-2),[
  {op:'wifi',spec:`ssid=Docs Example,psk=***********,epoch=${epoch}`},
  {op:'start',appDirect:false},
]);
docs.stop();

for (const {fixtures,kind='wifi-ntp',serve=true} of [
  {fixtures:[{...docsFixture,firmwareSha256:'0'.repeat(64)}]},
  {fixtures:[{...docsFixture,device:'cardputer-adv'}]},
  {fixtures:[docsFixture,docsFixture]},
  {fixtures:[{...docsFixture,network:{...docsNetwork,psk:'password,epoch=1'}}]},
  {fixtures:[docsFixture],kind:'arbitrary-network'},
  {fixtures:[docsFixture],serve:false},
]) {
  const worker = new WorkerFixture();
  const rejected = docsRuntime(worker,fixtures,serve);
  await assert.rejects(rejected.start({device:'cores3',firmware:docsFirmware,docsNetworkKind:kind}),
    {code:'browser_fixture_mismatch'});
  assert.equal(worker.calls.length,0);
}
const unlistedFirmware = docsFirmware.slice(0);
new Uint8Array(unlistedFirmware)[0x100ff] = 1;
const standalone = parseLaunchConfig(new URLSearchParams({
  device:'cores3', mode:'browser', engine:'esp32sim', firmware:'https://example.test/display.bin',
  sha256:sha256Bytes(unlistedFirmware), network:'wifi-ntp',
}), [{id:'cores3'}]);
const standaloneRejected = docsRuntime(null,[docsFixture]);
standaloneRejected.workerFactory = () => assert.fail('Unlisted standalone firmware must never create a Worker');
await assert.rejects(standaloneRejected.start({
  device:standalone.device.id, firmware:unlistedFirmware, docsNetworkKind:standalone.docsNetworkKind,
}), {code:'browser_fixture_mismatch'});
const noRequestWorker = new WorkerFixture();
const noRequest = docsRuntime(noRequestWorker,[docsFixture]);
await noRequest.start({device:'cores3',firmware:docsFirmware});
assert(!noRequestWorker.calls.some(call=>call.op==='wifi'));
noRequest.stop();

const c3Worker = new WorkerFixture(), pcm = [];
const c3 = new PublicBrowserRuntime({...newLane(c3Worker)});
const player = {push:packet=>pcm.push(packet),close:()=>pcm.push('closed')};
await c3.start({device:'cores3',firmware:firmware(),audio:{player}});
let powerKeyClock = 0;
const powerKeyNow = mock.method(performance,'now',() => powerKeyClock);
try {
  const button = (id,down) => c3.input({type:'button',id,down});
  const count = () => c3Worker.calls.filter(call=>call.op==='text').length;
  for (const [duration,expected] of [[80,200],[1250,1250],[2700,2700],[5000,3000]]) {
    const before = count();
    await button('p',true);
    await button('power',false);
    assert.equal(count(),before);
    powerKeyClock += 40;
    await button('p',true);
    powerKeyClock += duration - 40;
    await button('p',false);
    assert.deepEqual(JSON.parse(c3Worker.calls.at(-1).data),{t:'power-key',duration_ms:expected});
    await button('p',false);
    assert.equal(count(),before+1);
  }
} finally {
  powerKeyNow.mock.restore();
}
const audio = new Uint8Array([2,0x80,0xbb,0,0,0x12,0]).buffer;
c3Worker.emit({bin:audio});
assert.deepEqual(pcm,[audio]);
assert.equal(c3.receipt.normalization.runtimeBytes,16*1024*1024);
c3.stop();
assert.deepEqual(pcm,[audio,'closed']);

for (const [device,id] of [
  ['stackchan','power'],['sticks3','btnPWR'],['stopwatch','power'],['papermono','p'],['papercolor','power'],
]) {
  const profile = getBrowserProfile(device);
  assert.equal(profile.inputs.powerKey,true);
  const profiles = [profile.board];
  const fixture = new WorkerFixture();
  const simulator = new PublicBrowserRuntime(options({availableProfiles:profiles,workerFactory:()=>fixture,
    fetchImpl:async()=>new Response(JSON.stringify({...currentManifest,profiles}))}));
  await simulator.start({device,firmware:firmware()});
  const sent = fixture.calls.length;
  await simulator.input({type:'button',id,down:true});
  await simulator.input({type:'button',id,down:false});
  assert.deepEqual(fixture.calls.slice(sent).map(call=>JSON.parse(call.data)),[{t:'power-key'}]);
  if (device==='papercolor') {
    const wav = new Uint8Array(46);
    wav.set([82,73,70,70]);
    await assert.rejects(simulator.input({type:'mic-wav',bytes:new ArrayBuffer(43)}),{code:'invalid_input'});
    assert.deepEqual(await simulator.input({type:'mic-wav',bytes:wav.buffer}),{accepted:true,delivery:'i2s-source'});
    const packet = fixture.calls.at(-1);
    assert.equal(packet.op,'bin');
    assert.deepEqual(new Uint8Array(packet.data),new Uint8Array([6,...wav]));
  }
  simulator.stop();
}

const advWorker = new WorkerFixture(), adv = new PublicBrowserRuntime(newLane(advWorker));
await adv.start({device:'cardputer-adv',firmware:firmware()});
await assert.rejects(adv.input({type:'touch',x:1,y:1,down:true}),{code:'unsupported_control'});
const key = (id,down)=>adv.input({type:'button',id,down});
await Promise.all([key('up',true),key('compose',true),key('up',false),key('compose',false)]);
await key('delete',true); await key('delete',false);
await key('boot',true); await key('boot',false);
assert.deepEqual(advWorker.calls.filter(m=>m.op==='text').map(m=>JSON.parse(m.data)),[
  {t:'matrix-key',key:'fn',down:1},{t:'matrix-key',key:';',down:1},
  {t:'matrix-key',key:';',down:0},{t:'matrix-key',key:'fn',down:0},
  {t:'matrix-key',key:'fn',down:1},{t:'matrix-key',key:'backspace',down:1},
  {t:'matrix-key',key:'backspace',down:0},{t:'matrix-key',key:'fn',down:0},
  {t:'btn',pin:0,v:1},{t:'btn',pin:0,v:0},
]);
adv.stop();

const programmingFlash = new Uint8Array(16 * 1024 * 1024).fill(255);
programmingFlash.set(new Uint8Array(firmware()));
const uartWorker = new WorkerFixture();
const uart = new PublicBrowserRuntime({...newLane(uartWorker),workbenchProfiles:{profiles:[{
  deviceId:'cores3',firmwareSHA256:sha256Bytes(programmingFlash),readyMarker:'M5_UIFLOW_WORKBENCH_READY',
  files:{'boot.py':{path:'tests/browser-qemu/uiflow_workbench/boot_uart.py'}},
}]}});
await uart.start({device:'cores3',firmware:programmingFlash.buffer});
assert.equal(uart.status,'booting');
assert.throws(()=>uart.acquireUart(),{code:'uart_unavailable'});
const guestSerial = (src,data,hex) => uartWorker.emit({text:JSON.stringify({t:'serial',src,data,hex})});
guestSerial('usb','M5_UIFLOW_WORKBENCH_READY');
assert.equal(uart.status,'booting','the workbench requires readiness on its actual console');
guestSerial('uart0','M5_UIFLOW_');
guestSerial('uart0','WORKBENCH_READY');
assert.equal(uart.status,'running');
const owner = uart.acquireUart(), received = [];
assert.throws(()=>uart.acquireUart(),{code:'uart_busy'});
const unsubscribe = uart.subscribeUart(bytes=>received.push(...bytes));
guestSerial('usb','ignore');
guestSerial('uart0','\ufffd','c3');
guestSerial('uart0','\ufffd','a9');
assert.deepEqual(received,[0xc3,0xa9]);
unsubscribe();
await uart.writeUart(Uint8Array.of(0x03,0xc3,0xa9),owner);
assert.deepEqual(JSON.parse(uartWorker.calls.at(-1).data),{t:'bytes',src:'uart0',hex:'03c3a9'});
uart.stop();
await assert.rejects(uart.writeUart(Uint8Array.of(3),owner),{name:'AbortError'});

const c6Worker = new WorkerFixture(), led = [];
const c6Rom = {path:'esp32c6_rev0_rom.elf',sha256:'788e1d38724aeb8fd974fa10c4a7b089c02627d35342ce84b9e0b12b239f3551'};
const c6Manifest = {...currentManifest,profiles:['m5stack-nanoc6'],extra_roms:{esp32c6:c6Rom}};
const fetched = [];
const c6 = new PublicBrowserRuntime(options({
  availableProfiles:c6Manifest.profiles,workerFactory:()=>c6Worker,
  fetchImpl:async ()=>new Response(JSON.stringify(c6Manifest)),
  downloadImpl:async (url,{expectedSha256})=>{fetched.push(url);return {bytes:new ArrayBuffer(8),sha256:expectedSha256};},
  onLeds:commands=>led.push(commands),
}));
await c6.start({device:'nanoc6',firmware:firmware(13)});
assert.match(fetched.at(-1),/esp32c6_rev0_rom\.elf$/);
assert.equal(c6.receipt.romSha256,c6Rom.sha256);
await c6.input({type:'button',id:'button',down:true});
assert.deepEqual(JSON.parse(c6Worker.calls.at(-1).data),{t:'btn',pin:9,v:1});
c6Worker.emit({text:'{"t":"ring","leds":[[64,160,32],[0,0,255]]}'});
assert.deepEqual(led,[{type:'led',target:'rgb',color:0x40a020,brightness:1,on:true}]);
c6.stop();
const wrongRom = new PublicBrowserRuntime(options({
  availableProfiles:c6Manifest.profiles,
  fetchImpl:async ()=>new Response(JSON.stringify({...c6Manifest,extra_roms:{esp32c6:manifest.rom}})),
}));
await assert.rejects(wrongRom.start({device:'nanoc6',firmware:firmware(13)}),{code:'rom_mismatch'});
console.log('browser adapter image admission, worker lifecycle, native-frame, input and cancellation contracts passed');

// The guest can deliver a complete clip while the WebAudio clock catches up.
{
  const scheduled = [];
  const sampleRate = 48000;
  const packetSamples = 960;
  const priorAudioContext = globalThis.AudioContext;
  globalThis.AudioContext = class {
    currentTime = 0;
    state = 'running';
    resume() { return Promise.resolve(); }
    close() { return Promise.resolve(); }
    createBuffer(_channels, size, rate) {
      const samples = new Float32Array(size);
      return {duration:size / rate,getChannelData:()=>samples};
    }
    createBufferSource() {
      return {connect(){},stop(){},start(at){scheduled.push({at,buffer:this.buffer});}};
    }
  };
  try {
    const output = createBrowserAudioPlayer();
    const packet = new ArrayBuffer(5 + packetSamples * 2);
    const view = new DataView(packet);
    view.setUint8(0,2);
    view.setUint32(1,sampleRate,true);
    view.setInt16(5,16384,true);
    for (let index = 0; index < 128; index++) output.push(packet);
    assert.equal(scheduled.length,128);
    assert.ok(scheduled.every(({buffer})=>buffer.getChannelData(0)[0]===0.5));
    for (let index = 0; index < 50; index++) output.push(packet);
    const last = scheduled.at(-1);
    assert.ok(last.at + last.buffer.duration <= 3);
    output.close();
  } finally {
    if (priorAudioContext) globalThis.AudioContext = priorAudioContext;
    else delete globalThis.AudioContext;
  }
}

// Exercise the workbench's actual raw-canvas handlers.
{
  const {readFileSync} = await import('node:fs');
  const {runInNewContext} = await import('node:vm');
  const source = readFileSync(new URL('../web/public.js', import.meta.url), 'utf8');
  const handlers = new Map();
  const touches = [];
  const canvas = {
    width:480, height:480,
    addEventListener: (type, handler) => handlers.set(type, handler),
    getBoundingClientRect: () => ({left:0, top:0, width:480, height:480}),
    setPointerCapture() {},
    closest: () => null,
  };
  const controller = {
    status:'running', profile:{deviceId:'corep4x'},
    input: async event => touches.push(event.type === 'reset' ? 'reset' : [event.slot, event.x, event.down]),
  };
  const state = {run:{kind:'browser', controller}, holds:new Map()};
  const input = runInNewContext(
    source.slice(source.indexOf('const contacts = new Map();'), source.indexOf('async function deliverEncoderInput')) +
    source.slice(source.indexOf("for (const type of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'])"),
      source.indexOf("window.addEventListener('blur'")) + '\ndeliverInput;',
    {state, $:() => canvas, active:() => true, error:assert.fail, closeBrowserRadioPair() {},
      performance:{now:() => 0}, setTimeout, clearTimeout,
      PublicQemuRuntime:class {}},
  );
  const emit = (type, pointerId, clientX=pointerId) =>
    handlers.get(type)({pointerId, clientX, clientY:40, buttons:1});
  for (let id=1; id<=6; id++) emit('pointerdown', id);
  emit('pointermove', 6);
  emit('pointerup', 6);
  emit('pointermove', 2, 20);
  emit('pointermove', 2, 21);
  emit('pointercancel', 2);
  emit('lostpointercapture', 2);
  emit('pointerdown', 7);
  emit('lostpointercapture', 7);
  await input({type:'reset'});
  emit('pointermove', 1);
  emit('pointerup', 1);
  assert.deepEqual(touches, [
    [0,1,true], [1,2,true], [2,3,true], [3,4,true], [4,5,true],
    [1,21,true], [1,21,false], [1,7,true], [1,7,false],
    [0,1,false], [2,3,false], [3,4,false], [4,5,false], 'reset',
  ]);
  assert.equal(state.holds.size, 0);
  for (const id of ['cores3', 'core2', 'tab5']) {
    touches.length = 0;
    controller.profile.deviceId = id;
    emit('pointerdown', 4);
    emit('pointerup', 4);
    emit('lostpointercapture', 4);
    assert.deepEqual(touches, [[undefined,4,true], [undefined,4,false]]);
  }
}
