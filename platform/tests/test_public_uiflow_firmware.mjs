import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {composeUIFlowWorkbenchImage, validateUIFlowWorkbenchRegistry, resolveUIFlowWorkbenchProfile,
  getUIFlowWorkbenchExample, getUIFlowWorkbenchFirmware, UIFLOW_WORKBENCH_READY} from '../web/public-uiflow-firmware.js';
import {validateQemuBrowserProfiles, resolveQemuFirmwareProfile, validateQemuRuntimeRequirements, buildQemuArguments,
  clearQemuFirmwareExecutionBinding, QEMU_ONE_INSN_RUNTIME_PATCH, QEMU_ICOUNT_FAIRNESS_RUNTIME_PATCH} from '../web/public-qemu-profiles.js';
import {planPublicQemuGate, publicQemuGateChildEnvironment, validatePublicQemuGateResult, PUBLIC_QEMU_GATE_PHASES,
  checkEsp32simCase, publicQemuGateWorkers, schedulePublicQemuGate} from './test_public_qemu_admitted_boards.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const registry = validateUIFlowWorkbenchRegistry(JSON.parse(await fs.readFile(path.join(root, 'platform/web/uiflow-workbench-profiles.json'))));
const qemu = validateQemuBrowserProfiles(JSON.parse(await fs.readFile(path.join(root, 'platform/web/qemu-browser-profiles.json'))));
const originalQemu = structuredClone(qemu);
// Exact workbench Flash admission is an explicit per-image policy, never a
// blanket rule for this chip or an unknown/new firmware revision.
const EXACT_S3_WORKBENCH_FLASH = Object.freeze({
  "stopwatch": "5a7fb2941c2dfa7b17ca57defa5ea857191e64daeb774d05da5cd427cd45fe2a",
  "sticks3": "43855f0144edec8fafc4525ac6c8e30b01e2386d7b7f282ddb92833d792932fc",
  "atoms3": "8252177a41539523b8fcdd49c3d2bb0835c5087d76ab9cbe563051b44074e1ab",
  "atoms3-lite": "5c06f621bd765980f8ac274760b5648df58f3828d647f9d13acf77fb4d9601e8",
  "atoms3r": "babc0e35df7677a469e8829ac98eb465a6565d431182c0c6ff812df0c50be45a",
  "cores3": "b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49",
  "cardputer-adv": "b6255f6af5ad10236380eae09a76b44ca174b5c4de391aef16413bdc590952bd",
  "cardputer": "220add58feadeb6087593bf9e6c078e51a3541a0c6b80be8460559d51db12fd8",
  "stamplc": "0b2b9b4f69dba03a7f764499555bdbf5d2e608c9c1c6496369e8d520186fcb5d",
  "stackchan": "8ed58bd2c21ccb811fcef5ffbce902ebe3a8eea7cb005d641a4c3ecf54df0394",
  "papercolor": "c4486aba3d494048a8dd9e464a610bce0d19369b51ae814f2f221ddc630b6b34",
  "papermono": "f03a6fccab31e3f3b1a3c83aabff6953f822744b5672e5b46df2ee7e57b5a9f0",
  "papers3": "4eb25cbc42d72a644d1b6c06971cf5c7d9bc3c2951024d1c122bda9bf3cb39aa",
  "paperdiy": "f2b52d72b9bdc8d439695aaa835a09fa6c8d29d81f586de1ff491029a253acc9"
});
const EXACT_S3_WORKBENCH_MAIN = 'a109d9c11c09b4aa649e1a0a2d0929136fe7083f75bf2452e9c17b57f8b13ab0';
const CORE_S3_LVGL_WORKBENCH_MAIN = '12ae78c798dc3f36d2e35d5a7927e403ff46131bd3437870552fa953476c6e06';
const CORE_S3_UNPATCHED_WORKBENCH_FLASH = '52f38f562f6e3749357a2ed4834efd72d16870046ea052f2f31691743cb5384d';
const STANDARD_TCI_PAPER_WORKBENCH = new Set(['papers3','paperdiy']);
assert.deepEqual(Object.keys(EXACT_S3_WORKBENCH_FLASH).sort(),registry.profiles
  .filter(row=>qemu.profiles.find(profile=>profile.deviceId===row.deviceId)?.chip==='esp32s3')
  .map(row=>row.deviceId).sort(),'a new S3 workbench needs explicit image/policy review');

assert.deepEqual(registry.profiles.map(row => row.deviceId).sort(), qemu.profiles
  .filter(row => row.admission === 'public' || row.firmwareProfiles?.some(variant => variant.fixture === 'uiflow-workbench-v1'))
  .map(row => row.deviceId).sort());
