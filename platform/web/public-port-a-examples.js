const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

const examples = {
  "bldc-driver": {
    "name": "BLDC Driver",
    "attachment": "bldc-driver",
    "path": "unit/bldc_driver/cores3_bldc_driver_example.py",
    "bytes": 1629,
    "sha256": "341a61ad46fae8340fa434773bc56444ceebfbe336d57bef73f11b8bb5134952"
  },
  "hbridge": {
    "name": "HBridge",
    "attachment": "hbridge",
    "path": "unit/hbridge/cores3_hbridge_motor_control.py",
    "bytes": 1671,
    "sha256": "3bbfeaafddbdd150924b3149266d0a02370a6a2fc172840715019a13f013da85"
  },
  "byteswitch": {
    "name": "ByteSwitch",
    "attachment": "byteswitch",
    "path": "unit/byteswitch/byteswitch_cores3_example.py",
    "bytes": 2904,
    "sha256": "04b854200b3b0a6d8faaa622096626a4c0ee6f0f68a8e605a84a94fb632687ff",
    "defaultValue": 255,
    "maximum": 255,
    "minimum": 0,
    "inputLabel": "开关状态字节 (0–255)"
  },
  "step16": {
    "name": "Step16",
    "attachment": "step16",
    "path": "unit/step16/cores3_step16_unit_example.py",
    "bytes": 1857,
    "sha256": "6a1c8f190ace4fca851bc3705e4dbf4e226476dd99944df26434ad2bfec26a2b",
    "defaultValue": 0,
    "maximum": 15,
    "minimum": 0,
    "inputLabel": "编码器位置 (0–15)"
  },
  "nfc-unit": {
    "name": "NFC Unit",
    "attachment": "nfc-unit",
    "path": "unit/nfc/cores3_unit_nfc_example.py",
    "bytes": 3655,
    "sha256": "492bc7f4d718afa4cf73a7f20dfd7a1c88f88776c047f69a7a04f60d74ca13a7",
    "defaultValue": 0,
    "minimum": 0,
    "maximum": 1,
    "inputLabel": "模拟卡片 (0 移开，1 放置)"
  },
  "ncir2": {
    "name": "NCIR2",
    "attachment": "ncir2",
    "path": "unit/ncir2/m5cores3_ncir2_base_example.py",
    "bytes": 2523,
    "sha256": "cb8c74ff6cdcc6312a8e73d4a02c0c1582d22d92d02c74bc7d8dca62b25647c2",
    "defaultValue": 2550,
    "minimum": -4000,
    "maximum": 32767,
    "inputLabel": "物体温度 (0.01 °C)"
  }
};

export function portAUnitExample(id) {
  const row = Object.hasOwn(examples, id) ? examples[id] : null;
  return row && {...row, board: `m5stack-cores3+${id}`, url: root + row.path};
}
