export const THERMAL_ID = 'thermal-unit';
const base = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const path = 'unit/thermal/cores3_thermal_imaging.py';
const example = Object.freeze({
  name:'Thermal Unit', attachment:THERMAL_ID, board:'m5stack-cores3+thermal-unit', path,
  url:base+path, bytes:3025,
  sha256:'22d2eef2d25afdcfa2526d5e6924563aaf9357c0b0261bd651eedfe3866a8b0e',
});

export function thermalExample(id) {
  return id === THERMAL_ID ? example : null;
}