for (const row of registry.profiles) {
  const profile = qemu.profiles.find(profile => profile.deviceId === row.deviceId);
  for (const source of Object.values(row.files)) {
    const bytes = await fs.readFile(path.join(root, source.path));
    assert.equal(bytes.toString('utf8'), source.text); assert.equal(bytes.length, source.bytes); assert.equal(sha(bytes), source.sha256);
  }
  assert.equal(row.files['boot.py'].path.endsWith('/boot_native.py'), profile.fixture.sources?.['boot.py']?.path.endsWith('/core2_boot.py') === true);
  if (row.deviceId === 'cores3') {
    assert.equal(row.files['main.py'].sha256, CORE_S3_LVGL_WORKBENCH_MAIN);
    assert.equal(row.files['candidate_lvgl_loop.py'].path, 'tests/browser-qemu/cores3_lvgl_wallclock/candidate_lvgl_loop.py');
  } else {
    assert.deepEqual(Object.keys(row.files), ['boot.py','main.py']);
    assert.equal(row.files['main.py'].text, 'import M5\n\nM5.begin()\nprint("M5_UIFLOW_WORKBENCH_READY")\n');
  }
  const resolved = resolveUIFlowWorkbenchProfile(resolveQemuFirmwareProfile(profile, row.firmwareSHA256), row.firmwareSHA256, registry);
  assert.equal(resolved.readyMarker, UIFLOW_WORKBENCH_READY); assert.equal(resolved.readyFirmwareSHA256, row.firmwareSHA256);
  if (row.deviceId === 'atom-matrix') {
    assert.deepEqual(resolved.accelerator, {...profile.accelerator, icountMaxPerCpuNs:10000});
    assert.deepEqual(buildQemuArguments(resolved), buildQemuArguments(profile), 'fairness preserves QEMU clock and CPU arguments');
    assert.throws(() => validateQemuRuntimeRequirements(resolved,{source:{patches:[]}}), /required per-CPU icount/);
    assert.throws(() => validateQemuRuntimeRequirements(resolved,{source:{patches:[
      {...QEMU_ICOUNT_FAIRNESS_RUNTIME_PATCH, sha256:'0'.repeat(64)}]}}), /required per-CPU icount/);
    validateQemuRuntimeRequirements(resolved,{source:{patches:[QEMU_ICOUNT_FAIRNESS_RUNTIME_PATCH]}});
    assert.deepEqual(resolveQemuFirmwareProfile(resolved,'f'.repeat(64)).accelerator, profile.accelerator);
    assert.deepEqual(clearQemuFirmwareExecutionBinding(structuredClone(resolved)).accelerator, profile.accelerator);
  } else if (Object.hasOwn(EXACT_S3_WORKBENCH_FLASH,row.deviceId)) {
    const standardPaper=STANDARD_TCI_PAPER_WORKBENCH.has(row.deviceId);
    assert.equal(row.firmwareSHA256,EXACT_S3_WORKBENCH_FLASH[row.deviceId]);
    assert.equal(resolved.clockDivisor, 1); assert.equal(resolved.oneInsnPerTb, standardPaper?undefined:true);
    assert.equal(resolved.profile, standardPaper?`${row.deviceId}-wasm-uiflow-workbench-wallclock`
      :row.deviceId==='cores3'?'cores3-wasm-uiflow-workbench-lvgl-wallclock-candidate'
      :`${row.deviceId}-wasm-uiflow-workbench-wallclock-oneinsn-candidate`);
    assert.deepEqual(resolved.requiredRuntimePatch, standardPaper?undefined:QEMU_ONE_INSN_RUNTIME_PATCH);
    assert.equal(resolved.firmwareVariant.firmwareSHA256, row.firmwareSHA256);
    assert.equal(resolved.firmwareVariant.sourceSHA256, row.files['main.py'].sha256);
    assert.equal(resolved.firmwareVariant.fixture, 'uiflow-workbench-v1');
    assert.equal(resolved.firmwareVariant.schedulerCandidate, standardPaper?'qemu-tci-wallclock-v1':'qemu-tci-mmio-blocks-v1');
    assert.equal(resolved.accelerator, undefined);
  } else if(row.deviceId==='corematrix'){
    assert.equal(row.firmwareSHA256,'bfe9e28a1ac0795c74d0c25c0619224974bb8ef00d230bc412a26889f23eafe1');
    assert.equal(row.chip,'esp32c61');
    assert.equal(row.board,'esp32c61,m5corematrix=on');
    assert.equal(resolved.profile,'corematrix-wasm-uiflow-workbench');
    assert.equal(resolved.oneInsnPerTb,undefined);
    assert.equal(resolved.firmwareVariant.fixture,'uiflow-workbench-v1');
    assert.equal(resolved.firmwareVariant.sourceSHA256,row.files['main.py'].sha256);
  } else {
    assert.equal(resolved.clockDivisor, profile.clockDivisor, `${row.deviceId} cannot inherit another board's exact execution policy`);
    assert.deepEqual(resolved.accelerator, profile.accelerator);
    assert.equal(resolved.oneInsnPerTb, undefined); assert.equal(resolved.firmwareVariant, undefined);
  }
  assert.deepEqual(profile, qemu.profiles.find(profile => profile.deviceId === row.deviceId), 'resolution must not mutate the base registry');
  assert.deepEqual(resolveUIFlowWorkbenchProfile(profile, 'f'.repeat(64), registry), profile, 'unknown Flash cannot acquire programming readiness');
  const mismatch = structuredClone(profile); mismatch.reference.sha256 = '0'.repeat(64);
  assert.throws(() => resolveUIFlowWorkbenchProfile(mismatch, row.firmwareSHA256, registry), /no matching/);
}
const cores3 = qemu.profiles.find(profile => profile.deviceId === 'cores3');
const workbench = registry.profiles.find(row => row.deviceId === 'cores3');
const displayExample = getUIFlowWorkbenchExample(registry,'cores3','cores3-display');
assert.deepEqual(displayExample, {
  id:'cores3-display', deviceId:'cores3', version:'2.5.5',
  baseUrl:'https://m5burner-cdn.m5stack.com/community/1/1897200000000001950/2122962394541932546/bin/2122962394541932547.bin',
  baseSHA256:'60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833',
  baseBytes:16121856, baseFileCount:17, firmwareSHA256:'565f1de9c87e8fe12f133e64ae6e3c6d32085c46e52269b864ea1cf4604f0927',
  source:{path:'tests/browser-qemu/uiflow_workbench/cores3_display_example.py', bytes:1729,
    sha256:'03869b2d115675642900d900a9bc9c442a75a92b99db05883948876a22cbfe3d'},
});
const displaySource = await fs.readFile(path.join(root,displayExample.source.path));
assert.equal(displaySource.byteLength,displayExample.source.bytes);
assert.equal(sha(displaySource),displayExample.source.sha256);
assert.equal(getUIFlowWorkbenchExample(registry,'cores3','unknown-example'),null);
assert.equal(getUIFlowWorkbenchExample(registry,'cardputer-adv',displayExample.id),null);
for (const missing of [undefined,null]) {
  assert.equal(getUIFlowWorkbenchExample(missing,'cores3',displayExample.id),null);
  assert.equal(getUIFlowWorkbenchFirmware(missing,'cores3',displayExample.firmwareSHA256),null);
}
const defaultOnly = structuredClone(registry);
delete defaultOnly.examples;
assert.equal(getUIFlowWorkbenchExample(defaultOnly,'cores3',displayExample.id),null);
assert.equal(getUIFlowWorkbenchFirmware(registry,'cardputer-adv',displayExample.firmwareSHA256),null);
assert.equal(getUIFlowWorkbenchFirmware(registry,'cores3',displayExample.baseSHA256),null);
assert.deepEqual(getUIFlowWorkbenchFirmware(defaultOnly,'cores3',workbench.firmwareSHA256),workbench);
const displayWorkbench = getUIFlowWorkbenchFirmware(registry,'cores3',displayExample.firmwareSHA256);
assert.deepEqual(displayWorkbench, {...workbench, exampleId:displayExample.id, version:displayExample.version,
  baseUrl:displayExample.baseUrl, baseBytes:displayExample.baseBytes, baseSHA256:displayExample.baseSHA256,
  baseFileCount:displayExample.baseFileCount, firmwareSHA256:displayExample.firmwareSHA256, source:displayExample.source});
for (const change of [value=>value.examples.push(structuredClone(displayExample)),
  value=>value.examples[0].baseUrl += '?override=1', value=>value.examples[0].deviceId='cardputer-adv',
  value=>value.examples[0].baseSHA256=workbench.baseSHA256, value=>value.examples[0].firmwareSHA256=workbench.firmwareSHA256,
  value=>value.examples[0].baseBytes--, value=>value.examples[0].source.path='../../escaped.py']) {
  const invalid=structuredClone(registry);
  change(invalid);
  assert.throws(()=>validateUIFlowWorkbenchRegistry(invalid),/Invalid UIFlow programming example/);
}
const displayProfile = resolveQemuFirmwareProfile(cores3,displayExample.firmwareSHA256);
assert.equal(displayProfile.profile,'cores3-wasm-docs-v255-lvgl-wallclock-candidate');
assert.equal(displayProfile.clockDivisor,1);
assert.equal(displayProfile.oneInsnPerTb,true);
assert.deepEqual(displayProfile.requiredRuntimePatch,QEMU_ONE_INSN_RUNTIME_PATCH);
assert.deepEqual(resolveUIFlowWorkbenchProfile(displayProfile,displayExample.firmwareSHA256,registry),displayProfile);
assert.throws(()=>resolveUIFlowWorkbenchProfile(cores3,displayExample.firmwareSHA256,registry),/exact workbench/);
for (const [key,value] of [['sourceSHA256','0'.repeat(64)], ['fixture','unrelated-fixture-v1'],
  ['readyMarker','UNRELATED_READY']]) {
  const invalid=structuredClone(cores3);
  invalid.firmwareProfiles.find(row=>row.firmwareSHA256===displayExample.firmwareSHA256)[key]=value;
  const resolved=resolveQemuFirmwareProfile(invalid, displayExample.firmwareSHA256);
  assert.throws(()=>resolveUIFlowWorkbenchProfile(resolved,displayExample.firmwareSHA256,registry),/exact workbench/);
}
const exactVariant = cores3.firmwareProfiles.find(row => row.firmwareSHA256 === workbench.firmwareSHA256);
const resolveWorkbench = (profile = cores3, workbenchRegistry = registry) => resolveUIFlowWorkbenchProfile(
  resolveQemuFirmwareProfile(profile, workbench.firmwareSHA256), workbench.firmwareSHA256, workbenchRegistry);
