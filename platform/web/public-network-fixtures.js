export const WLAN_AP_EXAMPLE_ID = 'wlan-ap';
export const TCP_CLIENT_EXAMPLE_ID = 'tcp-client';
export const MODBUS_TCP_CLIENT_EXAMPLE_ID = 'modbus-tcp-client';
export const MODBUS_TCP_SERVER_EXAMPLE_ID = 'modbus-tcp-server';
export const TCP_SERVER_EXAMPLE_ID = 'tcp-server';
export const EASY_TCP_SERVER_EXAMPLE_ID = 'easy-tcp-server';
const EASY_TCP_CLIENT_EXAMPLE_ID = 'easy-tcp-client';
export const LABEL_PLUS_EXAMPLE_ID = 'label-plus';
export const MQTT_BASIC_EXAMPLE_ID = 'mqtt-basic';
export const ARDUINO_RTC_EXAMPLE_ID = 'arduino-rtc';
export const ARDUINO_RTC_FIRMWARE = 'cf450835c9b8d88f815272158040afee79f0d88cf32b1f46add9bd783b8ab00d';
export const ARDUINO_RTC_WIFI = 'ssid=***********,psk=***********,epoch=1764000000';
const officialSource = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const examples = new Map([
  [EASY_TCP_CLIENT_EXAMPLE_ID,{name:'EasySocket TCP Client',url:officialSource+'software/easysocket/tcp_client/cores3_simple_client_example.py',
    bytes:12316,sha256:'84c03bc63992fb368113ce32b94f4e0236f39032f9c07942018c6bdcb80b3ece'}],
  [EASY_TCP_SERVER_EXAMPLE_ID,{name:'EasySocket TCP Server',url:officialSource+'software/easysocket/tcp_server/cores3_simple_server_example.py',
    bytes:6223,sha256:'ea6bf202a796f783c342bf2fb2912fd641db034d4db0eaeaa8d265c01d1aa273'}],
  [MODBUS_TCP_CLIENT_EXAMPLE_ID,{name:'Modbus TCP Client', url:officialSource+'software/modbus/cores3_tcp_client_example.py',
    bytes:6672,sha256:'679b48013916c439d80f7624915748116eb7f47d4b21fcfed9fa48e5cfb2cb14'}],
  [MODBUS_TCP_SERVER_EXAMPLE_ID,{name:'Modbus TCP Server', url:officialSource+'software/modbus/cores3_tcp_server_example.py',
    bytes:10845,sha256:'829a122d7025eac7a71e1f301d188e5da2ba4141d5e5f951e0b9408091f29d32'}],
  [WLAN_AP_EXAMPLE_ID,{name:'WLAN AP',url:officialSource+'system/wlan_ap/wlan_ap_cores3_example.py',
    bytes:1538,sha256:'3222b079c9f8239a284d993ad3bb8ef9a3ca826f7ec7791aaa0b1c2ba40e5853'}],
  [TCP_CLIENT_EXAMPLE_ID,{name:'TCP Client',url:officialSource+'software/tcp/cores3_tcp_client_example.py',
    bytes:2936,sha256:'76b52aec85fd69291178449a1a1b069b877acbfbd3915c772fdba5fa4c2ea379'}],
  [TCP_SERVER_EXAMPLE_ID,{name:'TCP Server',url:officialSource+'software/tcp/cores3_tcp_server_example.py',
    bytes:3141,sha256:'66852604195ea59f24ccc9c5dc33df549a444d9e52dc47e29ad2ba7c98636992'}],
  [LABEL_PLUS_EXAMPLE_ID,{name:'LabelPlus HTTP',url:officialSource+'widgets/labelplus/cores3_labelplus_example.py',
    bytes:1283,sha256:'013a27a4c1ac9a693049c42856c650ee49a6bdabd7e668efef524e6197577fb4'}],
  [MQTT_BASIC_EXAMPLE_ID,{name:'MQTT Client',url:officialSource+'software/mqtt/cores3_mqtt_basic_example.py',
    bytes:4600,sha256:'0242384b10d48a2aa5fcc8a863945f4a4b71c3f90a7be482e12b91bcba91afc2'}],
]);
export function networkFixtureSource(id) { return examples.get(id) || null; }
export function labelPlusEndpoint(source) {
  const addresses = [...source.matchAll(/["']http:\/\/([0-9]+(?:\.[0-9]+){3}):8000\/data["']/g)];
  if (addresses.length !== 1) return null;
  const address = addresses[0][1].split('.').map(Number);
  const [first,second] = address;
  if (address.some(part=>!Number.isInteger(part) || part < 0 || part > 255)
      || !(first===10 || first===172 && second>=16 && second<=31 || first===192 && second===168)) return null;
  return address;
}
export function usesTextTcpPeer(id) {
  return id===TCP_SERVER_EXAMPLE_ID || id===EASY_TCP_SERVER_EXAMPLE_ID;
}
export function usesExampleStation(id) {
  return [TCP_CLIENT_EXAMPLE_ID, TCP_SERVER_EXAMPLE_ID, MQTT_BASIC_EXAMPLE_ID, LABEL_PLUS_EXAMPLE_ID,
    MODBUS_TCP_CLIENT_EXAMPLE_ID, MODBUS_TCP_SERVER_EXAMPLE_ID, EASY_TCP_CLIENT_EXAMPLE_ID, EASY_TCP_SERVER_EXAMPLE_ID].includes(id);
}

export const NETWORK_STATION_PREP = `def _m5_fixture_connect():
    import network, time
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    if not sta.isconnected():
        sta.connect("M5ExampleNet")
    until = time.ticks_add(time.ticks_ms(), 8000)
    while not sta.isconnected():
        if time.ticks_diff(until, time.ticks_ms()) <= 0:
            raise OSError("fixture AP connection timed out")
        time.sleep_ms(100)
    print("M5_FIXTURE_STA", sta.ifconfig()[0])
try:
    _m5_fixture_connect()
finally:
    del _m5_fixture_connect
`;
