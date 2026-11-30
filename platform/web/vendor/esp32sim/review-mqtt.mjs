// Bounded MQTT 3.1.1 subset for the restricted CoreS3 documentation fixture.
// This uses the framing and subscription subset of review_sta_peer.py and
// runs inside the Worker on the current emulator's NAT stream.
const topic = 'testtopic/test';
const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8', {fatal:true});
const topicBytes = encoder.encode(topic);
const maxBody = 512;

function packet(bytes) {
  if (bytes.length < 2) return null;
  let length = bytes[1] & 127;
  let offset = 2;
  if (bytes[1] & 128) {
    if (bytes.length < 3) return null;
    if (bytes[2] & 128) throw new Error('fixture MQTT length exceeds limit');
    length += bytes[2] * 128;
    offset++;
  }
  if (length > maxBody) throw new Error('fixture MQTT packet exceeds limit');
  const end = offset + length;
  if (end > bytes.length) return null;
  return {header:bytes[0], body:bytes.subarray(offset,end), end};
}

function publish(message) {
  const payload = encoder.encode(message);
  return Uint8Array.of(0x30, 2 + topicBytes.length + payload.length, 0, topicBytes.length, ...topicBytes, ...payload);
}

function hasTopic(body, start) {
  return body[start] === 0 && body[start+1] === topicBytes.length
    && topicBytes.every((byte,index) => body[start+2+index] === byte);
}

export function serveReviewMqtt(flow, bytes, stats) {
  const size = flow.pending.length + bytes.length;
  if (size > 2 * maxBody) throw new Error('fixture MQTT input exceeds limit');
  const input = new Uint8Array(size);
  input.set(flow.pending);
  input.set(bytes, flow.pending.length);
  flow.pending = input;
  const responses = [];
  let current;
  while ((current = packet(flow.pending))) {
    const {header,body,end} = current;
    flow.pending = flow.pending.slice(end);
    if (!flow.connected) {
      const protocol = [0,4,77,81,84,84,4];
      if (header !== 0x10 || body.length < 12 || !protocol.every((byte,index) => body[index] === byte)) {
        throw new Error('invalid fixture MQTT CONNECT');
      }
      flow.connected = true;
      stats.handshakes++;
      responses.push(Uint8Array.of(0x20,2,0,0));
    } else if (header === 0x82 && body.length === topicBytes.length + 5 && hasTopic(body,2) && body.at(-1) === 0) {
      if (body[0] === 0 && body[1] === 0) throw new Error('invalid fixture MQTT packet identifier');
      flow.subscribed = true;
      stats.subscriptions++;
      responses.push(Uint8Array.of(0x90,3,body[0],body[1],0), publish('fixture-ready'));
    } else if (header === 0x30 && flow.subscribed && hasTopic(body,0)) {
      const payload = body.subarray(2 + topicBytes.length);
      if (payload.length > 96) throw new Error('fixture MQTT payload exceeds limit');
      stats.last = decoder.decode(payload);
      stats.exchanges++;
      responses.push(publish('fixture:' + stats.last));
    } else if (header === 0xc0 && body.length === 0) {
      responses.push(Uint8Array.of(0xd0,0));
    } else if (header === 0xe0 && body.length === 0) {
      return {responses,close:true};
    } else {
      throw new Error('fixture MQTT frame is outside the documented exchange');
    }
  }
  return {responses,close:false};
}
