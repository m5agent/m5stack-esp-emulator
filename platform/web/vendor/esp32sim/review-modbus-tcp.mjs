// Narrow Modbus TCP peer for the two original CoreS3 examples. The frame
// decoder only accepts MBAP records on the workbench's restricted NAT stream.
const unit = 1;
const registerStart = 1000;
const registerCount = 5;
const maxFrame = 260;

const word = (bytes, at) => bytes[at] * 256 + bytes[at + 1];
const splitWord = value => [value >> 8, value & 255];

function adu(transaction, pdu) {
  return Uint8Array.of(...splitWord(transaction), 0, 0, ...splitWord(pdu.length + 1), unit, ...pdu);
}

export function readModbusStream(flow, bytes) {
  if (flow.pending.length + bytes.length > 2 * maxFrame) throw new Error('Modbus TCP input exceeds fixture limit');
  const input = new Uint8Array(flow.pending.length + bytes.length);
  input.set(flow.pending);
  input.set(bytes, flow.pending.length);
  const packets = [];
  let at = 0;
  while (at + 7 <= input.length) {
    const length = word(input, at + 4);
    if (word(input, at + 2) !== 0 || length < 2 || length + 6 > maxFrame || input[at + 6] !== unit) {
      throw new Error('invalid Modbus TCP header');
    }
    const end = at + 6 + length;
    if (end > input.length) break;
    packets.push({ transaction: word(input, at), pdu: input.subarray(at + 7, end) });
    at = end;
  }
  flow.pending = input.slice(at);
  return packets;
}

export function newModbusRegisters() {
  const words = [258, 772, 1286, 1800, 2314];
  return { coils: 0x15, holding: [...words], input: words };
}

export function respondToModbus(model, { transaction, pdu }) {
  const fn = pdu[0];
  const error = code => adu(transaction, [fn | 0x80, code]);
  if (pdu.length < 5) return error(3);

  const offset = word(pdu, 1) - registerStart;
  const value = word(pdu, 3);
  if (offset < 0 || offset >= registerCount) return error(2);
  // Modbus function codes 1–4 read a contiguous range. 5/6 use the same
  // field for a value, and 15/16 give the number of following register items.
  if ((fn >= 1 && fn <= 4) || fn === 15 || fn === 16) {
    if (value < 1 || offset + value > registerCount) return error(2);
  }
  const bitMask = (1 << value) - 1;
  switch (fn) {
    case 1:
    case 2: {
      if (pdu.length !== 5) return error(3);
      const bits = fn === 1 ? model.coils : 0x15;
      return adu(transaction, [fn, 1, (bits >> offset) & bitMask]);
    }
    case 3:
    case 4: {
      if (pdu.length !== 5) return error(3);
      const regs = fn === 3 ? model.holding : model.input;
      return adu(transaction, [fn, value * 2, ...regs.slice(offset, offset + value).flatMap(splitWord)]);
    }
    case 5:
      if (pdu.length !== 5 || ![0, 0xff00].includes(value)) return error(3);
      model.coils = value === 0 ? model.coils & ~(1 << offset) : model.coils | (1 << offset);
      return adu(transaction, pdu);
    case 6:
      if (pdu.length !== 5) return error(3);
      model.holding[offset] = value;
      return adu(transaction, pdu);
    case 15:
      if (pdu.length !== 7 || pdu[5] !== 1) return error(3);
      model.coils = (model.coils & ~(bitMask << offset)) | ((pdu[6] & bitMask) << offset);
      return adu(transaction, pdu.subarray(0, 5));
    case 16:
      if (pdu.length !== 6 + 2 * value || pdu[5] !== 2 * value) return error(3);
      for (let i = 0; i < value; i++) model.holding[offset + i] = word(pdu, 6 + 2 * i);
      return adu(transaction, pdu.subarray(0, 5));
    default:
      return error(1);
  }
}

export function makeModbusRequest(transaction, action) {
  const register = splitWord(registerStart);
  switch (action) {
    case 'read-holding': return adu(transaction, [3, ...register, 0, registerCount]);
    case 'write-single': return adu(transaction, [6, ...register, ...splitWord(4660)]);
    default: return null;
  }
}
