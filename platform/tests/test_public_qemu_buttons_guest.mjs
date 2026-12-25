// Opt-in browser-WASM validation through the public model, UART and UIFlow API.
// The page executes real firmware. This test does not use Device Service.
import assert from 'node:assert/strict';
import {selectPublicDevice} from './public_device_picker.mjs';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname,extname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {capturePublicQemuProvenance,QEMU_EXECUTED_WEB_PATHS} from './public_qemu_artifacts.mjs';
import {observeWorkerTargets} from './public_qemu_worker_targets.mjs';
import {docsEmbedEnabled,serveDocsEmbed,openDocsEmbed,docsEmbedIdentity} from './public_docs_embed.mjs';
import {PUBLIC_QEMU_BUTTON_CASES,PUBLIC_QEMU_BUTTON_LIMITS,PM1_BUTTON_OBSERVER_SETUP} from './public_qemu_button_cases.mjs';
import {findPublicButtonPointerTarget} from './public_qemu_button_pointer.mjs';

const repo=resolve(dirname(fileURLToPath(import.meta.url)),'../..');
const site=process.env.M5_PUBLIC_SITE&&resolve(process.env.M5_PUBLIC_SITE);
if(!site){console.log('SKIP: explicit M5_PUBLIC_SITE export required');process.exit(0);}
const device=process.env.M5_QEMU_DEVICE||'stickc-plus';
const cases=PUBLIC_QEMU_BUTTON_CASES[device];
assert.ok(cases?.length,`No complete public button observer case for ${device}; ${PUBLIC_QEMU_BUTTON_LIMITS[device]||''}`);
const out=resolve(process.env.M5_PUBLIC_QEMU_OUT||resolve(repo,'.work/public-qemu-buttons-'+device));
assert.ok(out.startsWith(resolve(repo,'.work')+'/'),'raw browser evidence belongs in ignored .work');
await mkdir(out,{recursive:false});
const timeout=Number(process.env.M5_QEMU_READY_TIMEOUT_MS||180000);
assert.ok(Number.isSafeInteger(timeout)&&timeout>=30000&&timeout<=600000);
const holdMs=Number(process.env.M5_QEMU_BUTTON_HOLD_MS||250);
assert.ok(Number.isSafeInteger(holdMs)&&holdMs>=50&&holdMs<=1000);
const basePath=process.env.M5_PUBLIC_BASE_PATH||'/showcase/';
// Opt-in M5_PUBLIC_DOCS_EMBED=1: run inside a cross-site docs iframe.
const docsEmbed=docsEmbedEnabled();
const modules=process.env.M5_WASM_NODE_MODULES||resolve(repo,'platform/tests/node_modules');
const {chromium}=await import(pathToFileURL(resolve(modules,'playwright/index.mjs')));
const observerPath='tests/browser-qemu/uiflow_workbench/button_observer.py';
const observer=await readFile(resolve(repo,observerPath),'utf8');
const nonce=randomUUID(),specs=cases.map(item=>[item.id,item.owner]);
const pm1Setup=PM1_BUTTON_OBSERVER_SETUP[device]||{};
const source=`BUTTON_SPECS = ${JSON.stringify(specs)}\nBUTTON_PM1_SETUP = ${JSON.stringify(pm1Setup)}\nRUN_NONCE = ${JSON.stringify(nonce)}\n`+observer;
const digest=value=>createHash('sha256').update(value).digest('hex');
const checks=[],errors=[];
const report={kind:'browser-qemu-uiflow-buttons',device,status:'FAIL',started_at:new Date().toISOString(),
  checks,errors,nonce,input_cases:[],hardware_validation:'NOT RUN',
  scope:'Exact firmware/profile, original public M5.update/Button APIs and real public-model keyboard and mouse input.',
  observer:{path:observerPath,sha256:digest(observer),executed_sha256:digest(source)},
  pmic_application_setup:pm1Setup,
  input_registry:{path:'platform/tests/public_qemu_button_cases.mjs',
    sha256:digest(await readFile(resolve(repo,'platform/tests/public_qemu_button_cases.mjs')))},
  pointer_helper:{path:'platform/tests/public_qemu_button_pointer.mjs',
    sha256:digest(await readFile(resolve(repo,'platform/tests/public_qemu_button_pointer.mjs')))},
  limits:PUBLIC_QEMU_BUTTON_LIMITS[device]?[PUBLIC_QEMU_BUTTON_LIMITS[device]]:[]};
