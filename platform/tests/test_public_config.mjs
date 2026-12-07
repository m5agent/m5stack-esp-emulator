import assert from 'node:assert/strict';
import { assetUrl, siteRoot, resolveDevice, parseLaunchConfig, buildStandaloneUrl, buildShareUrl, normalizeServiceUrl, selectExecutionLane } from '../web/public-config.js';
import { downloadFirmware, normalizeFirmwareUrl } from '../web/public-firmware.js';
import { sha256Bytes } from '../web/sha256.js';
import { checkBrowserReferences } from './public_reference_contract.mjs';

const pageUrl = 'https://m5agent.github.io/m5stack-esp-emulator/';
const catalog = { devices: [{id:'cores3',path:'esp32-s3/cores3'}, {id:'papermono',path:'esp32-s3/papermono'}] };
const root = siteRoot(new URL('platform/web/public-config.js', pageUrl));
assert.equal(root.href, pageUrl);
for (const [options, expected, reason] of [
  [{browserAvailable:true,serviceReady:true},'service','auto prefers the connected native model'],
  [{browserAvailable:true,serviceReady:false},'browser','static browser export remains usable without a service'],
  [{browserAvailable:false,serviceReady:true},'service','browser availability is independent of native availability'],
  [{browserAvailable:false,serviceReady:false},null,'missing capabilities do not authorize execution'],
  [{mode:'browser',browserAvailable:true,serviceReady:true},'browser','explicit browser choice wins over a connected service'],
  [{mode:'browser',browserAvailable:false,serviceReady:true},null,'explicit browser choice cannot silently switch engines'],
  [{mode:'service',browserAvailable:true,serviceReady:false},null,'explicit service choice cannot silently switch engines'],
  [{mode:'service',browserAvailable:true,serviceReady:true},'service','explicit connected service is preserved'],
  [{hasAttachments:true,browserAvailable:true,serviceReady:true},'service','Units require their service path'],
  [{hasAttachments:true,browserAvailable:true,serviceReady:false},null,'browser admission does not include attached Units'],
  [{mode:'browser',hasAttachments:true,browserAvailable:true,serviceReady:true},null,'explicit browser rejects unsupported Units'],
  [{mode:'model',hasAttachments:true,browserAvailable:true,serviceReady:true},'model','model-only mode never executes firmware'],
]) assert.equal(selectExecutionLane(options),expected,reason);
assert.throws(()=>selectExecutionLane({mode:'unknown',browserAvailable:true,serviceReady:true}),{code:'invalid_mode'});
for (const path of ['/platform/web/app.css', 'platform/web/app.css', '/m5stack-esp-emulator/platform/web/app.css']) {
  assert.equal(assetUrl(path, root), `${pageUrl}platform/web/app.css`);
}
for (const path of ['../private', '%2e%2e/private', '//other.test/x', 'https://other.test/x']) assert.throws(() => assetUrl(path, root));
assert.equal(resolveDevice('M5CoreS3', catalog).id, 'cores3');
assert.equal(resolveDevice('devices/esp32-s3/cores3', catalog).id, 'cores3');
assert.throws(() => resolveDevice('m5papers3', catalog), {code:'unknown_device'});
const browserCatalog = {devices:[...catalog.devices,{id:'papers3',path:null}]};
for(const alias of ['m5papers3','paper-s3','m5stack-c139']) assert.equal(resolveDevice(alias,browserCatalog).id,'papers3');
const browserLaunch = parseLaunchConfig('?device=m5papers3&mode=browser&autostart=0',browserCatalog,{pageUrl});
assert.equal(browserLaunch.device.id,'papers3');
assert.equal(browserLaunch.mode,'browser');
assert.equal(browserLaunch.autostart,false);
assert.equal(parseLaunchConfig('?mode=model',catalog).autostart,false);
assert.equal(parseLaunchConfig('',catalog).autostart,true);
assert.throws(()=>parseLaunchConfig('?autostart=yes',catalog),{code:'invalid_autostart'});
assert.equal(new URL(buildShareUrl({deviceId:'papers3',mode:'browser',autostart:false},pageUrl)).searchParams.get('mode'),'browser');
assert.equal(normalizeFirmwareUrl('http://www.github.com/user/project/blob/main/firmware.bin?raw=true'), 'https://raw.githubusercontent.com/user/project/main/firmware.bin');
for (const url of ['javascript:alert(1)', 'data:text/html,a', 'https://user:secret@example.test/a.bin', 'https://example.test/a?token=private', 'https://example.test/a#<script>', 'http://example.test/a.bin']) assert.throws(() => normalizeFirmwareUrl(url, {pageUrl}));
assert.throws(() => normalizeServiceUrl('https://service.test/?token=secret'), {code:'service_credentials'});
assert.throws(() => normalizeServiceUrl('http://service.test'), {code:'insecure_service_url'});
assert.equal(normalizeServiceUrl('https://service.test/prefix/api/v1/'), 'https://service.test/prefix');
const launch = parseLaunchConfig('?device=core-s3&token=private&firmware=https%3A%2F%2Fexample.test%2Fa.bin', catalog, {pageUrl});
assert.equal(launch.device.id, 'cores3');
assert.equal(launch.warnings.length, 1);
assert.equal(JSON.stringify(launch).includes('private'), false);
assert.throws(() => parseLaunchConfig('?device=cores3&device=papermono', catalog), {code:'duplicate_parameter'});
assert.throws(() => parseLaunchConfig('?sha256=<img>', catalog), {code:'invalid_sha256'});
const share = buildShareUrl({deviceId:'cores3',firmware:'https://example.test/a.bin'}, `${pageUrl}?token=private#secret`);
assert.equal(share.includes('private'), false);
assert.equal(share.includes('secret'), false);

