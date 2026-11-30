const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/unit/';

const examples = {
  "key-unit": {
    "name": "Key",
    "file": "key/cores3_key_example.py",
    "sha256": "e71dd504577935d6bb80c09a55e0636379669ba4e3970f6547142f1a7f347b7d",
    "bytes": 1245
  },
  "fader-unit": {
    "name": "Fader",
    "file": "fader/cores3_fader_example.py",
    "sha256": "c3980d4f1144d22034421e15207793bdf3779e4aafd20af675a2d063c0ffa124",
    "bytes": 1279
  },
  "flashlight-unit": {
    "name": "FlashLight",
    "file": "flashlight/cores3_flashlight_example.py",
    "sha256": "110964876272aa2e4d075939d6088b65c35d09195c87adaf337e7d907154a909",
    "bytes": 805
  }
};

export function portBUnitExample(id) {
  if (!Object.hasOwn(examples,id)) return null;
  const example=examples[id];
  return {...example,attachment:id,board:`m5stack-cores3+${id}`,url:root+example.file};
}
