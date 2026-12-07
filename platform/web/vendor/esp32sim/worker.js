import { createJitHost } from './jit.mjs';
import { createPacing } from './pacing.mjs';
import { applyExperiments } from './experiments.mjs';
import { serveReviewMqtt } from './review-mqtt.mjs';
import { createTlsWorkerPeer } from './tls-worker-peer.mjs';
import { serveHttpsFixture } from './https-app.mjs';
import { makeModbusRequest, newModbusRegisters, readModbusStream, respondToModbus } from './review-modbus-tcp.mjs';
let pacing = createPacing();
// Optional host-stage diagnostics. Run entry is not controller consumption;
// framebuffer output is not physical panel scanout. Epoch times match the page.
let traceEnabled = false, pendingInputTrace = [];
const traceNow = () => performance.timeOrigin + performance.now();
// esp32sim in a Web Worker: owns the wasm instance, paces it to wall time, and relays the UI
// protocol (docs/web-ui.md) to the page as postMessage — text as strings, binary as ArrayBuffers.
let CPU_HZ = 240e6;   // replaced from the module once an emulator exists: the C3 runs at 160 MHz
let wasm = null, emu = 0, running = false, t0 = 0, resyncs = 0, lastStat = { wall: 0, insns: 0, cycles: 0 };
let net = 0, netNodes = 0, netT0 = 0;   // a network of motes: several emulators on one medium
const enc = new TextEncoder(), dec = new TextDecoder();
const mem = () => new Uint8Array(wasm.memory.buffer);
function put(bytes) { const p = wasm.esp32sim_alloc(bytes.length); mem().set(bytes, p); return p; }
function withBytes(bytes, f) { const p = put(bytes); try { return f(p, bytes.length); } finally { wasm.esp32sim_free(p, bytes.length); } }
const blockJit = createJitHost(() => wasm);
let experiments = [], setupError = null, smoothDisplay = false, imuMotion = 0;
let frameAck = false, framesInFlight = 0, pendingFrame = null;
const imports = { env: { ...blockJit.imports, host_log: (p, n) => postMessage({ log: dec.decode(mem().subarray(p, p + n)) }) } };

// The workbench's restricted relay terminates the exact documentation
// socket in memory. It has no fetch, WebSocket or other host-network route.
const reviewEndpoints = {
  'tcp-client': {address:[192,168,8,236],port:8001},
  'modbus-tcp-client': {address:[192,168,52,60],port:5000},
  'easy-tcp-client': {address:[192,168,8,196],port:8000},
  'mqtt-basic': {address:[192,0,2,20],port:1883,name:'broker.emqx.io'},
};
function reviewEndpoint(mode, address) {
  if (mode !== 'label-plus') {
    return Object.hasOwn(reviewEndpoints, mode) ? reviewEndpoints[mode] : null;
  }
  if (!Array.isArray(address) || address.length !== 4
      || !address.every(part => Number.isInteger(part) && part >= 0 && part <= 255)) return null;
  const [first, second] = address;
  if (!(first === 10 || first === 172 && second >= 16 && second <= 31
      || first === 192 && second === 168)) return null;
  return {address,port:8000};
}
const reviewTlsEndpoints = Object.freeze({
  'lan-module': {
    address:[192,0,2,52], port:443, name:'wttr.in', wired:true,
    path:'/?format=%22%C,%20%t%22', contentType:'text/plain', body:enc.encode('M5 weather fixture: Clear +19 C'),
  },
  'imageplus-https': {
    address:[192,0,2,54], port:443, name:'static-cdn.m5stack.com',
    path:'/resource/public/assets/aboutus/m5logo2022.png', contentType:'image/png',
  },
  'mqtt-over-ssl': {
    address:[192,0,2,55], port:8883, name:'y90166f4.ala.cn-hangzhou.emqxsl.cn', mqtt:true,
  },
  'https-get': {
    address:[192,0,2,53], port:443, name:'httpbin.org',
    path:'/get', contentType:'application/json', body:enc.encode('{"M5 HTTPS":"fixture response","path":"/get"}'),
  },
});
const emptyBytes = new Uint8Array();
let reviewTcp = null;
function reviewEvent(kind,id,arg=0,bytes=emptyBytes) {
  return withBytes(bytes,(pointer,size)=>wasm.esp32sim_nat_event(emu,kind,id,arg,pointer,size));
}
function* reviewRecords() {
  const count = wasm.esp32sim_nat_take(emu), pointer = wasm.esp32sim_nat_ptr(emu);
  const raw = mem().slice(pointer,pointer+count);
  const data = new DataView(raw.buffer);
  for(let at=0;at+12<=raw.length;) {
    const op=data.getUint8(at), port=data.getUint16(at+2,true), id=data.getUint32(at+4,true);
    const size=data.getUint32(at+8,true), start=at+12;
    if(size>raw.length-start) throw new Error('invalid restricted network record');
    const bytes=raw.subarray(start,start+size);
    at=start+Math.ceil(size/4)*4;
    yield {op,port,id,bytes,size};
  }
}

