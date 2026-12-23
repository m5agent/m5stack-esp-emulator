import {SerialChannelState, serialChannelLabel} from '../web/serial-channel-state.js';
import assert from 'node:assert/strict';
import {PublicDeviceService, deviceIdentityCapability} from '../web/public-service.js';
import {PublicSessionController} from '../web/public-session-controller.js';
import {claimPendingNativeCreate, nativeRecoveryLocksAvailable, newPendingNativeCreate, readPendingNativeCreates,
  writePendingNativeCreates} from '../web/public-run-recovery.js';

const recoveryTicket = suffix => ({instanceId:'a'.repeat(32),key:`workbench-v2:${suffix.repeat(32)}`});

const deferred = () => {let resolve, reject; const promise = new Promise((yes, no) => {resolve = yes; reject = no;}); return {promise, resolve, reject};};
const tick = () => new Promise(resolve => setImmediate(resolve));
async function until(predicate) {
  const deadline = performance.now() + 2000;
  while (!predicate()) {
    assert.ok(performance.now() < deadline, 'Polling contract did not reach its next phase');
    await new Promise(resolve => setTimeout(resolve, 1));
  }
}
const result = session_id => ({session_id, device_id: 'cores3', state: 'running', display: {width: 320, height: 240}});
const stopped = session_id => ({...result(session_id), state: 'stopped', worker: {lease_active: false}});

// Reloads recover the original server-side binding with no second create.
// The history entry preserves the key when sessionStorage access is denied.
{
  const savedStorage = Object.getOwnPropertyDescriptor(globalThis, 'sessionStorage');
  const savedHistory = Object.getOwnPropertyDescriptor(globalThis, 'history');
  Object.defineProperty(globalThis, 'sessionStorage', {configurable:true,get(){throw new Error('storage denied');}});
  globalThis.history = {state:null,replaceState(value){this.state=value;}};
  try {
    const pending = newPendingNativeCreate({url:'https://service.example',token:'owner-token'}, 'cores3', recoveryTicket('b'));
    assert.equal(writePendingNativeCreates(new Map([[pending.instanceId, pending]])),'history');
    assert.equal(JSON.stringify(history.state).includes('owner-token'),false);
    const record = structuredClone(readPendingNativeCreates().get(pending.instanceId));
    const id = 'b'.repeat(32);
    const service = fakeService();
    service.create = async () => assert.fail('Recovery dispatched a fresh create');
    service.reconcileCreate = async key => {
      assert.equal(key,pending.key);
      return {state:'bound',session_id:id};
    };
    service.session = async sid => result(sid);
    const afterReload = new PublicSessionController({service});
    await afterReload.recoverCreate(record.key,record.deviceId);
    await afterReload.stop();
    assert.deepEqual(service.calls, [['evidence',id],['stop',id]]);
    writePendingNativeCreates(new Map());
    assert.equal(readPendingNativeCreates().size,0);
  } finally {
    if (savedStorage) Object.defineProperty(globalThis,'sessionStorage',savedStorage);
    else delete globalThis.sessionStorage;
    if (savedHistory) Object.defineProperty(globalThis,'history',savedHistory);
    else delete globalThis.history;
  }
}

// An opener may inherit the full record, but only the live owner can use it.
{
  const held = new Set();
  const locks = {async request(name, options, handler) {
    assert.equal(options.ifAvailable,true);
    assert.match(name,/^m5-workbench-create:[a-f0-9]{64}$/);
    if (held.has(name)) return handler(null);
    held.add(name);
    try {return await handler({name});} finally {held.delete(name);}
  }};
  const service = {url:'https://service.example'};
  const owner = newPendingNativeCreate(service,'cores3',recoveryTicket('a'));
  const release = await claimPendingNativeCreate(owner,locks);
  assert.equal(await claimPendingNativeCreate(structuredClone(owner),locks),null);
  const independent = newPendingNativeCreate(service,'cores3',recoveryTicket('c'));
  (await claimPendingNativeCreate(independent,locks))();
  release();
  await tick();
  (await claimPendingNativeCreate(owner,locks))();
}

// A pre-lock record copied from a live opener may observe release, but never
// obtains permission to inspect or stop the opener's session.
{
  const saved = Object.fromEntries(['sessionStorage','opener','history'].map(name =>
    [name,Object.getOwnPropertyDescriptor(globalThis,name)]));
  const legacy = {url:'https://service.example',deviceId:'cores3',key:'workbench-v1:1720000120:' + 'a'.repeat(32)};
  Object.defineProperties(globalThis,{
    sessionStorage:{configurable:true,value:{getItem:()=>JSON.stringify(legacy)}},
    opener:{configurable:true,value:{closed:false}},
    history:{configurable:true,value:{state:null}},
  });
  try {
    const pending = readPendingNativeCreates().get(legacy.url);
    assert.equal(pending.inheritedBeforeLocks,true);
    assert.equal(await claimPendingNativeCreate(pending,{request:()=>assert.fail('Opener still owns the legacy session')}),null);
    const service = fakeService();
    let receipt = {state:'pending',session_id:null};
    service.reconcileCreate = async (key, options) => {
      assert.equal(key,legacy.key);
      assert.equal(options.terminalOnly,true);
      return receipt;
    };
    service.session = async () => assert.fail('Terminal-only recovery read a session');
    const controller = new PublicSessionController({service});
    const query = () => controller.recoverCreate(pending.key,pending.deviceId,{terminalOnly:true});
    await assert.rejects(query());
    receipt = {state:'released',session_id:null};
    await query();
    await controller.stop();
    assert.deepEqual(service.calls,[]);
  } finally {
    for (const [name, descriptor] of Object.entries(saved)) {
      if (descriptor) Object.defineProperty(globalThis,name,descriptor);
      else delete globalThis[name];
    }
  }
}

for (const race of [false,true]) {
  const service = fakeService();
  const id = 'a'.repeat(32);
  let reconciles = 0, reads = 0;
  service.reconcileCreate = async () => race && ++reconciles === 1
    ? {state:'bound',session_id:id} : {state:'released',session_id:null};
  service.session = async () => {reads++; throw Object.assign(new Error('history reclaimed'),{status:404});};
  const controller = new PublicSessionController({service});
  await controller.recoverCreate('original-key','cores3');
  await controller.stop();
  assert.equal(reads,race ? 1 : 0);
  assert.deepEqual(service.calls,[]);
}
assert.equal(nativeRecoveryLocksAvailable({}),false);
await assert.rejects(claimPendingNativeCreate({key:'original-key'},{}),/标签页所有权/);

// Acknowledgments extend the upload deadline. A stalled chunk is resumed
// from the service's last acknowledged offset on a newly connected client.
for (const stalled of [false,true]) {
  const file = new File([new Uint8Array(16)],`fixture-${stalled}.bin`);
  let offset = 0, uploadCount = 0, chunkSignal, allowResume = false, size, digest;
  const client = () => {
    const service = new PublicDeviceService('https://upload.example', {
      uploadIdleTimeoutMs:100, importTimeoutMs:70,
      fetchImpl:async (url, options) => {
        const path = new URL(url).pathname;
        if (path === '/api/v1/artifact-uploads') {
          uploadCount++;
          ({expected_size:size, expected_sha256:digest} = JSON.parse(options.body));
          return Response.json({upload_id:'upload',received_bytes:offset});
        }
        if (path.endsWith('/chunks')) {
          assert.equal(Number(options.headers.get('X-Chunk-Offset')),offset);
          if (stalled && offset === 4 && !allowResume) {
            chunkSignal = options.signal;
            return new Promise(()=>{});
          }
          await new Promise(resolve=>setTimeout(resolve,35));
          offset += options.body.size;
          return Response.json({upload_id:'upload',next_offset:offset});
        }
        if (path.endsWith('/complete')) return Response.json({artifact_id:'artifact'});
        if (path.endsWith('/firmware/import')) return Response.json({firmware_id:'firmware',device_id:'cores3'});
        assert.match(path,/\/artifact-uploads\/upload$/);
        return Response.json({upload_id:'upload',received_bytes:offset,expected_size:size,expected_sha256:digest,name:file.name});
      },
    });
    service.uploads.chunkBytes = 4;
    return service;
  };
  if (stalled) {
    await assert.rejects(client().importFirmware(file,'cores3'),{code:'service_deadline'});
    assert.equal(chunkSignal.aborted,true);
    assert.equal(offset,4);
    allowResume = true;
  }
  assert.equal((await client().importFirmware(file,'cores3')).firmware_id,'firmware');
  assert.equal(offset,16);
  assert.equal(uploadCount,1);
}
function fakeService() {
  const calls = [], pendingSession = deferred();
  return {calls, pendingSession,
    create: async () => result('own1'),
    session: () => pendingSession.promise,
    serial: async () => ({next_offset: 1, data: 'x'}),
    fetch: async () => new Response(new Blob(['frame']), {headers: {'ETag': 'frame1'}}),
    input: async (id, command) => {calls.push(['input', id, command]); return {session_id: id};},
    evidence: async id => {calls.push(['evidence', id]); return new Blob(['zip']);},
    stop: async id => {calls.push(['stop', id]); return stopped(id);},
    request: async path => {calls.push(['request', path]); return {};},
  };
}

