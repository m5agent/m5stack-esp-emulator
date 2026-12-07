const officialSource = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const defaultProfiles = {
  'env-iii':'m5stack-cores3+env-iii',
  'env-pro':'m5stack-cores3+env-pro',
};
const examples = new Map([
  ['env-chart', {name:'ENV III 折线图', attachment:'env-iii', path:'m5ui/chart/cores3_chart_line_example.py',
    bytes:2251, sha256:'7cb2b4d1062b8a952ac01f9cf6f59881fe217e0a62284a884de7bcc3b36f36dc'}],
  ['env-pro-bar', {name:'ENV Pro 温度计', attachment:'env-pro', path:'m5ui/bar/cores3_temperature_meter_example.py',
    bytes:1694, sha256:'91d8ccdee5a52bb77c1d46572ec3a92f09eddf1e16ce5f9e4b7c8a7869f84004'}],
]);

for (const example of examples.values()) {
  Object.assign(example,{url:officialSource+example.path,board:defaultProfiles[example.attachment]});
}

export function envExample(id) { return examples.get(id) || null; }
export function envBoard(attachment) { return Object.hasOwn(defaultProfiles,attachment) ? defaultProfiles[attachment] : null; }