assert.deepEqual(exactVariant, {
  firmwareSHA256:'b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49',
  profile:'cores3-wasm-uiflow-workbench-lvgl-wallclock-candidate', clockDivisor:1,
  readyMarker:UIFLOW_WORKBENCH_READY, fixture:'uiflow-workbench-v1',
  sourceSHA256:CORE_S3_LVGL_WORKBENCH_MAIN,
  schedulerCandidate:'qemu-tci-mmio-blocks-v1', oneInsnPerTb:true,
  requiredRuntimePatch:QEMU_ONE_INSN_RUNTIME_PATCH,
});
for (const [field, value] of [['sourceSHA256', '0'.repeat(64)], ['fixture', 'unrelated-fixture-v1'],
  ['readyMarker', 'UNRELATED_READY']]) {
  const copy = structuredClone(cores3);
  copy.firmwareProfiles.find(row => row.firmwareSHA256 === workbench.firmwareSHA256)[field] = value;
  assert.throws(() => resolveWorkbench(copy), /exact workbench source, fixture and ready binding/, `reject workbench ${field} mismatch`);
}
const changedMain = structuredClone(registry);
changedMain.profiles.find(row => row.deviceId === 'cores3').files['main.py'].sha256 = '0'.repeat(64);
assert.throws(() => resolveWorkbench(cores3, changedMain), /exact workbench source, fixture and ready binding/, 'main source registry cannot inherit a prior exact variant');
for (const other of cores3.firmwareProfiles.filter(row => row.firmwareSHA256 !== workbench.firmwareSHA256)) {
  const resolved = resolveQemuFirmwareProfile(cores3, other.firmwareSHA256);
  assert.throws(() => resolveUIFlowWorkbenchProfile(resolved, workbench.firmwareSHA256, registry), /exact workbench/, 'another exact image cannot acquire workbench readiness');
  assert.deepEqual(resolveUIFlowWorkbenchProfile(resolved, other.firmwareSHA256, registry), resolved, 'other images keep their separately bound policy');
  assert.notEqual(resolved.readyFirmwareSHA256, workbench.firmwareSHA256);
  if (other.firmwareSHA256 === displayExample.firmwareSHA256) {
    assert.deepEqual(resolved,displayProfile);
  } else if (other.firmwareSHA256 === CORE_S3_UNPATCHED_WORKBENCH_FLASH) {
    assert.equal(resolved.profile, 'cores3-wasm-uiflow-workbench-wallclock-candidate');
    assert.equal(resolved.readyMarker, workbench.readyMarker);
    assert.equal(resolved.firmwareVariant.sourceSHA256, EXACT_S3_WORKBENCH_MAIN);
  } else {
    assert.notEqual(resolved.readyMarker, workbench.readyMarker);
  }
}
const unknownCoreS3 = resolveQemuFirmwareProfile(cores3, 'f'.repeat(64));
assert.deepEqual(resolveUIFlowWorkbenchProfile(unknownCoreS3, 'f'.repeat(64), registry), unknownCoreS3);
assert.equal(unknownCoreS3.clockDivisor, 8); assert.equal(unknownCoreS3.oneInsnPerTb, undefined);
assert.equal(unknownCoreS3.firmwareVariant, undefined);
const conservative = resolveUIFlowWorkbenchProfile(cores3, workbench.firmwareSHA256, registry);
assert.equal(conservative.clockDivisor, 8); assert.equal(conservative.oneInsnPerTb, undefined);
const requiredRuntime = {source:{patches:[structuredClone(QEMU_ONE_INSN_RUNTIME_PATCH)]}};
validateQemuRuntimeRequirements(resolveWorkbench(), requiredRuntime);
for (const kind of ['missing', 'wrong', 'duplicate']) {
  const copy = structuredClone(requiredRuntime);
  if (kind === 'missing') copy.source.patches = [];
  if (kind === 'wrong') copy.source.patches[0].sha256 = '0'.repeat(64);
  if (kind === 'duplicate') copy.source.patches.push(structuredClone(QEMU_ONE_INSN_RUNTIME_PATCH));
  assert.throws(() => validateQemuRuntimeRequirements(resolveWorkbench(), copy), /required source patch/, `reject ${kind} runtime patch`);
}
for (const change of [variant => delete variant.requiredRuntimePatch, variant => variant.requiredRuntimePatch.sha256 = '0'.repeat(64),
  variant => variant.requiredRuntimePatch.path = 'patches/qemu-wasm-probe/unrelated.patch']) {
  const copy = structuredClone(cores3);
  change(copy.firmwareProfiles.find(row => row.firmwareSHA256 === workbench.firmwareSHA256));
  assert.throws(() => resolveWorkbench(copy), /runtime patch|one-instruction/, 'invalid patch identity fails before execution');
}
const stamplc=qemu.profiles.find(profile=>profile.deviceId==='stamplc');
const stamplcWorkbench=registry.profiles.find(row=>row.deviceId==='stamplc');
const stamplcVariant=stamplc.firmwareProfiles.find(row=>row.firmwareSHA256===stamplcWorkbench.firmwareSHA256);
const resolveStamPLC=(profile=stamplc,workbenchRegistry=registry)=>resolveUIFlowWorkbenchProfile(
  resolveQemuFirmwareProfile(profile,stamplcWorkbench.firmwareSHA256),stamplcWorkbench.firmwareSHA256,workbenchRegistry);
assert.deepEqual(stamplcVariant,{
  firmwareSHA256:'0b2b9b4f69dba03a7f764499555bdbf5d2e608c9c1c6496369e8d520186fcb5d',
  profile:'stamplc-wasm-uiflow-workbench-wallclock-oneinsn-candidate',clockDivisor:1,
  readyMarker:UIFLOW_WORKBENCH_READY,fixture:'uiflow-workbench-v1',
  sourceSHA256:'a109d9c11c09b4aa649e1a0a2d0929136fe7083f75bf2452e9c17b57f8b13ab0',
  schedulerCandidate:'qemu-tci-mmio-blocks-v1',oneInsnPerTb:true,requiredRuntimePatch:QEMU_ONE_INSN_RUNTIME_PATCH,
});
for(const [field,value] of [['sourceSHA256','0'.repeat(64)],['fixture','unrelated-fixture-v1'],['readyMarker','UNRELATED_READY']]){
  const copy=structuredClone(stamplc);
  copy.firmwareProfiles.find(row=>row.firmwareSHA256===stamplcWorkbench.firmwareSHA256)[field]=value;
  assert.throws(()=>resolveStamPLC(copy),/exact workbench source, fixture and ready binding/,`StamPLC rejects ${field} mismatch`);
}
const changedStamPLCMain=structuredClone(registry);
changedStamPLCMain.profiles.find(row=>row.deviceId==='stamplc').files['main.py'].sha256='0'.repeat(64);
assert.throws(()=>resolveStamPLC(stamplc,changedStamPLCMain),/exact workbench source, fixture and ready binding/);
const unknownStamPLC=resolveQemuFirmwareProfile(stamplc,'f'.repeat(64));
assert.deepEqual(resolveUIFlowWorkbenchProfile(unknownStamPLC,'f'.repeat(64),registry),unknownStamPLC);
assert.equal(unknownStamPLC.clockDivisor,1);assert.equal(unknownStamPLC.oneInsnPerTb,undefined);
assert.equal(unknownStamPLC.firmwareVariant,undefined);
const conservativeStamPLC=resolveUIFlowWorkbenchProfile(stamplc,stamplcWorkbench.firmwareSHA256,registry);
assert.equal(conservativeStamPLC.clockDivisor,1);assert.equal(conservativeStamPLC.oneInsnPerTb,undefined);
validateQemuRuntimeRequirements(resolveStamPLC(),requiredRuntime);
for(const kind of ['missing','wrong','duplicate']){
  const copy=structuredClone(requiredRuntime);
  if(kind==='missing')copy.source.patches=[];
  if(kind==='wrong')copy.source.patches[0].sha256='0'.repeat(64);
  if(kind==='duplicate')copy.source.patches.push(structuredClone(QEMU_ONE_INSN_RUNTIME_PATCH));
  assert.throws(()=>validateQemuRuntimeRequirements(resolveStamPLC(),copy),/required source patch/,`StamPLC rejects ${kind} runtime patch`);
}
for(const change of [variant=>delete variant.requiredRuntimePatch,variant=>variant.requiredRuntimePatch.sha256='0'.repeat(64),
  variant=>variant.requiredRuntimePatch.path='patches/qemu-wasm-probe/unrelated.patch']){
  const copy=structuredClone(stamplc);change(copy.firmwareProfiles.find(row=>row.firmwareSHA256===stamplcWorkbench.firmwareSHA256));
  assert.throws(()=>resolveStamPLC(copy),/runtime patch|one-instruction/);
}
const cardputer=qemu.profiles.find(profile=>profile.deviceId==='cardputer-adv');
const cardputerWorkbench=registry.profiles.find(row=>row.deviceId==='cardputer-adv');
const resolveCardputer=(profile=cardputer,workbenchRegistry=registry)=>resolveUIFlowWorkbenchProfile(
  resolveQemuFirmwareProfile(profile,cardputerWorkbench.firmwareSHA256),cardputerWorkbench.firmwareSHA256,workbenchRegistry);
