export const QRCODE_MODULE_ID = 'qrcode-module';
export const QRCODE_MODULE_BOARD = 'm5stack-cores3+qrcode-module';
export const QRCODE_MODULE_FIRMWARE = 'b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49';

const officialSource = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/module/qrcode/';
const examples = new Map([
  ['qrcode-module-auto',{url:officialSource+'cores3_qrcode_auto_mode_example.py',bytes:1361,sha256:'4dbb16f623e0f1b71a80f53ecfcb56fb0ff2904d2e646c4f44b59e801a979687'}],
  ['qrcode-module-continuous',{url:officialSource+'cores3_qrcode_continuous_mode_example.py',bytes:2058,sha256:'a753e46115983c5cf258d11d46a86f5a4fbfdd3c483fe5fca0d243aa14706ecb'}],
  ['qrcode-module-motion-sensing',{url:officialSource+'cores3_qrcode_motion_sensing_mode_example.py',bytes:1419,sha256:'1299279a9c2054d43066ba5ce41c635d24982965c087ea5c8c2e6e5f43e4231f'}],
  ['qrcode-module-pulse',{url:officialSource+'cores3_qrcode_pulse_mode_example.py',bytes:1851,sha256:'86a1140b1d8e65bd0a67830be3cfc5daceddc7103159bb3de06ab4753b17fa76'}],
]);

export function qrcodeModuleExample(id) { return examples.get(id) || null; }
