export const HALL_EFFECT_ID = 'hall-effect';
export const SSR_GPIO_ATTACHMENT = 'relay';

const gpioBoards = new Map([
  [HALL_EFFECT_ID, 'm5stack-cores3+hall-effect'],
  [SSR_GPIO_ATTACHMENT, 'm5stack-cores3+relay'],
]);
const sourceRoot = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/unit/';
const examples = new Map([
  [HALL_EFFECT_ID, {name: 'Hall Effect Unit', attachment: HALL_EFFECT_ID, board: gpioBoards.get(HALL_EFFECT_ID),
    url: sourceRoot+'hall_effect/cores3_hall_effect_example.py', bytes: 1312,
    sha256: '81072f81c2df86c988678a1f400978faeb7489f68f17874017536eec1def322a'}],
  ['ssr-unit', {name: 'SSR Unit', attachment: SSR_GPIO_ATTACHMENT, board: gpioBoards.get(SSR_GPIO_ATTACHMENT),
    url: sourceRoot+'ssr/cores3_ssr_example.py', bytes: 737,
    sha256: '455f40b111dc7a7b32ba4ebf51b0ff9ff33f97365fae490946b6a7c4700d62ce'}],
]);

export function gpioUnitBoard(attachment) { return gpioBoards.get(attachment) || null; }
export function gpioUnitExample(id) { return examples.get(id) || null; }