assert.equal(resolveCardputer().profile,'cardputer-adv-wasm-uiflow-workbench-wallclock-oneinsn-candidate');
assert.deepEqual(resolveCardputer().requiredInputPatch,cardputer.requiredInputPatch,'exact execution policy retains the GPIO0 input patch');
for(const [field,value] of [['sourceSHA256','0'.repeat(64)],['fixture','unrelated-fixture-v1'],['readyMarker','UNRELATED_READY']]){
  const copy=structuredClone(cardputer);
  copy.firmwareProfiles.find(row=>row.firmwareSHA256===cardputerWorkbench.firmwareSHA256)[field]=value;
  assert.throws(()=>resolveCardputer(copy),/exact workbench source, fixture and ready binding/,`Cardputer rejects ${field} mismatch`);
}
const changedCardputerMain=structuredClone(registry);
changedCardputerMain.profiles.find(row=>row.deviceId==='cardputer-adv').files['main.py'].sha256='0'.repeat(64);
assert.throws(()=>resolveCardputer(cardputer,changedCardputerMain),/exact workbench source, fixture and ready binding/);
const unknownCardputer=resolveQemuFirmwareProfile(cardputer,'f'.repeat(64));
assert.equal(unknownCardputer.profile,'cardputer-adv-wasm-wallclock');
assert.equal(unknownCardputer.clockDivisor,1);assert.equal(unknownCardputer.oneInsnPerTb,undefined);
assert.equal(unknownCardputer.firmwareVariant,undefined);
assert.deepEqual(resolveUIFlowWorkbenchProfile(unknownCardputer,'f'.repeat(64),registry),unknownCardputer);
const cardputerRuntime={source:{patches:[structuredClone(QEMU_ONE_INSN_RUNTIME_PATCH),structuredClone(cardputer.requiredInputPatch)]}};
validateQemuRuntimeRequirements(resolveCardputer(),cardputerRuntime);
for(const omitted of [QEMU_ONE_INSN_RUNTIME_PATCH,cardputer.requiredInputPatch]){
  const copy=structuredClone(cardputerRuntime);copy.source.patches=copy.source.patches.filter(row=>row.path!==omitted.path);
  assert.throws(()=>validateQemuRuntimeRequirements(resolveCardputer(),copy),/required source patch/,'both execution and input patches remain mandatory');
}
// All explicit S3 images get the same fail-closed identity controls.
for(const [deviceId,firmwareSHA256] of Object.entries(EXACT_S3_WORKBENCH_FLASH)){
  const profile=qemu.profiles.find(row=>row.deviceId===deviceId);
  const workbench=registry.profiles.find(row=>row.deviceId===deviceId);
  assert.equal(workbench.firmwareSHA256,firmwareSHA256);
  const expectedMain=deviceId==='cores3'?CORE_S3_LVGL_WORKBENCH_MAIN:EXACT_S3_WORKBENCH_MAIN;
  assert.equal(workbench.files['main.py'].sha256,expectedMain);
  const standardPaper=STANDARD_TCI_PAPER_WORKBENCH.has(deviceId);
  const variant=profile.firmwareProfiles.find(row=>row.firmwareSHA256===firmwareSHA256);
  assert.deepEqual(variant,{firmwareSHA256,
    profile:standardPaper?`${deviceId}-wasm-uiflow-workbench-wallclock`
      :deviceId==='cores3'?'cores3-wasm-uiflow-workbench-lvgl-wallclock-candidate'
      :`${deviceId}-wasm-uiflow-workbench-wallclock-oneinsn-candidate`,
    clockDivisor:1,readyMarker:UIFLOW_WORKBENCH_READY,fixture:'uiflow-workbench-v1',
    sourceSHA256:expectedMain,schedulerCandidate:standardPaper?'qemu-tci-wallclock-v1':'qemu-tci-mmio-blocks-v1',
    ...(standardPaper?{}:{oneInsnPerTb:true,requiredRuntimePatch:QEMU_ONE_INSN_RUNTIME_PATCH})});
  const resolveExact=(candidate=profile,workbenchRegistry=registry)=>resolveUIFlowWorkbenchProfile(
    resolveQemuFirmwareProfile(candidate,firmwareSHA256),firmwareSHA256,workbenchRegistry);
  const exact=resolveExact();assert.equal(exact.clockDivisor,1);assert.equal(exact.oneInsnPerTb,standardPaper?undefined:true);
  for(const [field,value] of [['firmwareSHA256','0'.repeat(64)],['sourceSHA256','0'.repeat(64)],
      ['fixture','unrelated-fixture-v1'],['readyMarker','UNRELATED_READY']]){
    const candidate=structuredClone(profile);
    candidate.firmwareProfiles.find(row=>row.firmwareSHA256===firmwareSHA256)[field]=value;
    if(field==='firmwareSHA256'){
      const noMatch=resolveUIFlowWorkbenchProfile(resolveQemuFirmwareProfile(candidate,firmwareSHA256),firmwareSHA256,registry);
      assert.equal(noMatch.oneInsnPerTb,undefined,`${deviceId}: wrong full Flash binding cannot inherit oneInsn`);
      assert.equal(noMatch.profile,profile.profile);
    }else assert.throws(()=>resolveExact(candidate),/exact workbench source, fixture and ready binding/,
      `${deviceId}: reject ${field} mismatch`);
  }
  const wrongMain=structuredClone(registry);
  wrongMain.profiles.find(row=>row.deviceId===deviceId).files['main.py'].sha256='0'.repeat(64);
  assert.throws(()=>resolveExact(profile,wrongMain),/exact workbench source, fixture and ready binding/);
  const unknownHash='f'.repeat(64),unknown=resolveQemuFirmwareProfile(profile,unknownHash);
  assert.equal(unknown.profile,profile.profile);assert.equal(unknown.clockDivisor,profile.clockDivisor);
  assert.equal(unknown.oneInsnPerTb,undefined);assert.equal(unknown.firmwareVariant,undefined);
  assert.deepEqual(resolveUIFlowWorkbenchProfile(unknown,unknownHash,registry),unknown);
  const conservative=resolveUIFlowWorkbenchProfile(profile,firmwareSHA256,registry);
  assert.equal(conservative.profile,profile.profile);assert.equal(conservative.clockDivisor,profile.clockDivisor);
  assert.equal(conservative.oneInsnPerTb,undefined,'readiness binding alone cannot synthesize execution policy');
  const oldFixed=profile.fixture.firmwareSHA256||profile.readyFirmwareSHA256;
  assert.notEqual(oldFixed,firmwareSHA256);
  assert.notEqual(resolveQemuFirmwareProfile(profile,oldFixed).profile,variant.profile,
    `${deviceId}: old fixed firmware cannot inherit its workbench variant`);
  const goodRuntime={source:{patches:[structuredClone(QEMU_ONE_INSN_RUNTIME_PATCH),
    ...(profile.requiredInputPatch?[structuredClone(profile.requiredInputPatch)]:[])]}};
  validateQemuRuntimeRequirements(exact,goodRuntime);
  if(standardPaper){
    validateQemuRuntimeRequirements(exact,{source:{patches:[]}});
    continue;
  }
  for(const mode of ['missing','wrong','duplicate']){
    const bad=structuredClone(goodRuntime),patch=bad.source.patches.find(row=>row.path===QEMU_ONE_INSN_RUNTIME_PATCH.path);
    if(mode==='missing')bad.source.patches=bad.source.patches.filter(row=>row.path!==QEMU_ONE_INSN_RUNTIME_PATCH.path);
    else if(mode==='wrong')patch.sha256='0'.repeat(64);
    else bad.source.patches.push(structuredClone(patch));
    assert.throws(()=>validateQemuRuntimeRequirements(exact,bad),/required source patch/,`${deviceId}: reject ${mode}0027`);
  }
}

