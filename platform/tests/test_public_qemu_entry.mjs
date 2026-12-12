// Actual public.js initialization/share/lane logic with mock DOM and execution
// boundaries. No browser, service, network request or guest is started.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import * as config from '../web/public-config.js';
import * as firmware from '../web/public-firmware.js';
import * as demoFirmware from '../web/public-demo-firmware.js';
import * as uiflowFirmware from '../web/public-uiflow-firmware.js';
import * as cloudStatus from '../web/uiflow-cloud-status.js';
import {PublicDeviceService, deviceIdentityCapability, isServiceUnavailable, serviceOwnerFingerprint} from '../web/public-service.js';
import * as recoveryStorage from '../web/public-run-recovery.js';
import {PublicSessionController} from '../web/public-session-controller.js';
import {PublicMicroPythonRunner} from '../web/public-micropython.js';
import {PublicBrowserRuntime, ESP32SIM_CAP_RADIO_MAX_BYTES, esp32simCapRadioBoard, validEsp32simCapRadioFrame} from '../web/public-browser-runtime.js';
import * as browserReference from '../web/public-browser-reference.js';
import * as qemuProfiles from '../web/public-qemu-profiles.js';
import * as qemuFrame from '../web/public-qemu-frame.js';
import * as qemuServo from '../web/public-qemu-servo.js';
import * as qemuPeerPair from '../web/public-qemu-peer-pair.js';
import * as qemuUnitExamples from '../web/public-qemu-unit-examples.js';
import * as fingerprint2 from '../web/public-fingerprint2-examples.js';
import * as miniScales from '../web/public-mini-scales.js';
import * as servos8 from '../web/public-8servos-examples.js';
import * as capGps from '../web/public-cap-gps-examples.js';
import * as dofExamples from '../web/public-dof-examples.js';
import * as moduleRadios from '../web/public-module-radio-examples.js';
import * as instruments from '../web/public-instrument-examples.js';
import * as uartUnits from '../web/public-uart-unit-examples.js';
import * as nbiotExamples from '../web/public-nbiot-examples.js';
import * as mqttUnitExamples from '../web/public-mqtt-unit-examples.js';
import * as espNow from '../web/public-espnow-example.js';
import * as gatewayH2 from '../web/public-gateway-h2-examples.js';
import * as rui3Module from '../web/public-rui3-module-example.js';
import * as portAUnitExamples from '../web/public-port-a-examples.js';
import * as usbModuleExamples from '../web/public-usb-module-examples.js';
import * as displayUnitExamples from '../web/public-display-unit-examples.js';
import * as driveModuleExamples from '../web/public-drive-module-examples.js';
import * as gpioExamples from '../web/public-gpio-unit-examples.js';
import * as portBUnitExamples from '../web/public-port-b-examples.js';
import * as serialSensorExamples from '../web/public-serial-sensor-examples.js';
import * as pwmUnitExamples from '../web/public-pwm-unit-examples.js';
import * as thermalExamples from '../web/public-thermal-example.js';
import * as cores3SensorExamples from '../web/public-cores3-sensor-examples.js';
import * as moduleLlm from '../web/public-module-llm-example.js';
import * as audioModule from '../web/public-audio-module.js';
import * as envExamples from '../web/public-env-examples.js';
import * as facesModule from '../web/public-faces-module.js';
import * as networkFixtures from '../web/public-network-fixtures.js';
import * as qrcodeModule from '../web/public-qrcode-module.js';
import * as modbusRtu from '../web/public-modbus-rtu.js';
import * as usbHidExamples from '../web/public-usb-hid-examples.js';
import {PublicQemuRuntime,QEMU_BROWSER_PROFILE} from '../web/public-qemu-runtime.js';
import {GNSS_EXAMPLE_ID,supportsQemuGnssWorkbench} from '../web/public-qemu-gnss-example.js';

const pageRoot='https://example.test/showcase/';
const fixtureSha='78961297e751ec9c743b4cdf89cc2c137e7e2c801dda3ead9df2ea45d59fbd3f';
const wallclockSha=demoFirmware.WALLCLOCK_DEMO_FIRMWARE.firmwareSHA256;
const drawingSha='565f1de9c87e8fe12f133e64ae6e3c6d32085c46e52269b864ea1cf4604f0927';
const html=await readFile(new URL('../web/index.html',import.meta.url),'utf8');
assert.match(html,/id="firmwareFile" data-testid="firmware-file"/);
const defaultExample=html.match(/id="referenceExample"[^>]*>\s*<option value="([^"]+)"/)[1];
const source=await readFile(new URL('../web/public.js',import.meta.url),'utf8');
const imports=[...source.matchAll(/^import \{([^}]+)\} from '([^']+)';$/gm)];
for(const module of ['./public-uiflow-firmware.js','./public-micropython.js','./public-unit-assembly.js','./public-service-program.js'])
  assert.ok(imports.some(match=>match[2]===module),'the workbench imports its programming and assembly adapters');
assert.deepEqual(imports.filter(match=>match[2]==='./public-qemu-servo.js')
  .flatMap(match=>match[1].split(',').map(name=>name.trim())),
['qemuServoVisualCommands','qemuServoDiagnostic']);
assert.ok(source.endsWith('void init().catch(error);\n'));
const body=source.replace(/^import \{[^}]+\} from '[^']+';\n/gm,'').replace(/void init\(\)\.catch\(error\);\n$/,'');
const required=imports.flatMap(match=>match[1].split(',').map(name=>name.trim()));
const registry=JSON.parse(await readFile(new URL('../web/qemu-browser-profiles.json',import.meta.url),'utf8'));
const workbenchRegistry=JSON.parse(await readFile(new URL('../web/uiflow-workbench-profiles.json',import.meta.url),'utf8'));
const catalog=JSON.parse(await readFile(new URL('../../devices/catalog.json',import.meta.url),'utf8'));
const legacyBrowserDevices=JSON.parse(await readFile(new URL('../web/browser-profiles.json',import.meta.url),'utf8')).devices;
// A candidate may precede native catalog admission; the real entry also merges
// these hosts from the pinned visual catalog. Keep that boundary in this mock.
const visualCandidates=registry.profiles.filter(profile=>!catalog.devices.some(device=>device.id===profile.deviceId))
  .map(profile=>({id:profile.deviceId,name:profile.deviceId,category:'controller',display:profile.display}));

