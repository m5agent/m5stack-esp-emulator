export const ESPNOW_EXAMPLE_ID='espnow-echo';
const example=Object.freeze({
  name:'CoreS3 ESP-NOW',
  attachment:ESPNOW_EXAMPLE_ID,
  board:'m5stack-cores3+espnow-echo',
  url:'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/system/m5espnow/m5espnow-example.py',
  bytes:1045,
  sha256:'884cde538c29b2dd256ec9e43b0af758af30a97e33b52e8d24b4e29bfc8c6aa6',
});

export function espNowExample(id) {
  return id===ESPNOW_EXAMPLE_ID?example:null;
}
