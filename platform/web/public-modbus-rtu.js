export const MODBUS_RTU_FIRMWARE = 'b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49';

const officialSource = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/software/modbus/';
const examples = new Map([
  ['acssr-rtu', {
    name: 'ACSSR Modbus RTU', board: 'm5stack-cores3+acssr-rtu',
    url: 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/unit/acssr/cores3_acssr_modbus_example.py',
    bytes: 3495, sha256: '90d4e03ba112d420a6961a34fd5a97f417c7d3e688c939beddc724aef9052f5e',
  }],
  ['modbus-rtu-master', {
    name: 'Modbus RTU Master', board: 'm5stack-cores3+modbus-rtu-master',
    url: officialSource+'cores3_rtu_master_example.py', bytes: 6976,
    sha256: '9bb0c09b7418c3978a11e827e0d39d59c9b5b83f8ea15b5dffed102884069ee8',
  }],
  ['modbus-rtu-slave', {
    name: 'Modbus RTU Slave', board: 'm5stack-cores3+modbus-rtu-slave',
    url: officialSource+'cores3_rtu_slave_example.py', bytes: 10565,
    sha256: 'ddcdf717b49a2c80594007df425d9b66672983986390abc69c518d02b49e2ab5',
  }],
]);

export function modbusRtuExample(id) { return examples.get(id) || null; }
