// Publication gate: each public default editor and buttons, then fixed examples.
// Compilation and another image's results never grant browser admission.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {validateQemuBrowserProfiles, ATOM_MATRIX_WORKBENCH_FLASH_SHA256,
  ATOM_MATRIX_ICOUNT_MAX_PER_CPU_NS} from '../web/public-qemu-profiles.js';
import {validateUIFlowWorkbenchRegistry} from '../web/public-uiflow-firmware.js';
import {getBrowserProfile} from '../web/public-browser-runtime.js';
import {PUBLIC_QEMU_BUTTON_CASES} from './public_qemu_button_cases.mjs';
import {STOPWATCH_STOCK_FIXTURES} from './public_stopwatch_fixtures.mjs';
import {TAB5_C6_ARCHIVE_SHA256,TAB5_STOCK_FIXTURES} from './public_tab5_fixtures.mjs';

const repo=resolve(dirname(fileURLToPath(import.meta.url)),'../..');
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
export const PUBLIC_QEMU_GATE_PHASES=Object.freeze(['all','uiflow','editor','buttons','fixed']);
const corematrixStockScript='test_public_qemu_corematrix_stock.mjs';
const lanes=['uiflow-editor','uiflow-buttons','cardputer-keyboard','stackchan-body-touch','fixed','esp32sim'];
const esp32simFixtures={
  cores3:[
    {example:'display',firmwareSHA256:'44c7912db911b32efb994e43bbb4ff7164265111e6c5efcfa8867bd86e2ff4c8'},
    {example:'touch',firmwareSHA256:'a3b1a46231ade128d44c0f1394febcadcb236d86d68ab67008fc19ab4be48c27'},
    {example:'uiflow',firmwareSHA256:'1324f12d3ddd5392f47a9eff537f9ce0b01a8e6e36d829b6bd22cdf82d2c1264'},
  ],
};

export function publicQemuGateWorkers(value,{ci=false}={}){
  assert.ok(value===undefined||value==='1'||value==='2','M5_QEMU_GATE_WORKERS must be exactly 1 or 2');
  const workers=value===undefined?1:Number(value);
  assert.ok(!ci||workers===1,'CI requires M5_QEMU_GATE_WORKERS=1');
  return workers;
}

/** Each callback owns one case through report and cleanup. Record every
 * independent result, retain the first blocking failure and drain all workers. */
export async function schedulePublicQemuGate(cases,{workers=1,runCase}={}){
  assert.ok(workers===1||workers===2,'Gate workers must be 1 or 2');
  assert.ok(Array.isArray(cases)&&cases.length&&typeof runCase==='function','Gate cases and callback required');
  assert.ok(cases.every(item=>typeof item.device==='string'&&lanes.includes(item.lane)),'Unknown scheduled gate case');
  const rows=cases.map(item=>({...item,status:'NOT RUN'}));
  let firstFailure=null,active=0,maxActive=0;
  for(const phase of ['esp32sim','uiflow','fixed']){
    const byDevice=new Map();
    cases.forEach((item,index)=>{
      const casePhase=['esp32sim','fixed'].includes(item.lane)?item.lane:'uiflow';
      if(casePhase!==phase)return;
      if(!byDevice.has(item.device))byDevice.set(item.device,[]);
      byDevice.get(item.device).push(index);
    });
    const groups=[...byDevice.values()];let nextGroup=0;
    async function worker(workerId){
      while(true){
        const group=groups[nextGroup++];if(!group)return;
        for(const index of group){
          const item=cases[index],row=rows[index];
          Object.assign(row,{status:'RUNNING',worker:workerId,phase});
          active++;maxActive=Math.max(maxActive,active);
          const noteFailure=error=>{
            if (!item.diagnostic) firstFailure??={case_index:index,...item,worker:workerId,phase,
              error:String(error?.message||error).slice(0,2000)};
          };
          try{
            const result=await runCase({...item},{index,worker:workerId,phase,noteFailure});
            Object.assign(row,result,item,{worker:workerId,phase,status:result?.status});
            if(row.status==='NOT RUN')noteFailure(new Error(row.not_run_reason||'Guest did not start'));
            else if(row.status!=='PASS')throw new Error(row.error||'Gate callback did not return PASS');
          }catch(error){
            row.status='FAIL';row.error=String(error?.message||error).slice(0,2000);
            noteFailure(error);
          }finally{active--;}
        }
      }
    }
    // Never let one rejection finish the parent while the other child is live.
    const completed=await Promise.allSettled(Array.from({length:Math.min(workers,groups.length)},(_,i)=>worker(i+1)));
    for(const result of completed)if(result.status==='rejected')
      firstFailure??={case_index:null,phase,error:String(result.reason?.message||result.reason).slice(0,2000)};
  }
  return {workers,max_active_children:maxActive,first_failure:firstFailure,cases:rows,
    all_passed:!firstFailure&&rows.every(row=>row.status==='PASS'||row.diagnostic&&row.status==='FAIL')};
}