function respondReviewHttp(flow, bytes, data) {
  if (flow.replied || flow.pending.length + bytes.length > 4096) throw new Error('invalid request length');
  const pending = new Uint8Array(flow.pending.length + bytes.length);
  pending.set(flow.pending);
  pending.set(bytes, flow.pending.length);
  flow.pending = pending;
  const raw = dec.decode(pending);
  const end = raw.indexOf('\r\n\r\n');
  if (end === -1) return null;
  const requestLine = raw.slice(0, raw.indexOf('\r\n'));
  if (!/^GET \/data HTTP\/1\.[01]$/.test(requestLine) || end + 4 !== raw.length) {
    throw new Error('unexpected HTTP request');
  }
  flow.replied = true;
  const body = JSON.stringify({ data });
  return enc.encode('HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n'
    + 'Connection: close\r\nContent-Length: ' + body.length + '\r\n\r\n' + body);
}

function drainReviewTcp() {
  if (!reviewTcp) return;
  const flows = reviewTcp.flows;
  const {endpoint}=reviewTcp;
  for(const {op,port,id,bytes,size} of reviewRecords()){
    if(op===1){
      if(port!==endpoint.port||size!==4||flows.size>=8||!endpoint.address.every((part,i)=>part===bytes[i])){
        reviewTcp.denied++;
        reviewEvent(2,id,3);
      }else{
        const flow = {pending:emptyBytes,connected:false,subscribed:false,replied:false};
        const tls = reviewTcp.tlsPeer;
        if (tls && !tls.open(id, {
          ciphertext(data) {
            if (reviewEvent(3,id,0,data) !== data.length) throw new Error('TLS fixture response is full');
          },
          plaintext(data) {
            if (endpoint.mqtt) {
              const {responses,close} = serveReviewMqtt(flow,data,reviewTcp);
              for (const chunk of responses) {
                if (!tls.reply(id,chunk)) throw new Error('MQTT TLS fixture response queue is full');
              }
              if (close && !tls.finish(id)) throw new Error('MQTT TLS fixture close queue is full');
              return;
            }
            const response = serveHttpsFixture(flow,data,endpoint);
            if (!response) return;
            for (const chunk of response) {
              if (!tls.reply(id,chunk)) throw new Error('TLS fixture response queue is full');
            }
            if (!tls.finish(id)) throw new Error('TLS fixture close queue is full');
            reviewTcp.exchanges++;
          },
          handshake() {
            reviewTcp.tlsHandshakes++;
            if (!endpoint.mqtt) reviewTcp.handshakes++;
          },
          closed() { flows.delete(id); reviewEvent(4,id); },
          failed() { flows.delete(id); reviewTcp.denied++; reviewEvent(5,id); },
        })) {
          reviewTcp.denied++;
          reviewEvent(2,id,3);
          continue;
        }
        flows.set(id,flow);
        reviewTcp.connects++;
        reviewEvent(1,id,4096);
      }
    }else if(op===2&&flows.has(id)){
      if (reviewTcp.tlsPeer) {
        if (reviewTcp.tlsPeer.receive(id,bytes)) reviewEvent(6,id,size);
        else {
          reviewTcp.tlsPeer.close(id);
          flows.delete(id);
          reviewTcp.denied++;
          reviewEvent(5,id);
        }
        continue;
      }
      if (reviewTcp.mode === 'label-plus') {
        try {
          const response = respondReviewHttp(flows.get(id), bytes, reviewTcp.httpData);
          if (response && reviewEvent(3,id,0,response) !== response.length) {
            throw new Error('restricted HTTP response is full');
          }
          reviewEvent(6,id,size);
          if (response) {
            reviewTcp.exchanges++;
            reviewTcp.last = reviewTcp.httpData;
            reviewEvent(4,id);
          }
        } catch {
          reviewTcp.denied++;
          flows.delete(id);
          reviewEvent(5,id);
        }
        continue;
      }
      if(reviewTcp.mode==='mqtt-basic'){
        try{
          const {responses,close}=serveReviewMqtt(flows.get(id),bytes,reviewTcp);
          for(const response of responses){
            if(reviewEvent(3,id,0,response)!==response.length)throw new Error('restricted MQTT receipt is full');
          }
          reviewEvent(6,id,size);
          if(close){
            flows.delete(id);
            reviewEvent(4,id);
          }
        }catch{
          reviewTcp.denied++;
          flows.delete(id);
          reviewEvent(5,id);
        }
        continue;
      }
      if(reviewTcp.mode==='modbus-tcp-client'){
        try{
          for(const packet of readModbusStream(flows.get(id),bytes)){
            const response=respondToModbus(reviewTcp.modbus,packet);
            if(reviewEvent(3,id,0,response)!==response.length)throw new Error('Modbus TCP receipt is full');
            reviewTcp.exchanges++;
            reviewTcp.last=packet.pdu[0];
          }
          reviewEvent(6,id,size);
        }catch{
          reviewTcp.denied++;
          flows.delete(id);
          reviewEvent(5,id);
        }
        continue;
      }
      const payload=dec.decode(bytes);
      const sink=reviewTcp.mode==='easy-tcp-client';
      const valid=sink?/^[ -~]{1,64}$/.test(payload):/^[0-9]{1,12}$/.test(payload);
      if(!valid){
        reviewTcp.denied++;
        flows.delete(id);
        reviewEvent(5,id);
        continue;
      }
      const response=enc.encode('fixture:'+payload);
      if(!sink&&reviewEvent(3,id,0,response)!==response.length){
        flows.delete(id);
        reviewEvent(5,id);
        continue;
      }
      reviewTcp.exchanges++;
      reviewTcp.last=payload;
      reviewEvent(6,id,size);
    }else if(op===3&&flows.has(id)){
      reviewEvent(4,id);
    }else if(op===4){
      reviewTcp.tlsPeer?.close(id);
      flows.delete(id);
    }else if(op===5||op===6){
      reviewTcp.denied++;
    }else if(op===8){
      if (endpoint.name && dec.decode(bytes).toLowerCase()===endpoint.name) {
        reviewEvent(8,id,60,port===1?Uint8Array.from(endpoint.address):emptyBytes);
      } else {
        reviewTcp.denied++;
        reviewEvent(9,id,3);
      }
    }
  }
}

