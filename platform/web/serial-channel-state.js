const IDS = new Set(['console', 'usb-serial-jtag', 'usb-cdc']);

// esp32sim sends USB before UART0 in each drain. Recognize adjacent
// byte-identical ROM batches with two headers before either ROM handoff.
// Two complete consecutive boots, or an unconfirmed/split line, stay visible.
const ROM_LINE = String.raw`(?:Build:|rst:|configsip:|configspi:|SPIWP:|mode:|load:)[ -~]{0,96}\r?\n`;
const ROM_PREFIX_PAIR = new RegExp(String.raw`^(ESP-ROM:esp32s3-20210327\r?\n(?:${ROM_LINE}){1,12})\1`, 'gm');
const ROM_LOAD = String.raw`load:0x[0-9a-fA-F]+,len:0x[0-9a-fA-F]+\r?\n`;
const ROM_ENTRY = String.raw`entry 0x[0-9a-fA-F]+\r?\n`;
const ROM_TAIL_PAIR = new RegExp(String.raw`^((?:${ROM_LOAD}){1,8}(?:${ROM_ENTRY})?|${ROM_ENTRY})\1`);

function chainCaptainConsoleText(text) {
  if (!text.includes('ESP-ROM:esp32s3-20210327')) return text;
  let view = '', offset = 0;
  for (const pair of text.matchAll(ROM_PREFIX_PAIR)) {
    const afterPrefix = pair.index + pair[0].length;
    // An interrupted boot could repeat the prefix alone. Require a matching
    // continuation batch before changing the view at all.
    if (!ROM_TAIL_PAIR.test(text.slice(afterPrefix))) continue;
    view += text.slice(offset, pair.index) + pair[1];
    offset = afterPrefix;
    for (let batch = 0; batch < 8; batch++) {
      const tail = ROM_TAIL_PAIR.exec(text.slice(offset));
      if (!tail) break;
      view += tail[1];
      offset += tail[0].length;
      if (tail[1].includes('entry 0x')) break;
    }
  }
  return view + text.slice(offset);
}

export function serialChannelLabel(item) {
  if (item.channel === 'usb-cdc') return 'USB OTG CDC';
  return item.channel === 'usb-serial-jtag' ? 'USB Serial/JTAG'
    : item.transport === 'usb-serial-jtag' ? '默认控制台 · USB Serial/JTAG' : '默认控制台';
}

/** Cursors and text belong to one session and one explicitly selected stream. */
export class SerialChannelState {
  constructor(sessionId, limit = 65536) {
    this.sessionId = sessionId; this.limit = limit; this.channel = 'console'; this.epoch = 0;
    this.streams = new Map(); this.channels = [{channel: 'console', transport: 'console', bytes: 0}];
    this.chainCaptainRomView = false;
  }
  update(session) {
    if (session.session_id !== this.sessionId) throw new Error('串口会话身份不匹配。');
    this.channels = session.serial_channels === undefined
      ? [{channel: 'console', transport: 'console', bytes: Number(session.serial_bytes || 0)}]
      : session.serial_channels.filter(item => IDS.has(item.channel)
        && Number.isSafeInteger(item.bytes) && item.bytes >= 0).map(item => ({...item}));
    this.chainCaptainRomView = session.device_id === 'chain-captain' && session.runtime === 'esp32sim'
      && this.channels.some(item => item.channel === 'usb-serial-jtag');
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
  accept(request, payload) {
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
      buffer.text = ''; buffer.offset = 0;
      return {reset: true, data: '', ...this.view()};
    }
    if (request.offset > buffer.offset) buffer.text = '…较早输出已省略…\n';
    buffer.offset = payload.next_offset;
    buffer.text = (buffer.text + payload.data).slice(-this.limit);
    return {reset, data: payload.data, ...this.view()};
  }
  view() {
    const {text, offset: bytes} = this.buffer();
    const rendered = this.chainCaptainRomView && this.channel === 'console' ? chainCaptainConsoleText(text) : text;
    return {channel: this.channel, channels: this.channels, text: rendered, bytes};
  }
}

export function renderSerialChannelSelect(select, state, disabled = false) {
  const view = state.view(), signature = JSON.stringify(view.channels.map(item => [item.channel, item.transport]));
  if (select.dataset.channels !== signature) {
    select.replaceChildren(...view.channels.map(item => {
      const option = document.createElement('option'); option.value = item.channel;
      option.textContent = serialChannelLabel(item); return option;
    }));
    select.dataset.channels = signature;
  }
  select.value = view.channel; select.disabled = disabled || view.channels.length < 2;
}
