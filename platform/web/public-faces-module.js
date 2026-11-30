const officialSource = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/module/faces/';
const examples = new Map([
  ['faces-calculator', {name:'FACES Calculator3',url:officialSource+'faces_calculator3_cores3_example.py',bytes:1387,sha256:'de4aba262272e487d6e455564cb167f243ce93baa3a541dd380af1e30806efbe'}],
  ['faces-gamepad', {name:'FACES Gamepad3',url:officialSource+'faces_gamepad3_cores3_example.py',bytes:1947,sha256:'d8e91fb4c574e6fd8975f62406583e088f7c82d8ca63b63f5fa53771250f2cf7'}],
  ['faces-keyboard', {name:'FACES Keyboard3',url:officialSource+'faces_keyboard3_cores3_example.py',bytes:1435,sha256:'df4620e19d3d34837d2f9cbad782424fa9fadee73d4b604d397d22e1f6f336fd'}],
]);

for (const [attachment,example] of examples) {
  Object.assign(example,{attachment,board:`m5stack-cores3+${attachment}`});
}

export function facesModuleExample(id) { return examples.get(id) || null; }