assert.deepEqual(qemu, originalQemu, 'resolving exact, unknown or invalid firmware must not mutate the registry');
const candidate = qemu.profiles.find(row => row.admission === 'candidate');
if (candidate) assert.deepEqual(resolveUIFlowWorkbenchProfile(candidate, 'f'.repeat(64), registry), candidate, 'programming registry must not admit candidate boards');
for (const change of [copy => copy.profiles.push(copy.profiles[0]), copy => copy.profiles[0].files['main.py'].path = '../main.py',
  copy => copy.profiles[0].files['main.py'].bytes++, copy => copy.profiles[0].vfsSize = copy.profiles[0].flashBytes,
  copy => copy.readyMarker = 'unrelated']) {
  const copy = structuredClone(registry); change(copy); assert.throws(() => validateUIFlowWorkbenchRegistry(copy));
}

const missingCoreS3Scheduler = structuredClone(registry);
delete missingCoreS3Scheduler.profiles.find(row => row.deviceId === 'cores3').files['candidate_lvgl_loop.py'];
assert.throws(() => validateUIFlowWorkbenchRegistry(missingCoreS3Scheduler), /firmware identity/);
const extraScheduler = structuredClone(registry);
extraScheduler.profiles.find(row => row.deviceId === 'cardputer-adv').files['candidate_lvgl_loop.py'] =
  workbench.files['candidate_lvgl_loop.py'];
assert.throws(() => validateUIFlowWorkbenchRegistry(extraScheduler), /firmware identity/);

// Planning contracts execute no browser or firmware. Independent cases still
// produce results after a blocking case fails.
const publicRegistry={...qemu,profiles:qemu.profiles.filter(row=>row.admission==='public')};
const gateInputs={manifest:{publication_eligible:true,candidate_profiles:[]},
  config:{publication_eligible:true,browser_candidate_profiles:[],browser_wallclock_example:true},
  registry:publicRegistry,
  runtime:{compiled_profiles:publicRegistry.profiles.filter(row=>row.target==='xtensa-softmmu').map(row=>row.deviceId)},
  c61Runtime:{compiled_profiles:publicRegistry.profiles.filter(row=>row.target==='riscv32-softmmu').map(row=>row.deviceId)},
  workbenchRegistry:{...registry,profiles:registry.profiles.filter(row=>publicRegistry.profiles.some(profile=>profile.deviceId===row.deviceId))}};
const plan=planPublicQemuGate(gateInputs),publicCount=publicRegistry.profiles.length;
const bodyCount=publicRegistry.profiles.some(row=>row.deviceId==='stackchan')?1:0;
const keyboardCount=publicRegistry.profiles.some(row=>row.deviceId==='cardputer-adv')?1:0;
assert.equal(plan.publication_eligible,true);assert.equal(plan.cases.length,publicCount*3+1+bodyCount+keyboardCount);
assert.throws(()=>planPublicQemuGate({...gateInputs,requireAll:true}),/mixed export/);
const mixed=planPublicQemuGate({...gateInputs,requireAll:true,config:{...gateInputs.config,browser_esp32sim_profiles:[
  'm5stack-cores3','m5stack-cardputer-adv','m5stack-atom-matrix','m5stack-stackchan','m5stack-stopwatch','m5stack-tab5+c6',
  'm5stack-paperdiy','m5stack-papers3','m5stack-papermono','m5stack-papercolor',
  'm5stack-atomu','m5stack-atom-echo','m5stack-atoms3r','m5stack-stickc-plus2','m5stack-cardputer','m5stack-corematrix',
]}});
for(const device of ['atomu','atom-echo']){
  const atom=mixed.cases.filter(row=>row.device===device);
  assert.deepEqual(atom.map(row=>[row.lane,row.example,row.fixtureId,row.diagnostic]),
    [['esp32sim','audio-and-button',device,undefined]]);
  assert.match(atom[0].firmwareSHA256,/^[a-f0-9]{64}$/);
}
for(const [device,examples] of [
  ['atoms3r',['probe']],
  ['stickc-plus2',['probe','stock-v2.5.3','peripherals']],
  ['cardputer',['probe','full-keyboard']],
]){
  const rows=mixed.cases.filter(row=>row.device===device);
  assert.deepEqual(rows.filter(row=>!row.diagnostic).map(row=>row.example),examples);
  assert.ok(rows.filter(row=>row.lane!=='esp32sim').every(row=>row.diagnostic));
}
assert.equal(mixed.cases.filter(row=>row.lane==='esp32sim'&&row.device==='cores3').length,3);
assert.equal(mixed.cases.find(row=>row.lane==='esp32sim'&&row.device==='cardputer-adv').keyboardCases,11);
assert.ok(mixed.cases.filter(row=>row.device==='cores3'&&row.lane!=='esp32sim').every(row=>row.diagnostic));
const stackchan=mixed.cases.filter(row=>row.device==='stackchan');
assert.deepEqual(stackchan.filter(row=>!row.diagnostic).map(row=>[row.lane,row.example]),[
  ['esp32sim','probe'],['esp32sim','continuous-servo'],['esp32sim','uiflow-editor'],
  ['esp32sim','uiflow-buttons'],['esp32sim','body-touch'],
]);
assert.deepEqual(stackchan.filter(row=>row.diagnostic).map(row=>row.lane),
  ['uiflow-editor','uiflow-buttons','stackchan-body-touch','fixed']);