/** One explicit export/image/input path for every gate child. Standalone
 * runners retain diagnostic overrides; a publication case cannot inherit them. */
export function publicQemuGateChildEnvironment(parent,item,{site,basePath,output}){
  const chrome=parent.M5_WASM_CHROME||parent.M5_CHROME||'';
  return {...parent,M5_PUBLIC_SITE:site,M5_PUBLIC_BASE_PATH:basePath,M5_PUBLIC_QEMU_OUT:output,M5_QEMU_DEVICE:item.device,
    M5_QEMU_EXAMPLE:item.example||'',M5_UIFLOW_SMOKE_ONLY:'',M5_UIFLOW_GUEST_RESET:'',M5_PUBLIC_UI:'1',M5_PUBLIC_URL:'',
    M5_QEMU_UPLOAD:'',M5_QEMU_CLOCK_DIVISOR:'',M5_QEMU_FRAME_DIAGNOSTIC:'',
    M5_CARDPUTER_KEYBOARD_IRQ:item.lane==='cardputer-keyboard'?'1':'',
    M5_QEMU_BUTTON_HOLD_MS:'250',M5_WASM_CHROME:chrome,M5_CHROME:chrome};
}

/** Bind each actual child report to this test source, export and runtime.
 * Different runner receipt layouts are explicit; missing fields fail closed. */
export function validatePublicQemuGateResult(item,result,{workbenchRegistry,wasmSHA256,siteManifestSHA256,testScriptSHA256}){
  const provenance=result.provenance;
  assert.equal(provenance?.site_manifest_sha256,siteManifestSHA256,'Gate cannot inherit another export result');
  assert.equal(provenance?.test_script?.path,'platform/tests/'+item.script,'Gate child control script path mismatch');
  assert.equal(provenance?.test_script?.sha256,testScriptSHA256,'Gate child control script SHA mismatch');
  const runtimeArtifact=item.device==='corematrix'
    ? provenance?.c61_runtime_assets?.['qemu-system-riscv32.wasm']
    : provenance?.runtime_assets?.['qemu-system-xtensa.wasm'];
  assert.equal(runtimeArtifact?.sha256,wasmSHA256,'Gate cannot inherit another runtime result');
  if(item.lane==='fixed')return;
  assert.ok(['uiflow-editor','uiflow-buttons','stackchan-body-touch','cardputer-keyboard'].includes(item.lane),'Unknown workbench lane');
  const expected=workbenchRegistry.profiles.find(row=>row.deviceId===item.device);
  assert.ok(expected,'Gate workbench identity missing');
  const receipt=item.lane==='cardputer-keyboard'?result.initial?.evidence?.receipt
    :item.lane==='uiflow-buttons'?result.running?.receipt:result.initial?.receipt;
  assert.equal(receipt?.deviceId,item.device,'Gate child device mismatch');
  assert.equal(receipt?.firmwareSha256,expected.firmwareSHA256,'Gate requires the exact default workbench image');
  assert.equal(receipt?.wasmSha256,wasmSHA256,'Gate cannot inherit another runtime receipt');
  const cap=item.device==='atom-matrix'&&expected.firmwareSHA256===ATOM_MATRIX_WORKBENCH_FLASH_SHA256
    ? ATOM_MATRIX_ICOUNT_MAX_PER_CPU_NS : undefined;
  assert.equal(receipt.accelerator?.icountMaxPerCpuNs,cap,'Gate child scheduling binding mismatch');
  if(item.lane==='uiflow-editor')assert.equal(result.smoke_only,false,'Publication requires the full editor runner');
  // Cleanup assertions stay in each source-bound runner. In particular the
  // keyboard runner does not measure a pthread fence with iframe held.
  return receipt;
}

