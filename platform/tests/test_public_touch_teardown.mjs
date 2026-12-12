import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const source = readFileSync(new URL('../web/public.js', import.meta.url), 'utf8');
const section = (start, end) => source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
const code = [
  section('const contacts = new Map()', 'async function deliverInput'),
  section('async function stopRun()', 'function recoveryServiceUrl('),
  section("window.addEventListener('blur'", "\n$('serialChannel')"),
];
const restart = section('async function startRun(audio)', "  message('errorBanner');");
for (const mode of ['stop', 'restart', 'pagehide', 'hidden', 'pending release', 'timeout', 'worker gone']) {
  const events = [], receipts = [];
  const controller = {
    status: 'running',
    profile: {deviceId: 'corep4x'},
    async input(event) {
      events.push([event.down, event.slot]);
      if (event.down) return;
      if (mode === 'worker gone') throw Error('Worker unavailable');
      await new Promise(resolve => receipts.push(resolve));
      events.push(['queued', event.slot]);
    },
    stop() { events.push('stop'); },
  };
  const state = {run: {kind: 'browser', controller}, holds: new Map(), runGeneration: 0,
    abort: {abort() { events.push('terminate'); }}};
  if (mode === 'pagehide') {
    state.picker = {
      dispose() { events.push('dispose picker'); },
      setLocked() { assert.fail('Stop tried to unlock the closed picker'); },
    };
  }
  const noop = () => {};
  const ctx = {state, setTimeout, clearTimeout, performance, active: () => true, pendingNative: () => null,
    message: noop, status: noop, updateCapability: noop, setBrowserModelsPaused: noop,
    closeBrowserRadioPair: noop, clearBrowserOutputs: noop, disposeUnitPreview: noop,
    PublicQemuRuntime: class {}, error: cause => { throw cause; },
    window: {addEventListener(name, listener) { ctx[name] = listener; }},
    document: {visibilityState: 'visible', addEventListener(name, listener) { ctx[name] = listener; }}};
  // Use one context so calls share the contact map and teardown state.
  ctx.events = events;
  runInNewContext(code.join('\n') + '\n' + restart + " events.push('start'); }", ctx);
  runInNewContext("updateContact('raw', 1, 'start', {x:1,y:1}); updateContact('raw', 2, 'start', {x:2,y:2});", ctx);
  if (mode === 'pending release') {
    runInNewContext("updateContact('raw', 1, 'end', {x:1,y:1});", ctx);
  }
  if (mode === 'hidden') {
    const run = state.run;
    ctx.visibilitychange();
    assert.deepEqual(events, [[true, 0], [true, 1]]);
    ctx.document.visibilityState = 'hidden';
    ctx.visibilitychange();
    assert.deepEqual(events, [[true, 0], [true, 1], [false, 0], [false, 1]]);
    assert.equal(receipts.length, 2);
    receipts.forEach(resolve => resolve());
    await Promise.resolve();
    assert.deepEqual(events.slice(4), [['queued', 0], ['queued', 1]]);
    assert.equal(state.run, run);
    assert.equal(state.stopping, undefined);
    continue;
  }
  const stopped = mode === 'pagehide' ? (ctx.pagehide(), state.stopping)
    : mode === 'restart' ? ctx.startRun() : ctx.stopRun();
  const dispatched = [[true, 0], [true, 1], [false, 0], [false, 1]];
  if (mode === 'pagehide') dispatched.push('dispose picker');
  assert.deepEqual(events, dispatched);
  if (['stop', 'restart', 'pagehide', 'pending release'].includes(mode)) receipts.forEach(resolve => resolve());
  await stopped;
  const acknowledged = ['stop', 'restart', 'pagehide', 'pending release'].includes(mode) ? [['queued', 0], ['queued', 1]] : [];
  assert.deepEqual(events.slice(dispatched.length), [...acknowledged, 'terminate', 'stop', ...(mode === 'restart' ? ['start'] : [])]);
}

const shell = section("  shell.on?.(\n    'touch',", "  shell.on?.('encoder'");
const contacts = [];
runInNewContext(shell, {
  indexedTouch: () => true,
  state: {run: {kind: 'browser', controller: {profile: {}}}},
  updateContact: (...args) => contacts.push(args.slice(0, 3)),
  shell: {on(type, callback) {
    callback({pointerId: 1, phase:'start', action:'start'});
    callback({pointerId: 2, phase:'start', action:'move'});
  }},
});
assert.deepEqual(contacts, [['shell', 1, 'start'], ['shell', 2, 'start']]);
console.log('Touch teardown and fallback shell contracts passed');
