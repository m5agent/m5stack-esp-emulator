export const RUI3_MODULE_ID = 'rui3-module';
export const RUI3_MODULE_BOARD = 'm5stack-cores3+rui3-module';

const source = {
  name: 'LoRaWAN 868 RUI3 Module', attachment: RUI3_MODULE_ID, board: RUI3_MODULE_BOARD,
  url: 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/module/lorawan_rui3/module_lorawan868_p2p_rx_cores3_example.py',
  bytes: 1661, sha256: 'c76d9ae7f572e3a0fbec007aa261b7ef49dbc63c2fa03b6b8b3931be16bea6ac',
};

export function rui3ModuleExample(id) {
  return id === RUI3_MODULE_ID ? source : null;
}