const check=(name,ok,details)=>{checks.push({name,ok,details});assert.ok(ok,name);console.log(name);};
let server,browser,page,workers,ui;
const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json',
  '.wasm':'application/wasm','.css':'text/css','.png':'image/png','.webp':'image/webp','.svg':'image/svg+xml'};
const events=async()=>ui.evaluate(nonce=>{
  const output=globalThis.buttonRun?.output||'';
  return output.split('\n').filter(line=>line.startsWith('M5_BUTTON_OBSERVER ')).flatMap(line=>{
    try{const item=JSON.parse(line.slice(19));return item.nonce===nonce?[item]:[];}catch{return [];}
  });
},nonce);
async function observe(predicate,description,waitMs=30000){
  const deadline=Date.now()+waitMs;
  for(;;){
    const state=await ui.evaluate(()=>({error:globalThis.buttonRun?.error,output:globalThis.buttonRun?.output||''}));
    if(state.error)throw new Error(state.error);
    if(/Traceback \(most recent call last\):|Guru Meditation Error|Interrupt wdt timeout/.test(state.output))throw new Error('Guest traceback or panic');
    const rows=await events(),result=rows.find(predicate);
    if(result)return result;
    if(Date.now()>=deadline)throw new Error(`Guest button observation timed out: ${description}`);
    await page.waitForTimeout(50);
  }
}
async function waitForIdleInputPolling(afterSeq,kind){
  const guestRangeMs=[990,1250],hostRangeMs=[750,1500];
  const samples=[],intervals=[];
  report.input_polling={kind,samples,intervals,guestRangeMs,hostRangeMs};
  let lastSeq=afterSeq;
  const last=await observe(row=>{
    if(row.seq<=lastSeq)return false;
    const consecutive=row.seq===lastSeq+1;
    lastSeq=row.seq;
    if(row.kind!=='heartbeat'||!Number.isSafeInteger(row.guest_ms)
      ||!cases.every(item=>row.states?.[item.id]===false)){
      samples.length=0;
      return false;
    }
    const observedAtMs=performance.now();
    const previous=samples.at(-1);
    if(previous){
      const guestMs=row.guest_ms-previous.guest_ms;
      const hostMs=observedAtMs-previous.observedAtMs;
      intervals.push({guestMs,hostMs});
      // Guest time identifies completed update-loop work. Host time rejects
      // backlogged UART bursts and host-side stalls before the short gesture.
      if(!consecutive||guestMs<guestRangeMs[0]||guestMs>guestRangeMs[1]
        ||hostMs<hostRangeMs[0]||hostMs>hostRangeMs[1])samples.length=0;
    }
    samples.push({seq:row.seq,guest_ms:row.guest_ms,observedAtMs,states:row.states});
    return samples.length===3;
  },`two consecutive idle ${kind} polling intervals`);
  check(`guest-${kind}-polling-idle-before-input`,true,report.input_polling);
  return last.seq;
}
try{
  report.provenance=await capturePublicQemuProvenance({repo,site,
    webPaths:[...QEMU_EXECUTED_WEB_PATHS,'platform/web/public-micropython.js',
      'platform/web/public-uiflow-firmware.js','platform/web/uiflow-workbench-profiles.json'],
    testScript:'platform/tests/test_public_qemu_buttons_guest.mjs'});
  server=createServer(async(request,response)=>{
    try{
      const path=new URL(request.url,'http://localhost').pathname;
      if(docsEmbed&&serveDocsEmbed(request.url,response,report.url))return;
      if(!path.startsWith(basePath)){response.writeHead(404).end();return;}
      const file=resolve(site,decodeURIComponent(path.slice(basePath.length))||'index.html');
      if(!file.startsWith(site+'/')){response.writeHead(403).end();return;}
      response.writeHead(200,{'content-type':mime[extname(file)]||'application/octet-stream','cache-control':'no-cache'});
      response.end(await readFile(file));
    }catch{response.writeHead(404).end();}
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const origin=`http://127.0.0.1:${server.address().port}${basePath}`;report.url=origin;
  browser=await chromium.launch({headless:true,...(process.env.M5_WASM_CHROME?{executablePath:process.env.M5_WASM_CHROME}:{}),
    args:['--enable-webgl','--use-gl=angle',...(process.env.M5_WASM_GPU==='hardware'?['--use-angle=metal','--ignore-gpu-blocklist']:['--use-angle=swiftshader'])]});
  workers=await observeWorkerTargets(browser);page=await browser.newPage({viewport:{width:1200,height:900}});
  report.browser=browser.version();
  await page.route(url=>[8787,8830].includes(Number(url.port))||/\/api\/v1(?:\/|$)/.test(url.pathname),route=>route.abort('blockedbyclient'));
  page.on('pageerror',error=>errors.push(error.message));
  if(docsEmbed){
    const embed=await openDocsEmbed(page,{port:server.address().port,workbenchUrl:new URL('?engine=qemu-wasm',origin).href});
    ui=embed.frame;report.docs_embed={parent_url:embed.parentUrl};
  }else{ui=page;await page.goto(new URL('?engine=qemu-wasm',origin).href,{waitUntil:'domcontentloaded'});}
  await ui.waitForFunction(()=>crossOriginIsolated,{}, {timeout:45000});
  if(docsEmbed){Object.assign(report.docs_embed,await docsEmbedIdentity(page,ui));
    check('docs-parent-unisolated-and-cross-site',report.docs_embed.ok,report.docs_embed);}
  await ui.waitForFunction(()=>document.querySelector('#deviceMount')?.dataset.deviceId==='cores3',{}, {timeout:45000});
  await ui.evaluate(async({device,origin})=>{
    const {ModelDeviceShell}=await import(new URL('platform/web/model-shell.js?v=20261026h',origin));
    const create=ModelDeviceShell.create;
    ModelDeviceShell.create=async function(...args){
      const shell=await create.apply(this,args);
      if(args[1].id===device){
        globalThis.buttonShell=shell;globalThis.buttonControlEvents=[];
        shell.on('control',event=>buttonControlEvents.push({...event,observed_at_ms:performance.now()}));
        shell.on('touch',event=>buttonControlEvents.push({...event,id:'screen',observed_at_ms:performance.now()}));
      }
      return shell;
    };
    const {PublicQemuRuntime}=await import(new URL('platform/web/public-qemu-runtime.js',origin));
    const start=PublicQemuRuntime.prototype.start;
    PublicQemuRuntime.prototype.start=function(...args){
      if(args[0].device===device)globalThis.buttonRuntime=this;
      return start.apply(this,args);
    };
  },{device,origin});
  if(device==='cores3'){
    await selectPublicDevice(ui, 'atom-matrix');
    await ui.waitForFunction(()=>document.querySelector('#deviceMount')?.dataset.deviceId==='atom-matrix');
  }
  await selectPublicDevice(ui, device);
  await ui.waitForFunction(device=>globalThis.buttonShell?.device.id===device,device,{timeout:45000});
  if(!await ui.locator('#runtimeMode').isVisible())await ui.locator('.advanced-options > summary').click();
  await ui.locator('#runtimeMode').selectOption('browser');
  await ui.locator('input[name="firmwareSource"][value="reference"]').check();
  await ui.locator('#startBtn').click();
  const readyDeadline=Date.now()+timeout;
  let nextProgress=0;
  for(;;){
    const state=await ui.evaluate(()=>{
      const runtime=globalThis.buttonRuntime,banner=document.querySelector('#errorBanner');
      return {status:runtime?.status,serial:runtime?.serial??'',error:banner?.hidden?'':banner?.textContent};
    });
    if(Date.now()>=nextProgress){
      await writeFile(resolve(out,'startup-progress.json'),JSON.stringify(state,null,2)+'\n');
      nextProgress=Date.now()+10000;
    }
    if(state.error||/Guru Meditation Error|Interrupt wdt timeout|A fatal error occurred/.test(state.serial))
      throw new Error(state.error||'Guest panic while booting the UIFlow input observer');
    if(state.status==='running')break;
    if(Date.now()>=readyDeadline)throw new Error('Guest input observer startup timed out');
    await page.waitForTimeout(100);
  }
  check('public-ui-started-browser-session',true,await ui.evaluate(()=>buttonRuntime.evidence().receipt));
  await ui.evaluate(async({source,origin})=>{
    const {PublicMicroPythonRunner}=await import(new URL('platform/web/public-micropython.js',origin));
    const runner=new PublicMicroPythonRunner(buttonRuntime);
    const run={runner,output:'',phases:[],result:null,error:null};globalThis.buttonRun=run;
    run.pending=runner.run(source,{timeoutMs:120000,onOutput:text=>{run.output+=text;},onPhase:phase=>run.phases.push(phase)})
      .then(result=>{run.result=result;},error=>{run.error=String(error?.message||error);});
  },{source,origin});
  const ready=await observe(row=>row.kind==='ready','ready',timeout);
  check('original-button-api-probe-ready',Object.keys(ready.states).length===cases.length
    &&cases.every(item=>ready.states[item.id]===false),ready);
  if(PM1_BUTTON_OBSERVER_SETUP[device])check('explicit-pm1-user-application-irq-mode',ready.pmic_setup?.applied===true
    &&ready.pmic_setup.configuration_api===pm1Setup.configuration_api
    &&ready.pmic_setup.api===(pm1Setup.configuration_api==='m5pm1-python-driver'
      ?'M5PM1.disable_single_click_reset+set_button_timing':'machine.I2C.readfrom_mem+writeto_mem')
    &&ready.pmic_setup.click_window_ms===500
    &&ready.pmic_setup.cfg49_after===((ready.pmic_setup.cfg49_before&~7)|5)
    &&ready.pmic_setup.cfg4a_before===ready.pmic_setup.cfg4a_after,ready.pmic_setup);
  for(const item of cases)for(const method of item.mode==='touch-edges'?['pointer']:['keyboard','pointer']){
    let afterSeq=(await events()).at(-1)?.seq||0;
    const controlsBefore=await ui.evaluate(()=>buttonControlEvents.length);
    let key=null,domKey=null,pointer=null,downAt,upAt;
    let pressed=null,released=null,event=null;
    const waitForPress=()=>observe(row=>row.kind==='state'&&row.button===item.id
      &&row.pressed===true&&row.seq>afterSeq,`${item.id} pressed`);
    const holdButton=async()=>{
      await page.waitForTimeout(holdMs);
      // The original Atom Matrix guest can advance much more slowly on the
      // hosted runner. Release its physical input after the guest samples it.
      if(device==='atom-matrix')pressed=await waitForPress();
    };
    const canvas=ui.locator('#deviceMount .three-device-stage canvas');
    await canvas.scrollIntoViewIfNeeded();
    if(method==='keyboard'){
      key=await ui.evaluate(component=>Object.entries(buttonShell.model.keymap).find(([,path])=>path===component)?.[0],item.component);
      assert.ok(key,`${device}/${item.component} has no focused public keyboard alias`);
      domKey=/^Key[A-Z]$/.test(key)?key.slice(3).toLowerCase():key==='Space'?'Space':key;
      await canvas.focus();
      if(device==='paperdiy'&&report.input_cases.length===0){
        // The ready row precedes the first sustained M5.update loop. Wait
        // for actual idle polling before the first fixed-length GPIO pulse.
        afterSeq=await waitForIdleInputPolling((await events()).at(-1)?.seq||afterSeq,'gpio');
      }
      downAt=performance.now();await page.keyboard.down(domKey);
      try{await holdButton();}finally{await page.keyboard.up(domKey);}upAt=performance.now();
    }else if(item.mode==='touch-edges'){
      pointer=await ui.evaluate(async({point,origin})=>{
        const {Vector3}=await import(new URL('platform/web/vendor/three/three.module.js',origin));
        const {display,viewer}=buttonShell;
        const projected=display.panel.localToWorld(new Vector3(
          ((point.x+0.5)/display.width-0.5)*display.size[0],
          (0.5-(point.y+0.5)/display.height)*display.size[1],0,
        )).project(viewer.camera);
        const rect=viewer.renderer.domElement.getBoundingClientRect();
        const clientX=rect.left+(projected.x+1)*rect.width/2,clientY=rect.top+(1-projected.y)*rect.height/2;
        if(document.elementFromPoint(clientX,clientY)!==viewer.renderer.domElement)
          throw new Error('Projected PaperS3 touch is occluded');
        return {clientX,clientY,point};
      },{point:item.point,origin});
      await page.mouse.move(pointer.clientX,pointer.clientY);
      // Prepare the real target first so the idle cadence is sampled directly
      // before input, without counting queued output from startup.
      afterSeq=await waitForIdleInputPolling((await events()).at(-1)?.seq||afterSeq,'touch');
      downAt=performance.now();await page.mouse.down();
      try{await holdButton();}finally{await page.mouse.up();}upAt=performance.now();
    }else{
      pointer=await ui.evaluate(findPublicButtonPointerTarget,{componentId:item.component,origin});
      await page.mouse.move(pointer.clientX,pointer.clientY);
      const verified=await ui.evaluate(({clientX,clientY,component})=>{
        const canvas=buttonShell.viewer.renderer.domElement;
        return document.elementFromPoint(clientX,clientY)===canvas
          &&buttonShell.viewer.pick({clientX,clientY})?.component.path===component;
      },pointer);
      assert.ok(verified,`${device}/${item.component} pointer target changed before the real mouse press`);
      downAt=performance.now();await page.mouse.down();
      try{await holdButton();}finally{await page.mouse.up();}upAt=performance.now();
    }
    let modelEvents;
    if(device==='paperdiy'){
      modelEvents=await ui.evaluate(start=>buttonControlEvents.slice(start),controlsBefore);
      // Retain both host edges even if the original GPIO observer times out.
      report.pending_input={id:item.id,method,keyboard:key,dom_key:domKey,pointer,after_seq:afterSeq,
        requested_hold_ms:holdMs,observed_hold_ms:upAt-downAt,model_events:modelEvents};
    }
    if(item.mode==='driver-edges'||item.mode==='touch-edges'){
      pressed??=await waitForPress();
      released=await observe(row=>row.kind==='state'&&row.button===item.id&&row.pressed===false&&row.seq>pressed.seq,`${item.id} released`);
    }else event=await observe(row=>row.kind==='event'&&row.button===item.id&&row.seq>afterSeq
      &&['wasPressed','wasClicked','wasHold'].includes(row.method),`${item.id} PMIC event`);
    const heartbeat=await observe(row=>row.kind==='heartbeat'&&row.seq>(released?.seq||event?.seq||0)
      &&row.states[item.id]===false,`${item.id} released heartbeat`);
    modelEvents??=await ui.evaluate(start=>buttonControlEvents.slice(start),controlsBefore);
    check(`${method}-${item.id}-actual-model-down-and-up`,modelEvents.length===2&&modelEvents[0].down===true
      &&modelEvents[1].down===false&&modelEvents[0].id===item.id&&modelEvents[1].id===item.id,modelEvents);
    if(item.mode==='touch-edges')check('gt911-original-logical-coordinates',
      ['x','y'].every(axis=>Math.abs(modelEvents[0][axis]-item.point[axis])<=2
        &&Math.abs(pressed[axis]-modelEvents[0][axis])<=1),{pressed,model:modelEvents[0]});
    const input={...item,method,keyboard:key,dom_key:domKey,pointer,model_events:modelEvents,
      requested_hold_ms:holdMs,observed_hold_ms:upAt-downAt,
      model_hold_ms:modelEvents[1].observed_at_ms-modelEvents[0].observed_at_ms,
      after_seq:afterSeq,pressed,released,event,heartbeat};
    report.input_cases.push(input);check(`guest-${method}-${item.id}-${item.mode}`,true,input);
    delete report.pending_input;
  }
  await ui.evaluate(()=>buttonRun.runner.interrupt());
  await ui.waitForFunction(()=>!buttonRun.runner.busy,{}, {timeout:30000});
  report.execution=await ui.evaluate(()=>({output:buttonRun.output,phases:buttonRun.phases,result:buttonRun.result,error:buttonRun.error}));
  check('probe-interrupt-returned-through-raw-repl',!report.execution.error&&report.execution.result?.interrupted===true,report.execution.phases);
  report.running=await ui.evaluate(()=>buttonRuntime.evidence());
  await page.screenshot({path:resolve(out,'buttons.png'),fullPage:true});
  await ui.locator('#stopBtn').click();
  await ui.waitForFunction(()=>buttonRuntime.status==='stopped',{}, {timeout:30000});
  report.stopped=await ui.evaluate(()=>buttonRuntime.evidence());
  const cleanup=report.stopped.cleanup;
  check('normal-browser-worker-cleanup',cleanup?.gracefulExit&&cleanup.exitCode===0&&cleanup.workersAtExit===0
    &&cleanup.disposal?.workersTerminatedByDispose===0&&cleanup.engineOwnership?.engineFinalizationAcknowledged===true&&cleanup.engineOwnership.engineNormalTerminations===1
    &&cleanup.engineOwnership.engineFallbackTerminations===0,cleanup);
  report.worker_targets=await workers.waitUntilClosed({minimumObserved:cleanup.workersCreated+1,timeoutMs:120000});
  check('actual-worker-targets-disappeared',report.worker_targets.ok,report.worker_targets);
  check('browser-page-free-of-errors',errors.length===0,errors);
  report.status='PASS';
}catch(error){
  report.failure=String(error?.stack||error);
  if(page&&ui&&!page.isClosed()){
    report.failure_state=await ui.evaluate(()=>({output:globalThis.buttonRun?.output,error:globalThis.buttonRun?.error,
      evidence:globalThis.buttonRuntime?.evidence(),banner:document.querySelector('#errorBanner')?.textContent})).catch(()=>null);
    report.failure_stopped_evidence=await ui.evaluate(async()=>{
      const runtime=globalThis.buttonRuntime;if(!runtime)return null;
      await runtime.stop();
      const evidence=runtime.evidence(),frame=evidence.last_frame;
      const {pixels,...frameSummary}=frame||{};
      return {session_id:evidence.session_id,console_epoch:evidence.console_epoch,status:runtime.status,
        stopped_at:evidence.stopped_at,receipt:evidence.receipt,cleanup:evidence.cleanup,
        machine_events:evidence.machine_events,last_frame:frame?frameSummary:null};
    }).catch(error=>({capture_error:String(error?.message||error)}));
    report.failure_worker_targets=await workers?.waitUntilClosed({minimumObserved:1,timeoutMs:30000}).catch(()=>null);
  }
  throw error;
}finally{
  report.finished_at=new Date().toISOString();await writeFile(resolve(out,'report.json'),JSON.stringify(report,null,2)+'\n');
  await workers?.detach();await browser?.close();await new Promise(resolve=>server?server.close(resolve):resolve());
}
console.log(`${device} public-model/UIFlow button validation passed`);
