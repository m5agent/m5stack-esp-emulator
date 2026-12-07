export const ADV_CAP_GPS_FIRMWARE = 'b6255f6af5ad10236380eae09a76b44ca174b5c4de391aef16413bdc590952bd';

const directory = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/cap/';
const examples = new Map([
  ['lora1262-cap-gps', {
    name: 'LoRa1262 Cap 定位', attachment: 'lora1262-cap-gps', board: 'm5stack-cardputer-adv+lora1262',
    deviceId: 'cardputer-adv', firmware: ADV_CAP_GPS_FIRMWARE,
    url: directory + 'lora1262/cardputer_adv_lora1262_cap_gps_example.py', bytes: 1205,
    sha256: '81674bd304f8755f1b9c94ee93d1073799c12c7dcc287000d3c7d56cf6b0e489',
  }],
  ['lora868-cap-gps', {
    name: 'LoRa868 Cap 定位', attachment: 'lora868-cap-gps', board: 'm5stack-cardputer-adv+lora868',
    deviceId: 'cardputer-adv', firmware: ADV_CAP_GPS_FIRMWARE,
    url: directory + 'lora868/cardputer_adv_lora868_cap_gps_example.py', bytes: 1198,
    sha256: '70045eb1167ab8bdb40a47b68bd21b93402cc1cdf8915e1640db696b65802ba9',
  }],
]);

export function capGpsExample(id) {
  return examples.get(id) || null;
}