/** Pure planning: no process, browser, firmware or runtime execution. */
export function planPublicQemuGate({manifest,config,registry,runtime,c61Runtime,workbenchRegistry,
  phase='all',devices=[],requireAll=false}){
  assert.ok(PUBLIC_QEMU_GATE_PHASES.includes(phase),'Unknown M5_QEMU_GATE_PHASE');
  assert.ok(Array.isArray(devices)&&new Set(devices).size===devices.length,'Duplicate gate device selection');
  assert.equal(manifest.publication_eligible,true);assert.equal(config.publication_eligible,true);
  assert.deepEqual(manifest.candidate_profiles,[]);assert.deepEqual(config.browser_candidate_profiles,[]);
  validateQemuBrowserProfiles(registry);validateUIFlowWorkbenchRegistry(workbenchRegistry);
  assert.ok(registry.profiles.length&&registry.profiles.some(profile=>profile.deviceId==='cores3'));
  const compiled=new Map([
    ['xtensa-softmmu',runtime.compiled_profiles||runtime.profiles],
    ['riscv32-softmmu',c61Runtime?.compiled_profiles||[]],
  ]);
  assert.ok(registry.profiles.every(profile=>profile.admission==='public'
    && compiled.get(profile.target)?.includes(profile.deviceId)),
  'Only explicitly public, compiled registry boards enter this gate');
  const publicIds=registry.profiles.map(profile=>profile.deviceId);
  assert.deepEqual(workbenchRegistry.profiles.map(row=>row.deviceId).sort(),[...publicIds].sort(),
    'Every exported public board needs its own default workbench identity');
  for(const profile of registry.profiles)assert.ok(PUBLIC_QEMU_BUTTON_CASES[profile.deviceId]?.length,
    `No public button observer case for ${profile.deviceId}`);
  const tab5=getBrowserProfile('tab5',config.browser_esp32sim_profiles||[]);
  const atoms=['atomu','atom-echo'];
  const atomProfiles=new Map(atoms.map(id=>[id,getBrowserProfile(id,config.browser_esp32sim_profiles||[])]));
  for(const id of devices)assert.ok(publicIds.includes(id)||(id==='tab5'&&tab5)||atomProfiles.get(id),`Unadmitted gate device: ${id}`);
  const publicationEligible=phase==='all'&&devices.length===0;
  assert.ok(!requireAll||publicationEligible,'Publication requires every phase and every public board');
  if(requireAll){
    const available=config.browser_esp32sim_profiles||[];
    assert.ok(available.includes('m5stack-cores3')&&available.includes('m5stack-cardputer-adv'),
      'Publication requires the mixed export with the esp32sim runtime');
    assert.ok(publicIds.includes('corematrix'),'Publication requires the CoreMatrix C61 QEMU runtime');
    const corematrix=getBrowserProfile('corematrix',available);
    assert.ok(corematrix&&!corematrix.preferQemu,'Publication requires the CoreMatrix esp32sim default');
    assert.ok(tab5&&!tab5.preferQemu,'Publication requires the esp32sim Tab5 runtime');
    for(const [id,profile] of atomProfiles)assert.ok(profile?.probeSha256&&!profile.preferQemu,
      `Publication requires the esp32sim ${id} runtime`);
  }
  if(publicationEligible)assert.equal(config.browser_wallclock_example,true,
    'Publication retains the independent CoreS3 SDK fixed example');
  const priority={'atom-matrix':0,'stickc-plus':1,'cardputer-adv':2,cores3:3};
  const profiles=registry.profiles.filter(profile=>!devices.length||devices.includes(profile.deviceId))
    .sort((a,b)=>(priority[a.deviceId]??4)-(priority[b.deviceId]??4));
  const defaults=new Map(profiles.flatMap(profile=>{
    const esp=getBrowserProfile(profile.deviceId,config.browser_esp32sim_profiles||[]);
    return esp&&!esp.preferQemu?[[profile.deviceId,esp]]:[];
  }));
  const cases=[];
  if(['all','fixed'].includes(phase))for(const [device,profile] of atomProfiles){
    if(profile&&(!devices.length||devices.includes(device)))cases.push({lane:'esp32sim',device,
      example:'audio-and-button',firmwareSHA256:profile.probeSha256,fixtureId:device,
      script:'test_public_esp32sim_board_guest.mjs'});
  }
  if(['all','fixed'].includes(phase))for(const [device,profile] of defaults){
    if(device==='corematrix'){
      assert.match(profile.referenceSha256,/^[a-f0-9]{64}$/,'CoreMatrix needs pinned stock firmware');
      cases.push({lane:'esp32sim',device,example:'stock-v2.5.4',firmwareSHA256:profile.referenceSha256,
        script:corematrixStockScript});
      continue;
    }
    const fixtures=esp32simFixtures[device];
    if(fixtures)for(const fixture of fixtures)cases.push({lane:'esp32sim',device,...fixture,script:'test_public_esp32sim_guest.mjs'});
    else{
      const qemuProfile=profiles.find(row=>row.deviceId===device);
      assert.equal(profile.probeSha256,qemuProfile.fixture?.firmwareSHA256,`${device} needs a pinned esp32sim input probe`);
      assert.match(profile.probeSha256,/^[a-f0-9]{64}$/,`${device} needs an esp32sim input probe`);
      cases.push({lane:'esp32sim',device,example:'probe',firmwareSHA256:profile.probeSha256,
        script:'test_public_esp32sim_board_guest.mjs',
        ...(device==='cardputer-adv'?{keyboardCases:qemuProfile.fixture.keyboardOracle.cases.length}:{})});
    }
  }
  if(defaults.has('stopwatch')){
    const script='test_public_esp32sim_stopwatch_guest.mjs';
    if(['all','fixed'].includes(phase))for(const {example,firmwareSHA256} of STOPWATCH_STOCK_FIXTURES)
      cases.push({lane:'esp32sim',device:'stopwatch',example,firmwareSHA256,script});
    if(['all','uiflow','editor'].includes(phase)){
      const {firmwareSHA256}=workbenchRegistry.profiles.find(row=>row.deviceId==='stopwatch');
      cases.push({lane:'esp32sim',device:'stopwatch',example:'uiflow-editor',firmwareSHA256,script});
    }
  }
  if(defaults.has('cardputer')&&['all','uiflow','buttons'].includes(phase)){
    const {firmwareSHA256}=workbenchRegistry.profiles.find(row=>row.deviceId==='cardputer');
    cases.push({lane:'esp32sim',device:'cardputer',example:'full-keyboard',firmwareSHA256,
      script:'test_public_cardputer_k132_keyboard_guest.mjs'});
  }
  if(defaults.has('stickc-plus2')){
    const device='stickc-plus2',script='test_public_esp32sim_stick_plus2_guest.mjs';
    if(['all','fixed'].includes(phase))cases.push({lane:'esp32sim',device,script,example:'stock-v2.5.3',
      firmwareSHA256:'6c785ba315d9e139ddc22acb7ed2a6fab4a74f17140fd4fc42c427665fbe32c3'});
    if(['all','uiflow','buttons'].includes(phase)){
      const {firmwareSHA256}=workbenchRegistry.profiles.find(row=>row.deviceId===device);
      cases.push({lane:'esp32sim',device,script,example:'peripherals',firmwareSHA256});
    }
  }
  if(defaults.has('stackchan')){
    const device='stackchan';
    const script='test_public_esp32sim_stackchan_guest.mjs';
    const {firmwareSHA256}=workbenchRegistry.profiles.find(row=>row.deviceId===device);
    if(['all','fixed'].includes(phase))cases.push({lane:'esp32sim',device,example:'continuous-servo',
      fixtureId:'stackchan-servo',firmwareSHA256:defaults.get(device).probeSha256,script:'test_public_esp32sim_board_guest.mjs'});
    if(['all','uiflow','editor'].includes(phase))
      cases.push({lane:'esp32sim',device,example:'uiflow-editor',firmwareSHA256,script});
    if(['all','uiflow','buttons'].includes(phase))for(const example of ['uiflow-buttons','body-touch'])
      cases.push({lane:'esp32sim',device,example,firmwareSHA256,script});
  }
  for(const device of ['paperdiy','papers3','papermono','papercolor']){
    if(!defaults.has(device))continue;
    const script='test_public_esp32sim_paper_guest.mjs';
    const {firmwareSHA256}=workbenchRegistry.profiles.find(row=>row.deviceId===device);
    if(['all','uiflow','editor'].includes(phase))
      cases.push({lane:'esp32sim',device,example:'uiflow-editor',firmwareSHA256,script});
    if(['all','uiflow','buttons'].includes(phase))
      cases.push({lane:'esp32sim',device,example:'uiflow-buttons',firmwareSHA256,script});
    if(device!=='paperdiy'&&['all','uiflow'].includes(phase))
      cases.push({lane:'esp32sim',device,example:'rtc',firmwareSHA256,script});
  }
  if(tab5&&!tab5.preferQemu&&['all','fixed'].includes(phase)&&(!devices.length||devices.includes('tab5'))){
    for(const {id,example,firmwareSHA256} of TAB5_STOCK_FIXTURES)
      cases.push({lane:'esp32sim',device:'tab5',example,firmwareSHA256,fixtureId:id,
        script:'test_public_esp32sim_board_guest.mjs'});
  }
  const qemuStart=cases.length;
  // Adjacent editor/button results keep per-board progress reviewable.
  for(const profile of profiles){
    if(['all','uiflow','editor'].includes(phase))cases.push({lane:'uiflow-editor',device:profile.deviceId,script:'test_public_uiflow_guest.mjs'});
    if(['all','uiflow','buttons'].includes(phase))cases.push({lane:'uiflow-buttons',device:profile.deviceId,script:'test_public_qemu_buttons_guest.mjs'});
    if(profile.deviceId==='cardputer-adv'&&['all','uiflow','buttons'].includes(phase))
      cases.push({lane:'cardputer-keyboard',device:'cardputer-adv',script:'test_public_uiflow_cardputer_keyboard_guest.mjs'});
    if(profile.deviceId==='stackchan'&&['all','uiflow','buttons'].includes(phase))
      cases.push({lane:'stackchan-body-touch',device:'stackchan',script:'test_public_stackchan_body_touch_guest.mjs'});
  }
  if(['all','fixed'].includes(phase))for(const profile of profiles){
    if(profile.deviceId==='cores3')for(const example of ['stock-reference',...(config.browser_wallclock_example?['wallclock-candidate']:[])])
      cases.push({lane:'fixed',device:'cores3',example,script:'test_public_qemu_guest.mjs'});
    else cases.push({lane:'fixed',device:profile.deviceId,script:profile.display===null
      ? 'test_public_qemu_headless_guest.mjs':'test_public_qemu_board_guest.mjs'});
  }
  for(const item of cases.slice(qemuStart))if(defaults.has(item.device))item.diagnostic=true;
  return {phase,devices:[...devices],publication_eligible:publicationEligible,cases};
}