const reviewServerPorts = {echo:8001,modbus:5000,'easy-tcp':8000};
let reviewServer = null;
function reviewServerSend(payload) {
  if(!reviewServer || reviewServer.pending!==null) return false;
  const modbus=reviewServer.mode==='modbus';
  if(!modbus && (typeof payload!=='string'||!/^[ -~]{1,64}$/.test(payload)))return false;
  const tx=(reviewServer.transaction+1)&0xffff;
  const bytes=modbus?makeModbusRequest(tx,payload):enc.encode(payload);
  if(!bytes) return false;
  if(reviewServer.flow===0){
    // The local DHCP station in this emulator. The forward is in memory.
    reviewServer.flow=wasm.esp32sim_nat_tcp_forward(emu,0x0a00020f,reviewServerPorts[reviewServer.mode],4096);
    if(reviewServer.flow===0) return false;
    reviewServer.stream.pending=emptyBytes;
  }
  if(reviewEvent(3,reviewServer.flow,0,bytes)!==bytes.length) return false;
  reviewServer.transaction=tx;
  reviewServer.pending=modbus?{tx,request:bytes.subarray(7)}:reviewServer.mode==='easy-tcp'?null:payload;
  reviewServer.partial='';
  return true;
}

function reviewServerReply(bytes) {
  if(reviewServer.mode==='modbus'){
    for(const {transaction,pdu} of readModbusStream(reviewServer.stream,bytes)){
      const pending=reviewServer.pending;
      const expected=pending?.request;
      if(!expected||transaction!==pending.tx||pdu[0]!==expected[0])return false;
      const valid=pdu[0]===3
        ? pdu.length===12&&pdu[1]===10
        : pdu.length===expected.length&&pdu.every((value,index)=>value===expected[index]);
      if(!valid)return false;
      reviewServer.echoes++;
      reviewServer.last=[...pdu];
      reviewServer.pending=null;
    }
    return true;
  }
  if(reviewServer.mode==='easy-tcp')return false;
  const text=reviewServer.partial+dec.decode(bytes);
  if(!reviewServer.pending?.startsWith(text))return false;
  if(text===reviewServer.pending){
    reviewServer.echoes++;
    reviewServer.last=text;
    reviewServer.pending=null;
    reviewServer.partial='';
  }else reviewServer.partial=text;
  return true;
}

