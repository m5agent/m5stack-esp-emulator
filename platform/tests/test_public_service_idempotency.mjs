import assert from 'node:assert/strict';
import {PublicDeviceService} from '../web/public-service.js';

// The stable caller key is a session-create JSON field. Replaying the same
// operation preserves its complete body rather than silently changing a key.
{
  const calls = [], units = [{unit_id: 'pir', port: 'A'}];
  const service = new PublicDeviceService('https://service.example/lab', {fetchImpl: async (url, options) => {
    calls.push({url, options});
    return Response.json({session_id: 'same-session', idempotent_replay: calls.length > 1}, {status: 202});
  }});
  const operation = {deviceId: 'cores3', firmwareId: 'firmware-a', units, idempotencyKey: 'public-op-123'};
  await service.create(operation);
  const replay = await service.create(operation);
  assert.equal(calls.length, 2);
  assert.equal(calls[0].url, 'https://service.example/lab/api/v1/sessions');
  assert.equal(calls[0].options.method, 'POST');
  assert.equal(calls[0].options.headers.has('Idempotency-Key'), false);
  assert.deepEqual(JSON.parse(calls[0].options.body), {
    device_id: 'cores3', firmware_id: 'firmware-a', ttl_seconds: 600,
    units, idempotency_key: 'public-op-123',
  });
  assert.equal(calls[1].options.body, calls[0].options.body);
  assert.equal(replay.idempotent_replay, true);
}

// Cloud startup binds the advertised stock reference, without an uploaded or
// locally recomposed firmware ID and without a programming bootstrap.
{
  const calls=[];
  const service=new PublicDeviceService('https://service.example', {fetchImpl:async(url,options)=>{
    calls.push({url,options});return Response.json({session_id:'cloud'});
  }});
  const uiflowStartup={mode:'cloud',reference_sha256:'a'.repeat(64)};
  await service.create({deviceId:'cores3',uiflowStartup,idempotencyKey:'cloud-key'});
  assert.deepEqual(JSON.parse(calls[0].options.body),{
    device_id:'cores3',ttl_seconds:600,uiflow_startup:uiflowStartup,idempotency_key:'cloud-key',
  });
  assert.equal(calls.length,1,'cloud startup does not upload or fetch a firmware artifact');
}

// Structured API failures retain the HTTP status and code for the controller.
for (const [status, code, outcomeUnknown] of [[409, 'session_idempotency_conflict', false], [503, 'backend_not_ready', true]]) {
  let calls = 0;
  const service = new PublicDeviceService('https://service.example', {fetchImpl: async () => {
    calls++;
    return Response.json({error: {code, message: 'test failure'}}, {status, headers: {'X-Request-ID': 'request-123'}});
  }});
  await assert.rejects(service.create({deviceId: 'cores3', idempotencyKey: 'unchanged-key'}), error => {
    assert.equal(error.status, status);
    assert.equal(error.code, code);
    assert.equal(error.requestId, 'request-123');
    assert.equal(error.outcomeUnknown, outcomeUnknown);
    return true;
  });
  assert.equal(calls, 1, 'the service client must never retry or mint another key');
}

// A malformed success receipt cannot be treated as proof of no allocation.
for (const status of [200, 202, 503]) {
  const service = new PublicDeviceService('https://service.example', {fetchImpl: async () =>
    new Response('{truncated', {status, headers: {'X-Request-ID': 'truncated-123'}})});
  await assert.rejects(service.create({deviceId: 'cores3', idempotencyKey: 'recover-this-key'}), error => {
    assert.equal(error.status, status);
    assert.equal(error.code, 'invalid_service_response');
    assert.equal(error.outcomeUnknown, true);
    assert.equal(error.requestId, 'truncated-123');
    return true;
  });
}

// Transport rejection and cancellation are observable, with no hidden retry.
for (const failure of [new TypeError('network unavailable'), new DOMException('cancelled', 'AbortError')]) {
  let calls = 0;
  const service = new PublicDeviceService('https://service.example', {fetchImpl: async () => {calls++; throw failure;}});
  await assert.rejects(service.create({deviceId: 'cores3', idempotencyKey: 'stable-operation'}), error => {
    if (failure.name === 'AbortError') return error === failure;
    return error.code === 'service_unreachable' && error.cause === failure;
  });
  assert.equal(calls, 1);
}

{
  const instanceId = 'a'.repeat(32);
  const ticket = 'workbench-v2:' + 'b'.repeat(32);
  const calls = [];
  let mismatch = false;
  const service = new PublicDeviceService('https://service.example', {fetchImpl: async (url, options) => {
    calls.push({path:new URL(url).pathname, cache:options.cache, body:JSON.parse(options.body || 'null')});
    return Response.json(options.method === 'POST'
      ? {instance_id:mismatch ? 'c'.repeat(32) : instanceId, idempotency_key:ticket, expires_at:1720000120}
      : {devices:[], workbench_create_recovery:'workbench-v2', workbench_instance_id:instanceId});
  }});
  const now = Date.now;
  try {
    for (const offset of [3_600_000, -3_600_000]) {
      Date.now = () => now() + offset;
      await service.devices();
      assert.deepEqual(await service.prepareCreate(), {instanceId, key:ticket});
      assert.equal(calls.at(-2).cache, 'no-store');
      assert.deepEqual(calls.at(-1), {path:'/api/v1/sessions/prepare-create', cache:undefined, body:{instance_id:instanceId}});
    }
    mismatch = true;
    await assert.rejects(service.prepareCreate(), {code:'workbench_instance_mismatch'});
  } finally {
    Date.now = now;
  }
}

console.log('PUBLIC_SERVICE_IDEMPOTENCY_OK: stable JSON key, server tickets independent of browser clock, HTTP errors, ambiguous receipts and no implicit retry');
