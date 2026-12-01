import { nbiotBoard } from './public-nbiot-examples.js';

const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const examples = {
  "mqtt-unit": {
    "name": "MQTT Unit",
    "attachment": "mqtt-unit",
    "path": "unit/mqtt/mqtt_demo.py",
    "bytes": 990,
    "sha256": "7e059096364a1fb95c972bab9de65545c836e67f58c5ba1888e845d324fabe21"
  },
  "mqttpoe-unit": {
    "name": "MQTTPoE Unit",
    "attachment": "mqttpoe-unit",
    "path": "unit/mqtt_poe/mqttpoe_demo.py",
    "bytes": 1029,
    "sha256": "96ba871c3497c187ca706da47feec49dc6118fb2c8e67ffb529359727fcf7814"
  }
};

export function serialMqttAttachment(attachment) {
  const board = nbiotBoard(attachment);
  if (board) return {board, topic:'testtopic/a', event:'nbiot-mqtt-message'};
  if (Object.hasOwn(examples,attachment)) {
    return {board:`m5stack-cores3+${attachment}`, topic:'SubTopic', event:'mqtt-unit-message'};
  }
  return null;
}

export function mqttUnitExample(id) {
  const row = Object.hasOwn(examples,id) ? examples[id] : null;
  return row && {...row, board:serialMqttAttachment(id).board, url:root + row.path};
}