const corematrix=mixed.cases.filter(row=>row.device==='corematrix');
const [corematrixStock]=corematrix.filter(row=>!row.diagnostic);
assert.deepEqual(corematrix.filter(row=>!row.diagnostic).map(row=>[row.lane,row.example,row.script]),[
  ['esp32sim','stock-v2.5.4','test_public_qemu_corematrix_stock.mjs'],
]);
assert.match(corematrixStock.firmwareSHA256,/^[a-f0-9]{64}$/);
assert.deepEqual(corematrix.filter(row=>row.diagnostic).map(row=>row.lane),['uiflow-editor','uiflow-buttons','fixed']);
const corematrixRuntime={source:{commit:'f'.repeat(40)},wasm:{sha256:'1'.repeat(64)},extra_roms:{esp32c61:{sha256:'2'.repeat(64)}}};
const corematrixBinding={runtime:corematrixRuntime,manifestHash:'3'.repeat(64),scriptHash:'4'.repeat(64)};
const corematrixEvidence={status:'PASS',device:'corematrix',engine:'esp32sim',
  defaultSelection:{device:'corematrix',engine:'esp32sim'},
  firmware:{sha256:corematrixStock.firmwareSHA256,flashSha256:'5'.repeat(64)},
  runtime:{deviceId:'corematrix',profile:'m5stack-corematrix',sourceCommit:corematrixRuntime.source.commit,
    wasmSha256:corematrixRuntime.wasm.sha256,romSha256:corematrixRuntime.extra_roms.esp32c61.sha256,
    firmwareInputSha256:corematrixStock.firmwareSHA256,firmwareRuntimeSha256:'5'.repeat(64),stockRepl:true},
  provenance:{site_manifest_sha256:corematrixBinding.manifestHash,
    test_script:{path:'platform/tests/'+corematrixStock.script,sha256:corematrixBinding.scriptHash}},
  worker_targets:{observed:1,live:0},interaction:{stock:{litPixels:36},usbTX:{payloadBytes:216},
    frames:Array(9).fill({}),quickstart:{litPixels:38}},
};
checkEsp32simCase(corematrixStock,corematrixEvidence,corematrixBinding);
for(const change of [
  copy=>copy.defaultSelection.engine='qemu-wasm',copy=>copy.runtime.firmwareInputSha256='6'.repeat(64),
  copy=>copy.runtime.wasmSha256='7'.repeat(64),copy=>copy.provenance.site_manifest_sha256='8'.repeat(64),
  copy=>copy.worker_targets.live=1,copy=>copy.interaction.frames.pop(),
]){
  const copy=structuredClone(corematrixEvidence);change(copy);
  assert.throws(()=>checkEsp32simCase(corematrixStock,copy,corematrixBinding));
}
const stopwatch=mixed.cases.filter(row=>row.device==='stopwatch');
assert.deepEqual(stopwatch.filter(row=>!row.diagnostic).map(row=>[row.lane,row.example]),[
  ['esp32sim','probe'],['esp32sim','stock-v2.5.3'],['esp32sim','stock-v2.5.5'],['esp32sim','uiflow-editor'],
]);
assert.deepEqual(stopwatch.filter(row=>row.diagnostic).map(row=>row.lane),['uiflow-editor','uiflow-buttons','fixed']);
for(const device of ['paperdiy','papers3','papermono','papercolor']){
  const board = mixed.cases.filter(row=>row.device===device);
  assert.deepEqual(board.filter(row=>!row.diagnostic).map(row=>[row.lane,row.example]),[
    ['esp32sim','probe'],['esp32sim','uiflow-editor'],['esp32sim','uiflow-buttons'],
    ...(device!=='paperdiy'?[['esp32sim','rtc']]:[]),
  ]);
  assert.deepEqual(board.filter(row=>row.diagnostic).map(row=>row.lane),['uiflow-editor','uiflow-buttons','fixed']);
}
const tab5Cases=mixed.cases.filter(row=>row.device==='tab5');
assert.deepEqual(tab5Cases.map(row=>[row.lane,row.example,row.diagnostic]),[
  ['esp32sim','stock-v2.5.3',undefined],['esp32sim','stock-v2.5.4',undefined],
]);
assert.deepEqual(planPublicQemuGate({...gateInputs,phase:'fixed',devices:['tab5'],
  config:{...gateInputs.config,browser_esp32sim_profiles:['m5stack-tab5+c6']}}).cases,tab5Cases);
assert.deepEqual(plan.cases.slice(0,9).map(row=>[row.lane,row.device]),[
  ['uiflow-editor','atom-matrix'],['uiflow-buttons','atom-matrix'],
  ['uiflow-editor','stickc-plus'],['uiflow-buttons','stickc-plus'],
  ['uiflow-editor','cardputer-adv'],['uiflow-buttons','cardputer-adv'],
  ['cardputer-keyboard','cardputer-adv'],
  ['uiflow-editor','cores3'],['uiflow-buttons','cores3'],
]);
assert.ok(plan.cases.slice(0,publicCount*2+bodyCount+keyboardCount).every(row=>row.lane!=='fixed'));
assert.ok(plan.cases.slice(publicCount*2+bodyCount+keyboardCount).every(row=>row.lane==='fixed'));
assert.deepEqual(plan.cases.filter(row=>row.lane==='stackchan-body-touch').map(row=>[row.device,row.script]),
  [['stackchan','test_public_stackchan_body_touch_guest.mjs']]);
assert.deepEqual(plan.cases.filter(row=>row.lane==='cardputer-keyboard').map(row=>[row.device,row.script]),
  [['cardputer-adv','test_public_uiflow_cardputer_keyboard_guest.mjs']]);
assert.equal(new Set(plan.cases.map(row=>[row.lane,row.device,row.example||''].join('/'))).size,plan.cases.length);
for(const row of publicRegistry.profiles){
  const board=plan.cases.filter(item=>item.device===row.deviceId);
  assert.equal(board[0].lane,'uiflow-editor');assert.equal(board[1].lane,'uiflow-buttons');
}
for(const phase of PUBLIC_QEMU_GATE_PHASES.filter(phase=>phase!=='all')){
  const diagnostic=planPublicQemuGate({...gateInputs,phase});assert.equal(diagnostic.publication_eligible,false);
  assert.equal(diagnostic.cases.length,phase==='uiflow'?publicCount*2+bodyCount+keyboardCount:phase==='fixed'?publicCount+1:phase==='buttons'?publicCount+bodyCount+keyboardCount:publicCount);
  assert.throws(()=>planPublicQemuGate({...gateInputs,phase,requireAll:true}),/Publication requires/);
}
const subset=planPublicQemuGate({...gateInputs,phase:'uiflow',devices:['cores3','atom-matrix']});
assert.equal(subset.publication_eligible,false);assert.equal(subset.cases.length,4);
assert.throws(()=>planPublicQemuGate({...gateInputs,devices:['cores3'],requireAll:true}),/Publication requires/);
assert.throws(()=>planPublicQemuGate({...gateInputs,phase:'silent-subset'}),/Unknown/);
assert.throws(()=>planPublicQemuGate({...gateInputs,devices:['not-public']}),/Unadmitted/);
assert.throws(()=>planPublicQemuGate({...gateInputs,devices:['cores3','cores3']}),/Duplicate/);
for(const change of [
  copy=>copy.manifest.publication_eligible=false,
  copy=>copy.config.browser_candidate_profiles=['cores3'],
  copy=>copy.config.browser_wallclock_example=false,
  copy=>copy.registry.profiles[0].admission='candidate',
  copy=>copy.runtime.compiled_profiles=[],
  copy=>copy.c61Runtime.compiled_profiles=[],
  copy=>copy.workbenchRegistry.profiles.pop(),
]){const copy=structuredClone(gateInputs);change(copy);assert.throws(()=>planPublicQemuGate(copy));}
assert.deepEqual(qemu,originalQemu,'gate planning cannot mutate the canonical registry');

// Callback-only scheduler simulations. No browser, firmware or child process.
assert.equal(publicQemuGateWorkers(),1);assert.equal(publicQemuGateWorkers('1'),1);assert.equal(publicQemuGateWorkers('2'),2);
assert.equal(publicQemuGateWorkers(undefined,{ci:true}),1);
assert.throws(()=>publicQemuGateWorkers('2',{ci:true}),/CI requires/);
for(const value of ['',null,'0','3','1.5','2.0','01',' 2','invalid',0,1,2,NaN])
  assert.throws(()=>publicQemuGateWorkers(value),/exactly 1 or 2/);