// Credentials are sent only to the explicitly chosen API, without cookies or
// redirects; this path never receives arbitrary firmware URL destinations.
{
  const calls = [];
  const service = new PublicDeviceService('https://service.example/lab', {token: 'test-only', fetchImpl: async (url, options) => {
    calls.push({url, options}); return Response.json({devices: [{device_id:'cores3',uiflow_startup:{runtime:'qemu-wifi'},device_identity:{schema_version:1,selectors:['key','mac'],runtimes:['qemu','qemu-wifi'],cloud_default:'persistent-key'}}]});
  }});
  await service.devices();
  assert.equal(calls[0].url, 'https://service.example/lab/api/v1/devices');
  assert.equal(calls[0].options.headers.get('Authorization'), 'Bearer test-only');
  assert.equal(calls[0].options.credentials, 'omit');
  assert.equal(calls[0].options.redirect, 'error');
  assert.throws(() => service.fetch('https://other.example/api/v1/devices'));
  assert.throws(() => service.fetch('/api/v1/../../private'));
  await service.evidence('own1');
  assert.match(calls[1].url, /\/sessions\/own1\/evidence$/);
  await service.create({deviceId:'cores3', uiflowStartup:{mode:'cloud'}, deviceIdentity:{mac:'020000000001'}});
  assert.deepEqual(JSON.parse(calls[2].options.body).device_identity, {mac:'020000000001'});
  await service.create({deviceId:'cores3', uiflowStartup:{mode:'cloud'}});
  assert.equal(Object.hasOwn(JSON.parse(calls[3].options.body), 'device_identity'), false, 'blank identity is omitted for the service default');
}

// A late frame/session response cannot paint a stopped or replaced model.
{
  const service = fakeService(), frames = [], serial = [], states = [];
  const controller = new PublicSessionController({service, shell: {setImage: async () => {frames.push('paint');}}, onSerial: text => serial.push(text), onState: state => states.push(state)});
  await controller.start({deviceId: 'cores3'});
  await controller.stop();
  service.pendingSession.resolve({...result('own1'), uiflow_cloud_status:{state:'observed', webrepl:{state:'heartbeat_observed'}}});
  await tick();
  assert.deepEqual(frames, []);
  assert.deepEqual(serial, []);
  assert.equal(states.some(state => state.session?.uiflow_cloud_status), false, 'a delayed cloud snapshot cannot restore stopped observations');
  assert.deepEqual(service.calls.map(row => row.slice(0, 2)), [['evidence', 'own1'], ['stop', 'own1']]);
}

// Metadata polling transports the full independent cloud observation unchanged.
{
  const service = fakeService(), states = [];
  const controller = new PublicSessionController({service, onState: state => states.push(state)});
  await controller.start({deviceId:'cores3'});
  const cloud = {source:'guest-pcap',state:'observed',pairing:{state:'code_received'},webrepl:{state:'identity_rejected',reason:'mac_not_bound'}};
  service.pendingSession.resolve({...result('own1'),uiflow_cloud_status:cloud});
  await until(() => states.some(state => state.session?.uiflow_cloud_status));
  assert.deepEqual(states.at(-1).session.uiflow_cloud_status,cloud);
  assert.equal(states.at(-1).status,'running','guest lifecycle does not become a cloud success/failure verdict');
  await controller.stop();
}

// A create that succeeds after cancellation is still owned and cleaned up.
{
  const service = fakeService(), created = deferred();
  service.create = () => created.promise;
  const controller = new PublicSessionController({service});
  const abort = new AbortController();
  const start = controller.start({deviceId: 'cores3', signal: abort.signal});
  const rejection = assert.rejects(start, error => error.name === 'AbortError');
  abort.abort();
  const stop = controller.stop();
  created.resolve(result('late1'));
  await Promise.all([stop, rejection]);
  assert.deepEqual(service.calls.map(row => row.slice(0, 2)), [['evidence', 'late1'], ['stop', 'late1']]);
}

// A frame decoding before stop still has to check its owner before commit.
{
  const service = fakeService(), decode = deferred();
  let guard, painted = false;
  const controller = new PublicSessionController({service, shell: {async setImage(blob, sequence, current) {
    guard = current; await decode.promise; if (current()) painted = true; return painted;
  }}});
  await controller.start({deviceId: 'cores3'});
  service.pendingSession.resolve(result('own1'));
  while (!guard) await tick();
  await controller.stop();
  decode.resolve();
  await tick();
  assert.equal(guard(), false);
  assert.equal(painted, false);
}

// Stop releases held controls, requests evidence first, and retains history.
{
  const service = fakeService();
  const controller = new PublicSessionController({service});
  await controller.start({deviceId: 'cores3'});
  await controller.input({kind: 'key', key: 'a', action: 'down'});
  await controller.stop();
  assert.deepEqual(service.calls.map(row => row[0]), ['input', 'input', 'evidence', 'stop']);
  assert.equal(service.calls[1][2].action, 'up');
}
// A failed DELETE must retain ownership and support retry, including dispose.
{
  const service = fakeService(), states = [];
  let attempts = 0, creates = 0;
  service.create = async () => {creates++; return result('retry1');};
  service.stop = async id => {attempts++; if (attempts < 3) throw new Error('503 offline'); return stopped(id);};
  const controller = new PublicSessionController({service, onState: state => states.push(state)});
  await controller.start({deviceId: 'cores3'});
  await assert.rejects(controller.stop(), /503/);
  assert.equal(controller.current.session_id, 'retry1');
  assert.equal(states.at(-1).status, 'stop_pending');
  await assert.rejects(controller.start({deviceId: 'cores3'}), /503/);
  assert.equal(creates, 1, 'a failed stop must prevent replacement creates');
  await controller.dispose();
  assert.equal(controller.current, null);
  assert.equal(controller.disposed, true);
}

// Concurrent stops share the request and retain the ID until confirmation.
{
  const service = fakeService(), confirmation = deferred();
  let attempts = 0;
  service.stop = async () => {attempts++; return confirmation.promise;};
  const controller = new PublicSessionController({service});
  await controller.start({deviceId: 'cores3'});
  const first = controller.stop(), second = controller.stop();
  await tick();
  assert.equal(attempts, 1);
  assert.equal(controller.current.session_id, 'own1');
  confirmation.resolve(stopped('own1'));
  await Promise.all([first, second]);
  assert.equal(controller.current, null);
}

// Late-create cancellation cleanup can fail without losing the new guest.
{
  const service = fakeService(), created = deferred();
  let attempts = 0;
  service.create = () => created.promise;
  service.stop = async id => {if (++attempts === 1) throw new Error('offline'); return stopped(id);};
  const controller = new PublicSessionController({service});
  const abort = new AbortController();
  const start = controller.start({deviceId: 'cores3', signal: abort.signal});
  const rejected = assert.rejects(start, /offline/);
  abort.abort();
  created.resolve(result('late-retry'));
  await rejected;
  assert.equal(controller.current.session_id, 'late-retry');
  await controller.stop();
  assert.equal(controller.current, null);
}
// A committed create whose response is lost is recovered with the same immutable
// request. Caller edits cannot alter the replay or create a second guest.
{
  const service = fakeService(), requests = [], allocated = new Map();
  const units = [{unit_id: 'pir', port_id: 'A'}];
  service.create = async ({signal, ...request}) => {
    requests.push(structuredClone(request));
    if (!allocated.has(request.idempotencyKey)) allocated.set(request.idempotencyKey, result('lost1'));
    if (requests.length === 1) throw new TypeError('response lost');
    return allocated.get(request.idempotencyKey);
  };
  const controller = new PublicSessionController({service, createKey: () => 'stable-request'});
  await assert.rejects(controller.start({deviceId: 'cores3', firmwareId: 'fw1', units}), /response lost/);
  units[0].port_id = 'B';
  assert.ok(controller.createIntent);
  await Promise.all([controller.stop(), controller.stop()]);
  assert.equal(allocated.size, 1);
  assert.equal(requests.length, 2);
  assert.deepEqual(requests[0], requests[1]);
  assert.equal(requests[1].units[0].port_id, 'A');
  assert.equal(controller.createIntent, null);
  assert.equal(controller.current, null);
  assert.deepEqual(service.calls.map(row => row.slice(0, 2)), [['evidence', 'lost1'], ['stop', 'lost1']]);
}

// If the first POST never arrived, cancellation recovery may allocate the same
// intent once, then immediately clean it up; it never changes the key.
{
  const service = fakeService(), requests = [];
  service.create = async ({signal, ...request}) => {
    requests.push(request);
    if (requests.length === 1) throw new TypeError('offline before dispatch');
    return result('canceled-new');
  };
  const controller = new PublicSessionController({service, createKey: () => 'not-dispatched'});
  await assert.rejects(controller.start({deviceId: 'cores3'}));
  await controller.dispose();
  assert.deepEqual(requests[0], requests[1]);
  assert.equal(controller.current, null);
  assert.equal(controller.disposed, true);
}

// A lost cloud-startup receipt replays the captured reference even if the
// directory or selected startup mode changes before cancellation cleanup.
{
  const service=fakeService(),requests=[];
  const uiflowStartup={mode:'cloud',reference_sha256:'a'.repeat(64)};
  const deviceIdentity={mac:'020000000001'};
  service.create=async({signal,...request})=>{
    requests.push(request);
    if(requests.length===1)throw new TypeError('cloud receipt lost');
    return result('cloud-lost');
  };
  const controller=new PublicSessionController({service,createKey:()=> 'cloud-stable'});
  await assert.rejects(controller.start({deviceId:'cores3',uiflowStartup,deviceIdentity}),/receipt lost/);
  uiflowStartup.reference_sha256='b'.repeat(64);uiflowStartup.mode='local';
  deviceIdentity.mac='020000000002';
  await controller.stop();
  assert.deepEqual(requests[0],requests[1]);
  assert.deepEqual(requests[1].uiflowStartup,{mode:'cloud',reference_sha256:'a'.repeat(64)});
  assert.deepEqual(requests[1].deviceIdentity,{mac:'020000000001'});
  assert.equal(requests[1].firmwareId,undefined);
  assert.deepEqual(service.calls.map(row=>row.slice(0,2)),[['evidence','cloud-lost'],['stop','cloud-lost']]);
}