export function checkEsp32simCase(item,evidence,{runtime,manifestHash,scriptHash}){
  if(item.script===corematrixStockScript){
    assert.equal(item.device,'corematrix');
    assert.equal(evidence.status,'PASS',evidence.failure);
    assert.equal(evidence.device,item.device);
    assert.equal(evidence.engine,'esp32sim');
    assert.deepEqual(evidence.defaultSelection,{device:item.device,engine:'esp32sim'});
    assert.equal(evidence.provenance?.site_manifest_sha256,manifestHash,'CoreMatrix stock receipt belongs to another export');
    assert.deepEqual(evidence.provenance?.test_script,{path:'platform/tests/'+item.script,sha256:scriptHash});
    assert.equal(evidence.firmware?.sha256,item.firmwareSHA256);
    const receipt=evidence.runtime;
    assert.equal(receipt?.deviceId,item.device);
    assert.equal(receipt?.profile,'m5stack-corematrix');
    assert.equal(receipt?.sourceCommit,runtime.source.commit);
    assert.equal(receipt?.wasmSha256,runtime.wasm.sha256);
    assert.equal(receipt?.romSha256,runtime.extra_roms.esp32c61.sha256);
    assert.equal(receipt?.firmwareInputSha256,item.firmwareSHA256);
    assert.match(evidence.firmware.flashSha256,/^[a-f0-9]{64}$/);
    assert.equal(receipt?.firmwareRuntimeSha256,evidence.firmware.flashSha256);
    assert.equal(receipt.stockRepl,true);
    assert.equal(evidence.worker_targets?.observed,1);
    assert.equal(evidence.worker_targets?.live,0);
    const interaction=evidence.interaction;
    assert.equal(interaction?.stock?.litPixels,36);
    assert.equal(interaction?.usbTX?.payloadBytes,216);
    assert.equal(interaction?.frames?.length,9);
    assert.equal(interaction?.quickstart?.litPixels,38);
    return;
  }
  assert.equal(evidence.manifestSha256,manifestHash,'esp32sim receipt belongs to another export');
  assert.equal(evidence.scriptSha256,scriptHash,'esp32sim receipt belongs to another test script');
  assert.deepEqual(evidence.runtime,runtime,'esp32sim receipt belongs to another runtime');
  const boardFixtureId=item.fixtureId||(item.example==='probe'?item.device:null);
  const result=boardFixtureId
    ? evidence.cases.find(row=>row.id===boardFixtureId)
    : evidence.cases.find(row=>row.device===item.device&&row.example===item.example);
  assert.ok(result,`Missing esp32sim guest receipt for ${item.device}/${item.example}`);
  if(boardFixtureId){
    assert.equal(result.status,'PASS',result.failure);
    if(item.device==='tab5'){
      assert.equal(result.inputSha256,item.firmwareSHA256);
      assert.equal(result.observed.create.board,'m5stack-tab5+c6');
      assert.deepEqual(result.observed.dimensions,[720,1280]);
      assert.equal(result.sidecar.archiveSha256,TAB5_C6_ARCHIVE_SHA256);
      assert.equal(result.observed.c6Loads[256],runtime.extra_roms.esp32c6.sha256);
      assert.match(result.sidecar.flashSha256,/^[a-f0-9]{64}$/);
      assert.equal(result.observed.c6Loads[261],result.sidecar.flashSha256);
      assert.deepEqual(result.hostedTransport,{slaveVersion:'2.0.13',request:'0x116',response:'0x216'});
      assert.ok(result.touch.before<150&&result.touch.after>240,'Tab5 launcher must redraw after touch');
    }else assert.equal(result.runtimeFlashSha256,item.firmwareSHA256);
    assert.equal(result.workersBefore?.length,1);
    assert.equal(result.workersAfter?.length,0);
    if(item.example==='audio-and-button'){
      assert.equal(result.observed.create.board,`m5stack-${item.device}`);
      assert.equal(result.inputSha256,item.firmwareSHA256);
      assert.ok(result.microphone?.nonzero>=100&&result.microphone?.peak>10);
      if(item.device==='atom-echo')assert.equal(result.observed.nonzeroAudio,true);
    }
    if(item.device==='atoms3r')assert.deepEqual(result.marker,[0xf800,0x07e0]);
    if(item.keyboardCases)assert.equal(result.keyboardCases,item.keyboardCases);
    if(item.example==='continuous-servo'){
      assert.deepEqual(result.motion.commands.map(row=>row.pose),[0,1,2,3,0,1,2,3]);
      assert.equal(result.motion.reached.filter(Boolean).length,8);
    }
  }else{
    assert.equal(result.result,'PASS',result.failure);
    assert.equal(result.firmwareSha256,item.firmwareSHA256);
    assert.equal(result.workersBefore,1);
    assert.equal(result.workersAfter,0);
    if(item.example==='full-keyboard'){
      assert.equal(result.engine,'esp32sim');
      assert.equal(result.wasmSha256,runtime.wasm.sha256);
      assert.equal(result.keys.length,112);
      for(const method of ['keyboard','pointer']){
        const keys=result.keys.filter(key=>key.method===method);
        assert.deepEqual(keys.map(key=>[key.row,key.col]),Array.from({length:56},
          (_,index)=>[Math.floor(index/14),index%14]));
        assert.ok(keys.every(key=>key.pressed&&key.released&&key.holdMs===250));
        if(method==='pointer')assert.ok(keys.every(key=>key.raycast===`key-${key.code}`));
      }
    }
    if(item.device==='stickc-plus2'){
      assert.equal(result.create.board,'m5stack-stickc-plus2');
      assert.equal(result.create.psram_mb,2);
      assert.equal(result.create.flash_mb,8);
      assert.match(result.frameSha256,/^[a-f0-9]{64}$/);
      if(item.example==='peripherals'){
        assert.deepEqual(result.buttons,['a','b','p'].map(key=>({key,pressed:true,released:true})));
        assert.ok(result.pcm.nonzero>100);
      }
    }
    if(item.script==='test_public_esp32sim_paper_guest.mjs'){
      if(item.example==='uiflow-editor'){
        assert.equal(result.interrupted,true);
        assert.equal(result.rerun,'PAPER_RERUN');
        assert.deepEqual(result.refresh.map(frame=>frame.color),[0xffffff,0,item.device==='papercolor'?0xff0000:0xffffff]);
        assert.ok(result.refresh.every(frame=>/^[a-f0-9]{64}$/.test(frame.sha256)));
      }else if(item.example==='uiflow-buttons'){
        const expected=PUBLIC_QEMU_BUTTON_CASES[item.device].map(spec=>spec.id);
        assert.deepEqual(result.inputs.map(row=>row.id),expected);
        for(const {id,press,release} of result.inputs){
          if(id==='power'){
            assert.equal(press.kind,'event');
            assert.ok(['wasPressed','wasClicked','wasHold'].includes(press.method));
            assert.equal(release.states.power,false);
          }else{
            assert.equal(press.pressed,true);
            assert.equal(release.pressed,false);
          }
        }
      }else assert.equal(result.rtcOutput,item.device==='papers3'
        ? 'PAPER_RTC (2026, 10, 22, 6, 7, 8)' : 'PAPER_RTC (2026, 10, 22, 7, 8, 9)');
    }
    if(item.device==='stackchan'){
      if(item.example==='uiflow-editor'){
        assert.equal(result.interrupted,true);
        assert.equal(result.rerun,'M5_STACKCHAN_RERUN');
        assert.match(result.frameSha256,/^[a-f0-9]{64}$/);
      }else{
        const expected=item.example==='body-touch'?['1:keyboard','1:pointer','2:keyboard','2:pointer','3:keyboard','3:pointer']
          :['power:keyboard','power:pointer'];
        assert.deepEqual(result.inputs.map(row=>`${row.zone||'power'}:${row.method}`),expected);
      }
    }
  }
}