const caseKey=item=>[item.lane,item.device,item.example||''].join('/');
const sequential=[];
const single=await schedulePublicQemuGate(plan.cases,{runCase:async item=>{sequential.push(caseKey(item));return {status:'PASS'};}});
assert.equal(single.workers,1);assert.equal(single.max_active_children,1);assert.equal(single.all_passed,true);
assert.equal(single.first_failure,null);assert.deepEqual(sequential,plan.cases.map(caseKey),'default1 retains the existing complete order');
const keyboardDiagnostic=await schedulePublicQemuGate([
  {device:'cardputer-adv',lane:'cardputer-keyboard',diagnostic:true},
  {device:'cardputer-adv',lane:'fixed'},
],{runCase:async (item,{noteFailure})=>{
  if (item.diagnostic) {
    noteFailure(new Error('Guest release diagnostic failed'));
    return {status:'FAIL'};
  }
  return {status:'PASS'};
}});
assert.equal(keyboardDiagnostic.all_passed,true);
assert.equal(keyboardDiagnostic.first_failure,null);
assert.deepEqual(keyboardDiagnostic.cases.map(row=>row.status),['FAIL','PASS']);
const missingDiagnostic=await schedulePublicQemuGate([
  {device:'cardputer-adv',lane:'cardputer-keyboard',diagnostic:true},
  {device:'cardputer-adv',lane:'fixed'},
],{runCase:async item=>item.diagnostic
  ? {status:'NOT RUN',not_run_reason:'Browser executable missing'} : {status:'PASS'}});
assert.equal(missingDiagnostic.all_passed,false);
assert.deepEqual(missingDiagnostic.cases.map(row=>row.status),['NOT RUN','PASS']);
const liveDevices=new Set(),parallelOrder=[],uiCount=plan.cases.filter(item=>item.lane!=='fixed').length;
let live=0,maxLive=0,uiComplete=0;
const dual=await schedulePublicQemuGate(plan.cases,{workers:2,runCase:async item=>{
  assert.ok(!liveDevices.has(item.device),'same device cannot run two cases concurrently');
  if(item.lane==='fixed')assert.equal(uiComplete,uiCount,'all UIFlow groups must finish before fixed examples');
  liveDevices.add(item.device);live++;maxLive=Math.max(maxLive,live);parallelOrder.push(caseKey(item));
  await new Promise(resolve=>setImmediate(resolve));
  if(item.lane!=='fixed')uiComplete++;
  liveDevices.delete(item.device);live--;return {status:'PASS'};
}});
assert.equal(dual.all_passed,true);assert.equal(dual.max_active_children,2);assert.equal(maxLive,2);assert.equal(live,0);
assert.equal(dual.cases.length,plan.cases.length);assert.ok(dual.cases.every(row=>row.status==='PASS'));
for(const profile of publicRegistry.profiles)assert.deepEqual(
  parallelOrder.filter(key=>key.split('/')[1]===profile.deviceId),
  plan.cases.filter(item=>item.device===profile.deviceId).map(caseKey),'editor/buttons/extra and fixed-example order stays local to each device');
