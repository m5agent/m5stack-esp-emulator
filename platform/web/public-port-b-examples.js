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
    "bytes": 1279,
    "adc": true
  },
  "watering-unit": {
    "name": "Watering",
    "file": "watering/cores3_watering_example.py",
    "sha256": "1c4eda35aacd3bc415868b3d07638aa926596aad08c111893a4274b25db956d3",
    "bytes": 1283,
    "adc": true,
    "output": "水泵 GPIO9"
  },
  "grove2grove-unit": {
    "name": "Grove2Grove",
    "file": "grove2grove/cores3_grove2_grove_example.py",
    "sha256": "adcb39895493236639fd898d1e833290a02aacd4e03a01977e79e530a8b58789",
    "bytes": 1027,
    "adc": true,
    "output": "使能 GPIO9"
  },
  "rf433t-unit": {
    "name": "RF433T",
    "file": "rf433t/cores3_rf433t_send_example.py",
    "sha256": "57b0534d1d4b31f9b524607b43b739dbb44f23accd62cc63286844adffa7c35c",
    "bytes": 1559,
    "rmt": true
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
