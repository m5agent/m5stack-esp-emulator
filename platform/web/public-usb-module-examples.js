const revision = 'a61a29409f09f1f4bebae05e15c4bd6dcc4956b6';
const root = `https://raw.githubusercontent.com/m5stack/uiflow-micropython/${revision}/examples/module/usb/`;

const examples = {
  'usb-module-gpio': {
    name: 'CoreS3 USB Module GPIO',
    file: 'cores3_module_usb_gpio_example.py',
    bytes: 1698,
    sha256: 'c486d50450abd246a30637cefa07f63442d1a40132bd33ec87064ac157b15afc',
  },
  'usb-module-mouse': {
    name: 'CoreS3 USB Module 鼠标',
    file: 'cores3_module_usb_mouse_example.py',
    bytes: 1785,
    sha256: '4879d4651762a33adb33c5129d55d406ed8411046a4df4020b87c45e81da635f',
  },
};

export function usbModuleExample(id) {
  if (!Object.hasOwn(examples,id)) return null;
  const example = examples[id];
  return {...example,attachment:id,board:`m5stack-cores3+${id}`,url:root+example.file};
}

export function isUsbModuleInput(id, action, value) {
  switch (id) {
    case 'usb-module-gpio':
      return action === 'gpio' && Number.isInteger(value) && value >= 0 && value <= 255;
    case 'usb-module-mouse':
      return (action === 'mouse' && ['left','right'].includes(value))
        || (['attach','detach'].includes(action) && value === undefined);
    default:
      return false;
  }
}
