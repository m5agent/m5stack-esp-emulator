const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const sources = {
  'uhf-rfid-unit': {
    name:'UHF-RFID Unit', path:'unit/uhf_rfid/cores3_uhf_rfid_example.py', bytes:1018,
    sha256:'f775b33324253d7c2fca66be4ee9a35858f048836553b9395d98185b2acea879',
  },
  'weight-unit': {
    name:'Weight Unit', path:'unit/weight/weight_cores3_example.py', bytes:1107,
    sha256:'250424223330169696c47a3a11063d9b0aab8cf31794e7880c071b70a30f9cf4',
  },
  'zigbee-unit': {
    name:'Zigbee Unit', path:'unit/zigbee/cores3_zigbee_tx_example.py', bytes:1150, uart:1,
    sha256:'338745add8d306ea0b1d3a0222b59bc9df40c8ef51627d52c4073fa794905cef',
  },
  'zigbee-module': {
    name:'Zigbee Module', path:'module/zigbee/cores3_zigbee_tx_example.py', bytes:1257, uart:2,
    sha256:'2760cb81e375bb6bd4064b624568833d6fc291af861413c70b1f9fd1c0af7b1b',
  },
};

export function serialSensorExample(id) {
  const row = Object.hasOwn(sources,id) ? sources[id] : null;
  return row && {...row,attachment:id,board:`m5stack-cores3+${id}`,url:root+row.path};
}

export function isWeightSample(raw) {
  return Number.isInteger(raw) && raw >= -8388608 && raw <= 8388607;
}
