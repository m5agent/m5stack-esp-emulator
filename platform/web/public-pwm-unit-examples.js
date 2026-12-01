const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

const examples = {
  "catch-unit": {
    "name": "Catch",
    "attachment": "catch-unit",
    "path": "unit/catch/cores3_catch_example.py",
    "bytes": 767,
    "sha256": "86a0928aa32877f82bc96e54bb5b6ecac02d84416a3d115c73f24f96c1d39c61",
    "pin": 9
  },
  "servo180": {
    "name": "Servo180",
    "attachment": "servo180",
    "path": "unit/servo180/cores3_servo180_example.py",
    "bytes": 8347,
    "sha256": "fd0f204a398c4651106d7d5fb0506a743c0b58e32814348e3d2894fef61d17de",
    "pin": 9
  },
  "servo360": {
    "name": "Servo360",
    "attachment": "servo360",
    "path": "unit/servo360/cores3_servo360_example.py",
    "bytes": 3516,
    "sha256": "da343918840aeef8f88a083c8f4b7c375fb15fc72636420a12001f8e16406e6c",
    "pin": 2
  }
};

export function pwmUnitExample(id) {
  const row = Object.hasOwn(examples, id) ? examples[id] : null;
  return row && {...row, board: `m5stack-cores3+${id}`, url: root + row.path};
}
