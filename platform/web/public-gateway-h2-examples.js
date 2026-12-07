const base='https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const examples=Object.freeze({
  'gateway-h2-unit': {
    name:'CoreS3 Gateway H2 Unit', path:'unit/gateway_h2/cores3_switch_endpoint_example.py',
    bytes:3217, sha256:'e6ceb2f52192d843b4a951ad3b27104de92b96a0d7487c264a960ce2d442e35d',
  },
  'gateway-h2-module': {
    name:'CoreS3 Gateway H2 Module', path:'module/gateway_h2/cores3_switch_endpoint_example.py',
    bytes:3177, sha256:'446bc4401045582fe0a224a2c112bcc57e0d0b93b96de8c22f9d8a5e4b1a5bae',
  },
});

export function gatewayH2Example(id) {
  const example=Object.hasOwn(examples,id)?examples[id]:null;
  return example&&{...example,attachment:id,board:'m5stack-cores3+'+id,url:base+example.path};
}
