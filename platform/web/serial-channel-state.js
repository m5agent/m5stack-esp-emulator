const IDS = new Set(['console', 'uart0', 'usb-serial-jtag', 'usb-cdc']);
const utf8 = new TextDecoder('utf-8', {ignoreBOM: true});

export function serialChannelsFor(session) {
  return session.serial_channels === undefined
    ? [{channel: 'console', transport: 'console', bytes: Number(session.serial_bytes || 0)}]
    : session.serial_channels.filter(item => IDS.has(item.channel)
      && Number.isSafeInteger(item.bytes) && item.bytes >= 0).map(item => ({...item}));
}

export function serialPageBytes(payload, offset) {
  if (typeof payload.data_base64 !== 'string') throw new Error('服务未返回原始串口字节。');
  const raw = Uint8Array.from(atob(payload.data_base64), char => char.charCodeAt(0));
  if ((payload.offset !== undefined && payload.offset !== offset) || raw.length !== payload.next_offset - offset)
    throw new Error('串口字节数与收据不匹配。');
  return raw;
}

const escapeByte = byte => `⟦${byte.toString(16).padStart(2, '0').toUpperCase()}⟧`;
const utf8Width = point => point <= 0x7f ? 1 : point <= 0x7ff ? 2 : point <= 0xffff ? 3 : 4;

// Each display segment keeps the exact capture bytes it renders. Valid UTF-8
// stays readable, a literal ⟦ becomes ⟦⟦, and every malformed byte becomes
// ⟦HH⟧, so any selection can be mapped back to byte-exact original output.
function decodeSerialSegments(raw, pending, final) {
  if (pending?.length) {
    const joined = new Uint8Array(pending.length + raw.length);
    joined.set(pending); joined.set(raw, pending.length);
    raw = joined;
  }
  const segments = [];
  let start = 0, pos = 0;
  const flush = end => {
    if (start < end) {
      const bytes = raw.slice(start, end);
      segments.push({text: utf8.decode(bytes), bytes, token: false});
    }
  };
  while (pos < raw.length) {
    const lead = raw[pos];
    const width = lead > 0 && lead <= 0x7f ? 1
      : lead >= 0xc2 && lead <= 0xdf ? 2
      : lead >= 0xe0 && lead <= 0xef ? 3
      : lead >= 0xf0 && lead <= 0xf4 ? 4 : 0;
    let end = pos + 1;
    while (end < pos + width && end < raw.length) {
      const first = end === pos + 1;
      const min = first && lead === 0xe0 ? 0xa0 : first && lead === 0xf0 ? 0x90 : 0x80;
      const max = first && lead === 0xed ? 0x9f : first && lead === 0xf4 ? 0x8f : 0xbf;
      if (raw[end] < min || raw[end] > max) break;
      end++;
    }
    if (width && end === pos + width) {
      if (lead === 0xe2 && raw[pos + 1] === 0x9f && raw[pos + 2] === 0xa6) {
        flush(pos);
        segments.push({text: '⟦⟦', bytes: raw.slice(pos, end), token: true});
        start = end;
      }
      pos = end;
      continue;
    }
    if (width && end === raw.length && !final) break;
    flush(pos);
    segments.push({text: escapeByte(lead), bytes: raw.slice(pos, pos + 1), token: true});
    start = ++pos;
  }
  flush(pos);
  return {segments, pending: pos < raw.length ? raw.slice(pos) : null};
}

function pendingSegments(pending) {
  return Array.from(pending, byte => ({text: escapeByte(byte), bytes: Uint8Array.of(byte), token: true}));
}

function segmentText(segments) {
  let text = '';
  for (const segment of segments) text += segment.text;
  return text;
}

function trimSegments(segments, limit) {
  if (!Number.isFinite(limit) || limit < 0) return segments;
  let total = 0;
  for (const segment of segments) total += segment.text.length;
  let excess = total - limit;
  if (excess <= 0) return segments;
  const kept = [];
  for (const segment of segments) {
    if (excess <= 0) {kept.push(segment); continue;}
    if (segment.text.length <= excess) {excess -= segment.text.length; continue;}
    // Tokens and synthetic text are atomic so their byte mapping stays whole.
    if (segment.token || !segment.bytes) {excess -= segment.text.length; continue;}
    let chars = 0, bytes = 0;
    for (const char of segment.text) {
      if (chars + char.length > excess) break;
      chars += char.length;
      bytes += utf8Width(char.codePointAt(0));
    }
    if (!chars) {
      const point = segment.text.codePointAt(0);
      chars = point > 0xffff ? 2 : 1;
      bytes = utf8Width(point);
    }
    kept.push({text: segment.text.slice(chars), bytes: segment.bytes.subarray(bytes), token: false});
    excess = 0;
  }
  return kept;
}

