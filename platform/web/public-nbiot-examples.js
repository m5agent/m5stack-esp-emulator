const source = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const examples = Object.freeze({
  'sim7020-unit-mqtt': {
    name:'NB-IoT Unit MQTT', path:'unit/nbiot/cores3_unit_nbiot_mqtt_example.py', attachment:'sim7020',
    bytes:1623, sha256:'dc099dba538981e3595843e3ba06fc63aac2df65d3567a0c2b72fbfda6c6965b',
  },
  'sim7020-module-mqtt': {
    name:'NB-IoT Module MQTT', path:'module/nbiot/cores3_module_nbiot_mqtt_example.py', attachment:'sim7020',
    bytes:1715, sha256:'dec736bdef287892f4d7c73b173a8bd766abd9b9937e2558ec18b9accf5dc75a',
  },
  'sim7028-unit-mqtt': {
    name:'NB-IoT2 Unit MQTT', path:'unit/nbiot2/cores3_unit_nbiot2_mqtt_example.py', attachment:'sim7028',
    bytes:1643, sha256:'b3da8d5d14a5a4e4b8a8ffd2ae6b3b190b621d87df2ea0baad8c3028eaaaf61e',
  },
});

export function nbiotBoard(attachment) {
  return ['sim7020','sim7028'].includes(attachment) ? 'm5stack-cores3+' + attachment : null;
}

export function nbiotExample(id) {
  const row = Object.hasOwn(examples,id) ? examples[id] : null;
  return row && {...row,board:nbiotBoard(row.attachment),url:source + row.path};
}