async function entry({search='',pageUrl=pageRoot,siteServiceUrl='',isolationError,registryFailure=false,publicationEligible=true,wallclockExample=false,
  browserEnabled=true,runtimeEngine='qemu-wasm',qemuAvailable=false,legacyProfile=null,browserDevices=[],visualProducts=visualCandidates,
  deviceCatalog=catalog,qemuRegistry=registry,serviceRows=null,
  exampleSourceLoader,cc1101Examples,sx1262Examples,dualKmeterExample,peerFactory,browserRuntime,sessionController,download,
  isolation={isolated:true,reloading:false},embedded=false,pendingRecords=[],clockNow,
  recoveryLocksAvailable,claimRecovery,deviceService}={}){
  const elements=new Map(),events=[],clipboard=[],downloads=[],nativeStarts=[],windowListeners=new Map();
  let evidenceBlob;
  class TestURL extends URL {
    static createObjectURL(blob){evidenceBlob=blob;return 'blob:https://example.test/evidence';}
    static revokeObjectURL(){}
  }
  const makeElement=id=>({id,value:'',textContent:'',hidden:true,dataset:{},files:[],options:[],children:[],
    listeners:new Map(),addEventListener(type,callback){this.listeners.set(type,callback);},setAttribute(){},
    querySelector(selector){return this.options.find(option=>selector===`[value="${option.value}"]`)||null;},
    replaceChildren(...children){this.children=children;},
    append(...children){
      for(const child of children){
        if(child.parentElement) child.parentElement.children=child.parentElement.children.filter(item=>item!==child);
        child.parentElement=this;
        this.children.push(child);
      }
    },focus(){},scrollIntoView(){},
    click(){if(id==='a')downloads.push({href:this.href,filename:this.download,blob:evidenceBlob});},
    classList:{add(){},remove(){},toggle(){}}});
  const element=(id)=>{
    if(!elements.has(id))elements.set(id,makeElement(id));
    return elements.get(id);
  };
  element('referenceExample').value=defaultExample;
  element('referenceExample').options=[...html.matchAll(/<option value="([^"]+)"/g)]
    .map(([,value])=>({value,hidden:false,textContent:''}));
  const radios=new Map(['reference','url','local'].map(value=>[value,{value,checked:value==='reference'}]));
  const document={addEventListener(){},getElementById:element,querySelectorAll:()=>[],
    querySelector(selector){if(selector.includes(':checked'))return [...radios.values()].find(item=>item.checked);
      const match=selector.match(/\[value="([^"]+)"\]/);return match?radios.get(match[1]):null;},
    createElement:makeElement,createTextNode:text=>({textContent:text})};
  const fetchFixture=async url=>{
    if(url.endsWith('platform/units/catalog.json'))return new Response('{"units":[]}');
    if(url.endsWith('platform/units/host-ports.json'))return new Response('{"hosts":[]}');
    if(url.endsWith('platform/units/runtime-profiles.json'))return new Response('{"units":{}}');
    if(url.endsWith('uiflow-workbench-profiles.json'))return new Response(JSON.stringify(workbenchRegistry));
    if(url.endsWith('qemu-browser-profiles.json')){events.push('registry');return new Response(JSON.stringify(qemuRegistry),{status:registryFailure?503:200});}
    if(url.endsWith('devices/catalog.json'))return new Response(JSON.stringify(deviceCatalog));
    if(url.endsWith('device-thumbnails/manifest.json'))return new Response('{"images":{}}');
    if(url.endsWith('catalog/products.json'))return new Response(JSON.stringify({products:visualProducts}));
    if(url.endsWith('browser-profiles.json'))return new Response(JSON.stringify({devices:browserDevices}));
    if(url.endsWith('site-config.json'))return new Response(JSON.stringify({service_url:siteServiceUrl,browser_runtime_engine:runtimeEngine,browser_qemu_available:qemuAvailable,browser_board_execution:browserEnabled,browser_firmware_composer:true,browser_esp32sim_profiles:legacyProfile?[legacyProfile.board||legacyProfile.deviceId]:[],publication_eligible:publicationEligible,browser_wallclock_example:wallclockExample,browser_cc1101_examples:cc1101Examples,browser_sx1262_examples:sx1262Examples,browser_dual_kmeter_example:dualKmeterExample}));
    throw new Error('Unexpected fetch '+url);
  };
  const dependencies=Object.fromEntries(required.map(name=>[name,()=>{throw new Error(`Unexpected execution boundary ${name}`);} ]));
  Object.assign(dependencies,config,firmware,demoFirmware,uiflowFirmware,cloudStatus,qemuProfiles,qemuFrame,qemuServo,qemuPeerPair,qemuUnitExamples,qrcodeModule,facesModule,envExamples,moduleLlm,miniScales,servos8,capGps,rui3Module,espNow,gatewayH2,nbiotExamples,mqttUnitExamples,instruments,uartUnits,dofExamples,moduleRadios,gpioExamples,portAUnitExamples,usbModuleExamples,displayUnitExamples,driveModuleExamples,portBUnitExamples,serialSensorExamples,pwmUnitExamples,thermalExamples,cores3SensorExamples,fingerprint2,modbusRtu,networkFixtures,usbHidExamples,audioModule,browserReference,{
    siteRoot:()=>new URL(pageUrl),
    ensurePublicIsolation:async()=>{events.push('isolation');if(isolationError)throw isolationError;return isolation;},
    ...recoveryStorage,
    readPendingNativeCreates:()=>new Map(pendingRecords.map(row=>[recoveryStorage.pendingNativeKey(row),row])),
    PublicMicroPythonRunner,deviceIdentityCapability,isServiceUnavailable,serviceOwnerFingerprint,GNSS_EXAMPLE_ID,supportsQemuGnssWorkbench,
    PublicBrowserRuntime:browserRuntime || PublicBrowserRuntime,ESP32SIM_CAP_RADIO_MAX_BYTES,esp32simCapRadioBoard,validEsp32simCapRadioFrame,
    PublicSessionController:sessionController || class {
      constructor(options){this.options=options;this.frameReady=false;}
      async start(request){nativeStarts.push(request);this.current={session_id:'cloud-host-contract',device_id:request.deviceId,state:'running',uiflow_startup:request.uiflowStartup};this.options.onState({status:'running',session:this.current,frameReady:false});return this.current;}
      async stop(){return {state:'stopped'};}
    },
    createPublicUnitAssembly:async()=>({attachments:()=>[]}),
    loadUIFlowWorkbenchProfiles:options=>uiflowFirmware.loadUIFlowWorkbenchProfiles({...options,fetchImpl:fetchFixture}),
    getBrowserProfile:id=>legacyProfile?.deviceId===id?{board:id,legacy:runtimeEngine===null,...legacyProfile}:null,QEMU_BROWSER_PROFILE,PublicQemuRuntime,browserQemuHistory:()=>[],
    loadQemuBrowserProfiles:options=>qemuProfiles.loadQemuBrowserProfiles({...options,fetchImpl:fetchFixture}),
  });
  if(exampleSourceLoader)dependencies.loadVerifiedRuntimeAsset=exampleSourceLoader;
  if(peerFactory)dependencies.openQemuPeerPair=peerFactory;
  if(download)dependencies.downloadFirmware=download;
  if(recoveryLocksAvailable !== undefined)dependencies.nativeRecoveryLocksAvailable=()=>recoveryLocksAvailable;
  if(claimRecovery)dependencies.claimPendingNativeCreate=claimRecovery;
  if(deviceService)dependencies.PublicDeviceService=deviceService;
  const windowFixture={addEventListener(type,listener){windowListeners.set(type,listener);}};
  windowFixture.parent=embedded?{}:windowFixture;
  const context=vm.createContext({...dependencies,document,window:windowFixture,
    navigator:{clipboard:{writeText:async url=>clipboard.push(url)}},location:{href:new URL(search,pageUrl).href,search},
    URL:TestURL,URLSearchParams,Map,TextEncoder,TextDecoder,AbortController,DOMException,Blob,File,console,setTimeout,clearTimeout,BroadcastChannel,
    fetch:fetchFixture,events,serviceRows,Date:clockNow ? class extends Date {static now(){return clockNow();}} : Date,
  });
  vm.runInContext(body+`
    renderDevices=()=>events.push('render-devices');renderUnits=()=>events.push('render-units');
    selectDevice=async id=>{state.selected=state.devices.find(item=>item.id===id);state.shell={};events.push('select:'+id);};
    const connectServiceActual=connectService;
    if (!${Boolean(deviceService)}) connectService=async()=>{state.serviceDevices=serviceRows||[{device_id:state.selected.id,creatable:true}];updateReferenceDefault();events.push('connect-service');};
    const startRunActual=startRun;
    startRun=async()=>events.push('start:'+lane());
    globalThis.contract={state,browserProfile,lane,deviceRuntimeLabel,share,reference,status,applyBrowserFrame,applyBrowserPresentation,
      firmware,updateCapability,sourceChanged,updateBrowserBoot,updateFirmwareIdentity,updateReferenceDefault,startRunActual,stopRun,updateBrowserRadioPair,
      renderDetails,connectServiceActual};
    globalThis.initialization=init();
  `,context);
  await context.initialization;
  return {...context.contract,elements,events,clipboard,downloads,element,radios,nativeStarts,windowListeners};
}

for(const code of ['coi_unavailable','coi_insecure_context','coi_storage_unavailable']){
  const app=await entry({search:'?device=cores3&mode=service&service=https://service.example.test&autostart=0',isolationError:Object.assign(new Error(code),{code})});
  assert.match(app.state.browserUnavailableReason,new RegExp(code));assert.equal(app.browserProfile('cores3'),null);
  assert.equal(app.state.devices.length,catalog.devices.length+visualCandidates.length);assert.equal(app.state.selected.id,'cores3');
  assert.ok(app.events.includes('render-devices')&&app.events.includes('render-units'));
  assert.ok(app.events.includes('connect-service'));assert.equal(app.lane(),'service');
  app.element('runtimeMode').value='model';assert.equal(app.lane(),'model');
  app.element('runtimeMode').value='browser';assert.equal(app.lane(),null);
  app.updateCapability();
  assert.match(app.element('capabilityText').textContent,/仍可浏览模型或连接 HTTPS 仿真服务/);
}
// A docs iframe whose browser cannot isolate it links to the same project page.
const embeddedFailure=await entry({search:'?device=cardputer-adv&autostart=0',embedded:true,
  isolationError:Object.assign(new Error('coi_isolation_failed'),{code:'coi_isolation_failed'})});
assert.equal(embeddedFailure.browserProfile('cardputer-adv'),null);
embeddedFailure.element('runtimeMode').value='browser';embeddedFailure.updateCapability();
assert.match(embeddedFailure.element('capabilityText').textContent,/新标签页/);
assert.equal(embeddedFailure.element('openStandalone').hidden,false);
assert.equal(embeddedFailure.element('openStandalone').href,new URL('?device=cardputer-adv&autostart=0',pageRoot).href);
const topFailure=await entry({search:'?device=cardputer-adv&autostart=0',
  isolationError:Object.assign(new Error('coi_isolation_failed'),{code:'coi_isolation_failed'})});
topFailure.element('runtimeMode').value='browser';topFailure.updateCapability();
assert.equal(topFailure.element('openStandalone').hidden,true,'a top-level page has no other tab to offer');
const navigation=await entry({isolation:{isolated:false,reloading:true}});
assert.deepEqual(navigation.events,['registry','isolation'],'a first-load isolation navigation must not accept firmware or start execution');

{
  const serviceA='https://old-service.example.test', serviceB='https://new-service.example.test';
  const pending={url:serviceA,deviceId:'cores3',key:`workbench-v1:100:${'f'.repeat(32)}`};
  const options={siteServiceUrl:serviceA,pendingRecords:[pending],qemuAvailable:true,browserEnabled:true};
  const blocked=await entry({...options,search:'?device=cores3&mode=browser&autostart=0'});
  assert.equal(blocked.element('startBtn').disabled,false);
  assert.equal(blocked.element('runtimeStatus').dataset.status,'stop_pending');
  const other=await entry({...options,search:`?device=cores3&service=${encodeURIComponent(serviceB)}&mode=browser&autostart=0`});
  assert.equal(other.element('serviceUrl').value,serviceB);
  assert.equal(other.element('startBtn').disabled,false);
  assert.equal(other.state.pendingNative.get(serviceA).key,pending.key);
  assert.doesNotMatch(html,/id="discardNativeRecovery"/);
}

const mixedExport={runtimeEngine:'esp32sim',qemuAvailable:true,
  legacyProfile:{deviceId:'cores3',board:'m5stack-cores3',display:{width:320,height:240}}};
for (const [query, engine] of [
  ['device=cores3','esp32sim'],
  ['device=atom-matrix','qemu-wasm'],
  ['device=cores3&engine=qemu-wasm','qemu-wasm'],
  ['device=atom-matrix&engine=esp32sim','esp32sim'],
]) {
  const app=await entry({...mixedExport,search:`?${query}&mode=browser&autostart=0`});
  assert.equal(app.state.config.browser_runtime_engine,engine);
  assert.equal(app.events.includes('isolation'),engine==='qemu-wasm');
}

const localService=await entry({pageUrl:'http://127.0.0.1:8787/platform/web/',siteServiceUrl:'http://127.0.0.1:8787',search:'?device=cardputer-adv&autostart=0'});
assert.equal(localService.element('serviceUrl').value,'http://127.0.0.1:8787');
assert.ok(localService.events.includes('connect-service'),'a loopback page served by its own Device Service must connect the same origin automatically');
assert.equal(localService.lane(),'service','auto uses a connected device service even when browser QEMU is available');
localService.element('runtimeMode').value='browser';assert.equal(localService.lane(),'browser','an explicit browser choice is preserved');
localService.element('runtimeMode').value='auto';
localService.state.serviceDevices=[{device_id:'stackchan',creatable:true}];assert.equal(localService.lane(),'browser','another device cannot authorize native execution');
localService.state.serviceDevices=[{device_id:'cardputer-adv',creatable:false}];assert.equal(localService.lane(),'browser','an unavailable native backend does not win auto selection');
localService.state.serviceDevices=[{device_id:'cardputer-adv',creatable:true}];
localService.state.picker={attachments:()=>[{id:'service-unit'}]};assert.equal(localService.lane(),'service');
localService.element('runtimeMode').value='browser';assert.equal(localService.lane(),null,'Unit routing remains fail-closed in browser mode');
localService.state.picker=null;localService.element('runtimeMode').value='auto';
localService.state.browserUnavailableReason='Isolation unavailable';
assert.equal(localService.deviceRuntimeLabel(localService.state.selected),'服务可运行','connected devices must not keep the connect-service label');
const localBrowser=await entry({pageUrl:'http://127.0.0.1:8787/platform/web/',siteServiceUrl:'http://127.0.0.1:8787',search:'?device=cardputer-adv&mode=browser&autostart=0'});
assert.equal(localBrowser.element('serviceUrl').value,'http://127.0.0.1:8787');
assert.equal(localBrowser.events.includes('connect-service'),false,'an explicit browser-only link must not create a service connection');

const esp32simBoards=JSON.parse(await readFile(new URL('../web/esp32sim-browser-boards.json',import.meta.url),'utf8'));
const captainProfile=esp32simBoards.find(row=>row.deviceId==='chain-captain');
const captainStation={device_id:'chain-captain',creatable:true,program_modes:['uiflow-live'],
  native_network:{default_station:{profile:'esp32sim-sta',mode:'restricted',uiflow2_egress:'allowlist'}}};
const captain=await entry({search:'?device=chain-captain&autostart=0',
  siteServiceUrl:'https://service.example.test',serviceRows:[captainStation],
  runtimeEngine:'esp32sim',legacyProfile:captainProfile});
const captainFirmware=catalog.devices.find(row=>row.id==='chain-captain').uiflow2.firmware;
for(const referenceAvailable of [false,true]) {
  captain.state.serviceDevices=[{...captainStation,reference_available:referenceAvailable}];
  assert.equal(captain.lane(),'service','Auto uses the available native station for stock UIFlow2');
  assert.equal(captain.reference().sha256,captainProfile.referenceSha256,'Switching runtimes preserves the pinned download hash');
  assert.equal(captain.reference().url,captainFirmware.download_url);
  assert.equal(captain.reference().nativeWorkbench,undefined,'Stock UIFlow2 keeps its official startup even with a cached programming image');
  captain.updateCapability();
  assert.equal(captain.element('serviceNetworkOption').hidden,false);
}
captain.element('runtimeMode').value='browser';
assert.equal(captain.lane(),'browser');
captain.updateCapability();
assert.equal(captain.element('serviceNetworkOption').hidden,true);
assert.match(captain.element('capabilityText').textContent,/云端连接需要原生设备服务/);
captain.element('runtimeMode').value='auto';
for(const rows of [[],[{...captainStation,native_network:{}}],[{...captainStation,creatable:false}]]) {
  captain.state.serviceDevices=rows;
  assert.equal(captain.lane(),'browser','Auto still works without a ready native station');
}
{
  const serviceA='https://old-service.example.test', serviceB='https://new-service.example.test';
  const aliasA='https://alias-service.example.test', unknown='https://unknown-service.example.test';
  const instanceA='a'.repeat(32), instanceB='b'.repeat(32);
  const nominal=Date.now();
  const pending={...recoveryStorage.newPendingNativeCreate({url:serviceA},'chain-captain',
    {instanceId:instanceA,key:`workbench-v2:${'f'.repeat(32)}`}),leaseDeadline:nominal+600_000};
  let released=false, receiptInstance=instanceA;
  const recoveryUrls=[];
  class RecoveryService {
    constructor(url,{token}) {
      this.url=url;this.token=token;this.workbenchCreateRecovery=true;
      this.workbenchInstanceId=url===unknown ? null : url===serviceB ? instanceB : instanceA;
    }
    async devices() {return {devices:[captainStation]};}
    async request() {return {sessions:[]};}
    async reconcileCreate(key,{instanceId}) {
      assert.equal(instanceId,instanceA);
      assert.equal(key,pending.key);
      recoveryUrls.push(this.url);
      if (!released) throw new TypeError('service unreachable');
      assert.equal(this.url,aliasA,'the recorded URL is still offline');
      assert.equal(this.token,'rotated-token');
      return {state:'released',session_id:null,instance_id:receiptInstance};
    }
  }
  const bytes=new Uint8Array(4), browserStarts=[];
  const options={search:'?device=chain-captain&autostart=0',siteServiceUrl:serviceA,
    runtimeEngine:'esp32sim',legacyProfile:captainProfile,
    deviceService:RecoveryService,sessionController:PublicSessionController,
    browserRuntime:class {async start(request){browserStarts.push(request);} async stop(){}},
    download:async (url,{expectedSha256}) => {
      assert.equal(url,captainFirmware.download_url);
      assert.equal(expectedSha256,captainProfile.referenceSha256);
      return {name:'stock.bin',size:4,bytes};
    }};
  const app=await entry({...options,pendingRecords:[pending],clockNow:()=>nominal+3_600_000,
    recoveryLocksAvailable:true,claimRecovery:async()=>()=>{}});
  app.state.picker=null;
  assert.deepEqual(recoveryUrls,[serviceA]);
  assert.equal(app.state.pendingNative.get(instanceA).key,pending.key);
  assert.equal(app.element('runtimeStatus').dataset.status,'stop_pending');
  app.element('runtimeMode').value='service';
  app.updateCapability();
  assert.equal(app.element('startBtn').disabled,true);
  for (const mode of ['auto','browser']) {
    app.element('runtimeMode').value=mode;
    app.updateCapability();
    assert.equal(app.lane(),'browser');
    assert.equal(app.element('startBtn').disabled,false);
    await app.startRunActual();
    assert.match(app.element('launchNotice').textContent,/原生会话可能仍在运行/);
    assert.equal(app.element('launchNotice').parentElement,app.element('stageNotices'));
    assert.equal(browserStarts.at(-1).firmware,bytes);
    assert.equal(app.state.pendingNative.get(instanceA).key,pending.key);
    await app.stopRun();
  }
  assert.equal(browserStarts.length,2);
  assert.equal(app.nativeStarts.length,0);

  app.element('runtimeMode').value='auto';
  for (const target of [aliasA,unknown]) {
    app.element('serviceUrl').value=target;
    await app.connectServiceActual();
    assert.equal(app.state.service.url,target);
    assert.equal(app.lane(),'browser','an alias or unknown instance cannot acquire another lease');
    app.element('runtimeMode').value='service';
    assert.equal(app.lane(),null);
    app.element('runtimeMode').value='auto';
  }
  app.element('serviceUrl').value=serviceB;
  await app.connectServiceActual();
  assert.equal(app.state.service.url,serviceB);
  assert.equal(app.lane(),'service');
  assert.equal(app.element('runtimeStatus').dataset.status,'model');
  assert.equal(app.element('stopBtn').hidden,true);
  assert.equal(app.state.pendingNative.get(instanceA).key,pending.key);

  released=true;
  assert.deepEqual(recoveryUrls,[serviceA,aliasA]);
  app.element('serviceUrl').value=aliasA;
  app.element('serviceToken').value='rotated-token';
  receiptInstance=instanceB;
  await app.connectServiceActual();
  assert.equal(app.state.pendingNative.has(instanceA),true,'a wrong-instance receipt cannot clear recovery');
  assert.equal(app.lane(),'browser');
  receiptInstance=instanceA;
  await app.connectServiceActual();
  assert.deepEqual(recoveryUrls,[serviceA,aliasA,aliasA,aliasA]);
  assert.equal(app.state.pendingNative.has(instanceA),false);
  assert.equal(app.lane(),'service');
  assert.equal(app.element('launchNotice').textContent,'');

  const noLocks=await entry({...options,recoveryLocksAvailable:false});
  noLocks.state.picker=null;
  assert.equal(noLocks.state.service.workbenchCreateRecovery,true);
  assert.equal(noLocks.lane(),'browser');
  await noLocks.startRunActual();
  assert.match(noLocks.element('launchNotice').textContent,/缺少 Web Locks/);
  assert.equal(browserStarts.length,3);
  assert.equal(noLocks.nativeStarts.length,0);

  released=false;
  const noLocksRecovery=await entry({...options,recoveryLocksAvailable:false,pendingRecords:[pending]});
  assert.equal(noLocksRecovery.state.pendingNative.get(instanceA).key,pending.key);
  assert.equal(recoveryUrls.length,5,'a browser without the lock may check the terminal state');
}
const atomuProfile=esp32simBoards.find(row=>row.deviceId==='atomu');
const atomuStock=await entry({search:'?device=atomu&autostart=0',siteServiceUrl:'https://service.example.test',
  serviceRows:[{...captainStation,device_id:'atomu'}],runtimeEngine:'esp32sim',
  legacyProfile:atomuProfile});
assert.equal(atomuStock.lane(),'service','The official AtomU v0.1 release is still UIFlow2');
assert.equal(atomuStock.reference().sha256,atomuProfile.referenceSha256);
const p4xDemo=await entry({search:'?device=corep4x&autostart=0',siteServiceUrl:'https://service.example.test',
  serviceRows:[{...captainStation,device_id:'corep4x'}],runtimeEngine:'esp32sim',
  legacyProfile:esp32simBoards.find(row=>row.deviceId==='corep4x')});
assert.equal(p4xDemo.lane(),'browser','The pinned touch sample keeps its browser lane');

for (const failure of ['hung-health', 'dead-service', 'hung-upload', 'hung-import', 502, 503, 504, 200]) {
  const bytes = new Uint8Array([1,2,3,4]);
  const browserStarts = [];
  const fetched = [];
  let faultSignal;
  const expectedPath = {
    'hung-health': '/api/v1/devices', 'dead-service': '/api/v1/devices',
    'hung-upload': '/api/v1/artifact-uploads', 'hung-import': '/api/v1/firmware/import',
  }[failure] || '/api/v1/devices';
  const client = new PublicDeviceService('https://service.example.test', {
    healthTimeoutMs: 15, uploadIdleTimeoutMs: 30, importTimeoutMs: 30,
    fetchImpl: async (url, {signal}) => {
      const path = new URL(url).pathname;
      fetched.push(path);
      if (path === expectedPath) {
        faultSignal = signal;
        if (failure === 'dead-service') throw new TypeError('Failed to fetch');
        if (typeof failure === 'number')
          return new Response('<html>gateway</html>', {status:failure, headers:{'Content-Type':'text/html'}});
        if (failure === 'hung-health') return {ok:true, json:()=>new Promise(()=>{})};
        return new Promise(()=>{});
      }
      assert.equal(path, '/api/v1/devices');
      return Response.json({devices:[captainStation]});
    },
  });
  if (failure === 'hung-import') client.uploads.upload = async () => ({artifact:{artifact_id:'fixture'}});
  const app = await entry({search:'?device=chain-captain&autostart=0',
    siteServiceUrl:'https://service.example.test',serviceRows:[captainStation],
    runtimeEngine:'esp32sim',legacyProfile:captainProfile,
    browserRuntime:class {async start(request) {browserStarts.push(request);}},
    download:async (url,{expectedSha256}) => {
      assert.equal(url,captainFirmware.download_url);
      assert.equal(expectedSha256,captainProfile.referenceSha256);
      return {name:'stock.bin',size:bytes.length,bytes};
    }});
  app.state.service = client;
  app.state.picker = null;
  await app.startRunActual();
  assert.ok(fetched.includes(expectedPath), failure);
  assert.equal(faultSignal.aborted, failure !== 'dead-service' && typeof failure !== 'number');
  assert.equal(app.nativeStarts.length,0,'A pre-create fault dispatches no lease request');
  assert.equal(browserStarts.length,1,failure);
  assert.equal(browserStarts[0].firmware,bytes);
  assert.equal(app.state.service,null);
  assert.equal(app.state.serviceDevices.length,0);
  assert.equal(app.lane(),'browser');
  assert.match(app.element('launchNotice').textContent,/已改用浏览器运行（无服务端联网）/);
  assert.equal(app.element('launchNotice').parentElement,app.element('stageNotices'));
}

{
  const creates = [];
  let lostSignal, deletions = 0;
  const session = {session_id:'same-lease',device_id:'chain-captain',state:'running'};
  const client = new PublicDeviceService('https://service.example.test', {
    fetchImpl: async (url, options) => {
      const path = new URL(url).pathname;
      if (path === '/api/v1/devices') return Response.json({devices:[captainStation]});
      if (path === '/api/v1/sessions' && options.method === 'POST') {
        creates.push(JSON.parse(options.body));
        if (creates.length === 1) {
          lostSignal = options.signal;
          return new Promise(()=>{});
        }
        return Response.json(session, {status:202});
      }
      if (path.endsWith('/evidence')) return new Response('zip');
      assert.equal(options.method,'DELETE');
      deletions++;
      return Response.json({...session,state:'stopped',worker:{lease_active:false}});
    },
  });
  client.importFirmware = async () => ({firmware_id:'fixture'});
  const app = await entry({search:'?device=chain-captain&autostart=0',
    siteServiceUrl:'https://service.example.test',serviceRows:[captainStation],
    runtimeEngine:'esp32sim',legacyProfile:captainProfile,
    sessionController:class extends PublicSessionController {
      constructor(options) {super({...options,createTimeoutMs:15,createKey:()=> 'same-intent'});}
    },
    download:async () => ({name:'stock.bin',size:4,bytes:new Uint8Array(4)})});
  app.state.service = client;
  app.state.picker = null;
  await app.startRunActual();
  assert.equal(lostSignal.aborted,true);
  assert.equal(creates.length,1,'An ambiguous POST awaits an explicit cleanup retry');
  assert.equal(app.state.run.kind,'service');
  assert.equal(app.state.stopUnconfirmed,true);
  assert.equal(app.element('startBtn').disabled,true);
  assert.match(app.element('errorBanner').textContent,/重试停止/);
  assert.equal(app.element('errorBanner').parentElement,app.element('stageNotices'));
  await app.stopRun();
  assert.equal(creates.length,2);
  assert.deepEqual(creates[0],creates[1]);
  assert.equal(deletions,1);
  assert.equal(app.state.run,null);
}

const cloudRows=[{device_id:'cores3',runtime:'esp32sim',creatable:true,program_modes:['uiflow-live'],
  uiflow_startup:{modes:['cloud'],runtime:'esp32sim',reference_sha256:'a'.repeat(64)}}];
const cloud=await entry({pageUrl:'http://127.0.0.1:8787/platform/web/',siteServiceUrl:'http://127.0.0.1:8787',
  search:'?device=cores3&autostart=0',serviceRows:cloudRows});
assert.equal(cloud.element('referenceExample').value,'uiflow-cloud');
assert.equal(cloud.reference().nativeCloud,true);assert.equal(cloud.lane(),'service');
cloud.updateCapability();assert.equal(cloud.element('cloudIdentityFields').hidden,true,'cloud startup alone must not expose identity promises');
cloud.state.picker=null;
cloud.state.service={async devices(){return {devices:cloudRows};},importFirmware(){throw new Error('Cloud startup must not import a composed or uploaded BIN');}};
await cloud.startRunActual();
assert.equal(cloud.nativeStarts.length,1);
assert.deepEqual(JSON.parse(JSON.stringify(cloud.nativeStarts[0].uiflowStartup)),{mode:'cloud',reference_sha256:'a'.repeat(64)});
assert.equal(cloud.nativeStarts[0].firmwareId,undefined);
assert.equal(cloud.nativeStarts[0].deviceIdentity,undefined);
assert.equal(cloud.element('pythonRunBtn').disabled,true,'cloud startup must not replace the official boot with a web REPL');
assert.match(cloud.element('pythonStatus').textContent,/云端配对模式/);
assert.equal(cloud.element('stageFirmwareNotice').dataset.phase,'cloud-starting');
assert.doesNotMatch(cloud.element('stageFirmwareTitle').textContent,/已就绪|已联网|配对成功/);
cloud.state.run.controller.frameReady=true;cloud.status('running');
assert.equal(cloud.element('stageFirmwareNotice').hidden,true,'the startup overlay yields to actual guest frames without declaring pairing success');
await cloud.share();
assert.equal(new URL(cloud.clipboard.at(-1)).searchParams.get('sha256'),null,'cloud service reference cannot masquerade as a browser upload hash');
assert.equal(new URL(cloud.clipboard.at(-1)).searchParams.get('autostart'),'0');
for(const mac of ['', '020000000001']) {
  const identityRows=[{...cloudRows[0],device_identity:{schema_version:1,selectors:['key','mac'],runtimes:['esp32sim'],cloud_default:'persistent-key'}}];
  const app=await entry({search:'?device=cores3&autostart=0',siteServiceUrl:'https://service.example.test',serviceRows:identityRows});
  app.updateCapability();assert.equal(app.element('cloudIdentityFields').hidden,false);
  app.state.picker=null;app.state.service={async devices(){return {devices:identityRows};}};app.element('cloudIdentityMac').value=mac;
  await app.startRunActual();
  assert.deepEqual(JSON.parse(JSON.stringify(app.nativeStarts[0].deviceIdentity)),mac?{mac}:{key:'uiflow-cloud-cores3'});
}
const explicitBrowserCloud=await entry({search:'?device=cores3&mode=browser&autostart=0',serviceRows:cloudRows});
explicitBrowserCloud.state.serviceDevices=cloudRows;explicitBrowserCloud.updateReferenceDefault();
assert.equal(explicitBrowserCloud.element('referenceExample').value,'uiflow');
assert.equal(explicitBrowserCloud.lane(),'browser');
explicitBrowserCloud.element('referenceExample').value='uiflow-cloud';
assert.equal(explicitBrowserCloud.lane(),null,'an explicitly selected browser lane never silently starts cloud mode in a service');
cloud.element('referenceExample').value='uiflow';cloud.element('referenceExample').listeners.get('change')();
cloud.updateReferenceDefault();assert.equal(cloud.element('referenceExample').value,'uiflow','an explicit local programming choice survives directory refresh');
assert.equal(cloud.reference().nativeWorkbench,true);
for(const [name,radio] of cloud.radios)radio.checked=name==='local';
cloud.element('referenceExample').value='uiflow-cloud';cloud.element('runtimeMode').value='browser';
assert.equal(cloud.lane(),'browser','an unrelated local BIN keeps its explicit execution lane');
const pinnedReference=await entry({pageUrl:'http://127.0.0.1:8787/platform/web/',siteServiceUrl:'http://127.0.0.1:8787',
  search:`?device=cores3&sha256=${fixtureSha}&autostart=0`,serviceRows:cloudRows});
assert.equal(pinnedReference.element('referenceExample').value,'stock-div8','a hash-pinned shared reference must not be replaced by cloud defaults');
assert.equal(pinnedReference.reference().sha256,fixtureSha);
const staticBrowser=await entry({pageUrl:'http://127.0.0.1:8000/platform/web/',search:'?device=cardputer-adv&autostart=0'});
assert.equal(staticBrowser.element('serviceUrl').value,'');
assert.equal(staticBrowser.events.includes('connect-service'),false,'a static loopback export must not probe or connect a Device Service');
assert.equal(staticBrowser.lane(),'browser');
assert.equal(staticBrowser.element('browserGnssPanel').hidden,true,'Ordinary browser boot keeps the GNSS panel hidden');
staticBrowser.element('referenceExample').value=GNSS_EXAMPLE_ID;
assert.equal(staticBrowser.reference().gnssExample,GNSS_EXAMPLE_ID);
assert.equal(staticBrowser.reference().sha256,workbenchRegistry.profiles.find(row=>row.deviceId==='cardputer-adv').firmwareSHA256);
assert.equal(staticBrowser.lane(),'browser','Explicit Cap GNSS resolves the browser lane without reference recursion');
staticBrowser.element('runtimeMode').value='service';
assert.equal(staticBrowser.lane(),null);
staticBrowser.element('runtimeMode').value='auto';
await staticBrowser.share();
assert.equal(new URL(staticBrowser.clipboard.at(-1)).searchParams.get('autostart'),'0');
assert.match(staticBrowser.element('shareStatus').textContent,/打开后选择/);
staticBrowser.element('referenceExample').value='cc1101-rf-rx';
assert.equal(staticBrowser.reference(),null,'a baseline site cannot advertise CC1101');
assert.equal(staticBrowser.lane(),null);
const cc1101Examples=Object.fromEntries(['tx','rx'].map(role=>[role,
  {path:`platform/runtime/qemu-probe/fixture/cc1101_cap_rf_${role}_example.py`,sha256:'5'.repeat(64),bytes:3500}]));
const cc1101=await entry({search:'?device=cardputer-adv&autostart=0',cc1101Examples});
assert.equal(cc1101.element('referenceExample').value,'uiflow','available CC1101 cases do not change the bare default');
assert.equal(cc1101.element('browserCc1101Panel').hidden,true);
for(const role of ['tx','rx']){
  cc1101.element('referenceExample').value='cc1101-rf-'+role;
  assert.equal(cc1101.reference().cc1101Role,role);
  assert.equal(cc1101.reference().sha256,workbenchRegistry.profiles.find(row=>row.deviceId==='cardputer-adv').firmwareSHA256);
  assert.equal(cc1101.lane(),'browser');
}
cc1101.element('runtimeMode').value='service';
assert.equal(cc1101.lane(),null,'same-origin peer selection cannot fall through to host service');
cc1101.element('runtimeMode').value='auto';
cc1101.element('browserCc1101Code').value='a'.repeat(32);
await cc1101.share();
const cc1101Share=new URL(cc1101.clipboard.at(-1));
assert.equal(cc1101Share.searchParams.get('autostart'),'0');
assert.ok(!cc1101Share.href.includes('a'.repeat(32))&&!cc1101Share.href.includes('cc1101-rf'));
let closeCount=0,pairOptions;
const cc1101Cleanup=await entry({search:'?device=cardputer-adv&autostart=0',cc1101Examples,peerFactory:options=>{
  pairOptions=options;
  options.onStatus({state:'waiting',accepted:0});
  return {close(){closeCount++;}};
}});
const ccController=new PublicQemuRuntime({root:pageRoot,profiles:registry});
ccController.status='running';
ccController.profile={...cc1101Cleanup.browserProfile('cardputer-adv'),capPeer:true};
ccController.readCc1101PeerState=async()=>({reset_epoch:1,rx_armed:true});
let stopped=false;
ccController.stop=()=>{stopped=true;};
const ccRun={kind:'browser',generation:cc1101Cleanup.state.runGeneration,controller:ccController,cc1101Role:'rx'};
cc1101Cleanup.state.run=ccRun;
cc1101Cleanup.updateBrowserRadioPair(ccRun);
assert.equal(cc1101Cleanup.element('browserCc1101Panel').hidden,false);
cc1101Cleanup.element('browserCc1101Code').value='a'.repeat(32);
cc1101Cleanup.element('browserCc1101Connect').listeners.get('click')();
assert.equal(pairOptions.role,'rx');
assert.deepEqual({...await pairOptions.readState()},{epoch:1,armed:true});
assert.ok(pairOptions.canUse());
ccController.consoleEpoch++;
assert.equal(pairOptions.canUse(),false);
cc1101Cleanup.updateBrowserRadioPair(ccRun);
assert.equal(closeCount,1,'real machine reset epoch disconnects the paired session');
cc1101Cleanup.element('browserCc1101Connect').listeners.get('click')();
assert.ok(pairOptions.canUse());
cc1101Cleanup.state.shell=null;
cc1101Cleanup.state.picker=null;
cc1101Cleanup.windowListeners.get('pagehide')();
assert.equal(closeCount,2,'navigation closes the pair before the guest stop');
assert.equal(pairOptions.canUse(),false);
await cc1101Cleanup.state.stopping;

assert.equal(stopped,true);
const cc1101WrongBoard=await entry({search:'?device=cores3&autostart=0',cc1101Examples});
cc1101WrongBoard.element('referenceExample').value='cc1101-rf-rx';
assert.equal(cc1101WrongBoard.reference(),null);
staticBrowser.element('referenceExample').value='lora1262-rf-rx';
assert.equal(staticBrowser.reference(),null);
const sx1262Examples={};
for(const variant of ['lora1262','lora868'])for(const [role,sourceSuffix] of [['tx','sender'],['rx','receiver']]){
  sx1262Examples[`${variant}-rf-${role}`]={path:`platform/runtime/qemu-probe/fixture/cardputer_adv_${variant}_cap_${sourceSuffix}_example.py`,sha256:'6'.repeat(64),bytes:1800};
}
const sx1262=await entry({search:'?device=cardputer-adv&autostart=0',sx1262Examples,peerFactory:options=>{
  pairOptions=options;
  return {close(){closeCount++;}};
}});
assert.equal(sx1262.element('referenceExample').value,'uiflow');
assert.equal(sx1262.element('browserCc1101Panel').hidden,true);
for(const id of Object.keys(sx1262Examples)){
  sx1262.element('referenceExample').value=id;
  assert.equal(sx1262.reference().sx1262Example,id);
  assert.equal(sx1262.lane(),'browser');
}
sx1262.element('runtimeMode').value='service';
assert.equal(sx1262.lane(),null);
const sxController=new PublicQemuRuntime({root:pageRoot,profiles:registry});
sxController.status='running';
sxController.profile={...sx1262.browserProfile('cardputer-adv'),sx1262Example:'lora868-rf-rx'};
sxController.readSx1262PeerState=async()=>({commands:25,reset_edges:2,frequency_word:910163968,irq_status:0,
  tx_sequence:0,rx_sequence:0,rx_bytes_read:0,receiving:true,busy:false,dio1:false,tx_hex:''});
sxController.input=async event=>({accepted:true,event});
const sxRun={kind:'browser',generation:sx1262.state.runGeneration,controller:sxController,sx1262Example:'lora868-rf-rx'};
sx1262.state.run=sxRun;
sx1262.updateBrowserRadioPair(sxRun);
assert.equal(sx1262.element('browserRadioCapName').textContent,'LoRa868 Cap');
assert.equal(sx1262.element('browserCc1101Role').textContent,'接收端');
sx1262.element('browserCc1101Code').value='b'.repeat(32);
sx1262.element('browserCc1101Connect').listeners.get('click')();
assert.equal(pairOptions.protocol,'lora868');
assert.equal(pairOptions.role,'rx');
assert.deepEqual({...await pairOptions.readState()},{epoch:2,armed:true});
assert.deepEqual({... (await pairOptions.receiveFrame('7761736d')).event},{type:'sx1262-peer-packet',packetHex:'7761736d'});
sxController.consoleEpoch++;
assert.equal(pairOptions.canUse(),false);
sx1262.updateBrowserRadioPair(sxRun);
assert.equal(closeCount,3);
const disabledBrowser=await entry({browserEnabled:false,search:'?device=stopwatch&autostart=0'});
assert.equal(disabledBrowser.browserProfile('stopwatch'),null);assert.equal(disabledBrowser.lane(),null);
const legacy={deviceId:'stopwatch',board:'stopwatch',display:{width:468,height:466}};
const disabledLegacy=await entry({browserEnabled:false,runtimeEngine:null,legacyProfile:legacy,
  siteServiceUrl:'https://service.example.test',search:'?device=stopwatch&autostart=0'});
assert.equal(disabledLegacy.browserProfile('stopwatch'),null,'a hardcoded legacy profile cannot bypass the site runtime switch');
assert.equal(disabledLegacy.lane(),'service');
disabledLegacy.element('runtimeMode').value='browser';assert.equal(disabledLegacy.lane(),null);

const textOf=node=>[node.textContent||'',...(node.children||[]).map(textOf)].join(' ');
const paperModel={id:'papers3',name:'PaperS3',category:'controller',display:{width:540,height:960}};
const visualWithPaper=[...visualCandidates,paperModel];
const catalogWithoutPaper={...catalog,devices:catalog.devices.filter(row=>row.id!=='papers3')};
const exportWithoutPaper={...registry,profiles:registry.profiles.filter(row=>row.deviceId!=='papers3')};
const papers=await entry({browserDevices:legacyBrowserDevices,visualProducts:visualWithPaper,deviceCatalog:catalogWithoutPaper,
  qemuRegistry:exportWithoutPaper,search:'?device=papers3&mode=browser&autostart=0'});
papers.status('model');
assert.equal(papers.browserProfile('papers3'),null);assert.equal(papers.lane(),null);assert.equal(papers.element('startBtn').disabled,true);
assert.equal(papers.deviceRuntimeLabel(papers.state.selected),'仅模型');
assert.equal(papers.reference(),null,'the legacy PaperS3 BIN cannot become this QEMU site reference');
assert.match(textOf(papers.element('deviceDetails')),/旧浏览器演示不属于当前运行内核/);
assert.doesNotMatch(textOf(papers.element('deviceDetails')),/浏览器运行 · 黑白显示与单点触摸/);
assert.match(papers.element('pythonStatus').textContent,/模型预览/);assert.equal(papers.element('pythonRunBtn').disabled,true);
const legacyPapers=await entry({runtimeEngine:null,legacyProfile:{deviceId:'papers3'},browserDevices:legacyBrowserDevices,visualProducts:visualWithPaper,
  deviceCatalog:catalogWithoutPaper,search:'?device=papers3&mode=browser&autostart=0'});
assert.equal(legacyPapers.reference().sha256,legacyBrowserDevices.find(row=>row.id==='papers3').browser.reference.sha256,
  'engine-specific metadata selection preserves the separate legacy reference path');
assert.match(textOf(legacyPapers.element('deviceDetails')),/浏览器运行 · 黑白显示与单点触摸/);
assert.equal(legacyPapers.lane(),'browser','a legacy experimental profile can replace the PaperS3 model-only row in its own build');
const nativePaper={id:'papers3',name:'PaperS3',path:'esp32-s3/papers3',hardware:{controls:[{id:'power'}]}};
const nativePapers=await entry({browserDevices:legacyBrowserDevices,visualProducts:visualWithPaper,
  deviceCatalog:{...catalogWithoutPaper,devices:[...catalogWithoutPaper.devices,nativePaper]},
  qemuRegistry:exportWithoutPaper,search:'?device=papers3&mode=service&autostart=0'});
assert.equal(nativePapers.state.selected.path,nativePaper.path);
assert.equal(nativePapers.state.selected.hardware.controls[0].id,'power');
assert.equal(nativePapers.state.selected.browser_only,undefined);
assert.equal(nativePapers.browserProfile('papers3'),null);
assert.equal(nativePapers.reference(),null);
const stopwatchScope=await entry({browserDevices:legacyBrowserDevices,search:'?device=stopwatch&mode=browser&autostart=0'});
assert.match(textOf(stopwatchScope.element('deviceDetails')),/PM1 应用配置/);
assert.match(textOf(stopwatchScope.element('deviceDetails')),/BtnPWR.*应用中配置/);
assert.doesNotMatch(textOf(stopwatchScope.element('deviceDetails')),/RTC、音频与物理电源键未接入/);
assert.equal(stopwatchScope.reference().composedWorkbench,true);
for(const id of ['cardputer-zero','m5stick','stickt2']){
  const app=await entry({search:`?device=${id}&mode=browser&autostart=0`});app.status('model');
  assert.equal(app.lane(),null);assert.equal(app.element('startBtn').disabled,true);assert.equal(app.element('pythonRunBtn').disabled,true);
  assert.match(app.element('pythonStatus').textContent,/不支持 UIFlow2.*网页编程不可用/);
  assert.match(textOf(app.element('deviceDetails')),/不支持 UIFlow2/);
  if(id==='cardputer-zero')assert.match(textOf(app.element('deviceDetails')),/Raspberry Pi CM0\/Linux/);
  app.state.serviceDevices=[{device_id:id,creatable:true}];app.element('runtimeMode').value='service';
  assert.equal(app.lane(),'service','an explicit compatible service remains available for non-UIFlow firmware');
}
const visualOnly=await entry({visualProducts:[{id:'stickv',name:'StickV',category:'controller'}],
  search:'?device=stickv&mode=browser&autostart=0'});visualOnly.status('model');
assert.equal(visualOnly.lane(),null);assert.equal(visualOnly.element('startBtn').disabled,true);
assert.equal(visualOnly.element('pythonRunBtn').disabled,true);assert.match(visualOnly.element('pythonStatus').textContent,/仅提供.*模型预览/);
visualOnly.element('runtimeMode').value='model';visualOnly.updateCapability();
assert.equal(visualOnly.element('startBtn').textContent,'浏览设备模型 →');assert.equal(visualOnly.element('pythonRunBtn').disabled,true);
const uploadedUart=await entry({search:'?device=cores3&mode=browser&autostart=0'});
const uploadController=new PublicQemuRuntime({root:pageRoot,profiles:registry});uploadController.profile=uploadedUart.browserProfile('cores3');
uploadController.receipt={deviceId:'cores3',firmwareSha256:'f'.repeat(64),uiflowWorkbench:null};
uploadedUart.state.run={kind:'browser',generation:uploadedUart.state.runGeneration,controller:uploadController};uploadedUart.status('running');
assert.equal(uploadedUart.element('pythonRunBtn').disabled,false,'compatible UART still permits the existing REPL handshake attempt');
assert.match(uploadedUart.element('pythonStatus').textContent,/MicroPython REPL 未验证/);
assert.doesNotMatch(uploadedUart.element('pythonStatus').textContent,/UIFlow.*就绪/);
assert.equal(uploadedUart.element('stageFirmwareNotice').hidden,true);
uploadController.receipt.uiflowWorkbench={};uploadedUart.status('running');
assert.doesNotMatch(uploadedUart.element('pythonStatus').textContent,/UIFlow.*就绪/,'stale workbench metadata cannot label an unknown Flash ready');
assert.equal(uploadedUart.element('stageFirmwareNotice').hidden,true);
const uploadedWorkbench=workbenchRegistry.profiles.find(row=>row.deviceId==='cores3');
uploadController.receipt.firmwareSha256=uploadedWorkbench.firmwareSHA256;
uploadedUart.status('booting');assert.equal(uploadedUart.element('pythonRunBtn').disabled,true);assert.match(uploadedUart.element('pythonStatus').textContent,/正在启动 MicroPython/);
assert.equal(uploadedUart.element('stageFirmwareNotice').dataset.phase,'starting');
assert.equal(uploadedUart.element('stageFirmwareEditor').hidden,true);
uploadedUart.status('running');assert.equal(uploadedUart.element('pythonStatus').textContent,'MicroPython 已就绪');
assert.equal(uploadedUart.element('stageFirmwareNotice').dataset.phase,'ready');
assert.match(uploadedUart.element('stageFirmwareDetail').textContent,/程序绘图后/);
assert.equal(uploadedUart.element('stageFirmwareEditor').hidden,false);
uploadedUart.status('error');assert.equal(uploadedUart.element('pythonRunBtn').disabled,true);
assert.match(uploadedUart.element('pythonStatus').textContent,/运行未完成/);
assert.equal(uploadedUart.element('stageFirmwareNotice').hidden,true);
uploadedUart.status('sleeping');assert.equal(uploadedUart.element('pythonRunBtn').disabled,true);
assert.match(uploadedUart.element('pythonStatus').textContent,/已休眠/);

// Execute the production local-file path: WebCrypto hashes the same buffer
// handed to the runtime, with one File read and the existing SHA rejection.
const localFile=await entry({search:'?device=stackchan&autostart=0'});
for(const [name,radio] of localFile.radios)radio.checked=name==='local';
localFile.sourceChanged();
assert.equal(localFile.element('firmwareSetup').dataset.firmwareSource,'local');
assert.equal(localFile.element('firmwareSetup').dataset.firmwareSelected,'false');
const localBytes=new Uint8Array([0xe9,1,2,3,4,5]).buffer;let fileReads=0;
localFile.element('firmwareFile').files=[{size:localBytes.byteLength,name:'fixture.bin',arrayBuffer:async()=>{fileReads++;return localBytes;}}];
localFile.element('firmwareFile').listeners.get('change')();
assert.equal(localFile.element('firmwareSetup').dataset.firmwareSelected,'true');
assert.equal(localFile.element('localFileName').textContent,'fixture.bin');
const loadedLocal=await localFile.firmware(new AbortController().signal,localFile.state.runGeneration);
assert.equal(loadedLocal.bytes,localBytes);assert.equal(fileReads,1,'local Flash is read once and the hashed buffer is reused');
assert.equal(loadedLocal.sha256,createHash('sha256').update(new Uint8Array(localBytes)).digest('hex'));
localFile.element('firmwareSha').value='0'.repeat(64);
await assert.rejects(localFile.firmware(new AbortController().signal,localFile.state.runGeneration),/SHA-256/);
localFile.updateFirmwareIdentity({firmwareInputSha256:'a'.repeat(64),firmwareRuntimeSha256:'b'.repeat(64),
  normalization:{kind:'pad-ff',inputBytes:6,runtimeBytes:16}});
assert.equal(localFile.element('firmwareInputSha256').textContent,'a'.repeat(64));
assert.equal(localFile.element('firmwareRuntimeSha256').textContent,'b'.repeat(64));
assert.match(localFile.element('firmwareNormalization').textContent,/0xFF.*6 B.*16 B/);
localFile.updateFirmwareIdentity(null);
assert.equal(localFile.element('firmwareIdentity').hidden,true);
assert.equal(localFile.element('firmwareInputSha256').textContent,'');
assert.equal(localFile.element('firmwareRuntimeSha256').textContent,'');
const stockBoot={assetsReady:true,guestStarted:true,firstFrameSequence:1,applicationReady:'unknown'};
localFile.updateBrowserBoot({status:'running',boot:stockBoot});
assert.equal(localFile.element('browserBootStatus').dataset.firstFrameSequence,'1');
assert.equal(localFile.element('browserBootStatus').dataset.applicationReady,'unknown');
assert.match(localFile.element('browserBootStatus').textContent,/首帧已收到.*应用就绪未确认/);
localFile.updateBrowserBoot({status:'error',boot:{assetsReady:false,guestStarted:false,firstFrameSequence:null,applicationReady:'waiting'}});
assert.match(localFile.element('browserBootStatus').textContent,/未就绪.*未取得首帧.*未收到应用就绪标记/);
const evidenceController={sessionId:'test-session',receipt:{deviceId:'stackchan'},evidence:()=>({session_id:'test-session'})};
localFile.state.lastBrowserController=evidenceController;
localFile.status('stopped');
assert.equal(localFile.element('browserEvidenceStatus').dataset.evidenceState,'ready');
const requestDownload=localFile.element('browserEvidenceBtn').listeners.get('click');
requestDownload();
assert.equal(localFile.element('browserEvidenceStatus').dataset.evidenceState,'download-requested');
assert.equal(localFile.downloads[0].filename,'stackchan-test-session.json');
assert.deepEqual(JSON.parse(await localFile.downloads[0].blob.text()),{session_id:'test-session'});
evidenceController.evidence=()=>{throw new Error('Cannot generate evidence');};
requestDownload();
assert.equal(localFile.element('browserEvidenceStatus').dataset.evidenceState,'download-error');
assert.equal(localFile.downloads.length,1);
localFile.state.lastBrowserController=null;
localFile.status('loading');
assert.equal(localFile.element('browserEvidenceStatus').dataset.evidenceState,'unavailable');
assert.equal(localFile.element('browserEvidenceBtn').hidden,true);

const unavailable=await entry({registryFailure:true,search:'?device=cores3&mode=service&service=https://service.example.test&autostart=0'});
assert.match(unavailable.state.browserUnavailableReason,/仍可浏览模型或连接 HTTPS 仿真服务/);assert.equal(unavailable.browserProfile('cores3'),null);
assert.ok(unavailable.events.includes('render-devices')&&unavailable.events.includes('connect-service'));assert.equal(unavailable.lane(),'service');
unavailable.element('runtimeMode').value='model';assert.equal(unavailable.lane(),'model');

const original=await entry();assert.equal(original.events.some(item=>item.startsWith('start:')),false);
assert.equal(original.reference().composedWorkbench,true,'official UIFlow programming firmware is the default');
assert.equal(original.reference().sha256,workbenchRegistry.profiles.find(row=>row.deviceId==='cores3').firmwareSHA256);
original.element('referenceExample').value='stock-div8';
original.element('runtimeMode').value='browser';await original.share();
const share=new URL(original.clipboard[0]);
assert.equal(share.searchParams.get('device'),'cores3');assert.equal(share.searchParams.get('sha256'),fixtureSha);
assert.equal(share.searchParams.has('firmware'),false,'the composed reference has no prebuilt firmware URL');
const reopened=await entry({search:share.search});
assert.ok(reopened.events.includes('start:browser'),'an exact composed-reference SHA authorizes reference autostart');
assert.equal(reopened.element('firmwareSha').value,fixtureSha);
assert.equal(reopened.element('referenceExample').value,'stock-div8');
const wallclock=await entry({wallclockExample:true});wallclock.element('referenceExample').value='wallclock-candidate';
assert.equal(wallclock.reference().sha256,wallclockSha);assert.equal(wallclock.reference().wallclockCandidate,true);
wallclock.element('runtimeMode').value='browser';await wallclock.share();
const wallclockLink=new URL(wallclock.clipboard[0]);assert.equal(wallclockLink.searchParams.get('sha256'),wallclockSha);
assert.equal(wallclockLink.searchParams.has('firmware'),false);
const wallclockReopen=await entry({wallclockExample:true,search:wallclockLink.search});
assert.equal(wallclockReopen.element('referenceExample').value,'wallclock-candidate');
assert.equal(wallclockReopen.reference().sha256,wallclockSha);assert.ok(wallclockReopen.events.includes('start:browser'));
const oldReopen=await entry({wallclockExample:true,search:share.search});
assert.equal(oldReopen.element('referenceExample').value,'stock-div8');assert.equal(oldReopen.reference().sha256,fixtureSha);
assert.ok(oldReopen.events.includes('start:browser'),'old hash sharing must restore the old composer even with the new default');
const disabledCandidate=await entry({wallclockExample:false,search:wallclockLink.search});
assert.equal(disabledCandidate.reference().sha256,fixtureSha);assert.equal(disabledCandidate.events.some(item=>item.startsWith('start:')),false);
const unknownCandidate=await entry({wallclockExample:true,search:wallclockLink.search.replace(wallclockSha,'0'.repeat(64))});
assert.equal(unknownCandidate.events.some(item=>item.startsWith('start:')),false);
wallclock.element('referenceExample').value='stock-div8';assert.equal(wallclock.reference().sha256,fixtureSha);
wallclock.updateCapability();
assert.match(wallclock.element('capabilityText').textContent,/正常虚拟时钟/,
  'the exact stock reference resolves its normal-clock execution before display');
assert.doesNotMatch(wallclock.element('capabilityText').textContent,/1\/8|调度候选/);
assert.match(wallclock.reference().name,/原始程序，正常时钟/);
wallclock.radios.get('reference').checked=false;wallclock.radios.get('local').checked=true;
wallclock.updateCapability();
assert.match(wallclock.element('capabilityText').textContent,/1\/8/,
  'an unidentified local image keeps the base clock explanation');
const runningStock=new PublicQemuRuntime({root:pageRoot,profiles:registry});
runningStock.profile=qemuProfiles.resolveQemuFirmwareProfile(qemuProfiles.getQemuBrowserProfile('cores3',registry),fixtureSha);
wallclock.state.run={controller:runningStock,generation:wallclock.state.runGeneration};
wallclock.updateCapability();
assert.match(wallclock.element('capabilityText').textContent,/正常虚拟时钟/,
  'an active uploaded image reports its actual resolved execution profile');
wallclock.state.run.stopping=true;wallclock.updateCapability();
assert.match(wallclock.element('capabilityText').textContent,/1\/8/,
  'a stopping run cannot override the next unidentified upload');
wallclock.state.run=null;
wallclock.radios.get('local').checked=false;wallclock.radios.get('reference').checked=true;
for(const search of [share.search+'&autostart=0',share.search.replace(fixtureSha,'0'.repeat(64)),share.search.replace('cores3','core2'),share.search.replace('mode=browser','mode=model')]){
  const app=await entry({search});assert.equal(app.events.some(item=>item.startsWith('start:')),false,'wrong device/hash, disabled autostart and model mode cannot run the reference');
}
const drawingSource=await readFile(new URL('../../tests/browser-qemu/uiflow_workbench/cores3_display_example.py',import.meta.url));
const drawingSourceSha=createHash('sha256').update(drawingSource).digest('hex');
const drawing=await entry({search:'?device=cores3&mode=browser&autostart=0',exampleSourceLoader:async(url,options)=>{
  assert.equal(url,pageRoot+'platform/runtime/qemu-probe/fixture/cores3_display_example.py');
  assert.equal(options.expectedSha256,drawingSourceSha);
  assert.equal(options.expectedBytes,drawingSource.length);
  return {bytes:drawingSource};
}});
assert.equal(drawing.element('referenceExample').value,'uiflow');
assert.equal(drawing.element('loadWorkbenchExampleBtn').hidden,true);
drawing.element('referenceExample').value='cores3-display';
assert.equal(drawing.reference().sha256,drawingSha);
assert.equal(drawing.reference().exampleId,'cores3-display');
await drawing.share();
const drawingLink=new URL(drawing.clipboard[0]);
assert.equal(drawingLink.searchParams.get('sha256'),drawingSha);
assert.equal(drawingLink.searchParams.has('firmware'),false);
const reopenedDrawing=await entry({search:drawingLink.search});
assert.equal(reopenedDrawing.element('referenceExample').value,'cores3-display');
assert.ok(reopenedDrawing.events.includes('start:browser'));
const wrongDrawingBoard=await entry({search:drawingLink.search.replace('device=cores3','device=core2')});
assert.ok(!wrongDrawingBoard.events.includes('start:browser'));

const drawingRun=new PublicQemuRuntime({root:pageRoot,profiles:registry,workbenchProfiles:workbenchRegistry});
drawingRun.profile=drawing.browserProfile('cores3');
drawingRun.status='running';
drawingRun.receipt={deviceId:'cores3',firmwareSha256:drawingSha,uiflowWorkbench:{exampleId:'cores3-display',version:'2.5.5'}};
drawing.state.run={controller:drawingRun,kind:'browser',generation:drawing.state.runGeneration};
drawing.status('running');
const sourceButton=drawing.element('loadWorkbenchExampleBtn');
assert.equal(sourceButton.hidden,false);
assert.equal(sourceButton.disabled,false);
drawing.element('pythonSource').value='print("retained until explicit load")';
await sourceButton.listeners.get('click')();
assert.equal(drawing.element('pythonSource').value,drawingSource.toString('utf8'));
assert.equal(sourceButton.disabled,false);

const meterSourceBytes=await readFile(new URL('../../tests/browser-qemu/uiflow_workbench/cores3_dual_kmeter_example.py',import.meta.url));
const meterSource={path:'platform/runtime/qemu-probe/fixture/cores3_dual_kmeter_example.py',
  sha256:createHash('sha256').update(meterSourceBytes).digest('hex'),bytes:meterSourceBytes.byteLength};
const {DUAL_KMETER_EXAMPLE_ID,DUAL_KMETER_FIRMWARE_SHA256}=qemuUnitExamples;
const meterApp=await entry({search:'?device=cores3&mode=browser&autostart=0',dualKmeterExample:meterSource,
  exampleSourceLoader:async(url,options)=>{
    assert.equal(url,pageRoot+meterSource.path);
    assert.equal(options.expectedSha256,meterSource.sha256);
    assert.equal(options.expectedBytes,meterSource.bytes);
    return {bytes:meterSourceBytes};
  }});
assert.equal(meterApp.reference().dualKmeterSource,undefined);
const meterSelector=`[value="${DUAL_KMETER_EXAMPLE_ID}"]`;
const meterOption=meterApp.element('referenceExample').querySelector(meterSelector);
meterApp.renderDetails();
assert.equal(meterOption.hidden,false);
meterApp.element('referenceExample').value=DUAL_KMETER_EXAMPLE_ID;
assert.deepEqual(meterApp.reference().dualKmeterSource,meterSource);
assert.equal(meterApp.reference().sha256,DUAL_KMETER_FIRMWARE_SHA256);
assert.equal(meterApp.lane(),'browser');
meterApp.element('runtimeMode').value='service';
assert.equal(meterApp.lane(),null);
meterApp.element('runtimeMode').value='browser';
await meterApp.share();
assert.equal(new URL(meterApp.clipboard[0]).searchParams.get('autostart'),'0');
assert.match(meterApp.element('shareStatus').textContent,/Dual Kmeter/);
const wrongMeter=await entry({search:'?device=cardputer-adv&mode=browser&autostart=0',dualKmeterExample:meterSource});
const wrongMeterOption=wrongMeter.element('referenceExample').querySelector(meterSelector);
wrongMeter.renderDetails();
assert.equal(wrongMeterOption.hidden,true);
wrongMeter.element('referenceExample').value=DUAL_KMETER_EXAMPLE_ID;
assert.equal(wrongMeter.reference(),null);
assert.equal(wrongMeter.lane(),null);
const meterRun=new PublicQemuRuntime({root:pageRoot,profiles:registry,workbenchProfiles:workbenchRegistry});
meterRun.profile={...meterApp.browserProfile('cores3'),unitExample:DUAL_KMETER_EXAMPLE_ID};
meterRun.status='running';
meterRun.sessionId='meter-session';
meterRun.receipt={deviceId:'cores3',firmwareSha256:DUAL_KMETER_FIRMWARE_SHA256,
  unitExample:DUAL_KMETER_EXAMPLE_ID,uiflowWorkbench:{}};
meterRun.lastUnitExampleState={kind:DUAL_KMETER_EXAMPLE_ID,temperatureCentiC:2350,transactions:7,bytesRead:12,bytesWritten:4};
meterApp.state.run={controller:meterRun,kind:'browser',generation:meterApp.state.runGeneration,dualKmeterSource:meterSource};
meterApp.status('running');
await meterApp.element('loadWorkbenchExampleBtn').listeners.get('click')();
assert.equal(meterApp.element('pythonSource').value,meterSourceBytes.toString('utf8'));
const temperature=meterApp.element('browserExampleTemperature'), temperatures=[];
assert.equal(temperature.disabled,false);
assert.equal(temperature.value,'23.50');
assert.match(meterApp.element('browserExampleUnitState').textContent,/23\.50 °C/);
temperature.valueAsNumber=-12.34;
temperature.checkValidity=()=>true;
meterRun.input=async event=>temperatures.push(JSON.parse(JSON.stringify(event)));
await temperature.listeners.get('change')({target:temperature});
assert.deepEqual(temperatures,[{type:'example-temperature',temperatureCentiC:-1234}]);
assert.match(meterApp.element('browserExampleUnitState').textContent,/23\.50 °C/,
  'The displayed state waits for actual controller readback.');
temperature.value='-12.345';
temperature.valueAsNumber=-12.345;
temperature.checkValidity=()=>temperature.disabled;
await temperature.listeners.get('change')({target:temperature});
assert.equal(temperatures.length,1,'A number with too many decimal places must never be rounded and sent.');
assert.equal(temperature.value,'23.50');

const unitApp=await entry({search:'?device=cores3&mode=browser&autostart=0'});
const unitController=new PublicQemuRuntime({root:pageRoot,profiles:registry});
unitController.profile={...unitApp.browserProfile('cores3'),unitExample:'ultrasonic-i2c'};
unitController.status='running';
unitController.sessionId='ultrasonic-session';
unitController.lastUnitExampleState={kind:'ultrasonic-i2c',distanceMm:1000,transactions:8,bytesRead:12,bytesWritten:1};
const distances=[];
unitController.input=async event=>{
  assert.equal(event.type,'example-distance');
  distances.push(event.millimeters);
};
unitApp.state.run={kind:'browser',generation:unitApp.state.runGeneration,controller:unitController};
unitApp.status('running');
const slider=unitApp.element('browserExampleDistance'),unitOutput=unitApp.element('browserExampleUnitState');
assert.equal(unitApp.element('browserExampleUnitPanel').hidden,false);
assert.equal(unitApp.element('browserExampleDistanceControl').hidden,false);
assert.equal(slider.value,'1000');
assert.equal(unitOutput.textContent,'I²C 距离 1000 mm');
slider.value='250';
await slider.listeners.get('change')({target:slider});
assert.deepEqual(distances,[250]);
assert.equal(unitOutput.textContent,'I²C 距离 1000 mm','the input request cannot stand in for a controller observation');
unitController.lastUnitExampleState.distanceMm=250;
unitApp.status('running');
assert.equal(unitOutput.textContent,'I²C 距离 250 mm');
unitController.lastUnitExampleState=null;
unitApp.status('running');
assert.equal(slider.disabled,true);
unitController.lastUnitExampleState={kind:'ultrasonic-i2c',distanceMm:1000,transactions:0,bytesRead:0,bytesWritten:0};
unitApp.status('running');
assert.equal(slider.value,'1000','after a reset, the first readback reinitializes the input');
unitController.profile.unitExample='relay';
unitController.lastUnitExampleState={kind:'relay',level:false,transitions:1};
unitApp.status('running');
assert.equal(unitApp.element('browserExampleDistanceControl').hidden,true);
assert.equal(unitOutput.textContent,'Port B 继电器 · GPIO 低电平');
unitController.lastUnitExampleState.level=true;
unitApp.status('running');
assert.equal(unitOutput.textContent,'Port B 继电器 · GPIO 高电平');
delete unitController.profile.unitExample;
unitApp.status('running');
assert.equal(unitApp.element('browserExampleUnitPanel').hidden,true);
assert.equal(unitOutput.textContent,'');

for(const profile of registry.profiles){
  const app=await entry({publicationEligible:false,search:`?device=${profile.deviceId}&mode=browser&autostart=0`});
  assert.equal(app.browserProfile(profile.deviceId).board,profile.board);assert.equal(app.lane(),'browser');
  assert.equal(app.browserProfile(profile.deviceId).inputs.uart,true);
  const controller=new PublicQemuRuntime({root:pageRoot,profiles:registry,allowCandidateProfiles:true});controller.profile=app.browserProfile(profile.deviceId);
  app.state.run={kind:'browser',generation:app.state.runGeneration,controller};app.status('running');
  assert.equal(app.element('serialInput').disabled,false,'an active UART-capable QEMU run exposes its real serial input');
  assert.equal(app.element('browserPirPanel').hidden,!profile.inputs.pir,'PIR controls must follow the selected actual profile');
  assert.equal(app.element('nativeScreenBtn').hidden,profile.display===null,'headless devices cannot offer a fabricated flat screen');
  if(workbenchRegistry.profiles.some(row=>row.deviceId===profile.deviceId)){
    assert.equal(app.reference().composedWorkbench,true);
    assert.equal(app.element('referenceExampleFields').hidden,false,'all19 retain the default UIFlow startup selector');
  }else assert.equal(app.element('referenceExampleFields').hidden,true,'a preview without a workbench identity cannot advertise the UIFlow selector');
  app.element('referenceExample').value='probe';
  const reference=app.reference();
  if(['xtensa-board-display-v1','xtensa-board-led-v1'].includes(profile.fixture?.id)){
    assert.equal(reference.composedProbe,true);assert.equal(reference.sha256,profile.fixture.firmwareSHA256);
    await app.share();const link=new URL(app.clipboard[0]);assert.equal(link.searchParams.get('device'),profile.deviceId);assert.equal(link.searchParams.get('sha256'),profile.fixture.firmwareSHA256);assert.equal(link.searchParams.has('firmware'),false);
    const reopenedProbe=await entry({publicationEligible:false,search:link.search});assert.ok(reopenedProbe.events.includes('start:browser'));
    const wrong=await entry({publicationEligible:false,search:link.search.replace(profile.fixture.firmwareSHA256,'0'.repeat(64))});assert.equal(wrong.events.some(event=>event.startsWith('start:')),false);
  }
  if(profile.admission==='candidate'){
    const published=await entry({publicationEligible:true,search:`?device=${profile.deviceId}&mode=browser&autostart=0`});assert.equal(published.browserProfile(profile.deviceId),null);assert.equal(published.lane(),null);
    app.state.picker={attachments:()=>[{id:'unsupported-extra-unit'}]};assert.equal(app.lane(),null,'candidate browser admission cannot inherit arbitrary attached Units');app.element('runtimeMode').value='auto';app.state.serviceDevices=[{device_id:profile.deviceId,creatable:true}];assert.equal(app.lane(),'service');
  }
}
// Execute the production frame and pointer handlers with an asymmetric raster.
// This is a host contract; real driver/glass evidence is a separate guest test.
const raster=await entry({search:'?device=cardputer-adv&mode=browser&autostart=0'});
const rgba=[[255,0,0,255],[0,255,0,255],[0,0,255,255],
  [255,255,255,255],[255,255,0,255],[0,255,255,255]];
const packed=[0xf800,0x07e0,0x001f,0xffff,0xffe0,0x07ff];
let painted;const canvas=raster.element('rawFrameCanvas');
canvas.getContext=()=>({createImageData:(w,h)=>({width:w,height:h,data:new Uint8ClampedArray(w*h*4)}),
  putImageData:image=>{painted=image;}});
canvas.closest=()=>raster.element('rawFramePanel');
canvas.getBoundingClientRect=()=>({left:0,top:0,width:canvas.width,height:canvas.height});
canvas.setPointerCapture=()=>{};
const controller=new PublicQemuRuntime({root:pageRoot,profiles:registry}),input=[];
controller.profile={inputs:{touch:true}};controller.status='running';controller.input=async event=>{input.push(event);};
const run={kind:'browser',generation:raster.state.runGeneration,controller};
raster.state.run=run;raster.state.shell={setFrameLE:()=>true,setDeviceRotation:()=>{}};
const frame={width:3,height:2,sequence:1,pixels:new Uint8Array(packed.flatMap(v=>[v&255,v>>8]))};
controller.display={orientation:'portrait',deviceRotationDeg:-90};
raster.applyBrowserPresentation({display:controller.display});raster.applyBrowserFrame(frame,run);
controller.lastFrame=frame;
assert.deepEqual([canvas.width,canvas.height],[2,3]);
assert.deepEqual(Array.from(painted.data),[rgba[3],rgba[0],rgba[4],rgba[1],rgba[5],rgba[2]].flat(),
  'portrait canvas must rotate the native glass clockwise without mirroring');
canvas.listeners.get('pointerdown')({clientX:1.5,clientY:2.5,pointerId:1});
assert.deepEqual([input.at(-1).x,input.at(-1).y,input.at(-1).down],[2,0,true],
  'portrait pointer mapping must invert the displayed rotation');
controller.display={orientation:'portrait',deviceRotationDeg:90};
raster.applyBrowserPresentation({display:controller.display});
assert.deepEqual([canvas.width,canvas.height],[2,3]);
assert.deepEqual(Array.from(painted.data),[rgba[2],rgba[5],rgba[1],rgba[4],rgba[0],rgba[3]].flat(),
  'opposite portrait presentation must repaint retained pixels counterclockwise without mirroring');
canvas.listeners.get('pointerdown')({clientX:1.5,clientY:2.5,pointerId:1});
assert.deepEqual([input.at(-1).x,input.at(-1).y,input.at(-1).down],[0,1,true],
  'opposite portrait pointer mapping must invert the displayed rotation');
controller.display={orientation:'landscape',deviceRotationDeg:0};
raster.applyBrowserPresentation({display:controller.display});
assert.deepEqual([canvas.width,canvas.height],[3,2]);assert.deepEqual(Array.from(painted.data),rgba.flat());
assert.equal(Number(raster.element('deviceMount').dataset.frameSequence),frame.sequence,
  'presentation-only repaint must retain the real guest frame sequence');
const paintedBeforeStale=painted;
raster.applyBrowserPresentation({display:{orientation:'portrait',deviceRotationDeg:-90}},{...run});
assert.equal(painted,paintedBeforeStale,'an unowned presentation event cannot repaint the active run');
assert.deepEqual([canvas.width,canvas.height],[3,2]);
canvas.listeners.get('pointerup')({clientX:2.5,clientY:1.5,pointerId:1});
assert.deepEqual([input.at(-1).x,input.at(-1).y,input.at(-1).down],[2,1,false]);
console.log('public QEMU entry, exact reference sharing and asymmetric portrait/frame pointer contracts passed; no guest executed');
console.log('public.js SHA256 '+createHash('sha256').update(source).digest('hex'));
