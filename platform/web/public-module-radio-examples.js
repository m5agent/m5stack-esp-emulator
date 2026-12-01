const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

const examples = {
  "cc1101-module-tx": {
    "name": "CC1101 Module",
    "attachment": "cc1101-module",
    "board": "m5stack-cores3+cc1101",
    "protocol": "cc1101",
    "role": "tx",
    "path": "module/cc1101/m5cores3_cc1101_tx_example.py",
    "bytes": 4046,
    "sha256": "28e9cae9f7565da94ea5aa99967e81419bc3591e2ed35e32f20421a1a9945232"
  },
  "cc1101-module-rx": {
    "name": "CC1101 Module",
    "attachment": "cc1101-module",
    "board": "m5stack-cores3+cc1101",
    "protocol": "cc1101",
    "role": "rx",
    "path": "module/cc1101/m5cores3_cc1101_rx_example.py",
    "bytes": 3159,
    "sha256": "c3fa10646051d60b8adace8e436c3c32bbb8035d26acbe8466a6960b0b1e58e0"
  },
  "lora868-sx1276-module-tx": {
    "name": "LoRa868 Module (SX1276)",
    "attachment": "lora868-sx1276-module",
    "board": "m5stack-cores3+lora868-sx1276",
    "protocol": "sx1276",
    "role": "tx",
    "path": "module/lora/cores3_lora868_tx_example.py",
    "bytes": 1565,
    "sha256": "bba0bfcdadcaf75c75a210b08ab79b1638eb8b4146da0b48e8481c9d37a2f367"
  },
  "lora868-sx1276-module-rx": {
    "name": "LoRa868 Module (SX1276)",
    "attachment": "lora868-sx1276-module",
    "board": "m5stack-cores3+lora868-sx1276",
    "protocol": "sx1276",
    "role": "rx",
    "path": "module/lora/cores3_lora868_rx_example.py",
    "bytes": 1765,
    "sha256": "b684aa46a6fe79c6dd56ce565ec969bee3d0029ae6f4eebcf17f5e56f2998779"
  },
  "lora868-v12-module-tx": {
    "name": "LoRa868 V1.2 Module",
    "attachment": "lora868-v12-module",
    "board": "m5stack-cores3+lora868-v12",
    "protocol": "lora868",
    "role": "tx",
    "path": "module/lora868_v12/cores3_lora868_v12_tx_example.py",
    "bytes": 2322,
    "sha256": "ec76b968da0b5e51fefdbc2be7b2ca160039e4b245f0dd802b307a40d97d8f48"
  },
  "lora868-v12-module-rx": {
    "name": "LoRa868 V1.2 Module",
    "attachment": "lora868-v12-module",
    "board": "m5stack-cores3+lora868-v12",
    "protocol": "lora868",
    "role": "rx",
    "path": "module/lora868_v12/cores3_lora868_v12_rx_example.py",
    "bytes": 3536,
    "sha256": "d9e576219fae711d7c80d3da7a40013d8e3c1a8282080ad5adff776eedbb6c4f"
  },
  "lora1262-module-tx": {
    "name": "LoRa1262 Module",
    "attachment": "lora1262-module",
    "board": "m5stack-cores3+lora1262",
    "protocol": "lora1262",
    "role": "tx",
    "path": "module/lora1262/cores3_lora1262_tx_example.py",
    "bytes": 1646,
    "sha256": "eddaf7cb10df5dff7f812bb5c7f2902d8bc558d9da8157065552492968cc9034"
  },
  "lora1262-module-rx": {
    "name": "LoRa1262 Module",
    "attachment": "lora1262-module",
    "board": "m5stack-cores3+lora1262",
    "protocol": "lora1262",
    "role": "rx",
    "path": "module/lora1262/cores3_lora1262_rx_example.py",
    "bytes": 2956,
    "sha256": "bbc0f21f67ebc0a94558849f22b60d24a71d0b152052858b04b421e98c2d8ad5"
  },
  "e220-433-unit-tx": {
    "name": "LoRa E220-433 Unit",
    "attachment": "e220-433-unit",
    "board": "m5stack-cores3+e220-433",
    "protocol": "e220-433",
    "role": "tx",
    "path": "unit/lora_e220_433/lora-e220-433-tx.py",
    "bytes": 754,
    "sha256": "320eab6bf7dd98a0637280b1958b0b7b970f0dec6e9b1578a40dbd4bdb450388"
  },
  "e220-433-unit-rx": {
    "name": "LoRa E220-433 Unit",
    "attachment": "e220-433-unit",
    "board": "m5stack-cores3+e220-433",
    "protocol": "e220-433",
    "role": "rx",
    "path": "unit/lora_e220_433/lora-e220-433-rx.py",
    "bytes": 1242,
    "sha256": "52eff20a4c4312f7f85f53d6721ed11373ee14399de2bdddbd57e9f026b3212f"
  }
};

export function moduleRadioExample(id) {
  const row = Object.hasOwn(examples, id) ? examples[id] : null;
  return row && {...row, url: root + row.path};
}

export function moduleRadioAttachment(id) {
  return Object.values(examples).find(row => row.attachment === id) ?? null;
}
