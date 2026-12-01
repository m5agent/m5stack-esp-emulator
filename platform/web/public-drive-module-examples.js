const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/module/';

const examples = {
  "dc-motor-module": {
    "name": "DC Motor Module",
    "file": "dc_motor/cores3_dc_motor_module_speed_control.py",
    "sha256": "00f1c645f961dc11d0194d45661a4cd90a02e32c4167256973ef65e14384e43d",
    "bytes": 2494
  },
  "fan-module": {
    "name": "Fan Module",
    "file": "fan/fan_cores3_example.py",
    "sha256": "4b0c58fa15d372b542e96ed6afc387d8641a950b6031b31deec9d3fa3c7573ae",
    "bytes": 1899
  }
};

export function driveModuleExample(id) {
  if (!Object.hasOwn(examples,id)) return null;
  const example=examples[id];
  return {...example,attachment:id,board:`m5stack-cores3+${id}`,url:root+example.file};
}