// A later 401 must not erase an already ambiguous allocation. Replacement
// starts remain blocked until the original key is recovered and stopped.
{
  const service = fakeService(), requests = [];
  service.create = async ({signal, ...request}) => {
    requests.push(request);
    if (requests.length === 1) throw new TypeError('lost');
    if (requests.length === 2) throw Object.assign(new Error('expired token'), {status:401, code:'unauthorized'});
    return result('recover-after-auth');
  };
  const controller = new PublicSessionController({service, createKey: () => 'never-replace'});
  await assert.rejects(controller.start({deviceId: 'cores3', firmwareId: 'original'}));
  await assert.rejects(controller.start({deviceId: 'cores3', firmwareId: 'replacement'}), /expired token/);
  assert.ok(controller.createIntent);
  await controller.stop();
  assert.ok(requests.every(request => request.firmwareId === 'original' && request.idempotencyKey === 'never-replace'));
}

// Explicit first-attempt pre-allocation errors do not invent an orphan guest.
for (const [status,code] of [[429,'capacity_exhausted'],[400,'invalid_uiflow_startup'],
  [409,'uiflow_startup_conflict'],[409,'uiflow_startup_unavailable'],[409,'uiflow_startup_reference_mismatch'],
  [400,'invalid_device_identity'],[409,'unsupported_device_identity'],[409,'device_identity_device_mismatch'],
  [409,'device_identity_in_use'],[503,'device_identity_store_invalid'],[503,'device_identity_store_unavailable']]) {
  const service = fakeService(); let creates = 0;
  service.create = async () => {creates++; throw Object.assign(new Error('preallocation rejection'), {status,code});};
  const controller = new PublicSessionController({service});
  await assert.rejects(controller.start({deviceId: 'cores3'}), /preallocation/);
  assert.equal(controller.createIntent, null);
  await controller.stop();
  assert.equal(creates, 1);
}

// The real HTTP adapter conservatively marks 5xx uncertain, including these
// source-proven pre-allocation store failures.
for (const code of ['device_identity_store_invalid','device_identity_store_unavailable']) {
  let attempts=0;
  const service=new PublicDeviceService('https://service.example', {fetchImpl:async()=>{
    attempts++;return Response.json({error:{code,message:'Identity store unavailable'}},{status:503});
  }});
  const controller=new PublicSessionController({service});
  await assert.rejects(controller.start({deviceId:'cores3'}),error=>error.code===code&&error.outcomeUnknown===true);
  assert.equal(controller.createIntent,null,'the explicit pre-allocation store contract overrides the generic 5xx flag');
  await controller.stop();assert.equal(attempts,1);
}

// The same fixed error cannot erase a previous ambiguous allocation attempt.
{
  const service=fakeService();let attempts=0;
  service.create=async()=>{
    if(++attempts===1)throw new TypeError('receipt lost');
    if(attempts===2)throw Object.assign(new Error('store unavailable'),{status:503,code:'device_identity_store_unavailable',outcomeUnknown:true});
    return result('identity-recovered');
  };
  const controller=new PublicSessionController({service});
  await assert.rejects(controller.start({deviceId:'cores3'}),/receipt lost/);
  await assert.rejects(controller.stop(),/store unavailable/);
  assert.ok(controller.createIntent?.uncertain);
  await controller.stop();assert.equal(controller.createIntent,null);
  assert.deepEqual(service.calls.map(row=>row.slice(0,2)),[['evidence','identity-recovered'],['stop','identity-recovered']]);
}

// A malformed success receipt is ambiguous, never permission to stop an ID
// belonging to another device.
{
  const service = fakeService(); let creates = 0;
  service.create = async () => ++creates === 1 ? {...result('other'),device_id:'core2'} : result('verified');
  const controller = new PublicSessionController({service});
  await assert.rejects(controller.start({deviceId:'cores3'}), /收据/);
  assert.equal(controller.current, null);
  await controller.stop();
  assert.ok(service.calls.every(row => row[1] === 'verified'));
}

// HTTP 200/stopping is not terminal. Keep ownership until the service confirms
// stopped/failed and releases its worker lease.
{
  const service = fakeService(), confirmation = deferred();
  service.stop = async id => ({...result(id),state:'stopping',stop_pending:true,worker:{lease_active:true}});
  service.session = () => confirmation.promise;
  const controller = new PublicSessionController({service,stopPollIntervalMs:0});
  await controller.start({deviceId:'cores3'});
  const closing = controller.stop();
  await tick();
  assert.equal(controller.current.session_id, 'own1');
  confirmation.resolve(stopped('own1'));
  await closing;
  assert.equal(controller.current, null);
}

// A stop confirmation timeout keeps the same ID available for a later retry.
{
  const service = fakeService(); let stopCalls = 0;
  service.stop = async id => ++stopCalls === 1 ? {...result(id),state:'stopping',stop_pending:true} : stopped(id);
  service.session = async id => ({...result(id),state:'failed',worker:{lease_active:true}});
  const controller = new PublicSessionController({service,stopConfirmAttempts:2,stopPollIntervalMs:0});
  await controller.start({deviceId:'cores3'});
  await assert.rejects(controller.stop(), /尚未确认停止/);
  assert.equal(controller.current.session_id, 'own1');
  await controller.stop();
  assert.equal(controller.current, null);
}

// A hung request is bounded, retains its key, and cannot regain UI ownership
// after recovery has already stopped the same guest.
{
  const service = fakeService(), late = deferred(), requests = [];
  service.create = ({signal, ...request}) => {requests.push(request); return requests.length === 1 ? late.promise : Promise.resolve(result('timeout1'));};
  const controller = new PublicSessionController({service,createTimeoutMs:5,createKey:()=> 'timeout-key'});
  await assert.rejects(controller.start({deviceId:'cores3'}), /创建收据超时/);
  assert.ok(controller.createIntent);
  await controller.stop();
  late.resolve(result('timeout1'));
  await tick();
  assert.deepEqual(requests[0],requests[1]);
  assert.equal(controller.current,null);
}
// Unknown or malformed worker receipts never prove the lease was released.
for (const worker of [undefined, {}, {lease_active: null}, {lease_active: 'false'}]) {
  const service = fakeService();
  service.stop = async id => ({...result(id), state:'stopped', worker});
  service.session = async id => ({...result(id), state:'stopped', worker});
  const controller = new PublicSessionController({service,stopConfirmAttempts:1,stopPollIntervalMs:0});
  await controller.start({deviceId:'cores3'});
  await assert.rejects(controller.stop(), /尚未确认停止/);
  assert.equal(controller.current.session_id,'own1');
  service.stop = async id => stopped(id);
  await controller.stop();
}

// A stalled ZIP must not prevent DELETE. The actual request is aborted, and
// a late ZIP cannot overwrite the evidence of a subsequent session.
{
  const service = fakeService(), zip = deferred(), errors = [];
  let evidenceSignal;
  service.evidence = (id, {signal}) => {evidenceSignal=signal; return zip.promise;};
  const controller = new PublicSessionController({service,stopRequestTimeoutMs:5,onError:error=>errors.push(error)});
  await controller.start({deviceId:'cores3'});
  await controller.stop();
  assert.equal(evidenceSignal.aborted,true);
  assert.equal(controller.current,null);
  assert.ok(errors.some(error=>/证据 ZIP 未取得/.test(error.message)));
  assert.ok(service.calls.some(row=>row[0]==='stop'));
  zip.resolve(new Blob(['late-zip']));
  await tick();
  assert.equal(controller.lastEvidence,undefined);
}

// Hung DELETE/status reads end in a retryable failure retaining the identity.
for (const phase of ['delete','confirmation']) {
  const service = fakeService(), pending = deferred();
  let stopSignal;
  service.stop = async (id, {signal}) => {
    if (phase==='delete') {stopSignal=signal; return pending.promise;}
    return {...result(id),state:'stopping',stop_pending:true,worker:{lease_active:true}};
  };
  service.session = (id, {signal}={}) => {
    if (signal && phase==='confirmation') stopSignal=signal;
    return pending.promise;
  };
  const controller = new PublicSessionController({service,stopRequestTimeoutMs:5,stopPollIntervalMs:0});
  await controller.start({deviceId:'cores3'});
  await assert.rejects(controller.stop(), /超时/);
  assert.equal(stopSignal.aborted,true);
  assert.equal(controller.current.session_id,'own1');
  assert.equal(controller.stopOperation,null);
  service.stop = async id=>stopped(id);
  await controller.stop();
  pending.resolve(stopped('own1'));
  await tick();
  assert.equal(controller.current,null);
}

// Hung old inputs neither prevent stop nor poison the next session's queues.
{
  const service = fakeService(), oldInput = deferred(), errors=[];
  service.input = async id=>id==='own1' ? oldInput.promise : {session_id:id};
  const controller = new PublicSessionController({service,stopRequestTimeoutMs:5,onError:error=>errors.push(error)});
  await controller.start({deviceId:'cores3'});
  void controller.input({kind:'key',key:'a',action:'down'});
  await tick();
  await controller.stop();
  assert.equal(controller.inputQueues.size,0);
  assert.ok(errors.some(error=>/输入释放超时/.test(error.message)));
  service.create = async ()=>result('own2');
  await controller.start({deviceId:'cores3'});
  assert.deepEqual(await controller.input({kind:'key',key:'a',action:'down'}),{session_id:'own2'});
  await controller.stop();
  oldInput.resolve({session_id:'own1'});
  await tick();
}