function drainReviewServer() {
  for(const {op,id,bytes,size} of reviewRecords()){
    if(op===1){
      reviewServer.denied++;
      reviewEvent(2,id,3);
    }else if(op===2&&id===reviewServer.flow){
      let accepted=false;
      try{accepted=reviewServerReply(bytes);}catch{}
      if(accepted)reviewEvent(6,id,size);
      else{
        reviewServer.denied++;
        reviewServer.flow=0;
        reviewServer.pending=null;
        reviewServer.stream.pending=emptyBytes;
        reviewEvent(5,id);
      }
    }else if(op===3&&id===reviewServer.flow){
      reviewEvent(4,id);
    }else if(op===4&&id===reviewServer.flow){
      reviewServer.flow=0;
      reviewServer.pending=null;
    }else if(op===5||op===6){
      reviewServer.denied++;
    }else if(op===8){
      reviewServer.denied++;
      reviewEvent(9,id,3);
    }
  }
}

function drain() {
  const n = wasm.esp32sim_out_take(emu);
  for (let i = 0; i < n; i++) {
    const kind = wasm.esp32sim_out_kind(emu, i), p = wasm.esp32sim_out_ptr(emu, i), len = wasm.esp32sim_out_len(emu, i);
    if (kind === 1) postMessage({ text: dec.decode(mem().subarray(p, p + len)) });
    else {
      const display = mem()[p] === 1;
      // Backpressure is opt-in: legacy consumers need not acknowledge frames. A page
      // that has not handled its last two frames gets only the newest retained frame.
      const frameTrace = traceEnabled && display
        ? { stage: 'worker-frame', atMs: traceNow(), cycles: wasm.esp32sim_cycles(emu) } : undefined;
      if (frameAck && display && framesInFlight >= 2) { pendingFrame = { bin: mem().slice(p, p + len).buffer, frameTrace, ack: true }; continue; }
      const buf = new ArrayBuffer(len);
      new Uint8Array(buf).set(mem().subarray(p, p + len));
      if (frameAck && display) { framesInFlight++; pendingFrame = null; }
      postMessage({ bin: buf, frameTrace, ack: frameAck && display }, [buf]);
    }
  }
}

let turnGeneration = 0;
function loop(generation = turnGeneration) {
  if (!running || generation !== turnGeneration) return;
  const now = performance.now();
  let cur = wasm.esp32sim_cycles(emu);
  let target = (now - t0) / 1000 * CPU_HZ;
  if (target - cur > CPU_HZ * 0.5) { t0 = now - cur / CPU_HZ * 1000; target = cur + CPU_HZ * 0.02; resyncs++; }   // hopelessly behind: skip, don't burst
  const turnMs = pacing.turnMs(now);
  while (cur < target) {
    const before = performance.now();
    const remaining = pacing.sliceCycles(target - cur, turnMs - (before - now), now);
    const previous = cur;
    const inputTraceIds = pendingInputTrace;
    if (inputTraceIds.length) { postMessage({ touchTrace: { stage: 'run-entry', ids: inputTraceIds, atMs: traceNow(), cycles: cur } }); pendingInputTrace = []; }
    const rc = wasm.esp32sim_run(emu, remaining, Date.now());
    cur = wasm.esp32sim_cycles(emu);
    if (inputTraceIds.length) postMessage({ touchTrace: { stage: 'run-exit', ids: inputTraceIds, atMs: traceNow(), cycles: cur } });
    pacing.observe(cur - previous, performance.now() - before);
    drain();
    if (reviewServer) drainReviewServer(); else drainReviewTcp();
    if (rc !== 0) { running = false; postMessage({ stopped: rc }); return; }
    if (performance.now() - now >= turnMs) break;                       // let messages flow, come back
  }
  const aheadMs = cur / CPU_HZ * 1000 - (performance.now() - t0);
  const wall = performance.now();
  if (wall - lastStat.wall > 1000) {
    const insns = wasm.esp32sim_insns(emu);
    // Emulated seconds per wall second over the window. Unlike `behind`, a resync does not reset it.
    const speed = Math.max(0, cur - lastStat.cycles) / CPU_HZ / ((wall - lastStat.wall) / 1000);
    postMessage({ pace: { behind: Math.max(0, -aheadMs / 1000), resyncs, speed, mips: Math.max(0, (insns - lastStat.insns)) / (wall - lastStat.wall) / 1000 } });
    lastStat = { wall, insns, cycles: cur };
  }
  // Only yield immediately when this turn left catch-up work unfinished. Once we reach
  // its target, sleep even if running the guest has put us slightly behind wall time.
  // MessageChannel avoids the nested timer clamp during expensive interactive turns.
  if (cur < target) yieldPort.postMessage(generation);
  else setTimeout(loop, Math.max(1, Math.min(20, aheadMs)), generation);
}
const yieldChannel = typeof MessageChannel === 'function' ? new MessageChannel() : null;
const yieldPort = yieldChannel ? yieldChannel.port2 : { postMessage: generation => setTimeout(loop, 0, generation) };
if (yieldChannel) yieldChannel.port1.onmessage = event => loop(event.data);

