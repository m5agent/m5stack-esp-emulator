const source='https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const examples=Object.freeze({
  'module-16340': {
    name:'CoreS3 16340 Battery Module', path:'module/ina226/base16340_cores3_example.py',
    bytes:1755, sha256:'fcdb7e833ad790d1543109ec1895a6075fc22b93b050cafb72dc4810c7c742d0',
  },
  'pps-module': {
    name:'CoreS3 PPS Module', path:'module/pps/cores3_pps_example.py',
    bytes:1744, sha256:'6e132f2292354735b701d323d70c426bb6173a07da996aa4951881e16e7957d5',
  },
  'rs232-module': {
    name:'CoreS3 RS232 Receive', path:'module/rs232/cores3_rs232_rx_example.py',
    bytes:990, sha256:'642c92bd17a646553739a7a7d88ac749692b1dad85143c47c6579c7d722601c6',
  },
});

export function instrumentExample(id) {
  const row=Object.hasOwn(examples,id)?examples[id]:null;
  return row&&{...row,attachment:id,board:'m5stack-cores3+'+id,url:source+row.path};
}

export function instrumentSamplesAvailable(id) {
  return id==='module-16340'||id==='pps-module';
}