// Slow session metadata no longer holds display delivery behind a serial GET
// and the 350ms metadata cadence. Every frame still comes from the owned guest.
{
  const service = fakeService(), frames = [], requests = [];
  let fetches = 0;
  service.fetch = async (path, options) => {
    requests.push({path, options});
    return new Response(new Blob([String(++fetches)]), {headers: {ETag: `frame-${fetches}`}});
  };
  const controller = new PublicSessionController({service, shell: {setImage: async () => true}, onFrame: value => frames.push(value)});
  await controller.start({deviceId: 'cores3'});
  await until(() => frames.length >= 3);
  assert.equal(controller.metadataFlight?.generation, controller.generation, 'the original session GET is still pending');
  assert.equal(controller.serialOffset, 0);
  assert.ok(requests.every(row => row.path === '/api/v1/sessions/own1/frame.png?max_age_ms=1'));
  assert.ok(requests.every(row => row.options.cache === 'no-store'));
  assert.equal(requests[1].options.headers['If-None-Match'], 'frame-1');
  assert.deepEqual(frames.slice(0, 3).map(frame => frame.sequence), [1, 2, 3]);
  await controller.stop();
  const count = fetches;
  service.pendingSession.resolve(result('own1'));
  await new Promise(resolve => setTimeout(resolve, 45));
  assert.equal(fetches, count, 'stop clears both loops, including a scheduled display read');
}

// A stalled frame fetch neither delays serial/state progress nor starts more
// frame requests. Stop aborts that fetch and a late response cannot regain UI.
{
  const service = fakeService(), pending = deferred(), painted = [], states = [], serial = [];
  let fetches = 0, frameSignal, sessions = 0;
  service.session = async id => {sessions++; return result(id);};
  service.serial = async () => ({next_offset: sessions, data: String(sessions)});
  service.fetch = (path, {signal}) => {fetches++; frameSignal = signal; return pending.promise;};
  const controller = new PublicSessionController({service, pollIntervalMs: 1, frameIntervalMs: 1,
    shell: {setImage: async () => {painted.push('paint'); return true;}}, onSerial: value => serial.push(value), onState: value => states.push(value)});
  await controller.start({deviceId: 'cores3'});
  await until(() => serial.length >= 3);
  await controller.pollFrames(controller.generation, 'own1');
  assert.equal(fetches, 1, 'one display request remains in flight');
  assert.ok(states.length >= 3);
  await controller.stop();
  assert.equal(frameSignal.aborted, true);
  pending.resolve(new Response(new Blob(['late']), {headers: {ETag: 'late'}}));
  await tick();
  assert.deepEqual(painted, []);
  assert.equal(controller.etag, null);
}

// Slow image decoding is part of the display lane's single in-flight work.
// Switching away and back to the same shell still fences that old decoder.
{
  const service = fakeService(), decode = deferred(), observations = [], guards = [];
  let fetches = 0, paints = 0;
  const shell = {async setImage(blob, sequence, current) {
    guards.push(current);
    if (sequence === 1) await decode.promise;
    if (!current()) return false;
    paints++; return true;
  }};
  service.fetch = async () => {fetches++; return new Response(new Blob(['frame']), {headers: {ETag: `etag-${fetches}`}});};
  const controller = new PublicSessionController({service, shell, frameIntervalMs: 1, onFrame: value => observations.push(value)});
  await controller.start({deviceId: 'cores3'});
  await until(() => guards.length === 1);
  await controller.pollFrames(controller.generation, 'own1');
  assert.equal(fetches, 1, 'decode cannot queue another capture');
  controller.setShell({setImage: async () => true});
  controller.setShell(shell);
  assert.equal(guards[0](), false, 'shell epoch fences a swap back to the same object');
  decode.resolve();
  await until(() => observations.length >= 1);
  assert.equal(observations[0].sequence, 2, 'the old decode is never published');
  assert.equal(paints, observations.length);
  assert.notEqual(controller.etag, 'etag-1');
  await controller.stop();
}

// Conditional responses keep the current texture, while a failed image commit
// must not cache an ETag that would suppress the missing texture on retry.
{
  const service = fakeService(), requests = [], frames = [];
  let attempt = 0;
  service.fetch = async (path, options) => {
    requests.push(options.headers);
    if (++attempt === 3) return new Response(null, {status: 304});
    return new Response(new Blob(['frame']), {headers: {ETag: 'same-frame'}});
  };
  const controller = new PublicSessionController({service, frameIntervalMs: 60000,
    shell: {setImage: async () => attempt !== 1}, onFrame: value => frames.push(value)});
  await controller.start({deviceId: 'cores3'});
  await until(() => frames.length === 1);
  assert.equal(controller.frameReady, false);
  assert.equal(controller.etag, null);
  clearTimeout(controller.frameTimer);
  await controller.pollFrames(controller.generation, 'own1');
  clearTimeout(controller.frameTimer);
  assert.equal(requests[1]['If-None-Match'], undefined);
  assert.equal(controller.frameReady, true);
  await controller.pollFrames(controller.generation, 'own1');
  clearTimeout(controller.frameTimer);
  assert.equal(requests[2]['If-None-Match'], 'same-frame');
  assert.equal(frames.length, 2, '304 never decodes or republishes a stale frame');
  assert.equal(controller.frameReady, true);
  await controller.stop();
}

// Reset aborts both old lanes and discards a pre-reset image even when a
// noncompliant transport resolves it after the new generation is displaying.
{
  const service = fakeService(), beforeReset = deferred(), reset = deferred(), frames = [];
  let fetches = 0, oldSignal;
  service.fetch = (path, {signal}) => {
    if (++fetches === 1) {oldSignal = signal; return beforeReset.promise;}
    return Promise.resolve(new Response(new Blob(['new']), {headers: {ETag: 'after-reset'}}));
  };
  service.request = () => reset.promise;
  const controller = new PublicSessionController({service, shell: {setImage: async () => true}, onFrame: value => frames.push(value)});
  await controller.start({deviceId: 'cores3'});
  const resetting = controller.reset();
  await tick();
  assert.equal(oldSignal.aborted, true);
  assert.equal(fetches, 1, 'polling stays paused until reset acknowledges');
  reset.resolve({});
  await resetting;
  await until(() => frames.length === 1);
  beforeReset.resolve(new Response(new Blob(['old']), {headers: {ETag: 'before-reset'}}));
  await tick();
  assert.equal(frames.length, 1);
  assert.equal(controller.etag, 'after-reset');
  await controller.stop();
}

// A terminal session update fences an already decoding image and ends both
// polling lanes without waiting for the display response to finish.
{
  const service = fakeService(), decode = deferred(), guards = [], frames = [];
  const controller = new PublicSessionController({service, shell: {async setImage(blob, sequence, current) {
    guards.push(current); await decode.promise; return current();
  }}, onFrame: value => frames.push(value)});
  await controller.start({deviceId: 'cores3'});
  await until(() => guards.length === 1);
  service.pendingSession.resolve(stopped('own1'));
  await tick();
  assert.equal(controller.current.state, 'stopped');
  assert.equal(guards[0](), false);
  decode.resolve();
  await tick();
  assert.deepEqual(frames, []);
  assert.equal(controller.frameFlight, null);
  assert.equal(controller.metadataFlight, null);
  await controller.stop();
}

const servoProfile = {deviceId: 'stackchan', board: 'm5stackchan', firmwareSHA256: 'a'.repeat(64), outputs: {kind: 'stackchan-scs-qom-v1', path: '/machine/scs_servo', property: 'state',
  calibration: {yawZeroTicks: 460, pitchZeroTicks: 620, tickDegrees: 5 / 16, yawDirection: 1, pitchDirection: 1}}};
const servoState = (packets = 1) => ({schema_version: 1, source: 'qemu-uart1-scs-controller', powered: true, packets, rejected_packets: 0,
  motion_model: 'command-time-position-v1', pwm_motion_modelled: false,
  servos: [470, 650].map((position, index) => ({id: index + 1, present_position: position, goal_position: position + 10,
    torque: 1, mode: 'position', moving: true, goal_time_ms: 100, goal_speed: 0, pwm: 0}))});
const servoReceipt = (packets = 1) => ({session_id: 'own1', path: '/machine/scs_servo', property: 'state', value: servoState(packets)});
const servoCapability = () => ({session_id: 'own1', path: '/machine/scs_servo', properties: [{name: 'state', type: 'any'}]});
function servoService() {
  const service = fakeService();
  service.create = async () => ({...result('own1'), device_id: 'stackchan', firmware_sha256: 'a'.repeat(64)});
  service.stop = async id => ({...stopped(id), device_id: 'stackchan'});
  return service;
}