const payload = new Uint8Array([0xe9, 3, 2, 1]);
const calls = [];
const progress = [];
const result = await downloadFirmware('https://example.test/a.bin', {
  expectedSha256: sha256Bytes(payload), onProgress: value => progress.push(value),
  fetchImpl: async (url, options) => { calls.push(options); return new Response(payload); },
});
assert.deepEqual(new Uint8Array(result.bytes), payload);
assert.equal(result.sha256, sha256Bytes(payload));
assert.equal(result.name, 'a.bin');
assert.equal(progress.at(-1).phase, 'downloaded');
assert.equal(calls[0].credentials, 'omit');
assert.equal(calls[0].referrerPolicy, 'no-referrer');
await assert.rejects(downloadFirmware('https://example.test/a.bin', {expectedSha256:'0'.repeat(64),fetchImpl:async()=>new Response(payload)}), {code:'sha256_mismatch'});
await assert.rejects(downloadFirmware('https://example.test/a.bin', {fetchImpl:async()=>{throw new TypeError('private debug text');}}), {code:'firmware_cors_or_network'});
await assert.rejects(downloadFirmware('https://example.test/a.bin', {fetchImpl:async()=>new Response('<html>',{headers:{'content-type':'text/html'}})}), {code:'firmware_html'});
await assert.rejects(downloadFirmware('https://example.test/a.bin', {fetchImpl:async()=>new Response(new Uint8Array())}), {code:'empty_firmware'});
await assert.rejects(downloadFirmware('https://example.test/a.bin', {maxBytes:3,fetchImpl:async()=>new Response(payload)}), {code:'firmware_too_large'});
await assert.rejects(downloadFirmware('https://example.test/a.bin', {maxBytes:3,fetchImpl:async()=>new Response(payload,{headers:{'content-length':'4'}})}), {code:'firmware_too_large'});
const cancel = new AbortController();
cancel.abort();
let requested = false;
await assert.rejects(downloadFirmware('https://example.test/a.bin', {signal:cancel.signal,fetchImpl:async()=>{requested=true;}}), {name:'AbortError'});
assert.equal(requested, false);
const during = new AbortController();
await assert.rejects(downloadFirmware('https://example.test/a.bin', {
  signal:during.signal, onProgress:()=>during.abort(), fetchImpl:async()=>new Response(payload),
}), {name:'AbortError'});
console.log('public URL, credential, streaming, hash, CORS and cancellation contracts passed');

