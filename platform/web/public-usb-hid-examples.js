export const USB_HID_FIRMWARE = 'b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49';
const base = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/advanced/usb/device/';
const examples = new Map([
  ['usb-hid-keyboard', {
    name:'USB Keyboard', board:'m5stack-cores3+cardkb',
    url:base+'m5cores3_usbd_keyboard_example.py', bytes:1412,
    sha256:'89cb52041d53c8fa9dd79ac722ed6f11185bd6809253910c0bf3bb75d772a790',
  }],
  ['usb-hid-mouse', {
    name:'USB Mouse', board:'m5stack-cores3',
    url:base+'m5cores3_usbd_mouse_example.py', bytes:2516,
    sha256:'1025cf934fe57651eac852aeefa7fac7596106d84f51035c23d634c230b4942f',
  }],
]);
export function usbHidExample(id) { return examples.get(id) || null; }