async function run(){
  if(!process.env.M5_PUBLIC_SITE){console.log('SKIP: explicit M5_PUBLIC_SITE public export required');return;}
  const site=resolve(process.env.M5_PUBLIC_SITE);
  const out=resolve(process.env.M5_PUBLIC_QEMU_OUT||resolve(repo,'.work/public-qemu-admitted'));
  assert.ok(out.startsWith(resolve(repo,'.work')+'/'),'raw browser evidence must stay in ignored .work');
  await mkdir(out,{recursive:false});
  const report={kind:'public-qemu-every-admitted-board-gate',started_at:new Date().toISOString(),
    cases:[],status:'FAIL',publication_eligible:false,hardware_validation:'NOT RUN',
    gate_script_sha256:digest(await readFile(fileURLToPath(import.meta.url)))};
  try{
    const workers=publicQemuGateWorkers(process.env.M5_QEMU_GATE_WORKERS,
      {ci:!!process.env.CI&&process.env.CI!=='false'});
    Object.assign(report,{workers,execution_context:{kind:'functional-only',performance_sample:false,
      max_parallel_guests:workers,isolation:'Independent Node child, Chrome, VM, ephemeral server and output per case',
      ordering:'esp32sim receipt checks, then all QEMU-WASM UIFlow groups, then fixed examples'}});
    const assets={};
    async function json(path){const bytes=await readFile(resolve(site,path));assets[path]={bytes:bytes.length,sha256:digest(bytes)};return JSON.parse(bytes);}
    const manifest=await json('public-site-manifest.json'),config=await json('platform/web/site-config.json');
    const basePath=manifest.base_path;
    assert.match(basePath,/^\/(?:[A-Za-z0-9._-]+\/)*$/,'The export must declare its mount path');
    const registry=await json('platform/web/qemu-browser-profiles.json'),runtime=await json('platform/runtime/qemu/runtime.json');
    const c61Runtime=registry.profiles.some(row=>row.target==='riscv32-softmmu')
      ? await json('platform/runtime/qemu-c61/runtime.json') : null;
    const workbenchRegistry=await json('platform/web/uiflow-workbench-profiles.json');
    Object.assign(report,{assets,wasm_sha256:runtime.assets?.wasm?.sha256});
    if(c61Runtime)report.c61_wasm_sha256=c61Runtime.assets.wasm.sha256;
    const plan=planPublicQemuGate({manifest,config,registry,runtime,c61Runtime,workbenchRegistry,
      phase:process.env.M5_QEMU_GATE_PHASE||'all',
      devices:process.env.M5_QEMU_GATE_DEVICES?process.env.M5_QEMU_GATE_DEVICES.split(','):[],
      requireAll:process.env.M5_QEMU_GATE_REQUIRE_ALL==='1'});
    const espCases=plan.cases.filter(item=>item.lane==='esp32sim');
    const espRuntime=espCases.length?await json('platform/runtime/esp32sim/runtime.json'):null;
    const espReports=new Map();
    if(espRuntime){
      report.esp32sim_wasm_sha256=espRuntime.wasm.sha256;
      const inputs=[
        [corematrixStockScript,process.env.M5_ESP32SIM_COREMATRIX_EVIDENCE],
        ['test_public_esp32sim_guest.mjs',process.env.M5_ESP32SIM_ACCEPTANCE_EVIDENCE],
        ['test_public_esp32sim_board_guest.mjs',process.env.M5_ESP32SIM_BOARD_EVIDENCE],
        ['test_public_esp32sim_stopwatch_guest.mjs',process.env.M5_ESP32SIM_STOPWATCH_EVIDENCE],
        ['test_public_esp32sim_stackchan_guest.mjs',process.env.M5_ESP32SIM_STACKCHAN_EVIDENCE],
        ['test_public_esp32sim_paper_guest.mjs',process.env.M5_ESP32SIM_PAPER_EVIDENCE],
        ['test_public_cardputer_k132_keyboard_guest.mjs',process.env.M5_CARDPUTER_K132_EVIDENCE],
        ['test_public_esp32sim_stick_plus2_guest.mjs',process.env.M5_STICK_PLUS2_EVIDENCE],
      ];
      for(const [script,path] of inputs){
        try{
          assert.ok(path,`Release validation requires the ${script} receipt`);
          const bytes=await readFile(path);
          espReports.set(script,{data:JSON.parse(bytes),sha256:digest(bytes),bytes:bytes.length});
        }catch(error){espReports.set(script,{error});}
      }
    }
    Object.assign(report,{phase:plan.phase,selected_devices:plan.devices,full_scope:plan.publication_eligible,
      expected_cases:plan.cases.length,case_plan_sha256:digest(JSON.stringify(plan.cases)),
      lane_counts:Object.fromEntries(lanes.map(lane=>[lane,plan.cases.filter(row=>row.lane===lane).length])),
    });
    // Prepare all paths and source identities before any child can start.
    // Callback dispatch then reaches spawn without an intervening async gap.
    const scriptHashes=new Map();
    for(const item of plan.cases){
      if(!scriptHashes.has(item.script))scriptHashes.set(item.script,digest(await readFile(resolve(repo,'platform/tests',item.script))));
      await mkdir(resolve(out,item.lane),{recursive:true});
    }
    const scheduled=await schedulePublicQemuGate(plan.cases,{workers,runCase:async (item,{noteFailure})=>{
      const output=resolve(out,item.lane,item.device+(item.example?'-'+item.example:''));
      const env=publicQemuGateChildEnvironment(process.env,item,{site,basePath,output});
      const row={...item,status:'FAIL',started_at:new Date().toISOString(),
        test_script_sha256:scriptHashes.get(item.script)};
      try{
        if(item.lane==='esp32sim'){
          const evidence=espReports.get(item.script);
          if(evidence.error){
            row.status='NOT RUN';
            row.not_run_reason=String(evidence.error.message).slice(0,600);
            return row;
          }
          Object.assign(row,{report_sha256:evidence.sha256,report_bytes:evidence.bytes});
          checkEsp32simCase(item,evidence.data,{runtime:espRuntime,
            manifestHash:assets['public-site-manifest.json'].sha256,scriptHash:row.test_script_sha256});
          row.status='PASS';
          return row;
        }
        const code=await new Promise(done=>{
          let child;
          try{child=spawn(process.execPath,[resolve(repo,'platform/tests',item.script)],{cwd:repo,env,stdio:'inherit'});}
          catch(error){noteFailure(error);done({code:null,signal:null,error});return;}
          let launchError=null;
          child.once('error',error=>{launchError=error;noteFailure(error);});
          child.once('close',(code,signal)=>{
            if(launchError||code!==0)noteFailure(launchError||new Error(`${item.lane}/${item.device}/${item.example||'default'} guest runner failed`));
            done({code,signal,error:launchError});
          });
        });
        row.exit_code=code.code;row.exit_signal=code.signal;
        if(code.error){
          row.status='NOT RUN';
          row.not_run_reason=String(code.error.message).slice(0,600);
          return row;
        }
        const raw=await readFile(resolve(output,'report.json')),result=JSON.parse(raw);
        Object.assign(row,{status:result.result||result.status,report_sha256:digest(raw),report_bytes:raw.length});
        assert.equal(code.code,0,`${item.lane}/${item.device}/${item.example||'default'} guest runner failed`);
        assert.equal(row.status,'PASS',`${item.lane}/${item.device} guest did not pass`);
        const executionRuntime=item.device==='corematrix'?c61Runtime:runtime;
        validatePublicQemuGateResult(item,result,{workbenchRegistry,wasmSHA256:executionRuntime.assets.wasm.sha256,
          siteManifestSHA256:assets['public-site-manifest.json'].sha256,testScriptSHA256:row.test_script_sha256});
      }catch(error){noteFailure(error);row.status='FAIL';row.error=String(error?.message||error).slice(0,2000);}
      finally{row.finished_at=new Date().toISOString();}
      return row;
    }});
    const counts=diagnostic=>Object.fromEntries(['PASS','FAIL','NOT RUN'].map(status=>[status,
      scheduled.cases.filter(row=>Boolean(row.diagnostic)===diagnostic&&row.status===status).length]));
    Object.assign(report,{cases:scheduled.cases,first_failure:scheduled.first_failure,
      blocking_counts:counts(false),diagnostic_counts:counts(true),
      max_active_children:scheduled.max_active_children,
      completed_cases:scheduled.cases.filter(row=>row.status==='PASS'||row.status==='FAIL').length,
      not_run_cases:scheduled.cases.filter(row=>row.status==='NOT RUN').length});
    if(!scheduled.all_passed)throw new Error(scheduled.first_failure?.error||'A planned diagnostic did not run');
    report.publication_eligible=plan.publication_eligible&&scheduled.cases.length===plan.cases.length&&scheduled.all_passed;
    report.status=plan.publication_eligible?'PASS':'DIAGNOSTIC_PASS';
  }catch(error){report.error=String(error?.message||error).slice(0,2000);throw error;}
  finally{
    report.finished_at=new Date().toISOString();
    await writeFile(resolve(out,'report.json'),JSON.stringify(report)+'\n');
  }
  console.log(`${report.cases.length} independent browser guest cases: ${report.status}`);
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))await run();
