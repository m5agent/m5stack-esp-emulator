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

// Text selection and the clipboard carry Unicode. Escape invalid bytes and
// NUL as ⟦HH⟧, and double a literal ⟦ so the exact bytes can be recovered.
function decodeSerialBytes(raw, pending, final) {
  if (pending?.length) {
    const joined = new Uint8Array(pending.length + raw.length);
    joined.set(pending); joined.set(raw, pending.length);
    raw = joined;
  }
  const decode = (start, end) => utf8.decode(raw.subarray(start, end)).replaceAll('⟦', '⟦⟦');
  let text = '', start = 0, pos = 0;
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
      pos = end;
      continue;
    }
    if (width && end === raw.length && !final) break;
    if (start < pos) text += decode(start, pos);
    text += `⟦${lead.toString(16).padStart(2, '0').toUpperCase()}⟧`;
    start = ++pos;
  }
  if (start < pos) text += decode(start, pos);
  return {text, pending: pos < raw.length ? raw.slice(pos) : null};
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
    this.streams = new Map(); this.channels = [{channel: 'console', transport: 'console', bytes: 0}];
  }
  update(session) {
    if (session.session_id !== this.sessionId) throw new Error('串口会话身份不匹配。');
    this.channels = serialChannelsFor(session);
    if (!this.channels.some(item => item.channel === this.channel)) {
      this.channel = this.channels[0]?.channel || 'console'; this.epoch++;
    }
    return this.view();
  }
  buffer() {
    if (!this.streams.has(this.channel)) this.streams.set(this.channel, {offset: 0, text: ''});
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
    return {sessionId: this.sessionId, channel: this.channel, epoch: this.epoch,
      cursor: this.buffer().offset, offset: Math.max(this.buffer().offset, tailBytes ? size - tailBytes : 0)};
  }
  matches(request) { return request && request.sessionId === this.sessionId && request.channel === this.channel && request.epoch === this.epoch && request.cursor === this.buffer().offset; }
  accept(request, payload, {final = false} = {}) {
    if (!this.matches(request)) return null;
    if (payload.session_id !== undefined && payload.session_id !== this.sessionId
      || (payload.channel ?? 'console') !== request.channel
      || !Number.isSafeInteger(payload.next_offset) || payload.next_offset < 0 || typeof payload.data !== 'string') {
      throw new Error('串口通道收据不匹配。');
    }
    const buffer = this.buffer(), reset = payload.next_offset < request.offset;
    if (reset) {
      // The service clamps an old cursor to the truncated file's new EOF.
      // Restart at zero so the already-written prefix is not lost forever.
      this.streams.delete(this.channel);
      return {reset: true, data: '', ...this.view()};
    }
    const skipped = request.offset > buffer.offset;
    const raw = typeof payload.data_base64 === 'string' ? serialPageBytes(payload, request.offset) : null;
    let pending = skipped ? null : buffer.pending;
    let data = payload.data;
    if (raw) {
      ({text: data, pending} = decodeSerialBytes(raw, pending, final));
    } else if (pending?.length) {
      data = decodeSerialBytes(pending, null, true).text + data;
      pending = null;
    }
    buffer.pending = pending;
    buffer.hasRaw = !!raw;
    buffer.offset = payload.next_offset;
    buffer.text = ((skipped ? '…较早输出已省略…\n' : buffer.text) + data).slice(-this.limit);
    return {reset, data, ...this.view()};
  }
  view() {
    const {text, offset, hasRaw} = this.buffer();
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
