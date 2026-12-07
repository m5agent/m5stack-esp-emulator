export const SERVOS8_ID = '8servos';
export const SERVOS8_BOARD = 'm5stack-cores3+8servos';

const directory = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/unit/8servos/';
const examples = new Map([
  ['8servos-angle', {
    name: '8Servos Servo', attachment: SERVOS8_ID, board: SERVOS8_BOARD,
    url: directory + 'cores3_servo_example.py', bytes: 1208,
    sha256: '27584f41f691ce1f504c07d51f57fac81baa0d9b4a1d1c555a0370c3722d7583',
  }],
  ['8servos-rgb', {
    name: '8Servos RGB', attachment: SERVOS8_ID, board: SERVOS8_BOARD,
    url: directory + 'cores3_rgb_example.py', bytes: 1164,
    sha256: 'c409c9fcfa08690d6bbce0eb7848db666e1d9574627c83321062cb4dce6e8abe',
  }],
]);

export function servos8Example(id) {
  return examples.get(id) || null;
}
