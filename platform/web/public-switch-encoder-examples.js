const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

const examples = {
  "byteswitch": {
    "name": "ByteSwitch",
    "attachment": "byteswitch",
    "path": "unit/byteswitch/byteswitch_cores3_example.py",
    "bytes": 2904,
    "sha256": "04b854200b3b0a6d8faaa622096626a4c0ee6f0f68a8e605a84a94fb632687ff",
    "defaultValue": 255,
    "maximum": 255
  },
  "step16": {
    "name": "Step16",
    "attachment": "step16",
    "path": "unit/step16/cores3_step16_unit_example.py",
    "bytes": 1857,
    "sha256": "6a1c8f190ace4fca851bc3705e4dbf4e226476dd99944df26434ad2bfec26a2b",
    "defaultValue": 0,
    "maximum": 15
  }
};

export function switchEncoderExample(id) {
  const row = Object.hasOwn(examples, id) ? examples[id] : null;
  return row && {...row, board: `m5stack-cores3+${id}`, url: root + row.path};
}