// Native output is the same owned guest's validated controller readback.
// It progresses independently of metadata and never turns goal into present.
{
  const service = servoService(), outputs = [], availability = [], requests = [];
  let packets = 0;
  service.request = async (path, options) => {
    requests.push({path, options});
    return path.includes('/qom/list?') ? servoCapability() : servoReceipt(++packets);
  };
  const controller = new PublicSessionController({service, outputProfile: servoProfile, outputIntervalMs: 1,
    onDeviceState: value => outputs.push(value), onOutputState: value => availability.push(value)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => outputs.length >= 3);
  assert.ok(controller.metadataFlight, 'the native QOM lane does not await session polling');
  assert.equal(requests.filter(row => row.path.includes('/qom/list?')).length, 1);
  assert.ok(requests.every(row => row.path.startsWith('/api/v1/sessions/own1/qom') && row.path.includes('path=%2Fmachine%2Fscs_servo')));
  assert.ok(requests.every(row => row.options.signal instanceof AbortSignal));
  assert.equal(outputs[0].device_id, 'stackchan');
  assert.equal(outputs[0].servos[0].present_position, 470);
  assert.equal(outputs[0].servos[0].goal_position, 480);
  assert.equal(controller.outputObservation.transport, 'native-service-qom-v1');
  assert.equal(controller.outputObservation.session_id, 'own1');
  assert.equal(controller.outputObservation.firmware_sha256, 'a'.repeat(64));
  assert.deepEqual(availability.map(row => row.status), ['available']);
  assert.equal(controller.profile, undefined, 'native readback does not invent a browser runtime receipt/profile');
  await controller.stop();
}

// Unsupported old backends stay explicitly unknown after one capability read.
// Display delivery remains live, with no repeated QOM request or error spam.
{
  const service = servoService(), outputs = [], availability = [], errors = [];
  let requests = 0, frames = 0;
  service.request = async () => {requests++; return {...servoCapability(), properties: []};};
  const controller = new PublicSessionController({service, outputProfile: servoProfile, outputIntervalMs: 1, frameIntervalMs: 1,
    shell: {setImage: async () => true}, onFrame: () => frames++, onDeviceState: value => outputs.push(value),
    onOutputState: value => availability.push(value), onError: value => errors.push(value)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => availability.length === 1 && frames >= 3);
  await controller.pollOutputs(controller.generation, 'own1');
  assert.equal(requests, 1);
  assert.equal(controller.outputStatus, 'unavailable');
  assert.deepEqual(outputs, []);
  assert.deepEqual(errors, []);
  assert.equal(availability[0].transport, 'native-service-qom-v1');
  await controller.stop();
}

// Cross-session, wrong-path, wrong-property and untrusted controller payloads
// all fail closed before any angle reaches the model callback.
for (const corrupt of [
  receipt => {receipt.session_id = 'other';}, receipt => {receipt.path = '/machine/other';},
  receipt => {receipt.property = 'goal';}, receipt => {receipt.value.source = 'host-fake';},
  receipt => {receipt.value.servos[0].present_position = NaN;},
]) {
  const service = servoService(), outputs = [], availability = [];
  service.request = async path => {
    if (path.includes('/qom/list?')) return servoCapability();
    const receipt = servoReceipt(); corrupt(receipt); return receipt;
  };
  const controller = new PublicSessionController({service, outputProfile: servoProfile,
    onDeviceState: value => outputs.push(value), onOutputState: value => availability.push(value)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => availability.length === 1);
  assert.equal(availability[0].status, 'unavailable');
  assert.deepEqual(outputs, []);
  assert.equal(controller.lastDeviceState, null);
  await controller.stop();
}

// Legacy QMP errors and restricted native APIs disable the optional output
// lane once, preserving frame/session control and explicit unknown state.
for (const [status, code] of [[404, 'not_found'], [500, 'qmp_error'], [403, 'runtime_acl_denied']]) {
  const service = servoService(), availability = [], errors = [];
  let requests = 0;
  service.request = async () => {requests++; throw Object.assign(new Error('Unavailable controller fixture'), {status, code});};
  const controller = new PublicSessionController({service, outputProfile: servoProfile,
    onOutputState: value => availability.push(value), onError: error => errors.push(error)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => availability.length === 1);
  await controller.pollOutputs(controller.generation, 'own1');
  assert.equal(requests, 1);
  assert.equal(availability[0].status, 'unavailable');
  assert.deepEqual(errors, []);
  await controller.stop();
}

// A hung capability response cannot block frames, queue more probes, or begin
// reading controller state after its session has already stopped.
{
  const service = servoService(), capability = deferred(), outputs = [];
  let requests = 0, signal, frames = 0;
  service.request = (path, options) => {requests++; signal = options.signal; return capability.promise;};
  const controller = new PublicSessionController({service, outputProfile: servoProfile, frameIntervalMs: 1,
    shell: {setImage: async () => true}, onFrame: () => frames++, onDeviceState: value => outputs.push(value)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => frames >= 3);
  await controller.pollOutputs(controller.generation, 'own1');
  assert.equal(requests, 1);
  await controller.stop();
  assert.equal(signal.aborted, true);
  capability.resolve(servoCapability());
  await tick();
  assert.equal(requests, 1);
  assert.deepEqual(outputs, []);
}

// Reset invalidates an in-flight state reply, repeats capability discovery,
// and publishes only the new native generation's controller observation.
{
  const service = servoService(), oldState = deferred(), outputs = [];
  let capabilities = 0, reads = 0;
  service.request = async path => {
    if (path.endsWith('/reset')) return {};
    if (path.includes('/qom/list?')) {capabilities++; return servoCapability();}
    return ++reads === 1 ? oldState.promise : servoReceipt(20);
  };
  const controller = new PublicSessionController({service, outputProfile: servoProfile,
    onDeviceState: value => outputs.push(value)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => reads === 1);
  await controller.reset();
  await until(() => outputs.length === 1);
  oldState.resolve(servoReceipt(2));
  await tick();
  assert.equal(capabilities, 2);
  assert.equal(outputs.length, 1);
  assert.equal(outputs[0].packets, 20);
  await controller.stop();
}

// Replacing the shell forces a fresh application of even an unchanged state;
// the old in-flight reply cannot paint a shell swapped away and back.
{
  const service = servoService(), oldState = deferred(), outputs = [], shell = {};
  let reads = 0;
  service.request = async path => path.includes('/qom/list?') ? servoCapability() : ++reads === 1 ? oldState.promise : servoReceipt(5);
  const controller = new PublicSessionController({service, shell, outputProfile: servoProfile, outputIntervalMs: 1,
    onDeviceState: value => outputs.push(value)});
  await controller.start({deviceId: 'stackchan'});
  await until(() => reads === 1);
  controller.setShell({}); controller.setShell(shell);
  oldState.resolve(servoReceipt(1));
  await until(() => outputs.length === 1);
  assert.equal(outputs[0].packets, 5);
  controller.setShell({});
  await until(() => outputs.length === 2);
  assert.equal(outputs[1].packets, 5);
  await controller.stop();
}

// Pending reset and a failed post-reset capability read cannot expose the
// previous generation's validated position/timestamp as a current observation.
{
  const service = servoService(), resetAck = deferred();
  let afterReset = false;
  service.request = async path => {
    if (path.endsWith('/reset')) return resetAck.promise;
    if (path.includes('/qom/list?')) {
      if (afterReset) throw Object.assign(new Error('post-reset QMP unavailable'), {code: 'qmp_error'});
      return servoCapability();
    }
    return servoReceipt(7);
  };
  const controller = new PublicSessionController({service, outputProfile: servoProfile});
  await controller.start({deviceId: 'stackchan'});
  await until(() => controller.lastDeviceState !== null);
  assert.ok(controller.outputObservation.observed_at);
  afterReset = true;
  const resetting = controller.reset();
  await tick();
  assert.equal(controller.outputStatus, 'pending');
  assert.equal(controller.lastDeviceState, null);
  assert.equal(controller.outputObservation, null);
  resetAck.resolve({});
  await resetting;
  await until(() => controller.outputStatus === 'unavailable');
  assert.equal(controller.lastDeviceState, null);
  assert.equal(controller.outputObservation, null);
  await controller.stop();
}

// Output metadata cannot point at another device/controller or bypass its
// explicit firmware binding. Devices without a profile never probe SCS.
{
  const invalid = structuredClone(servoProfile); invalid.outputs.path = '/machine/other';
  assert.throws(() => new PublicSessionController({service: servoService(), outputProfile: invalid}), /output profile/);
  for (const firmwareSHA256 of [undefined, null, '', 'short', 'A'.repeat(64), 'g'.repeat(64), 123]) {
    assert.throws(() => new PublicSessionController({service: servoService(), outputProfile: {...servoProfile, firmwareSHA256}}), /explicit firmware SHA-256/);
  }
  const service = servoService(), availability = []; let reads = 0;
  service.request = async () => {reads++; return servoCapability();};
  const controller = new PublicSessionController({service, outputProfile: {...servoProfile, firmwareSHA256: 'b'.repeat(64)}, onOutputState: value => availability.push(value)});
  await assert.rejects(controller.start({deviceId: 'cores3'}), /不属于/);
  await controller.start({deviceId: 'stackchan'});
  await until(() => availability.length === 1);
  assert.equal(availability[0].status, 'unavailable');
  assert.equal(reads, 0, 'wrong firmware cannot use the declared geometry/readback binding');
  await controller.stop();
  const plain = new PublicSessionController({service});
  await plain.start({deviceId: 'stackchan'});
  await plain.pollOutputs(plain.generation, 'own1');
  assert.equal(reads, 0, 'unbound outputs never probe an arbitrary native backend');
  await plain.stop();
}

console.log('PUBLIC_SESSION_CONTROLLER_OK: independent single-flight frame/metadata/native-SCS lanes, fresh conditional frames, validated capability/receipt/firmware binding, unknown unsupported outputs, generation/shell/reset/stop fences and create recovery');

// Stream ownership rejects delayed A/B/A responses and never combines logs.
{
  const channels = [{channel:'console',transport:'console',bytes:4},{channel:'usb-serial-jtag',transport:'usb-serial-jtag',bytes:3}];
  const state = new SerialChannelState('own1'); state.update({...result('own1'),serial_channels:channels});
  const consoleRequest=state.request(); state.select('usb-serial-jtag'); const usbRequest=state.request();
  assert.equal(state.accept(consoleRequest,{session_id:'own1',channel:'console',data:'UART',next_offset:4}),null);
  state.accept(usbRequest,{session_id:'own1',channel:'usb-serial-jtag',data:'USB',next_offset:3});
  assert.equal(state.view().text,'USB');state.select('console');
  assert.equal(state.accept(consoleRequest,{data:'late UART',next_offset:9}),null);
  const request=state.request(); state.accept(request,{data:'UART',next_offset:4});
  assert.equal(state.accept(request,{data:'UART',next_offset:4}),null,'duplicate concurrent response is discarded');
  assert.equal(state.view().text,'UART');state.select('usb-serial-jtag');assert.equal(state.view().text,'USB');
  assert.throws(()=>state.accept(state.request(),{session_id:'other',channel:'usb-serial-jtag',data:'x',next_offset:4}));
  assert.throws(()=>state.accept(state.request(),{channel:'console',data:'x',next_offset:4}));
  const cdc = {channel:'usb-cdc',transport:'usb-cdc',bytes:4};
  state.update({...result('own1'),serial_channels:[...channels,cdc]});
  assert.equal(serialChannelLabel(cdc),'USB OTG CDC');
  state.select('usb-cdc');
  assert.equal(state.request().offset,0);
  state.accept(state.request(),{session_id:'own1',channel:'usb-cdc',data:'>>> ',next_offset:4});
  assert.equal(state.view().text,'>>> ');
  state.select('usb-serial-jtag'); assert.equal(state.view().text,'USB');
  state.update({...result('own1'),serial_channels:[]});assert.equal(state.request(),null);
}
// The actual controller carries channel and cursor to the service, fences late
// output on a switch, and restores the previous channel's separate cursor.
{
  const service=fakeService(), pending=deferred(), views=[], calls=[];
  const session={...result('own1'),serial_channels:[{channel:'console',transport:'console',bytes:4},{channel:'usb-serial-jtag',transport:'usb-serial-jtag',bytes:3}]};
  service.create=async()=>session;service.session=async()=>session;
  service.serial=async(id,offset,options)=>{calls.push([id,offset,options.channel]);return calls.length===1?pending.promise:{session_id:id,channel:options.channel,data:offset?'':'USB',next_offset:3};};
  const controller=new PublicSessionController({service,pollIntervalMs:1,onSerialView:view=>views.push(view)});
  await controller.start({deviceId:'cores3'});await until(()=>calls.length===1);
  controller.selectSerialChannel('usb-serial-jtag');pending.resolve({session_id:'own1',channel:'console',data:'UART',next_offset:4});
  await until(()=>views.some(view=>view.text==='USB'));
  assert.ok(calls.some(row=>row[2]==='usb-serial-jtag'&&row[1]===0));assert.ok(!views.some(view=>view.text.includes('UART')));
  await controller.stop();
}

// A stopped session can be paged from zero and switched to another raw
// source. An arbitrary byte-page boundary can split a UTF-8 character.
{
  const service = fakeService(), views = [];
  const prefix = 'a'.repeat(65535) + '中\r\n>>> ';
  const uart = Buffer.concat([Buffer.from(prefix + '\uFEFFÿ�⟦FF⟧😀'), Buffer.from([0xff, 0, 0xed, 0xa0, 0x80, 0xe2, 0x82])]);
  const captures = {console: Buffer.from('merged\r\n'), uart0: uart};
  const session = {...result('own1'), state:'stopped', serial_epoch:0,
    serial_channels: Object.entries(captures).map(([channel, raw]) => ({channel, transport:channel, bytes:raw.length}))};
  service.session = async () => session;
  service.serial = async (id, offset, {channel, raw}) => {
    assert.equal(raw, true);
    const bytes = captures[channel].subarray(offset, offset + 65536);
    return {session_id:id, channel, data:bytes.toString(), offset, next_offset:offset+bytes.length,
      serial_epoch:0, data_base64:bytes.toString('base64')};
  };
  const controller = new PublicSessionController({service, onSerialView:view => views.push(view)});
  await controller.adoptSession(session);
  await until(() => views.at(-1)?.text === 'merged\r\n');
  controller.selectSerialChannel('uart0');
  await until(() => views.at(-1)?.bytes === uart.length);
  assert.equal(views.at(-1).text, prefix + '\uFEFFÿ�⟦⟦FF⟧😀⟦FF⟧⟦00⟧⟦ED⟧⟦A0⟧⟦80⟧⟦E2⟧⟦82⟧');
  assert.equal(views.at(-1).escaped, true);
  const {channel, blob} = await controller.downloadSerial();
  assert.equal(channel, 'uart0');
  assert.deepEqual(Buffer.from(await blob.arrayBuffer()), uart);
  controller.selectSerialChannel('console');
  assert.equal(views.at(-1).text, 'merged\r\n');
  await controller.stop();
  const retained = await controller.downloadSerial();
  assert.equal(retained.channel, 'console');
  assert.equal(await retained.blob.text(), 'merged\r\n');
}

// Either metadata or a serial page can be the first to observe a reset.
for (const viaSnapshot of [true, false]) {
  const stream = new SerialChannelState('own1', Infinity);
  const before = Buffer.from('old\r\n');
  const after = Buffer.from('new\r\nnext\r\n');
  const snapshot = (raw, epoch) => ({session_id: 'own1', serial_epoch: epoch, serial_channels:
    ['console', 'uart0'].map(channel => ({channel, transport: channel, bytes: raw.length}))});
  const receipt = ({channel, offset}, raw, epoch) => ({
    session_id: 'own1', channel, offset, next_offset: raw.length, serial_epoch: epoch,
    data: raw.subarray(offset).toString(), data_base64: raw.subarray(offset).toString('base64'),
  });

  stream.update(snapshot(before, 1));
  for (const channel of ['uart0', 'console']) {
    stream.select(channel);
    const request = stream.request();
    stream.accept(request, receipt(request, before, 1));
  }

  const oldRequest = stream.request();
  assert.equal(oldRequest.offset, before.length);
  if (viaSnapshot) {
    stream.update(snapshot(after, 2));
  } else {
    const reset = stream.accept(oldRequest, receipt(oldRequest, after, 2));
    assert.equal(reset.reset, true);
    stream.update(snapshot(before, 1)); // The snapshot can lag the serial page.
  }
  assert.equal(stream.view().text, '');
  assert.equal(stream.accept(oldRequest, receipt(oldRequest, before, 1)), null);
  const nextRequest = stream.request();
  assert.equal(nextRequest.offset, 0);
  const current = stream.accept(nextRequest, receipt(nextRequest, after, 2));
  assert.equal(current.text, after.toString());
  assert.deepEqual(Buffer.from(stream.slice(0, current.text.length).bytes), after);
  assert.equal(stream.select('uart0').text, '');
  assert.equal(stream.request().offset, 0);
}
console.log('PASS serial capture epoch clears all cached sources and rereads a regrown capture from byte zero');

// A final poll after service restoration must replace the rendered and
// copyable bytes even when older services reused a lower or equal epoch.
for (const restoredEpoch of [3, 0, 1]) {
  const sessionId = 'restored-tab5';
  const oldBytes = Buffer.from('old\r\n'), freshBytes = Buffer.from('new\r\nnext\r\n');
  const session = (state, restored, serial_epoch, bytes) => ({
    session_id: sessionId, device_id: 'tab5', state, restored, serial_epoch, serial_bytes: bytes.length,
  });
  const page = (bytes, serial_epoch) => ({
    session_id: sessionId, channel: 'console', serial_epoch, offset: 0, next_offset: bytes.length,
    data: bytes.toString(), data_base64: bytes.toString('base64'),
  });
  const restored = session('failed', true, restoredEpoch, freshBytes);
  const service = {
    session: async () => restored,
    serial: async (id, offset) => {
      assert.equal(id, sessionId);
      assert.equal(offset, 0);
      return page(freshBytes, restoredEpoch);
    },
  };
  const rendered = [], errors = [];
  const controller = new PublicSessionController({service,
    onSerialView: view => rendered.push(view.text), onError: error => errors.push(error)});
  controller.current = session('running', false, 1, oldBytes);
  controller.pollAbort = new AbortController();
  const state = controller.serialChannels = new SerialChannelState(sessionId, Infinity);
  state.update(controller.current);
  assert.equal(state.accept(state.request(), page(oldBytes, 1)).text, oldBytes.toString());
  const staleRequest = state.request();

  await controller.poll(controller.generation, sessionId);
  assert.equal(controller.current.state, 'failed');
  assert.deepEqual(errors, []);
  const initialText = restoredEpoch === 1 ? oldBytes.toString() : '';
  assert.deepEqual(rendered, [initialText, freshBytes.toString()]);
  assert.deepEqual(Buffer.from(state.slice(0, rendered.at(-1).length).bytes), freshBytes);
  assert.equal(state.accept(staleRequest, page(oldBytes, 1)), null);
  assert.equal(state.update(restored).text, freshBytes.toString());
  assert.ok(!controller.timer);
}
console.log('PASS restored terminal serial view and Copy use the complete replacement capture');

// A same-epoch restore can preserve an unchanged capture through a failed
// read, but a successful rewind must still replace same-size legacy captures.
for (const replacement of ['old log\r\nnext\r\n', 'new log\r\nnext\r\n', null]) {
  const sessionId = 'restored-tab5';
  const capture = Buffer.from('old log\r\nnext\r\n');
  const session = {session_id: sessionId, device_id: 'tab5', state: 'running', serial_epoch: 1, serial_bytes: capture.length};
  const restored = {...session, state: 'failed', restored: true};
  const receipt = bytes => ({session_id: sessionId, channel: 'console', serial_epoch: 1, offset: 0,
    next_offset: bytes.length, data: bytes.toString(), data_base64: bytes.toString('base64')});
  const views = [], offsets = [], errors = [];
  let finish;
  const completed = new Promise(resolve => {finish = resolve;});
  const service = {
    session: async () => restored,
    serial: async (id, offset) => {
      assert.equal(id, sessionId);
      offsets.push(offset);
      if (offsets.length === 1) throw new DOMException('interrupted serial request', 'AbortError');
      if (replacement === null) throw new Error('serial is still unavailable');
      return receipt(Buffer.from(replacement));
    },
  };
  const controller = new PublicSessionController({service, pollIntervalMs: 1,
    onSerialView: view => {views.push(view); if (views.length === 3) finish();},
    onError: error => {errors.push(error.message); finish();}});
  controller.current = session;
  controller.pollAbort = new AbortController();
  const state = controller.serialChannels = new SerialChannelState(sessionId, Infinity);
  state.update(session);
  state.accept(state.request(), receipt(capture));
  const oldRequest = state.request();
  await controller.poll(controller.generation, sessionId);
  try {
    assert.equal(controller.current.state, 'failed');
    assert.deepEqual(offsets, [0]);
    assert.deepEqual(views.map(view => view.text), [capture.toString()]);
    assert.equal(state.view().downloadable, true);
    assert.deepEqual(Buffer.from(state.slice(0, Infinity).bytes), capture);
    assert.equal(state.accept(oldRequest, receipt(capture)), null);
    await completed;
    // Check terminal polling is quiescent after a success or the one retry.
    await new Promise(resolve => setTimeout(resolve, 10));
    assert.deepEqual(offsets, [0, 0]);
    const expected = replacement ?? capture.toString();
    assert.equal(state.view().text, expected);
    assert.deepEqual(Buffer.from(state.slice(0, Infinity).bytes), Buffer.from(expected));
    assert.deepEqual(errors, replacement === null ? ['serial is still unavailable'] : []);
  } finally {
    controller.stopPolling();
  }
}
console.log('PASS same-epoch terminal restore keeps 15 copyable bytes through a failed read and retries once from zero');

// A retry at the second page must leave the committed view and raw Copy data
// intact until the replay is complete, including UTF-8 split across pages.
{
  const pageSize = 65536;
  const capture = Buffer.from('a'.repeat(pageSize - 2) + '中' + 'b'.repeat(16) + '\n');
  const changed = Buffer.from(capture.toString().replace(/^a/, 'A').replace(/b\n$/, 'B\n'));
  const beforeGrowth = Buffer.concat([capture, Buffer.alloc(4215, 0x63)]);
  const grown = Buffer.concat([beforeGrowth, Buffer.alloc(45, 0x64)]);
  assert.equal(beforeGrowth.length, 69769);
  assert.equal(grown.length, 69814);
  for (const [cached, restoredCapture, retrySucceeds] of [
    [capture, capture, false],
    [capture, capture, true],
    [capture, changed, true],
    [beforeGrowth, grown, false],
    [beforeGrowth, grown, true],
  ]) {
    const sessionId = 'restored-tab5';
    const session = {session_id: sessionId, device_id: 'tab5', state: 'running', serial_epoch: 0, serial_bytes: cached.length};
    const restored = {...session, state: 'failed', restored: true, serial_bytes: restoredCapture.length};
    const receipt = (bytes, offset) => {
      const page = bytes.subarray(offset, offset + pageSize);
      return {session_id: sessionId, channel: 'console', serial_epoch: 0, offset, next_offset: offset + page.length,
        data: page.toString(), data_base64: page.toString('base64')};
    };
    const retry = deferred();
    const views = [], offsets = [], errors = [];
    const service = {
      session: async () => restored,
      serial: async (id, offset) => {
        assert.equal(id, sessionId);
        offsets.push(offset);
        if (offsets.length === 2) throw new DOMException('interrupted serial request', 'AbortError');
        if (offsets.length === 3) {
          await retry.promise;
          if (!retrySucceeds) throw new Error('serial page still unavailable');
        }
        return receipt(restoredCapture, offset);
      },
    };
    const controller = new PublicSessionController({service, pollIntervalMs: 1,
      onSerialView: view => views.push(view), onError: error => errors.push(error.message)});
    controller.current = session;
    controller.pollAbort = new AbortController();
    const state = controller.serialChannels = new SerialChannelState(sessionId, Infinity);
    state.update(session);
    for (const offset of [0, pageSize]) state.accept(state.request(), receipt(cached, offset));

    try {
      await controller.poll(controller.generation, sessionId);
      await until(() => offsets.length === 3);
      assert.deepEqual(offsets, [0, pageSize, pageSize]);
      assert.ok(views.every(view => view.text === cached.toString() && view.bytes === cached.length && view.downloadable));
      assert.deepEqual(Buffer.from(state.slice(0, Infinity).bytes), cached);
      retry.resolve();
      await until(() => !controller.metadataFlight);
      const expected = retrySucceeds ? restoredCapture : cached;
      assert.equal(controller.current.state, 'failed');
      assert.equal(state.view().bytes, expected.length);
      assert.equal(state.view().text, expected.toString());
      assert.equal(state.view().downloadable, true);
      assert.deepEqual(Buffer.from(state.slice(0, Infinity).bytes), expected);
      assert.deepEqual(errors, retrySucceeds ? [] : ['serial page still unavailable']);
    } finally {
      retry.resolve();
      controller.stopPolling();
    }
  }
}
console.log('PASS unchanged and growing same-epoch multipage restores keep 65554 or 69769 visible and copyable bytes through a failed retry and publish complete replays once (69814 bytes after growth)');

// Stream valid UTF-8 and escape malformed bytes regardless of the page boundary.
{
  const raw = Buffer.from([0xe2, 0x3e, 0xc0, 0xaf, 0xe0, 0x9f, 0xff, 0xf0, 0x9f, 0x98, 0x80, 0xf4, 0x90, 0x80, 0xf0, 0x9f]);
  for (let split = 0; split <= raw.length; split++) {
    const state = new SerialChannelState('own1');
    for (const [offset, end, final] of [[0, split, false], [split, raw.length, true]]) {
      state.accept(state.request(), {session_id:'own1', channel:'console', offset, next_offset:end,
        data:'', data_base64:raw.subarray(offset, end).toString('base64')}, {final});
    }
    assert.equal(state.view().text, '⟦E2⟧>⟦C0⟧⟦AF⟧⟦E0⟧⟦9F⟧⟦FF⟧😀⟦F4⟧⟦90⟧⟦80⟧⟦F0⟧⟦9F⟧');
  }
}

// A partial multibyte suffix stays visible and recoverable while the stream is
// live, and becomes readable once the next page completes the character.
{
  const state = new SerialChannelState('own1');
  state.update({...result('own1'), serial_channels:[{channel:'console',transport:'console',bytes:3}]});
  state.accept(state.request(), {session_id:'own1', channel:'console', offset:0, next_offset:3,
    data:'', data_base64:Buffer.from([0x41, 0xe4, 0xb8]).toString('base64')});
  assert.equal(state.view().text, 'A⟦E4⟧⟦B8⟧');
  assert.equal(state.view().escaped, true);
  let slice = state.slice(0, state.view().text.length);
  assert.deepEqual(Buffer.from(slice.bytes), Buffer.from([0x41, 0xe4, 0xb8]));
  assert.equal(slice.text, 'A⟦E4⟧⟦B8⟧');
  slice = state.slice(1, 3); // interior of the E4 escape still maps to that byte
  assert.deepEqual(Buffer.from(slice.bytes), Buffer.from([0xe4]));
  assert.equal(slice.text, '⟦E4⟧');
  state.update({...result('own1'), serial_channels:[{channel:'console',transport:'console',bytes:6}]});
  state.accept(state.request(), {session_id:'own1', channel:'console', offset:3, next_offset:6,
    data:'', data_base64:Buffer.from([0xad, 0x42, 0xff]).toString('base64')});
  assert.equal(state.view().text, 'A中B⟦FF⟧');
  slice = state.slice(0, state.view().text.length);
  assert.deepEqual(Buffer.from(slice.bytes), Buffer.from([0x41, 0xe4, 0xb8, 0xad, 0x42, 0xff]));
  assert.equal(slice.text, 'A中B⟦FF⟧');
  // A selection touching any part of a token maps to that token's exact bytes.
  const text = state.view().text, at = text.indexOf('⟦FF⟧');
  slice = state.slice(at + 1, at + 3);
  assert.deepEqual(Buffer.from(slice.bytes), Buffer.from([0xff]));
  assert.equal(slice.text, '⟦FF⟧');
  // A surrogate pair maps to its four UTF-8 bytes; a literal ⟦ to its three.
  const literal = new SerialChannelState('own1');
  literal.update({...result('own1'), serial_channels:[{channel:'console',transport:'console',bytes:7}]});
  literal.accept(literal.request(), {session_id:'own1', channel:'console', offset:0, next_offset:7,
    data:'', data_base64:Buffer.from('⟦😀', 'utf8').toString('base64')});
  assert.equal(literal.view().text, '⟦⟦😀');
  slice = literal.slice(0, 1);
  assert.deepEqual(Buffer.from(slice.bytes), Buffer.from('⟦', 'utf8'));
  assert.equal(slice.text, '⟦⟦');
  slice = literal.slice(2, 3); // half of the emoji's surrogate pair
  assert.deepEqual(Buffer.from(slice.bytes), Buffer.from('😀', 'utf8'));
  assert.equal(slice.text, '😀');
}

// Download starts at zero and is bound to the selected source and snapshot
// size even if selection changes and more serial bytes arrive during export.
{
  const service = fakeService(), firstPage = deferred(), calls = [];
  const controller = new PublicSessionController({service});
  controller.serialChannels = new SerialChannelState('own1');
  const session = {...result('own1'), serial_epoch: 4, serial_channels: [
    {channel:'console', transport:'console', bytes:0}, {channel:'usb-serial-jtag', transport:'usb-serial-jtag', bytes:3},
  ]};
  controller.serialChannels.update(session);
  controller.serialChannels.select('usb-serial-jtag');
  service.session = async () => session;
  service.serial = async (id, offset, {channel, raw}) => {
    calls.push([id, offset, channel, raw]);
    const chunk = offset === 0 ? await firstPage.promise : Buffer.from([0xff, 0x44]);
    return {session_id:id, channel, offset, next_offset:offset+chunk.length, data:chunk.toString(), serial_epoch:4,
      data_base64:chunk.toString('base64')};
  };
  const download = controller.downloadSerial();
  await until(() => calls.length === 1);
  controller.serialChannels.select('console');
  firstPage.resolve(Buffer.from('AB'));
  const {channel, blob} = await download;
  assert.equal(channel, 'usb-serial-jtag');
  assert.deepEqual(Buffer.from(await blob.arrayBuffer()), Buffer.from([0x41, 0x42, 0xff]));
  assert.deepEqual(calls, [['own1',0,channel,true], ['own1',2,channel,true]]);

  controller.serialChannels.select(channel);
  service.serial = async id => ({session_id:id, channel, offset:0, next_offset:0, data:'', serial_epoch:4, data_base64:''});
  await assert.rejects(controller.downloadSerial(), /不完整/);
  service.serial = async id => ({session_id:id, channel, offset:0, next_offset:3, data:'ABC', serial_epoch:4});
  await assert.rejects(controller.downloadSerial(), /未返回原始串口字节/);

  // A reset that truncates and regrows the capture between pages keeps valid
  // session, channel and offset receipts, but changes the capture generation.
  const resetService = fakeService();
  const resetController = new PublicSessionController({service: resetService});
  resetController.serialChannels = new SerialChannelState('reset');
  const resetSession = {session_id:'reset', device_id:'tab5', state:'running', serial_epoch:7,
    serial_channels:[{channel:'console', transport:'console', bytes:4}]};
  resetController.serialChannels.update(resetSession);
  resetService.session = async () => resetSession;
  resetService.serial = async (id, offset, {channel}) => ({
    session_id:id, channel, offset, next_offset:offset + 2, data:'AB', serial_epoch: offset ? 8 : 7,
    data_base64:Buffer.from(offset ? 'CD' : 'AB').toString('base64')});
  await assert.rejects(resetController.downloadSerial(), /已重置/);
  // A page without the capture generation cannot be proven consistent either.
  resetService.serial = async (id, offset, {channel}) => ({
    session_id:id, channel, offset, next_offset:offset + 2, data:'AB',
    data_base64:Buffer.from(offset ? 'CD' : 'AB').toString('base64')});
  await assert.rejects(resetController.downloadSerial(), /已重置/);
  // Legacy receipts without a capture generation fail closed rather than mixing.
  resetService.session = async () => ({...resetSession, serial_epoch: undefined});
  await assert.rejects(resetController.downloadSerial(), /捕获版本/);
  resetService.session = async () => resetSession;
  resetService.serial = async (id, offset, {channel}) => ({
    session_id:id, channel, offset, next_offset:offset + 2, data:'AB', serial_epoch: 7,
    data_base64:Buffer.from(offset ? 'CD' : 'AB').toString('base64')});
  const consistent = await resetController.downloadSerial();
  assert.equal(await consistent.blob.text(), 'ABCD');
  // A raw download without the documented text receipt is rejected instead of mixed.
  resetService.serial = async (id, offset, {channel}) => ({
    session_id:id, channel, offset, next_offset:offset + 2, serial_epoch: 7,
    data_base64:Buffer.from('AB').toString('base64')});
  await assert.rejects(resetController.downloadSerial(), /收据不匹配/);
}
console.log('SERIAL_SOURCE_OK: source-bound downloads, capture generation fencing, incomplete capture rejection and reversible UTF-8');

// Identity negotiation uses the actual client/controller, not version guesses.
// These are HTTP host fixtures: no guest or cloud identity is synthesized.
const identityCapability = {schema_version:1,selectors:['key','mac'],runtimes:['qemu','qemu-wifi'],cloud_default:'persistent-key'};
function identityClient({capability=identityCapability, receipt, failStop=false, loseFirst=false, createGate}={}) {
  const calls=[];let posts=0,stops=0;
  const service=new PublicDeviceService('https://identity.example',{fetchImpl:async(url,options)=>{
    const method=options.method||'GET';calls.push({method,body:options.body&&JSON.parse(options.body),path:new URL(url).pathname});
    if(url.endsWith('/devices'))return Response.json({devices:[{device_id:'cores3',runtime:'qemu',creatable:true,
      uiflow_startup:{modes:['cloud'],runtime:'qemu-wifi',reference_sha256:'a'.repeat(64)},
      ...(capability===null?{}:{device_identity:capability})}]});
    if(method==='POST'){
      posts++;if(loseFirst&&posts===1)throw new Error('lost POST response');
      if(createGate)await createGate.promise;
      return Response.json({...result('identity-own'),display:null,...(receipt===undefined?{}:{device_identity:receipt})});
    }
    if(method==='DELETE'){
      if(failStop&&++stops===1)return Response.json({error:{code:'cleanup_failed',message:'fixture cleanup pending'}},{status:503});
      return Response.json(stopped('identity-own'));
    }
    if(url.endsWith('/evidence'))return new Response('host fixture only');
    throw new Error('unexpected fixture request');
  }});
  const states=[],controller=new PublicSessionController({service,onState:value=>states.push(value),createKey:()=> 'identity-same-key'});
  controller.poll=controller.pollFrames=controller.pollOutputs=()=>{};
  return {service,controller,calls,states};
}
for(const capability of [null,{}, {schema_version:2,selectors:['mac'],runtimes:['qemu']},
  {...identityCapability,runtimes:['network']},{...identityCapability,selectors:[]}]){
  const x=identityClient({capability});await x.service.devices();
  await assert.rejects(x.controller.start({deviceId:'cores3',deviceIdentity:{mac:'020000000001'}}),error=>error.code==='unsupported_device_identity');
  assert.equal(x.calls.some(row=>row.method==='POST'),false,'unadvertised identity fails before allocation');
  assert.equal(x.controller.createIntent,null);assert.equal(x.controller.current,null);
}
assert.equal(deviceIdentityCapability({uiflow_startup:{modes:['cloud']}}),null);
{
  const x=identityClient({capability:null});await x.service.devices();
  await x.controller.start({deviceId:'cores3',uiflowStartup:{mode:'cloud'}});
  assert.equal(Object.hasOwn(x.calls.find(row=>row.method==='POST').body,'device_identity'),false,'legacy cloud remains available without a persistence claim');
  await x.controller.stop();
}
for(const [request,receipt] of [
  [{mac:'020000000001'},undefined],
  [{mac:'020000000001'},{source:'explicit-mac',mac:'02:00:00:00:00:02'}],
  [{mac:'020000000001'},{source:'persistent-fixture',key:'wrong',mac:'02:00:00:00:00:01'}],
  [{key:'named-board'},{source:'persistent-fixture',key:'another',mac:'02:00:00:00:00:01'}],
  [{key:'named-board'},{source:'explicit-mac',key:'named-board',mac:'02:00:00:00:00:01'}],
  [{key:'named-board'},{source:'persistent-fixture',key:'named-board',mac:'00:00:00:00:00:00'}],
  [{key:'named-board'},{source:'persistent-fixture',key:'named-board',mac:'03:00:00:00:00:01'}],
]){
  const x=identityClient({receipt});await x.service.devices();
  await assert.rejects(x.controller.start({deviceId:'cores3',deviceIdentity:request}),error=>error.code==='device_identity_receipt_mismatch');
  assert.equal(x.states.some(state=>state.status==='running'),false,'unconfirmed identity is never presented as started');
  assert.equal(x.calls.filter(row=>row.method==='POST').length,1);
  assert.equal(x.calls.filter(row=>row.method==='DELETE').length,1);
  assert.ok(x.calls.findIndex(row=>row.path.endsWith('/evidence'))<x.calls.findIndex(row=>row.method==='DELETE'));
  assert.equal(x.controller.current,null);assert.equal(x.controller.createIntent,null);
}
for(const [request,receipt] of [
  [{mac:'02AABB000001'},{source:'explicit-mac',mac:'02:aa:bb:00:00:01'}],
  [{key:'named-board'},{source:'persistent-fixture',key:'named-board',mac:'02:aa:bb:00:00:01'}],
]){
  const x=identityClient({receipt});await x.service.devices();
  const session=await x.controller.start({deviceId:'cores3',deviceIdentity:request});
  assert.equal(session.session_id,'identity-own');assert.equal(x.states[0].status,'running');
  await x.controller.stop();
}
{
  const x=identityClient({failStop:true});await x.service.devices();
  await assert.rejects(x.controller.start({deviceId:'cores3',deviceIdentity:{mac:'020000000001'}}),error=>error.code==='device_identity_receipt_mismatch'&&error.cleanupPending);
  assert.equal(x.controller.current.session_id,'identity-own');assert.equal(x.controller.createIntent,null);
  await x.controller.stop();
  assert.equal(x.controller.current,null);assert.equal(x.calls.filter(row=>row.method==='POST').length,1,'cleanup retry never creates another session');
}
{
  const x=identityClient({loseFirst:true});await x.service.devices();
  await assert.rejects(x.controller.start({deviceId:'cores3',deviceIdentity:{key:'named-board'}}),/lost POST/);
  assert.ok(x.controller.createIntent?.uncertain);
  await x.controller.stop();
  const posts=x.calls.filter(row=>row.method==='POST');assert.equal(posts.length,2);
  assert.deepEqual(posts[0].body,posts[1].body,'uncertain create replays identical selector and key');
  assert.equal(x.calls.filter(row=>row.method==='DELETE').length,1);
  assert.equal(x.controller.current,null);assert.equal(x.controller.createIntent,null);
}
{
  const createGate=deferred(),x=identityClient({createGate});await x.service.devices();
  const abort=new AbortController();
  const started=x.controller.start({deviceId:'cores3',deviceIdentity:{mac:'020000000001'},signal:abort.signal});
  const rejected=assert.rejects(started,error=>error.code==='device_identity_receipt_mismatch');
  await until(()=>x.calls.some(row=>row.method==='POST'));
  abort.abort();const stop=x.controller.stop();createGate.resolve();
  await Promise.all([rejected,stop]);
  assert.equal(x.calls.filter(row=>row.method==='DELETE').length,1,'late mismatch remains single-owner cleanup');
  assert.equal(x.controller.current,null);assert.equal(x.controller.createIntent,null);
}
for (const network of [undefined, null]) {
  const x = identityClient({loseFirst: true});
  await assert.rejects(x.controller.start({deviceId: 'cores3', network}), /lost POST/);
  await x.controller.stop();
  const posts = x.calls.filter(call => call.method === 'POST');
  assert.equal(posts.length, 2);
  assert.equal(Object.hasOwn(posts[0].body, 'network'), network === null);
  assert.equal(posts[0].body.network, network);
  assert.deepEqual(posts[1].body, posts[0].body);
}
console.log('Identity capability and receipt host controls passed');
