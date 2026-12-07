export const MINI_SCALES_ID = 'mini-scales';
export const MINI_SCALES_BOARD = 'm5stack-cores3+mini-scales';

const directory = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/unit/miniscales/';
const examples = new Map([
  [MINI_SCALES_ID, {
    name: 'Mini Scales', attachment: MINI_SCALES_ID, board: MINI_SCALES_BOARD,
    url: directory + 'm5cores3_miniscales_base_example.py', bytes: 1850,
    sha256: 'dc79ddfb873f1a6b46c55dfd343f35d0b1ea5be1b49ef992c262c23155c5de07',
  }],
  ['mini-scales-calibrate', {
    name: 'Mini Scales Calibration', attachment: MINI_SCALES_ID, board: MINI_SCALES_BOARD,
    url: directory + 'm5cores3_miniscales_calibrate_example.py', bytes: 4717,
    sha256: 'e5793bef64763f384cdb38fc41c9c069450432b3bff0d2b281fd4c0619fdda97',
  }],
]);

export function miniScalesExample(id) {
  return examples.get(id) || null;
}