const { parseEmbedCommand, normalizeEmbedOrigin, createEmbedReporter, preferredEmbedHeight, MAX_EMBED_CODE_BYTES } = await import('../web/public-embed.js');
{
  const parent = {};
  const parentOrigin = 'https://docs.example.org';
  const sha256 = 'a'.repeat(64);
  const query = `device=cores3&embed=1&mode=browser&engine=esp32sim&sha256=${sha256}`;
  const catalog = [{ id: 'cores3' }];
  const launch = parseLaunchConfig(`${query}&parentOrigin=${encodeURIComponent(parentOrigin)}`, catalog);
  const networkQuery = '&firmware=https%3A%2F%2Fexample.test%2Ffirmware.bin&network=wifi-ntp';
  const networkLaunch = parseLaunchConfig(query + networkQuery + '&parentOrigin=' + parentOrigin, catalog);
  assert.equal(networkLaunch.docsNetworkKind, 'wifi-ntp');
  const standaloneUrl = new URL(buildStandaloneUrl(networkLaunch, {engine:'esp32sim', language:'zh_CN', pageUrl}));
  assert.equal(standaloneUrl.searchParams.get('lang'), 'zh_CN');
  assert(!standaloneUrl.searchParams.has('embed'));
  assert(!standaloneUrl.searchParams.has('parentOrigin'));
  const standalone = parseLaunchConfig(standaloneUrl.search, catalog);
  assert.equal(standalone.docsNetworkKind, 'wifi-ntp');
  assert.equal(standalone.firmware, networkLaunch.firmware);
  assert.equal(standalone.sha256, networkLaunch.sha256);
  for (const [key, value] of [['engine', 'qemu-wasm'], ['mode', 'service'], ['sha256', ''], ['service', '']]) {
    const params = new URLSearchParams(standaloneUrl.search);
    params.set(key, value);
    assert.throws(() => parseLaunchConfig(params, catalog), {code:'invalid_embed_network'});
  }
  assert.throws(()=>parseLaunchConfig(query + '&network=wifi-ntp',catalog),{code:'invalid_embed_network'});
  assert.throws(()=>parseLaunchConfig(query + networkQuery + '&network=wifi-ntp',catalog),{code:'duplicate_parameter'});
  assert.equal(launch.embed, true);
  assert.equal(launch.parentOrigin, parentOrigin);
  assert.equal(launch.sha256, sha256);
  for (const suffix of ['&parentOrigin=*', '&parentOrigin=null', '&parentOrigin=https://docs.example.org/', '&embed=1', '&service=']) {
    assert.throws(() => parseLaunchConfig(query + suffix, catalog));
  }
  assert.throws(() => parseLaunchConfig(query.replace('mode=browser', 'mode=service'), catalog));
  assert.throws(() => parseLaunchConfig(query.replace(`&sha256=${sha256}`, ''), catalog));
  assert.equal(normalizeEmbedOrigin('http://127.0.0.1:18971'), 'http://127.0.0.1:18971');
  assert.equal(normalizeEmbedOrigin('http://docs.example.org'), null);

  const valid = { source: parent, origin: parentOrigin, data: { type: 'm5emu:stop', version: 1 } };
  assert.deepEqual(parseEmbedCommand(valid, parent, parentOrigin), valid.data);
  assert.equal(parseEmbedCommand({...valid, source: {}}, parent, parentOrigin), null);
  assert.equal(parseEmbedCommand({...valid, origin: 'null'}, parent, parentOrigin), null);
  assert.equal(parseEmbedCommand(valid, parent, null), null);
  for (const data of [null, [], {...valid.data, version: 2}, {...valid.data, code: 'ignored'}, {type: 'm5emu:reset', version: 1}]) {
    assert.equal(parseEmbedCommand({...valid, data}, parent, parentOrigin), null);
  }
  for (const code of ['', '\0', '界'.repeat(MAX_EMBED_CODE_BYTES / 2)]) {
    assert.equal(parseEmbedCommand({...valid, data: {type: 'm5emu:run-code', version: 1, code}}, parent, parentOrigin), null);
  }
  const data = {type: 'm5emu:run-code', version: 1, code: 'print("你好")'};
  assert.deepEqual(parseEmbedCommand({...valid, data}, parent, parentOrigin), data);
}
console.log('compact embed URL and parent message contracts passed');

assert.equal(preferredEmbedHeight('cardputer-adv', 330, 40), 245);
assert.equal(preferredEmbedHeight('cores3', 330, 40), 320);
assert.equal(preferredEmbedHeight('stickc-plus2', 330, 40), 470);
assert.equal(preferredEmbedHeight('cores3', 2000, 40), 470);
assert.equal(preferredEmbedHeight('cardputer-adv', 330, 72), 277);

{
  const messages = [];
  const reporter = createEmbedReporter((type, payload) => messages.push([type, payload]));
  reporter.status('booting', 'Starting', false);
  for (let i = 0; i < 500; i++) {
    reporter.status('running', 'Running', false);
    reporter.resize(350);
  }
  reporter.status('running', 'Running', true);
  reporter.resize(380);
  reporter.resize(350);
  reporter.status('stopped', '', false);
  reporter.status('stopped', '', false, {command: 'stop'});
  reporter.status('stopped', '', false, {command: 'stop'});
  reporter.status('stopped', '', false);
  reporter.status('error', 'x'.repeat(600), false);
  reporter.status('error', 'x'.repeat(512), false);
  reporter.status('running', 'Running', false);
  assert.deepEqual(messages, [
    ['status', {status: 'booting', message: 'Starting', codeReady: false}],
    ['status', {status: 'running', message: 'Running', codeReady: false}],
    ['resize', {height: 350}],
    ['status', {status: 'running', message: 'Running', codeReady: true}],
    ['resize', {height: 380}],
    ['resize', {height: 350}],
    ['status', {status: 'stopped', message: '', codeReady: false}],
    ['status', {status: 'stopped', message: '', codeReady: false, command: 'stop'}],
    ['status', {status: 'stopped', message: '', codeReady: false, command: 'stop'}],
    ['status', {status: 'error', message: 'x'.repeat(512), codeReady: false}],
    ['status', {status: 'running', message: 'Running', codeReady: false}],
  ]);
}
console.log('compact embed status and resize deduplication contracts passed');
await checkBrowserReferences();