for(const workers of [0,3,1.5,'2'])await assert.rejects(schedulePublicQemuGate(plan.cases,{workers,runCase:async()=>({status:'PASS'})}),/workers must be/);
const deferred=()=>{let resolve;const promise=new Promise(done=>{resolve=done;});return {resolve,promise};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const failureCases=[
  {device:'first',lane:'uiflow-editor'}, {device:'first',lane:'uiflow-buttons'},
  {device:'second',lane:'uiflow-editor'}, {device:'second',lane:'uiflow-buttons'},
  {device:'third',lane:'uiflow-editor'}, {device:'first',lane:'fixed'},
];
const firstChild=deferred(),otherChild=deferred(),failureStarts=[];let failureSettled=false;
const draining=schedulePublicQemuGate(failureCases,{workers:2,runCase:async item=>{
  failureStarts.push(caseKey(item));return item.device==='first'?firstChild.promise:otherChild.promise;
}}).then(value=>{failureSettled=true;return value;});
await tick();assert.deepEqual(failureStarts,['uiflow-editor/first/','uiflow-editor/second/']);
firstChild.resolve({status:'FAIL',error:'first actual failure'});await tick();
assert.equal(failureSettled,false,'one FAIL cannot finish the parent while another child still owns its cleanup');
assert.ok(failureStarts.length>2,'remaining independent cases still run after FAIL');
otherChild.resolve({status:'FAIL',error:'later failure'});
const failed=await draining;
assert.equal(failed.all_passed,false);assert.equal(failed.first_failure.error,'first actual failure');
assert.equal(failed.cases.filter(row=>row.status==='FAIL').length,6);
assert.equal(failed.cases.filter(row=>row.status==='NOT RUN').length,0);

// A known nonzero exit is retained immediately while the child report and
// independent sibling cases finish.
const reportFence=deferred(),peerFence=deferred();let announceFailure,earlySettled=false,earlyStarts=0;
const early=schedulePublicQemuGate(failureCases,{workers:2,runCase:async (item,{noteFailure})=>{
  earlyStarts++;
  if(item.device==='first'){
    announceFailure=()=>noteFailure(new Error('child nonzero exit'));await reportFence.promise;
    return {status:'FAIL',error:'child report retained'};
  }
  await peerFence.promise;return {status:'PASS'};
}}).then(value=>{earlySettled=true;return value;});
await tick();assert.equal(earlyStarts,2);announceFailure();peerFence.resolve();await tick();
assert.equal(earlySettled,false);assert.equal(earlyStarts,4,'an independent worker continues while the failed report is retained');
reportFence.resolve();const earlyResult=await early;
assert.equal(earlyResult.first_failure.error,'child nonzero exit');assert.equal(earlyResult.cases[0].error,'child report retained');
assert.equal(earlyResult.cases.filter(row=>row.status==='NOT RUN').length,0);
const launchFence=deferred();let launchStarts=0,launchSettled=false;
const launch=schedulePublicQemuGate(failureCases,{workers:2,runCase:(item,{noteFailure})=>{
  launchStarts++;noteFailure(new Error('synchronous launch failure'));return launchFence.promise;
}}).then(value=>{launchSettled=true;return value;});
await tick();assert.equal(launchStarts,2,'a synchronous failure announcement still allows independent dispatch');
assert.equal(launchSettled,false,'launch/close handling remains awaited');
launchFence.resolve({status:'FAIL',error:'synchronous launch failure'});
assert.equal((await launch).first_failure.error,'synchronous launch failure');
const thrown=await schedulePublicQemuGate(failureCases,{runCase:async()=>{throw new Error('callback rejected');}});
assert.equal(thrown.all_passed,false);assert.equal(thrown.first_failure.error,'callback rejected');
assert.equal(thrown.cases.filter(row=>row.status==='FAIL').length,6);

const inherited={M5_QEMU_DEVICE:'not-selected',M5_QEMU_EXAMPLE:'wallclock-candidate',M5_UIFLOW_SMOKE_ONLY:'1',
  M5_PUBLIC_URL:'https://example.test/other-export/',M5_QEMU_UPLOAD:'other-firmware.bin',M5_QEMU_CLOCK_DIVISOR:'8',
  M5_QEMU_FRAME_DIAGNOSTIC:'1',M5_QEMU_BUTTON_HOLD_MS:'1000',M5_CARDPUTER_KEYBOARD_IRQ:'0',M5_WASM_CHROME:'/explicit/chrome',M5_CHROME:'/different/chrome',
  M5_WASM_NODE_MODULES:'/test/node_modules',M5_PUBLIC_BASE_PATH:'/showcase/',M5_QEMU_READY_TIMEOUT_MS:'600000',M5_WASM_GPU:'hardware'};
for(const item of plan.cases){
  const env=publicQemuGateChildEnvironment(inherited,item,{site:'/review/site',basePath:'/review/',output:'/review/output'});
  for(const key of ['M5_UIFLOW_SMOKE_ONLY','M5_PUBLIC_URL','M5_QEMU_UPLOAD','M5_QEMU_CLOCK_DIVISOR','M5_QEMU_FRAME_DIAGNOSTIC'])
    assert.equal(env[key],'',`${item.lane} must not inherit ${key}`);
  assert.equal(env.M5_QEMU_DEVICE,item.device);assert.equal(env.M5_QEMU_EXAMPLE,item.example||'');
  assert.equal(env.M5_QEMU_BUTTON_HOLD_MS,'250','a longer inherited pulse cannot weaken gate input coverage');
  assert.equal(env.M5_CARDPUTER_KEYBOARD_IRQ,item.lane==='cardputer-keyboard'?'1':'','the real IRQ observer must not be skipped or inherited by another lane');
  assert.equal(env.M5_WASM_CHROME,'/explicit/chrome');assert.equal(env.M5_CHROME,'/explicit/chrome');
  assert.equal(env.M5_PUBLIC_SITE,'/review/site');assert.equal(env.M5_PUBLIC_QEMU_OUT,'/review/output');
  assert.equal(env.M5_PUBLIC_BASE_PATH,'/review/','The child must use the exported mount path');
  for(const key of ['M5_WASM_NODE_MODULES','M5_QEMU_READY_TIMEOUT_MS','M5_WASM_GPU'])assert.equal(env[key],inherited[key]);
}
assert.equal(inherited.M5_QEMU_BUTTON_HOLD_MS,'1000','child environment normalization cannot mutate its caller');
const chromeFallback=publicQemuGateChildEnvironment({M5_CHROME:'/fallback/chrome'},plan.cases[0],{site:'/site',basePath:'/',output:'/out'});
assert.equal(chromeFallback.M5_WASM_CHROME,'/fallback/chrome');assert.equal(chromeFallback.M5_CHROME,'/fallback/chrome');

// Source/export receipt contracts use each runner's actual report layout.
// These synthetic metadata fixtures execute no guest or input controller.
const binding={workbenchRegistry:registry,wasmSHA256:'a'.repeat(64),siteManifestSHA256:'b'.repeat(64),testScriptSHA256:'c'.repeat(64)};
for(const item of plan.cases){
  const expected=registry.profiles.find(row=>row.deviceId===item.device);
  const receipt={deviceId:item.device,firmwareSha256:expected.firmwareSHA256,wasmSha256:binding.wasmSHA256};
  if(item.device==='atom-matrix')receipt.accelerator={icountMaxPerCpuNs:10000};
  const assetGroup=item.device==='corematrix'?'c61_runtime_assets':'runtime_assets';
  const wasmPath=item.device==='corematrix'?'qemu-system-riscv32.wasm':'qemu-system-xtensa.wasm';
  const result={provenance:{site_manifest_sha256:binding.siteManifestSHA256,
    test_script:{path:'platform/tests/'+item.script,sha256:binding.testScriptSHA256},
    [assetGroup]:{[wasmPath]:{sha256:binding.wasmSHA256}}},smoke_only:false};
  if(item.lane==='cardputer-keyboard')result.initial={evidence:{receipt}};
  else if(item.lane==='uiflow-buttons')result.running={receipt};
  else if(item.lane!=='fixed')result.initial={receipt};
  validatePublicQemuGateResult(item,result,binding);
  if(item.device==='atom-matrix'&&item.lane!=='fixed'){
    delete receipt.accelerator;
    assert.throws(()=>validatePublicQemuGateResult(item,result,binding),/scheduling binding mismatch/);
    receipt.accelerator={icountMaxPerCpuNs:10000};
  }
  for(const change of [copy=>copy.provenance.site_manifest_sha256='0'.repeat(64),
    copy=>copy.provenance.test_script.sha256='0'.repeat(64),copy=>copy.provenance.test_script.path='platform/tests/other.mjs',
    copy=>copy.provenance[assetGroup][wasmPath].sha256='0'.repeat(64)]){
    const copy=structuredClone(result);change(copy);assert.throws(()=>validatePublicQemuGateResult(item,copy,binding));
  }
  if(item.lane!=='fixed')for(const field of ['deviceId','firmwareSha256','wasmSha256']){
    const copy=structuredClone(result),actual=item.lane==='cardputer-keyboard'?copy.initial.evidence.receipt
      :item.lane==='uiflow-buttons'?copy.running.receipt:copy.initial.receipt;
    actual[field]=field==='deviceId'?'another-device':'0'.repeat(64);
    assert.throws(()=>validatePublicQemuGateResult(item,copy,binding));
  }
  if(item.lane==='cardputer-keyboard'){
    const wrongLayout=structuredClone(result);wrongLayout.initial={receipt};
    assert.throws(()=>validatePublicQemuGateResult(item,wrongLayout,binding),'keyboard must use its actual initial.evidence.receipt');
  }
  if(item.lane==='uiflow-editor'){
    const smoke=structuredClone(result);smoke.smoke_only=true;
    assert.throws(()=>validatePublicQemuGateResult(item,smoke,binding),/full editor/);
  }
}

const args = new Map(); for (let i = 2; i < process.argv.length; i += 2) args.set(process.argv[i], process.argv[i + 1]);
if (args.get('--runtime') && args.get('--firmware-cache')) {
  const runtime = path.resolve(args.get('--runtime')), cache = path.resolve(args.get('--firmware-cache'));
  const manifest = JSON.parse(await fs.readFile(path.join(runtime, 'manifest.json')));
  const {default:factory} = await import(pathToFileURL(path.join(runtime, manifest.assets.module.path)).href);
  const engine = await factory({wasmBinary:await fs.readFile(path.join(runtime, manifest.assets.wasm.path)), print(){}, printErr(){}});
  const jobs = (args.get('--devices') || 'cores3,stickc-plus,atom-matrix').split(',').map(deviceId=>({deviceId}));
  if (args.has('--example')) {
    assert.equal(args.get('--example'),displayExample.id);
    jobs.push({deviceId:displayExample.deviceId,exampleId:displayExample.id});
  }
  for (const {deviceId,exampleId} of jobs) {
    const row = exampleId ? displayWorkbench : registry.profiles.find(item => item.deviceId === deviceId);
    const profile = qemu.profiles.find(item => item.deviceId === deviceId);
    assert.ok(row && profile);
    const base = await fs.readFile(path.join(cache, row.baseSHA256 + '.bin'));
    const options = {profile, registry, baseBytes:base, engine, exampleId};
    const result = await composeUIFlowWorkbenchImage(options);
    assert.equal(result.sha256, row.firmwareSHA256); assert.equal(result.provenance.source_readback_verified, true);
    assert.deepEqual(result.bytes.slice(0, row.vfsOffset), new Uint8Array(base.subarray(0, row.vfsOffset)));
    assert.deepEqual(result.bytes.slice(row.vfsOffset + row.vfsSize, base.length), new Uint8Array(base.subarray(row.vfsOffset + row.vfsSize)));
    assert.ok(result.bytes.slice(base.length).every(byte => byte === 255), 'Flash padding must remain erased');
    const bad = Buffer.from(base); bad[0] ^= 1;
    await assert.rejects(composeUIFlowWorkbenchImage({...options,baseBytes:bad}), /official base SHA256/);
    const changed = structuredClone(registry);
    const main = changed.profiles.find(item => item.deviceId === deviceId).files['main.py'];
    main.text = 'print("altered")\n';
    main.bytes = new TextEncoder().encode(main.text).length;
    await assert.rejects(composeUIFlowWorkbenchImage({...options,registry:changed}), /startup source SHA256/);
    const abort = new AbortController(); abort.abort();
    await assert.rejects(composeUIFlowWorkbenchImage({...options,signal:abort.signal}), /abort/i);
    if (exampleId) {
      assert.equal(result.provenance.example_id,exampleId);
      assert.equal(result.provenance.sdk_version,displayExample.version);
      await assert.rejects(composeUIFlowWorkbenchImage({...options,exampleId:undefined}), /official base SHA256/);
      await assert.rejects(composeUIFlowWorkbenchImage({...options,exampleId:'unknown-example'}), /no matching UIFlow programming example/);
    } else assert.equal(result.provenance.example_id,undefined);
    console.log(`${exampleId || deviceId}: real LittleFS WASM composition and negative controls PASS; guest execution NOT RUN`);
  }
}
console.log('UIFlow programming firmware contracts PASS. Firmware guest execution: NOT RUN.');