// A network runs on its own clock: network time in nanoseconds paced to the wall clock, with
// each node's console and LED drained per turn. The medium and the stepping are in the module
// (esp32c6::net) — this only says how far to run and relays what came out.
function netLoop() {
  if (!running) return;
  const now = performance.now();
  const targetNs = (now - netT0) * 1e6;
  const curNs = wasm.esp32sim_net_now_ns(net);
  if (targetNs - curNs > 5e8) { netT0 = now - curNs / 1e6; resyncs++; }   // hopelessly behind: skip
  const turnStart = performance.now();
  while (wasm.esp32sim_net_now_ns(net) < targetNs) {
    wasm.esp32sim_net_run(net, Math.min(targetNs, wasm.esp32sim_net_now_ns(net) + 5e6));   // 5 ms of network time
    if (performance.now() - turnStart >= 12) break;
  }
  const stats = [];
  for (let i = 0; i < netNodes; i++) {
    const len = wasm.esp32sim_net_console_take(net, i);
    if (len) { const p = wasm.esp32sim_net_console_ptr(net); postMessage({ netText: { node: i, data: dec.decode(mem().subarray(p, p + len)) } }); }
    stats.push({ tx: wasm.esp32sim_net_stat(net, i, 0), rx: wasm.esp32sim_net_stat(net, i, 1),
                 dropped: wasm.esp32sim_net_stat(net, i, 2), ns: wasm.esp32sim_net_stat(net, i, 3),
                 led: wasm.esp32sim_net_stat(net, i, 4), halted: wasm.esp32sim_net_stat(net, i, 6) !== 0 });
  }
  const wall = performance.now();
  if (wall - lastStat.wall > 500) {
    // `t` is the protocol's message type, so the network clock travels as `sec`
    postMessage({ netStat: { sec: wasm.esp32sim_net_now_ns(net) / 1e9, nodes: stats, resyncs,
                             behind: Math.max(0, (targetNs - wasm.esp32sim_net_now_ns(net)) / 1e9) } });
    lastStat = { wall, insns: 0 };
  }
  setTimeout(netLoop, 5);
}