function segmentSliceBytes(segment, start, end) {
  if (segment.token) return segment.bytes;
  let char = 0, byte = 0, first = -1, last = -1;
  for (const point of segment.text) {
    const length = point.length, width = utf8Width(point.codePointAt(0));
    if (char + length > start && char < end) {
      if (first < 0) first = byte;
      last = byte + width;
    }
    char += length; byte += width;
    if (char >= end) break;
  }
  return first < 0 ? new Uint8Array(0) : segment.bytes.subarray(first, last);
}

export function serialChannelLabel(item) {
  if (item.merged) return '合并输出';
  if (item.channel === 'uart0') return 'UART0';
  if (item.channel === 'usb-cdc') return 'USB OTG CDC';
  return item.channel === 'usb-serial-jtag' ? 'USB Serial/JTAG'
    : item.transport === 'usb-serial-jtag' ? '默认控制台 · USB Serial/JTAG' : '默认控制台';
}

/** Cursors and text belong to one session and one explicitly selected stream. */
export class SerialChannelState {
  constructor(sessionId, limit = 65536) {
    this.sessionId = sessionId; this.limit = limit; this.channel = 'console'; this.epoch = 0;
    this.captureEpoch = undefined;
    this.restored = false;
    this.streams = new Map(); this.channels = [{channel: 'console', transport: 'console', bytes: 0}];
  }
  update(session) {
    if (session.session_id !== this.sessionId) throw new Error('串口会话身份不匹配。');
    const newlyRestored = session.restored === true && !this.restored;
    const channels = serialChannelsFor(session);
    if (newlyRestored && this.captureEpoch !== undefined && session.serial_epoch === this.captureEpoch) {
      // A legacy restart can reuse an epoch. Recheck from the beginning, but
      // keep compatible cached bytes visible until the whole replay arrives.
      for (const [channel, buffer] of this.streams) {
        const size = channels.find(item => item.channel === channel)?.bytes;
        const previousSize = this.channels.find(item => item.channel === channel)?.bytes;
        if (buffer.offset <= size && (size === previousSize || size === buffer.offset)) {
          buffer.replay = {offset: 0, segments: [], pending: null, hasRaw: false};
        } else this.streams.delete(channel);
      }
      this.epoch++;
    } else {
      this.observeCaptureEpoch(session.serial_epoch, newlyRestored);
    }
    this.restored ||= session.restored === true;
    this.channels = channels;
    if (!this.channels.some(item => item.channel === this.channel)) {
      this.channel = this.channels[0]?.channel || 'console'; this.epoch++;
    }
    return this.view();
  }
  observeCaptureEpoch(epoch, newlyRestored = false) {
    if (!Number.isSafeInteger(epoch) || epoch < 0 || (!newlyRestored && epoch <= this.captureEpoch)) return false;
    const reset = this.captureEpoch !== undefined
      || [...this.streams.values()].some(buffer => buffer.offset > 0);
    this.captureEpoch = epoch;
    if (reset) {
      this.streams.clear();
      this.epoch++;
    }
    return reset;
  }
  buffer() {
    if (!this.streams.has(this.channel)) {
      this.streams.set(this.channel, {offset: 0, segments: [], pending: null, hasRaw: false});
    }
    return this.streams.get(this.channel);
  }
  select(channel) {
    if (!this.channels.some(item => item.channel === channel)) throw new Error('串口通道不可用。');
    if (channel !== this.channel) {this.channel = channel; this.epoch++;}
    return this.view();
  }
  request(tailBytes = 0) {
    if (!this.channels.some(item => item.channel === this.channel)) return null;
    const size = this.channels.find(item => item.channel === this.channel).bytes;
    const cursor = this.cursor();
    return {sessionId: this.sessionId, channel: this.channel, epoch: this.epoch,
      cursor, offset: Math.max(cursor, tailBytes ? size - tailBytes : 0)};
  }
  cursor() {
    const buffer = this.buffer();
    return (buffer.replay ?? buffer).offset;
  }
  matches(request) { return request && request.sessionId === this.sessionId && request.channel === this.channel && request.epoch === this.epoch && request.cursor === this.cursor(); }
  visibleSegments() {
    const buffer = this.buffer();
    return buffer.pending?.length ? buffer.segments.concat(pendingSegments(buffer.pending)) : buffer.segments;
  }
  accept(request, payload, {final = false} = {}) {
    if (!this.matches(request)) return null;
    if (payload.session_id !== undefined && payload.session_id !== this.sessionId
      || (payload.channel ?? 'console') !== request.channel
      || !Number.isSafeInteger(payload.next_offset) || payload.next_offset < 0 || typeof payload.data !== 'string') {
      throw new Error('串口通道收据不匹配。');
    }
    if (this.captureEpoch !== undefined) {
      if (!Number.isSafeInteger(payload.serial_epoch) || payload.serial_epoch < 0)
        throw new Error('服务未提供有效的串口捕获版本。');
      if (payload.serial_epoch < this.captureEpoch) return null;
    }
    // A reset replaces every channel, even when the new log has grown past
    // the old cursor. Discard that receipt and reread the new capture at zero.
    if (this.observeCaptureEpoch(payload.serial_epoch)) return {reset: true, data: '', ...this.view()};
    const buffer = this.buffer(), reset = payload.next_offset < request.offset;
    if (reset) {
      // The service clamps an old cursor to the truncated file's new EOF.
      // Restart at zero so the already-written prefix is not lost forever.
      this.streams.delete(this.channel);
      return {reset: true, data: '', ...this.view()};
    }
    const skipped = request.offset > request.cursor;
    const raw = typeof payload.data_base64 === 'string' ? serialPageBytes(payload, request.offset) : null;
    const target = buffer.replay ?? buffer;
    let pending = skipped ? null : target.pending;
    const segments = skipped ? [{text: '…较早输出已省略…\n', bytes: null, token: false}]
      : target.segments;
    let data = payload.data, added = [];
    if (raw) {
      const decoded = decodeSerialSegments(raw, pending, final);
      added = decoded.segments; pending = decoded.pending;
      data = segmentText(added);
    } else if (pending?.length) {
      added = [...pendingSegments(pending), {text: payload.data, bytes: null, token: false}];
      pending = null;
    } else if (payload.data) {
      added = [{text: payload.data, bytes: null, token: false}];
    }
    target.pending = pending;
    target.hasRaw = !!raw;
    target.offset = payload.next_offset;
    target.segments = trimSegments(segments.concat(added), this.limit);
    if (buffer.replay) {
      const size = this.channels.find(item => item.channel === request.channel).bytes;
      if (target.offset < size) return {reset, data: '', ...this.view()};
      this.streams.set(request.channel, target);
      data = segmentText(target.segments);
    }
    return {reset, data, ...this.view()};
  }
  // Byte-exact capture slice for display character offsets [start, end).
  slice(start, end) {
    const segments = this.visibleSegments();
    const from = Math.max(0, start), to = Math.max(from, end);
    const pieces = [];
    let length = 0, total = 0;
    for (const segment of segments) {
      const segmentStart = length, segmentEnd = length + segment.text.length;
      length = segmentEnd;
      if (segmentEnd <= from) continue;
      if (segmentStart >= to) break;
      if (!segment.bytes) continue;
      const a = Math.max(from, segmentStart) - segmentStart;
      const b = Math.min(to, segmentEnd) - segmentStart;
      if (b <= a) continue;
      pieces.push(segmentSliceBytes(segment, a, b));
      total += pieces.at(-1).length;
    }
    const bytes = new Uint8Array(total);
    let offset = 0;
    for (const piece of pieces) {bytes.set(piece, offset); offset += piece.length;}
    const text = segmentText(decodeSerialSegments(bytes, null, true).segments);
    return {bytes, text};
  }
  view() {
    const {offset, hasRaw} = this.buffer();
    const text = segmentText(this.visibleSegments());
    return {channel: this.channel, channels: this.channels, text, bytes: offset,
      downloadable: !!hasRaw && offset > 0, escaped: !!hasRaw && text.includes('⟦')};
  }
}

export function renderSerialChannelSelect(select, state, disabled = false) {
  const view = state.view(), signature = JSON.stringify(view.channels.map(item => [item.channel, item.transport, item.merged]));
  if (select.dataset.channels !== signature) {
    select.replaceChildren(...view.channels.map(item => {
      const option = document.createElement('option'); option.value = item.channel;
      option.textContent = serialChannelLabel(item); return option;
    }));
    select.dataset.channels = signature;
  }
  select.value = view.channel; select.disabled = disabled || view.channels.length < 2;
}