onmessage = async (ev) => {
  const m = ev.data;
  try {
    if (m.op === 'frame-ack') {
      if (!frameAck) return;
      framesInFlight = Math.max(0, framesInFlight - 1);
      if (pendingFrame && framesInFlight < 2) { const message = pendingFrame; pendingFrame = null; framesInFlight++; postMessage(message, [message.bin]); }
      return;
    }
    if (m.op === 'init') { frameAck = m.frameAck === true; traceEnabled = !!m.touchTrace; const r = await WebAssembly.instantiate(m.wasm, imports); wasm = r.instance.exports;  postMessage({ ready: true }); }
    else if (m.op === 'create') {
      running = false;
      // Keep credits for already posted frames until their ACKs arrive, but never send
      // a retained frame from the emulator being replaced.
      pendingFrame = null;
      turnGeneration++;
      pacing = createPacing();
      pendingInputTrace = [];
      if (emu) { wasm.esp32sim_delete(emu); emu = 0; }
      emu = withBytes(enc.encode(m.board), (p, n) => wasm.esp32sim_new(p, n, m.flash_mb | 0, m.psram_mb | 0));
      if (emu !== 0) wasm.esp32sim_set_jit(emu, m.jit === false ? 0 : 1);
      setupError = null;
      reviewTcp = null;
      reviewServer = null;
      experiments = m.experiments === undefined ? [] : m.experiments;
      smoothDisplay = m.smoothDisplay === true;
      imuMotion = m.imuMotion | 0;
      if (emu !== 0 && wasm.esp32sim_cpu_hz) CPU_HZ = wasm.esp32sim_cpu_hz(emu);
      postMessage({ created: emu !== 0 });
    }
    else if (m.op === 'load') { const rc = withBytes(new Uint8Array(m.data), (p, n) => m.at !== undefined ? wasm.esp32sim_load_at(emu, m.at >>> 0, p, n) : wasm.esp32sim_load(emu, m.kind, p, n)); postMessage({ loaded: m.at !== undefined ? 'at' + m.at : m.kind, ok: rc === 0 }); }
    else if (m.op === 'stub') { if (withBytes(enc.encode(m.spec), (p, n) => wasm.esp32sim_stub_spec(emu, p, n)) !== 0) setupError ||= 'invalid stub: ' + m.spec; }
    else if (m.op === 'usb-hid-host') {
      const actions = {attach:0, poll:1, detach:2};
      if (!emu || !wasm.esp32sim_usb_hid_host || !Object.hasOwn(actions,m.action)) {
        postMessage({text:'{"t":"usb-hid-host","ok":false,"error":"USB HID operation is unavailable"}'});
      } else {
        wasm.esp32sim_usb_hid_host(emu,actions[m.action]);
        drain();
      }
    }
    else if (m.op === 'review-server') {
      const mode=m.mode||'echo';
      if(!Object.hasOwn(reviewServerPorts,mode)||!wasm.esp32sim_nat_tcp_forward || withBytes(enc.encode('ssid=M5ExampleNet'),(p,n)=>wasm.esp32sim_wifi(emu,p,n))!==0
          || wasm.esp32sim_nat_relay(emu,3)!==0) {
        setupError ||= 'restricted TCP server fixture is unavailable';
      }else {
        reviewTcp=null;
        reviewServer={mode,flow:0,pending:null,partial:'',last:null,echoes:0,denied:0,transaction:0,stream:{pending:emptyBytes}};
      }
    }
    else if (m.op === 'review-server-send') {
      const ok=reviewServerSend(m.payload);
      postMessage({text:JSON.stringify({t:'review-server-send',ok})});
    }
    else if (m.op === 'review-server-state') {
      const value=reviewServer&&{pending:reviewServer.pending!==null,echoes:reviewServer.echoes,
        denied:reviewServer.denied,last:reviewServer.last};
      postMessage({text:JSON.stringify({t:'review-server-state',value})});
    }
    else if (m.op === 'wifi') {
      if (withBytes(enc.encode(m.spec), (p, n) => wasm.esp32sim_wifi(emu, p, n)) !== 0) setupError ||= 'invalid WiFi configuration (see console)';
      // the Network panel: the station's frames as type-5 messages (a module without the export has none)
      else if (m.netmon && wasm.esp32sim_netmon) wasm.esp32sim_netmon(emu);
    }
    else if (m.op === 'review-tls') {
      let ok = false;
      let certificate;
      const mode = m.mode;
      const preset = Object.hasOwn(reviewTlsEndpoints,mode) ? reviewTlsEndpoints[mode] : null;
      if (preset && m.wasm instanceof ArrayBuffer && !reviewTcp && !reviewServer && wasm.esp32sim_nat_relay) {
        try {
          let endpoint = preset;
          if (mode === 'imageplus-https') {
            if (!(m.image instanceof ArrayBuffer) || m.image.byteLength !== 21772) throw new Error('missing ImagePlus fixture PNG');
            const digest = new Uint8Array(await crypto.subtle.digest('SHA-256',m.image));
            const hex = Array.from(digest,byte=>byte.toString(16).padStart(2,'0')).join('');
            if (hex !== 'af67b4d946924504fafd390099638056ab7e6975f3fc920b20392e85e7114dc0')
              throw new Error('ImagePlus fixture PNG mismatch');
            endpoint = {...preset,body:new Uint8Array(m.image)};
          }
          if (!endpoint.wired && withBytes(enc.encode('ssid=M5ExampleNet'),(p,n)=>wasm.esp32sim_wifi(emu,p,n)) !== 0)
            throw new Error('restricted TLS Wi-Fi configuration is unavailable');
          if (wasm.esp32sim_nat_relay(emu,3) !== 0) throw new Error('restricted TLS relay is unavailable');
          await import('../../../runtime/workbench-tls/wasm_exec.js');
          const tlsPeer = await createTlsWorkerPeer(m.wasm,globalThis.Go,endpoint.name);
          reviewTcp = {
            mode, endpoint, tlsPeer, flows:new Map(),
            connects:0, exchanges:0, denied:0, handshakes:0, tlsHandshakes:0, subscriptions:0, last:null,
          };
          if (endpoint.mqtt) certificate = tlsPeer.pem;
          ok = true;
        } catch (error) {
          setupError ||= String(error);
        }
      }
      postMessage({text:JSON.stringify({t:'review-tls-ready',ok,certificate})});
    }
    else if (m.op === 'review-tcp') {
      const mode=m.mode||'tcp-client';
      const endpoint=reviewEndpoint(mode,m.address);
      if (!endpoint||!wasm.esp32sim_nat_relay || withBytes(enc.encode('ssid=M5ExampleNet'),(p,n)=>wasm.esp32sim_wifi(emu,p,n)) !== 0
          || wasm.esp32sim_nat_relay(emu,3) !== 0) {
        setupError ||= 'restricted TCP fixture is unavailable';
      } else {
        reviewServer=null;
        reviewTcp={mode,endpoint,flows:new Map(),connects:0,exchanges:0,handshakes:0,subscriptions:0,denied:0,last:null,httpData:'M5-A',
          modbus:mode==='modbus-tcp-client'?newModbusRegisters():null};
      }
    }
    else if (m.op === 'review-http-data') {
      const accepted = reviewTcp?.mode === 'label-plus'
        && typeof m.data === 'string' && /^[A-Za-z0-9 -]{1,32}$/.test(m.data);
      if (accepted) reviewTcp.httpData = m.data;
      postMessage({text:JSON.stringify({t:'review-http-data',ok:accepted})});
    }
    else if (m.op === 'review-tcp-state') {
      const value=reviewTcp&&{connects:reviewTcp.connects,exchanges:reviewTcp.exchanges,
        handshakes:reviewTcp.handshakes,tlsHandshakes:reviewTcp.tlsHandshakes,subscriptions:reviewTcp.subscriptions,denied:reviewTcp.denied,last:reviewTcp.last};
      postMessage({text:JSON.stringify({t:'review-tcp-state',value})});
    }
    else if (m.op === 'wifi-station') {
      if (!wasm.esp32sim_wifi_station || withBytes(enc.encode(m.spec), (p, n) => wasm.esp32sim_wifi_station(emu, p, n)) !== 0)
        setupError ||= 'invalid WiFi station configuration (see console)';
    }
    else if (m.op === 'wifi-station-state') {
      const value = emu && wasm.esp32sim_wifi_station_state ? wasm.esp32sim_wifi_station_state(emu) : 0;
      postMessage({text: JSON.stringify({t:'wifi-station-state',value})});
    }
    else if (m.op === 'wifi-nearby') { if (withBytes(enc.encode(m.spec), (p, n) => wasm.esp32sim_wifi_nearby(emu, p, n)) !== 0) setupError ||= 'invalid networks around the station (see console)'; }
    else if (m.op === 'start') {
      // Optional timing-model exports (`?timing=hw`), applied after the loads and before the first instruction.
      running = false;
      if (!emu) throw new Error('no emulator to start');
      if (setupError) throw new Error(setupError);
      applyExperiments(wasm, emu, experiments);
      if (smoothDisplay && (!wasm.esp32sim_set_smooth_display || wasm.esp32sim_set_smooth_display(emu, 1) !== 0)) throw new Error('smooth display publication is unsupported');
      // A manifest's `imu_motion`: the board's scripted handling (its IMU and magnetometers), from the first instruction.
      if (imuMotion && (!wasm.esp32sim_set_imu_motion || wasm.esp32sim_set_imu_motion(emu, imuMotion) !== 0)) throw new Error('scripted IMU motion is unsupported on this board');
      const rc = wasm.esp32sim_boot(emu, m.appDirect ? 1 : 0); if (rc === 0) { running = true; t0 = performance.now(); lastStat = { wall: t0, insns: wasm.esp32sim_insns(emu), cycles: wasm.esp32sim_cycles(emu) }; loop(); } postMessage({ started: rc === 0 }); }
    else if (m.op === 'net-create') {
      setupError = null;
      running = false;
      pendingFrame = null;
      if (net) { wasm.esp32sim_net_delete(net); net = 0; }
      if (emu) { wasm.esp32sim_delete(emu); emu = 0; }
      net = wasm.esp32sim_net_new(m.slice_ns || 0);
      netNodes = 0;
      for (const node of m.nodes) {
        const mac = (node.mac || '02:00:00:00:00:0' + (netNodes + 1)).split(':').map(h => parseInt(h, 16));
        const added = withBytes(new Uint8Array(mac), (mp) => withBytes(enc.encode(node.board || m.board || 'none'),
          (bp, bn) => wasm.esp32sim_net_add(net, mp, node.flash_mb || m.flash_mb || 2, (node.start_ms || 0) * 1e6, node.x || 0, node.y || 0, bp, bn)));
        if ((added >>> 0) === 0xffffffff) {
          wasm.esp32sim_net_delete(net); net = 0; netNodes = 0;
          break;
        }
        netNodes++;
      }
      postMessage({ created: net !== 0, nodes: netNodes });
    }
    else if (m.op === 'net-load') { const rc = withBytes(new Uint8Array(m.data), (p, n) => wasm.esp32sim_net_load(net, m.node, m.kind, p, n)); postMessage({ loaded: 'n' + m.node + ':' + m.kind, ok: rc === 0 }); }
    else if (m.op === 'net-stub') { if (withBytes(enc.encode(m.spec), (p, n) => wasm.esp32sim_net_stub_spec(net, m.node, p, n)) !== 0) setupError ||= 'invalid stub for node ' + m.node + ': ' + m.spec; }
    else if (m.op === 'net-start') { if (setupError) throw new Error(setupError); const rc = wasm.esp32sim_net_boot(net); if (rc === 0) { running = true; netT0 = performance.now(); netLoop(); } postMessage({ started: rc === 0 }); }
    else if (m.op === 'stop') { running = false; turnGeneration++; postMessage({ stopped: 0 }); }
    else if (m.op === 'resume') {
      if (emu && !running) {
        const now = performance.now(), cycles = wasm.esp32sim_cycles(emu);
        t0 = now - cycles / CPU_HZ * 1000;
        lastStat = { wall: now, cycles, insns: wasm.esp32sim_insns(emu) };
        running = true;
        loop();
        postMessage({ resumed: running });
      } else postMessage({ resumed: false });
    }
    else if (m.op === 'text') {
      if (traceEnabled && m.touchTrace) {
        postMessage({ touchTrace: { stage: 'worker-receive', ...m.touchTrace, atMs: traceNow(), cycles: wasm.esp32sim_cycles(emu) } });
        if (pendingInputTrace.length < 2048) pendingInputTrace.push(m.touchTrace.id);
      }
      pacing.input(performance.now());
      // Forward touch-contact JSON intact, including its slot, through the text ABI.
      withBytes(enc.encode(m.data), (p, n) => wasm.esp32sim_in_text(emu, p, n));
      if (m.inputId !== undefined) postMessage({ inputQueued: m.inputId, time: wasm.esp32sim_cycles(emu) / CPU_HZ });
    }
    else if (m.op === 'bin') {
      pacing.input(performance.now());
      const data = new Uint8Array(m.data);
      if (data.length > 8 * 1024 * 1024) {
        postMessage({ text: JSON.stringify({ t: 'camera-error', message: 'input exceeds 8 MiB' }) });
        return;
      }
      withBytes(data, (p, n) => wasm.esp32sim_in_bin(emu, p, n));
    }
  } catch (err) { postMessage({ log: '[worker] ' + (err && err.stack || err) }); running = false; if (m.op === 'start' || m.op === 'net-start') postMessage({ started: false, error: err.message || String(err) }); else postMessage({ stopped: 1 }); }
};
