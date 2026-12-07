import { assetUrl, siteRoot } from './public-config.js';
import { downloadFirmware } from './public-firmware.js';
import { sha256Bytes } from './sha256.js';
import { cardputerAdvBoardKey } from './cardputer-adv-keymap.js';
import { readTab5Sidecar } from './public-tab5-sidecar.js';
import { getUIFlowWorkbenchFirmware } from './public-uiflow-firmware.js';
import { loadQemuSdExample } from './public-qemu-sd-media.js';
import { loadVerifiedRuntimeAsset } from './public-verified-assets.js';
import { workbenchResources } from './public-workbench-resources.js';
import { DUAL_KMETER_EXAMPLE_ID, DUAL_KMETER_FIRMWARE_SHA256, documentedCoreS3Unit } from './public-qemu-unit-examples.js';
import { capGpsExample } from './public-cap-gps-examples.js';
import { gnssFixtureSentences } from './public-qemu-gnss-example.js';
import { portAUnitExample } from './public-port-a-examples.js';
import { HALL_EFFECT_ID, gpioUnitBoard } from './public-gpio-unit-examples.js';
import { driveModuleExample } from './public-drive-module-examples.js';
import { isUsbModuleInput, usbModuleExample } from './public-usb-module-examples.js';
import { portBUnitExample } from './public-port-b-examples.js';
import { pwmUnitExample } from './public-pwm-unit-examples.js';
import { THERMAL_ID, thermalExample } from './public-thermal-example.js';
import { cores3SensorExample } from './public-cores3-sensor-examples.js';
import { DISPLAY_MODULE_ID, displayUnitExample, hasDisplayUnitFrame } from './public-display-unit-examples.js';
import { ASR_UNIT_ID, ECG_MODULE_ID, uartUnitExample } from './public-uart-unit-examples.js';
import { isWeightSample, serialSensorExample } from './public-serial-sensor-examples.js';
import { dofBoard } from './public-dof-examples.js';
import { moduleRadioAttachment } from './public-module-radio-examples.js';
import { instrumentExample,instrumentSamplesAvailable } from './public-instrument-examples.js';
import { serialMqttAttachment } from './public-mqtt-unit-examples.js';
import { espNowExample } from './public-espnow-example.js';
import { gatewayH2Example } from './public-gateway-h2-examples.js';
import { RUI3_MODULE_ID, RUI3_MODULE_BOARD } from './public-rui3-module-example.js';
import { FINGER_BOARD, FINGER_ID, FINGERPRINT2_BOARD, FINGERPRINT2_ID } from './public-fingerprint2-examples.js';
import { SERVOS8_ID, SERVOS8_BOARD } from './public-8servos-examples.js';
import { MINI_SCALES_ID, MINI_SCALES_BOARD } from './public-mini-scales.js';
import { MODULE_LLM_EXAMPLE_BOARD, MODULE_LLM_EXAMPLE_ID } from './public-module-llm-example.js';
import { AUDIO_MODULE_BOARD, AUDIO_MODULE_ID, PDM_UNIT_BOARD, PDM_UNIT_ID } from './public-audio-module.js';
import { envBoard } from './public-env-examples.js';
import { facesModuleExample } from './public-faces-module.js';
import { WLAN_AP_EXAMPLE_ID, TCP_SERVER_EXAMPLE_ID, MODBUS_TCP_SERVER_EXAMPLE_ID, EASY_TCP_SERVER_EXAMPLE_ID, ARDUINO_RTC_EXAMPLE_ID, ARDUINO_RTC_FIRMWARE,
  ARDUINO_RTC_WIFI, DOCS_NETWORK_MANIFEST, docsWifiNtpFixture, WIFI_NTP_FIXTURE, LABEL_PLUS_EXAMPLE_ID, LAN_MODULE_EXAMPLE_ID, MQTT_SSL_EXAMPLE_ID, labelPlusEndpoint, networkFixtureSource,
  usesExampleStation, usesTextTcpPeer, usesWorkbenchTls } from './public-network-fixtures.js';
import { QRCODE_MODULE_ID, QRCODE_MODULE_BOARD, QRCODE_MODULE_FIRMWARE } from './public-qrcode-module.js';
import { USB_HID_FIRMWARE, usbHidExample } from './public-usb-hid-examples.js';
import { MODBUS_RTU_FIRMWARE, modbusRtuExample } from './public-modbus-rtu.js';
import admittedBoards from './esp32sim-browser-boards.json' with {type:'json'};

export const ESP32SIM_SOURCE_COMMIT = 'e603ab27e56cf1d073d8498ef84672d172f6eea6';
export const ESP32SIM_LEGACY_COMMIT = '3cd3db3b7202e9fc559328c7247c11134c0437f9';
export const ESP32SIM_DUAL_KMETER_BOARD = 'm5stack-cores3+dual-kmeter';
const CAP_RADIO_KIND = Object.freeze({cc1101:'02',lora1262:'01',lora868:'01',sx1276:'03'});
const PAIRED_RADIO_KIND = Object.freeze({...CAP_RADIO_KIND,'e220-433':'03'});
export const ESP32SIM_CAP_RADIO_MAX_BYTES = 266;
export function esp32simCapRadioBoard(protocol) {
  return protocol!=='sx1276' && Object.hasOwn(CAP_RADIO_KIND,protocol) ? `m5stack-cardputer-adv+${protocol}` : null;
}
export function validEsp32simCapRadioFrame(frame, protocol) {
  return Object.hasOwn(PAIRED_RADIO_KIND,protocol) && typeof frame === 'string'
    && frame.startsWith(PAIRED_RADIO_KIND[protocol]) && /^(?:[0-9a-f]{2}){11,266}$/.test(frame);
}

const CURRENT_PROFILES = new Map(admittedBoards.map(profile => [profile.deviceId,profile]));
const serialEncoder = new TextEncoder();
const CHIP_LAYOUT = {
  esp32: {id:0,bootloader:0x1000,rom:'esp32_rev300_rom.elf',sha256:'920b70635440517866aab2230964a570d2cf2b676658d93c52fbac108c1cca31'},
  esp32s3: {id:9,bootloader:0,rom:'esp32s3_rev0_rom.elf',sha256:'c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd'},
  esp32c6: {id:13,bootloader:0,rom:'esp32c6_rev0_rom.elf',sha256:'788e1d38724aeb8fd974fa10c4a7b089c02627d35342ce84b9e0b12b239f3551'},
  esp32c61: {id:20,bootloader:0,rom:'esp32c61_rev100_rom.elf',sha256:'c4ee94d3a8e335da4ef5f30a8a1ebb9691e639f1c773f484e9ba721aa1557c2e'},
  esp32p4: {id:18,bootloader:0x2000,rom:'esp32p4_rev0_rom.elf',sha256:'948f2c7d108d04a9c3a982f9c1c498fb17f2c4a68abc51f87782592034d7ce44'},
  'esp32p4-rev3': {id:18,bootloader:0x2000,rom:'esp32p4_rev300_rom.elf',sha256:'90e723f71fe4701adee7e40bfab6971d8ecf5e356f4d5a81e77743248abc3a97'},
};
const CORES3_POWER_KEY_SHORT_MS = 200;
const CORES3_POWER_KEY_MAX_MS = 3000;
const ADV_REFERENCE_LIMIT = 'ADV 的 UIFlow2 v2.5.3 支持离线首页。浏览器运行尚未开放联网与云端绑定。';
const PROFILES = {
  cores3: {deviceId:'cores3',board:'m5stack-cores3',chip:'esp32s3',flashMb:16,psramMb:8,jit:true,
    display:{width:320,height:240}, inputs:{touch:true,powerKey:true,microphone:true,camera:true}, execution:'browser-wasm',
    referenceSha256:'1324f12d3ddd5392f47a9eff537f9ce0b01a8e6e36d829b6bd22cdf82d2c1264',
    probeDownloadSha256:'a3b1a46231ade128d44c0f1394febcadcb236d86d68ab67008fc19ab4be48c27',
    probeReference:{
      name:'CoreS3 · 触屏示例',
      url:'https://media.githubusercontent.com/media/m5agent/m5stack-firmware-archive/829cfe6bc14cbdff40b1f4980a5e1ea4f130f66c/devices/cores3/arduino-docs/touch/touch.ino.merged.bin',
      limit:'点按屏幕，观察来宾绘制的触点。',
    },
    limitations:['浏览器内运行，支持屏幕、触摸与电源键；外接 Unit 和联网功能未启用。']},
  'cardputer-adv': {deviceId:'cardputer-adv',board:'m5stack-cardputer-adv',chip:'esp32s3',flashMb:8,psramMb:0,jit:true,
    display:{width:240,height:135}, inputs:{touch:false}, execution:'browser-wasm',
    referenceUrl:'https://m5burner-cdn.m5stack.com/community/1/1897200000000000936/2113079532912463874/bin/2113079532912463875.bin',
    referenceLimit:ADV_REFERENCE_LIMIT,
    referenceSha256:'38b308769e35fe3393bde711e67d27403c32166cf62c10951c19d684fdb38631',
    probeSha256:'9ca3d53adf8bc81013a1062461961c27ae0450c1ee5e5b1ece6c21753818623b',
    limitations:['点击模型后使用电脑键盘，方向键通过 Fn 层映射；F12 对应 G0。']},
  cardputer: {deviceId:'cardputer',board:'m5stack-cardputer',chip:'esp32s3',flashMb:8,psramMb:0,jit:true,
    display:{width:240,height:135}, inputs:{touch:false}, execution:'browser-wasm',
    referenceVersion:'v2.5.4', referenceSha256:'d9e1287eccb641863e7b1cc7cf057733592403d65aeec2d4b1fa4cb3e8b1b309',
    probeSha256:'2a086148973b22f6c7f289536c977e1e7968e17f7f02717c552088269ed3ac55',
    limitations:['支持 GPIO0 和物理键盘矩阵。']},

  papers3: {deviceId:'papers3',board:'papers3',chip:'esp32s3',flashMb:16,psramMb:8,jit:true,legacy:true,
    display:{width:540,height:960}, execution:'browser-wasm',
    limitations:['黑白电子纸与单点触摸子集；灰阶光学、RTC、TF、音频、电源键及网络未验证。']},
  stopwatch: {deviceId:'stopwatch',board:'stopwatch',chip:'esp32s3',flashMb:16,psramMb:8,jit:false,legacy:true,
    display:{width:468,height:466}, execution:'browser-wasm',
    limitations:['使用解释器避开官方 V0.5 IMU 页面的已知 JIT 卡住；速度可能低于实时。','RTC、音频、实体电源与全部固件兼容性未验证。']},
};

export function getBrowserProfile(deviceId, availableProfiles) {
  const id = String(deviceId || '').toLowerCase();
  const canonical = ['papers3','m5papers3','paper-s3','m5stack-c139'].includes(id) ? 'papers3' : id;
  const current = CURRENT_PROFILES.get(canonical);
  if (current && (!availableProfiles || availableProfiles.includes(current.board))) return structuredClone(current);
  const previous = Object.hasOwn(PROFILES, canonical) && PROFILES[canonical];
  return previous && (!availableProfiles || availableProfiles.includes(previous.board)) ? structuredClone(previous) : null;
}

export function getBrowserReference(device, profile = getBrowserProfile(device?.id), published) {
  const firmware = device?.uiflow2?.firmware;
  if (!profile?.referenceSha256) return null;
  const version = profile.referenceVersion || 'v2.5.3';
  const url = profile.referenceUrl || (firmware?.version === version ? firmware.download_url : null)
    || (published?.sha256 === profile.referenceSha256 ? published.url : null);
  return url ? {url, name:profile.referenceName || `UIFlow2 ${version}`, sha256:profile.referenceSha256, limit:profile.referenceLimit} : null;
}

export class BrowserRuntimeError extends Error {
  constructor(code, message) { super(message); this.name = 'BrowserRuntimeError'; this.code = code; }
}

function requireValue(condition, code, message) {
  if (!condition) throw new BrowserRuntimeError(code, message);
}

export function resolveBrowserFirmwareProfile(firmware, profile) {
  if (profile.flashSizes) {
    const bytes = firmware instanceof ArrayBuffer ? new Uint8Array(firmware) : firmware;
    const flashMb = 2 ** (bytes?.[CHIP_LAYOUT[profile.chip].bootloader + 3] >> 4);
    requireValue(profile.flashSizes.includes(flashMb), 'flash_size_mismatch', '引导程序声明的 Flash 容量与板型不匹配。');
    profile = {...profile, flashMb};
  }
  validateBrowserFirmware(firmware, profile);
  return profile;
}

export function validateBrowserFirmware(firmware, profile) {
  const bytes = firmware instanceof ArrayBuffer ? new Uint8Array(firmware) : firmware;
  requireValue(bytes instanceof Uint8Array, 'invalid_firmware', '固件必须是二进制数据。');
  const flashBytes = profile.flashMb * 1024 * 1024;
  const factoryCoreP4x = profile.deviceId === 'corep4x' && bytes[0x9000] === 0xaa
    && sha256Bytes(bytes) === profile.factoryFirmwareSha256;
  const table = factoryCoreP4x ? 0x9000 : 0x8000;
  requireValue(Object.hasOwn(CHIP_LAYOUT,profile.chip), 'firmware_chip_mismatch', '所选芯片尚未配置浏览器 Flash 布局。');
  const layout = CHIP_LAYOUT[profile.chip];
  const bootloader = layout.bootloader;
  requireValue(bytes.length <= flashBytes, 'flash_overflow', '固件超过该设备的 Flash 容量。');
  requireValue(bytes.length > table + 32 && bytes[bootloader] === 0xe9 && bytes[table] === 0xaa && bytes[table + 1] === 0x50,
    'merged_firmware_required', `浏览器运行需要完整合并固件，引导程序须位于 0x${bootloader.toString(16)}，分区表须位于 0x${table.toString(16)}。`);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const image = (at, end) => {
    requireValue(at + 24 <= end && bytes[at] === 0xe9 && bytes[at + 1] > 0 && bytes[at + 1] <= 16, 'truncated_firmware', '固件镜像头无效或不完整。');
    requireValue(view.getUint16(at + 12, true) === layout.id, 'firmware_chip_mismatch', '固件芯片与所选设备不匹配。');
    let offset = at + 24;
    for (let i = 0; i < bytes[at + 1]; i++) {
      requireValue(offset + 8 <= end, 'truncated_firmware', '固件段头不完整。');
      offset += 8 + view.getUint32(offset + 4, true);
      requireValue(offset <= end, 'truncated_firmware', '固件数据段不完整。');
    }
  };
  image(bootloader, table);
  const flashSizeCode = bytes[bootloader + 3] >> 4;
  // Some pinned Tab5 stock images declare 32 MiB; real Tab5 has 16 MiB and
  // this image's partitions fit the native capacity.
  const stockTab5 = profile.deviceId === 'tab5' && flashSizeCode === 4
    && profile.stockFirmwareSha256?.includes(sha256Bytes(bytes));
  requireValue(flashSizeCode <= 7 && (stockTab5 || 2 ** flashSizeCode <= profile.flashMb), 'flash_size_mismatch', '引导程序声明的 Flash 容量超过板型容量。');
  const partitions = [];
  let apps = 0;
  for (let at = table; at + 32 <= Math.min(bytes.length, table + 0x1000); at += 32) {
    const magic = view.getUint16(at, true);
    if (magic === 0xffff || magic === 0xebeb) break;
    requireValue(magic === 0x50aa, 'invalid_partition', '固件分区表无效。');
    const offset = view.getUint32(at + 4, true), size = view.getUint32(at + 8, true);
    requireValue(size > 0 && offset >= table + 0x1000 && offset + size <= flashBytes, 'invalid_partition', '固件分区超出所选设备的 Flash 范围。');
    requireValue(!partitions.some(part => offset < part.end && offset + size > part.start), 'invalid_partition', '固件分区重叠。');
    partitions.push({start:offset,end:offset+size});
    if (bytes[at + 2] === 0 && offset < bytes.length && bytes[offset] === 0xe9) { image(offset, Math.min(bytes.length, offset + size)); apps++; }
  }
  requireValue(apps > 0, 'missing_app', '合并固件中没有完整的应用分区。');
  return true;
}

export function decodeBrowserFrame(buffer, sequence) {
  const bytes = new Uint8Array(buffer);
  requireValue(bytes.length >= 5 && bytes[0] === 1, 'invalid_frame', '运行时返回了无效显示帧。');
  const width = bytes[1] | bytes[2] << 8, height = bytes[3] | bytes[4] << 8;
  requireValue(width > 0 && height > 0 && width * height <= 2048 * 2048 && bytes.length === 5 + width * height * 2,
    'invalid_frame', '运行时显示帧尺寸或长度无效。');
  // Native board-controller output, RGB565 little endian; no guest framebuffer
  // scanning, screenshot substitute, or host-side application rendering.
  return {width, height, pixels:bytes.slice(5), sequence, format:'rgb565le', source:'emulator'};
}

export const CHAIN_INPUT_FIELDS = {
  encoder: {count: [-32768, 32767], delta: [-32768, 32767], button: [0, 1]},
  joystick: {x: [0, 65535], y: [0, 65535], button: [0, 1]},
  key: {button: [0, 1]},
  angle: {value: [0, 4095]},
  tof: {mm: [0, 65535]},
};
export class PublicBrowserRuntime {
  constructor({onSerial = () => {}, onFrame = () => {}, onCamera = () => {}, onLeds = () => {}, onServo = () => {}, onState = () => {}, onError = () => {}, availableProfiles,
    root = siteRoot(), fetchImpl = globalThis.fetch, workbenchProfiles, sdExamples = [],
    workerFactory = url => new Worker(url, {type:'module'}), requestTimeout = 30000, downloadImpl = downloadFirmware} = {}) {
    Object.assign(this, {onSerial,onFrame,onCamera,onLeds,onServo,onState,onError,availableProfiles,workbenchProfiles,sdExamples,root:new URL(root),fetchImpl,workerFactory,requestTimeout,downloadImpl});
    this.fetchImpl = (...args) => fetchImpl(...args);
    this.status = 'stopped'; this.worker = null; this.pending = new Map(); this.powerKeyHold = null;
    this.generation = 0; this.sequence = 0; this.inputSequence = 0; this.profile = null;
    this.stats = {};
    this.consoleEpoch = 0; this.uartOwner = null; this.uartListeners = new Set();
  }

  observe() { return {status:this.status,deviceId:this.profile?.deviceId || null,sequence:this.sequence,execution:'browser-wasm',runtime:this.receipt || null,display:this.display,stats:{...this.stats},persistentStorage:false,
    sessionId:this.sessionId,consoleEpoch:this.consoleEpoch,boot:{assetsReady:!!this.receipt,guestStarted:!!this.guestStarted,
      firstFrameSequence:this.lastFrame?.sequence ?? null,applicationReady:this.replReadyMarker ? (this.readyMarkerObserved ? 'confirmed' : 'waiting') : 'unknown'}}; }
  state(status) { this.status = status; this.onState(this.observe()); }
  rejectPending(error) { for (const item of this.pending.values()) { clearTimeout(item.timer); item.reject(error); } this.pending.clear(); }
  fail(error) {
    if (this.status === 'error' && this.worker === null) return;
    this.worker?.terminate(); this.worker = null;
    this.audioPlayer?.close(); this.audioPlayer = null; this.rejectPending(error); this.state('error'); this.onError(error);
  }

  ask(key, message, transfer = []) {
    requireValue(this.worker, 'not_running', '浏览器运行时尚未启动。');
    requireValue(!this.pending.has(key), 'runtime_busy', '上一条运行时命令尚未完成。');
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.pending.delete(key); reject(new BrowserRuntimeError('runtime_timeout', '浏览器运行时响应超时。')); }, this.requestTimeout);
      this.pending.set(key, {resolve,reject,timer});
      try { this.worker.postMessage(message, transfer); }
      catch (error) { clearTimeout(timer); this.pending.delete(key); reject(error); }
    });
  }

  receive(message) {
    try {
      if (message.text !== undefined) {
        let data;
        try { data = JSON.parse(message.text); } catch { this.onSerial(String(message.text)); }
        if (data?.t === 'serial') this.receiveSerial(data);
        else if (data?.t === 'emu') this.onSerial(`[emulator] ${data.msg}\n`);
        else if (['mic-input','module-llm','ir-envelope','dual-kmeter-temperature','ultrasonic-distance','cap-radio-state','cap-radio-frame','cap-gps','qrcode-module-result','faces-input','env-sample','mini-scales-adc','finger-input','fingerprint2-input','hall-magnet','rui3-payload','espnow-peer','gateway-h2-join','drive-module-sample','nbiot-mqtt-message','mqtt-unit-message','instrument-sample','rs232-line','dof-sample','cores3-sensor-sample','usb-module-input','port-b-key','port-b-adc','weight-unit-sample','thermal-scene','uart-example-sample','unit-example-value','rtu-peer','cardkb-key','usb-hid-host','review-server-send','review-http-data','review-tls-ready','display-module-frame'].includes(data?.t)) {
          const pending = this.pending.get(data.t);
          if (pending) {
            this.pending.delete(data.t);
            clearTimeout(pending.timer);
            pending.resolve(data);
          }
        }
        else if (data?.t === 'ring' && this.profile.ledTargets) {
          const targets = this.profile.ledTargets;
          requireValue(Array.isArray(data.leds) && data.leds.length === targets.length
            && data.leds.every(rgb => Array.isArray(rgb) && rgb.length === 3
              && rgb.every(value => Number.isInteger(value) && value >= 0 && value <= 255)),
            'invalid_led', '运行时返回了无效的 RGB LED 状态。');
          targets.forEach((target,index) => {
            if (!target) return;
            const [red,green,blue] = data.leds[index];
            const color = (red << 16) | (green << 8) | blue;
            this.onLeds({type:'led',target,color,brightness:1,on:color !== 0});
          });
        }
        else if (data?.t === 'servo' && this.profile.deviceId === 'stackchan') {
          const {yaw,pitch,packets} = data;
          requireValue(Number.isFinite(yaw) && Number.isFinite(pitch)
            && Number.isSafeInteger(packets) && packets > 0, 'invalid_servo', '运行时返回了无效的舵机状态。');
          if (this.servo?.yaw !== yaw || this.servo?.pitch !== pitch || this.servo?.packets !== packets) {
            this.servo = {yaw,pitch,packets};
            this.onServo(this.servo);
          }
        }
        else if (data?.t === 'unit-example-state' && data.unit === this.profile.unitExample) {
          const value = data.value;
          const count = n => Number.isSafeInteger(n) && n >= 0;
          const sensor = serialSensorExample(data.unit);
          if (data.unit === 'weight-unit' && isWeightSample(value?.['raw-setpoint'])
            && (value['last-transferred'] === null || isWeightSample(value['last-transferred'])) && count(value.conversions)) {
            this.lastUnitExampleState = {kind:data.unit,...value};
          }
          if (data.unit === 'uhf-rfid-unit' && value && typeof value.selected === 'boolean'
            && [value.inventories,value.reads,value.writes].every(count)
            && [null,0,1].includes(value['select-bank'])
            && (value['last-error'] === null || count(value['last-error']) && value['last-error'] <= 255)
            && Array.isArray(value.reserved) && value.reserved.length === 8
            && value.reserved.every(byte=>count(byte)&&byte<=255)) {
            this.lastUnitExampleState = {kind:data.unit,...value};
          }
          if (sensor?.uart && value?.uart === sensor.uart && typeof value.configured === 'boolean'
            && [value.directed,value.broadcasts].every(count)
            && [value['last-directed'],value['last-broadcast']].every(bytes=>Array.isArray(bytes)
              && bytes.length<=92 && bytes.every(byte=>count(byte)&&byte<=255))) {
            this.lastUnitExampleState = {kind:data.unit,...value};
          }
          if (data.unit === 'relay' && typeof value?.['output-level'] === 'boolean' && count(value['output-transitions'])) {
            this.lastUnitExampleState = {kind:data.unit,level:value['output-level'],transitions:value['output-transitions']};
          } else if (data.unit === 'ultrasonic-i2c' && Number.isInteger(value?.['distance-mm'])
            && value['distance-mm'] >= 20 && value['distance-mm'] <= 4500
            && [value.transactions,value['read-bytes'],value['written-bytes']].every(count)) {
            this.lastUnitExampleState = {kind:data.unit,distanceMm:value['distance-mm'],transactions:value.transactions,
              bytesRead:value['read-bytes'],bytesWritten:value['written-bytes']};
          } else if (data.unit === SERVOS8_ID) {
            const bytes = (values, length) => Array.isArray(values) && values.length === length
              && values.every(n => Number.isInteger(n) && n >= 0 && n <= 255);
            if (bytes(value?.angle, 8) && Array.isArray(value.rgb) && value.rgb.length === 8
              && value.rgb.every(color => bytes(color, 3))) {
              this.lastUnitExampleState = {kind:data.unit, angle:value.angle, rgb:value.rgb};
            }
          }
          const readDriveState = driveModuleExample(data.unit);
          if (readDriveState && count(value?.['read-bytes']) && count(value['written-bytes'])) {
            const valid = data.unit === 'dc-motor-module'
              ? Number.isInteger(value['motor-1-command']) && Number.isSafeInteger(value['encoder-1-count'])
              : typeof value.enabled === 'boolean' && count(value['pwm-duty-percent']) && count(value['tach-rpm']);
            if (valid) this.lastUnitExampleState = {kind:data.unit,...value};
          }
          if (usbModuleExample(data.unit)
            && typeof value?.connected === 'boolean' && typeof value.configured === 'boolean'
            && [value['gpio-in'],value['gpio-out']].every(n => count(n) && n <= 255)
            && [value['spi-bytes'],value['usb-transfers'],value['hid-reports']].every(count)) {
            this.lastUnitExampleState = {kind:data.unit, ...value};
          }
          const portB = portBUnitExample(data.unit);
          if (portB) {
            const leds = size => Array.isArray(value?.leds) && value.leds.length === size
              && value.leds.every(rgb => Array.isArray(rgb) && rgb.length === 3 && rgb.every(n => count(n) && n <= 255));
            const output = typeof value?.['output-high'] === 'boolean';
            const adc = count(value?.['adc-raw']) && value['adc-raw'] <= 4095 && count(value['adc-conversions']);
            const valid = portB.rmt
              ? value?.gpio === 9 && count(value.frames) && Array.isArray(value.payload)
                && value.payload.length <= 64 && value.payload.every(n => count(n) && n <= 255)
              : data.unit === 'key-unit'
              ? typeof value?.pressed === 'boolean' && count(value['led-frames']) && leds(1)
              : portB.adc
                ? adc && (portB.output ? output : leds(14))
                : output && count(value.flashes) && (value['last-high-us'] === null || count(value['last-high-us']));
            if (valid) this.lastUnitExampleState = {kind:data.unit,...value};
          }
          const pwm = pwmUnitExample(data.unit);
          if (pwm && value?.pin === pwm.pin) {
            const fields = ['frequency-hz','high-time-us','last-frequency-hz','last-high-time-us','last-burst-ms'];
            if (fields.every(key => value[key] === null || Number.isFinite(value[key]) && value[key] >= 0)) {
              this.lastUnitExampleState = {kind:data.unit,...Object.fromEntries(fields.map(key => [key,value[key]]))};
            }
          }
          if (data.unit === THERMAL_ID && ['left','right'].includes(value?.scene)
            && ['subpages','eeprom-words-read','ram-words-read'].every(key => count(value[key]))) {
            this.lastUnitExampleState = {kind:data.unit,...value};
          }
          if (serialMqttAttachment(data.unit) && typeof value?.['mqtt-listening'] === 'boolean') {
            this.lastUnitExampleState = {kind:data.unit,listening:value['mqtt-listening']};
          }
          if (gatewayH2Example(data.unit) && ['ready','joined','bound','light-on'].every(key => typeof value?.[key] === 'boolean')) {
            this.lastUnitExampleState={kind:data.unit,ready:value.ready,joined:value.joined,bound:value.bound,light:value['light-on']};
          }
          if (data.unit === RUI3_MODULE_ID && typeof value?.listening === 'boolean') {
            this.lastUnitExampleState = {kind:data.unit, listening:value.listening};
          }
          const displayUnit = displayUnitExample(data.unit);
          if (data.unit===DISPLAY_MODULE_ID && value?.width===displayUnit.width && value.height===displayUnit.height
            && ['id-reads','i2c-read-bytes','i2c-write-bytes','timing-commands','draw-commands'].every(key=>count(value[key]))) {
            this.lastUnitExampleState = {kind:data.unit,...value};
          }
          if (displayUnit && hasDisplayUnitFrame(displayUnit, value)
            && count(value.commands) && count(value['data-bytes'])) {
            this.lastUnitExampleState = {kind:data.unit, ...value};
          }
          if (uartUnitExample(data.unit) && value && count(value['tx-bytes']) && count(value['rx-bytes'])
            && typeof value['tx-tail-hex'] === 'string' && /^(?:[a-f0-9]{2}){0,64}$/.test(value['tx-tail-hex'])) {
            this.lastUnitExampleState = {kind:data.unit, ...value};
          }
          this.onState(this.observe());
        }
        else if (data?.t === 'stat') {
          this.stats = {...this.stats,...data};
          const rotation = data.display_rotation;
          const portrait = this.profile.deviceId === 'cardputer-adv' && (rotation === -90 || rotation === 90);
          this.display = {orientation:portrait ? 'portrait' : 'landscape',deviceRotationDeg:portrait ? rotation : 0};
          this.onState(this.observe());
          if (this.status === 'running' && (['relay','ultrasonic-i2c',SERVOS8_ID,RUI3_MODULE_ID,THERMAL_ID,LAN_MODULE_EXAMPLE_ID].includes(this.profile.unitExample)
              || gatewayH2Example(this.profile.unitExample) || usbModuleExample(this.profile.unitExample) || displayUnitExample(this.profile.unitExample)
              || uartUnitExample(this.profile.unitExample) || driveModuleExample(this.profile.unitExample)
              || serialMqttAttachment(this.profile.unitExample)
              || pwmUnitExample(this.profile.unitExample) || portBUnitExample(this.profile.unitExample)
              || serialSensorExample(this.profile.unitExample))) {
            const now = performance.now();
            if (now >= this.nextUnitObservationAt) {
              this.nextUnitObservationAt = now + 250;
              this.worker?.postMessage({op:'text',data:JSON.stringify({t:'unit-example-state',unit:this.profile.unitExample})});
            }
          }
        }
      }
      if (message.log !== undefined) this.onSerial(`[emulator] ${message.log}\n`);
      if (message.bin !== undefined) {
        try {
          const bytes = new Uint8Array(message.bin);
          if (bytes[0] === 1 && this.profile.display) {
            const frame = decodeBrowserFrame(message.bin, ++this.sequence);
            requireValue(frame.width === this.profile.display?.width && frame.height === this.profile.display?.height, 'frame_profile_mismatch', '显示帧与所选浏览器板型不匹配。');
            this.lastFrame = frame;
            this.onFrame(frame);
            if (this.sequence === 1) this.onState(this.observe());
          } else if (bytes[0] === 2) {
            this.audioPlayer?.push(message.bin);
          } else if (bytes[0] === 4 && (this.profile.camera || this.profile.inputs?.camera)) {
            const width = bytes[1] | bytes[2] << 8, height = bytes[3] | bytes[4] << 8;
            requireValue(width === 320 && height === 240 && bytes.length === 5 + width * height * 3,
              'invalid_camera_frame', '运行时返回了无效的相机预览。');
            this.onCamera({width,height,rgb:bytes.subarray(5)});
          }
        }
        finally { if (message.ack) this.worker?.postMessage({op:'frame-ack'}); }
      }
      if (message.pace) { this.stats = {...this.stats,...message.pace}; this.onState(this.observe()); }
      const key = message.ready !== undefined ? 'ready' : message.created !== undefined ? 'created'
        : message.loaded !== undefined ? `load:${message.loaded}` : message.started !== undefined ? 'started'
        : message.resumed !== undefined ? 'resumed' : message.stopped !== undefined ? 'stopped'
        : message.inputQueued !== undefined ? `input:${message.inputQueued}` : null;
      if (key && this.pending.has(key)) {
        const item = this.pending.get(key); this.pending.delete(key); clearTimeout(item.timer); item.resolve(message);
      }
      if (message.stopped && message.stopped !== 0) throw new BrowserRuntimeError('guest_stopped', `客体执行停止（${message.stopped}），请查看串口输出。`);
    } catch (error) { this.fail(error); }
  }

  receiveSerial({src, data, hex}) {
    if (typeof data !== 'string') return;
    this.onSerial(data);
    if (!this.replReadyMarker || src !== this.uartChannel) return;
    // The runtime sends hex when a drain contains a partial UTF-8 sequence or
    // arbitrary protocol bytes. TextEncoder alone would corrupt those bytes.
    const bytes = typeof hex === 'string' && /^(?:[0-9a-f]{2})+$/i.test(hex)
      ? Uint8Array.from(hex.match(/../g), byte => parseInt(byte, 16)) : serialEncoder.encode(data);
    for (const listener of this.uartListeners) listener(bytes);
    if (this.readyMarkerObserved) return;
    const marker = this.replReadyMarker, tail = this.readySerialTail + data;
    this.readyMarkerObserved = tail.includes(marker);
    this.readySerialTail = tail.slice(1 - marker.length);
    if (this.status === 'booting' && this.readyMarkerObserved) this.state('running');
  }

  subscribeUart(listener) {
    this.uartListeners.add(listener);
    return () => this.uartListeners.delete(listener);
  }

  editorResources(source) { return workbenchResources(this.receipt, source); }

  acquireUart() {
    requireValue(this.replReadyMarker && this.status === 'running', 'uart_unavailable', '请先启动并等待本地 MicroPython 编程环境。');
    requireValue(!this.uartOwner, 'uart_busy', '串口正由另一项操作使用，请等待其完成。');
    const owner = Object.freeze({generation:this.generation, sessionId:this.sessionId, consoleEpoch:this.consoleEpoch});
    this.uartOwner = owner;
    return owner;
  }

  releaseUart(owner) { if (this.uartOwner === owner) this.uartOwner = null; }

  requireUartOwner(owner) {
    if (!owner || this.uartOwner !== owner || owner.generation !== this.generation || owner.consoleEpoch !== this.consoleEpoch)
      throw new DOMException('串口所属设备或程序已改变。', 'AbortError');
  }

  async writeUart(bytes, owner) {
    this.requireUartOwner(owner);
    requireValue(this.status === 'running', 'not_running', '请先启动或继续浏览器固件。');
    requireValue(bytes instanceof Uint8Array && bytes.length > 0 && bytes.length <= 1024, 'invalid_input', '串口输入应为 1–1024 字节。');
    const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
    const result = await this.queueInput({t:'bytes',src:this.uartChannel,hex});
    this.requireUartOwner(owner);
    return result;
  }

  async applyGnssFix(fix) {
    requireValue(this.status === 'running' && capGpsExample(this.profile.unitExample),
      'unsupported_control', '当前会话未挂接 CAP 定位附件。');
    const sentence = gnssFixtureSentences(fix).at(-1);
    const reply = await this.ask('cap-gps',{op:'text',data:JSON.stringify({t:'cap-gps',sentence:sentence.trimEnd()})});
    requireValue(reply.ok === true, 'cap_gps_rejected', '定位附件未接收输入，请稍后重试。');
    return {bytesQueued:sentence.length};
  }

  async readCapRadioPeerState() {
    requireValue(this.status === 'running' && this.profile.capRadioProtocol,
      'unsupported_control', '无线附件未在当前运行中启用。');
    const {value} = await this.ask('cap-radio-state',{op:'text',data:'{"t":"cap-radio-state"}'});
    requireValue(value && Number.isSafeInteger(value.epoch) && value.epoch >= 0
      && Number.isSafeInteger(value.sequence) && value.sequence >= 0 && typeof value.armed === 'boolean'
      && (value.frameHex === '' || validEsp32simCapRadioFrame(value.frameHex,this.profile.capRadioProtocol)),
      'invalid_cap_radio_state', '无线附件返回了无效状态。');
    return value;
  }

  async start({device, firmware, signal, audio, sidecarArchive, unitExample, capExample, sx1262Example, networkFixture, peerImage, docsNetworkKind} = {}) {
    this.stop();
    this.fixtureCertificate = null;
    const generation = this.generation;
    const admitted = getBrowserProfile(typeof device === 'string' ? device : device?.id, this.availableProfiles);
    requireValue(admitted, 'browser_board_unsupported', '该设备尚未接入浏览器内核，请连接 Device Service。');
    const profile = resolveBrowserFirmwareProfile(firmware, admitted);
    this.profile = profile; this.sequence = 0; this.receipt = null; this.stats = {};
    this.sessionId = crypto.randomUUID(); this.workbench = null; this.replReadyMarker = null; this.readySerialTail = '';
    this.readyMarkerObserved = false; this.guestStarted = false;
    this.display = null; this.lastFrame = null; this.servo = null;
    this.lastUnitExampleState = null; this.nextUnitObservationAt = 0;
    this.advKeys = new Map(); this.advFnKeys = new Set();
    this.saved = {device:profile.deviceId,firmware:firmware.slice(0),sidecarArchive,unitExample,capExample,sx1262Example,networkFixture,peerImage,docsNetworkKind};
    this.controller = new AbortController();
    const cancel = () => this.stop();
    signal?.addEventListener('abort', cancel, {once:true});
    this.signalCleanup = () => signal?.removeEventListener('abort', cancel);
    const active = () => {
      if (signal?.aborted || generation !== this.generation) throw new DOMException('浏览器启动已取消。', 'AbortError');
    };
    this.state('loading');
    try {
      active();
      this.audioPlayer = audio?.player;
      const tab5 = profile.deviceId === 'tab5';
      const input = new Uint8Array(firmware);
      const firmwareInputSha256 = sha256Bytes(input);
      const arduinoRtc = profile.deviceId === 'cores3' && firmwareInputSha256 === ARDUINO_RTC_FIRMWARE;
      if(networkFixture!==undefined){
        requireValue(networkFixtureSource(networkFixture) && profile.deviceId==='cores3'
          && firmwareInputSha256===QRCODE_MODULE_FIRMWARE && unitExample===undefined
          && capExample===undefined && sx1262Example===undefined, 'browser_fixture_mismatch',
          '联网例程需使用匹配的 CoreS3 编程固件。');
      }
      let docsWifi;
      if (docsNetworkKind !== undefined) {
        requireValue(networkFixture === undefined && unitExample === undefined && capExample === undefined
          && sx1262Example === undefined, 'browser_fixture_mismatch', '文档模拟网络不能与其他例程附件同时启用。');
        const response = await this.fetchImpl(assetUrl(DOCS_NETWORK_MANIFEST, this.root),
          {signal:this.controller.signal,credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'});
        active();
        requireValue(response.ok, 'browser_fixture_mismatch', '此导出没有文档模拟网络清单。');
        docsWifi = docsWifiNtpFixture(await response.json(), docsNetworkKind, profile, firmwareInputSha256);
        active();
        requireValue(docsWifi, 'browser_fixture_mismatch', '此设备和固件未获准使用请求的文档模拟网络。');
      }
      const documentedUnit = profile.deviceId === 'cores3' && documentedCoreS3Unit(firmwareInputSha256);
      if (documentedUnit && this.availableProfiles?.includes(`m5stack-cores3+${documentedUnit}`)) {
        profile.board = `m5stack-cores3+${documentedUnit}`;
        profile.unitExample = documentedUnit;
      }
      if (networkFixture === LAN_MODULE_EXAMPLE_ID) {
        const board = 'm5stack-cores3+lan-module';
        requireValue(this.availableProfiles?.includes(board), 'browser_fixture_mismatch', '浏览器内核缺少 LAN Module。');
        Object.assign(profile, {board,unitExample:LAN_MODULE_EXAMPLE_ID});
      }
      const gps = capGpsExample(unitExample);
      const gpioUnit = gpioUnitBoard(unitExample);
      const dof = dofBoard(unitExample);
      const cores3Sensor = cores3SensorExample(unitExample);
      const thermal = thermalExample(unitExample);
      const usbModule = usbModuleExample(unitExample);
      const pwmUnit = pwmUnitExample(unitExample);
      const serialSensor = serialSensorExample(unitExample);
      const portBUnit = portBUnitExample(unitExample);
      const displayUnit = displayUnitExample(unitExample);
      const uartUnit = uartUnitExample(unitExample);
      const driveModule = driveModuleExample(unitExample);
      const moduleRadio = moduleRadioAttachment(unitExample);
      const portAUnit = portAUnitExample(unitExample);
      const usb = usbHidExample(unitExample);
      const rtu = modbusRtuExample(unitExample);
      const env = envBoard(unitExample);
      const faces = facesModuleExample(unitExample);
      if (gps) {
        requireValue(profile.deviceId === gps.deviceId && this.availableProfiles?.includes(gps.board)
          && firmwareInputSha256 === gps.firmware,
          'browser_attachment_mismatch', 'CAP 定位需使用匹配的 Cardputer-ADV 编程固件和浏览器内核。');
        Object.assign(profile,{board:gps.board,unitExample,gnssExample:unitExample});
      } else if (cores3Sensor) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(cores3Sensor.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '板载传感器例程需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:cores3Sensor.board,unitExample});
      } else if (dof) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(dof)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'DoF 或 BMM350 Unit 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:dof,unitExample});
      } else if (displayUnit) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(displayUnit.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此屏幕 Unit 需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:displayUnit.board,unitExample});
      } else if (driveModule) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(driveModule.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此 M-Bus 模块需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:driveModule.board,unitExample});
      } else if (serialSensor) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(serialSensor.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此附件需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:serialSensor.board,unitExample});
      } else if (usbModule) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(usbModule.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'USB Module 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:usbModule.board,unitExample});
      } else if (uartUnit) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(uartUnit.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此 UART Unit 需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:uartUnit.board,unitExample});
      } else if (portBUnit) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(portBUnit.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'Port B Unit 需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:portBUnit.board,unitExample});
      } else if (pwmUnit) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(pwmUnit.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此 PWM Unit 需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:pwmUnit.board,unitExample});
      } else if (moduleRadio) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(moduleRadio.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '无线模块需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:moduleRadio.board,unitExample,capRadioProtocol:moduleRadio.protocol});
      } else if (thermal) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(thermal.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'Thermal Unit 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board:thermal.board,unitExample});
      } else if (portAUnit) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(portAUnit.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此 Port A 附件需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile, {board:portAUnit.board,unitExample});
      } else if (gpioUnit) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(gpioUnit)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'GPIO Unit 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = gpioUnit;
        profile.unitExample = unitExample;
      } else if (usb) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(usb.board)
          && firmwareInputSha256 === USB_HID_FIRMWARE,
          'browser_attachment_mismatch', 'USB HID 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = usb.board;
        profile.unitExample = unitExample;
      } else if (rtu) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(rtu.board)
          && firmwareInputSha256 === MODBUS_RTU_FIRMWARE,
          'browser_attachment_mismatch', 'Modbus RTU 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = rtu.board;
        profile.unitExample = unitExample;
      } else if (instrumentExample(unitExample)) {
        const {board} = instrumentExample(unitExample);
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此模块需要匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board,unitExample});
      } else if (serialMqttAttachment(unitExample)) {
        const {board} = serialMqttAttachment(unitExample);
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '此 MQTT 例程需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board,unitExample});
      } else if (espNowExample(unitExample)) {
        const {board}=espNowExample(unitExample);
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'ESP-NOW 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board,unitExample});
      } else if (gatewayH2Example(unitExample)) {
        const {board}=gatewayH2Example(unitExample);
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'Gateway H2 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board,unitExample});
      } else if (unitExample === RUI3_MODULE_ID) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(RUI3_MODULE_BOARD)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'RUI3 模块需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = RUI3_MODULE_BOARD;
        profile.unitExample = unitExample;
      } else if ([FINGER_ID,FINGERPRINT2_ID].includes(unitExample)) {
        const board = unitExample === FINGER_ID ? FINGER_BOARD : FINGERPRINT2_BOARD;
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '指纹附件需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board,unitExample});
      } else if (unitExample === SERVOS8_ID) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(SERVOS8_BOARD)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '8Servos 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = SERVOS8_BOARD;
        profile.unitExample = unitExample;
      } else if (unitExample === MINI_SCALES_ID) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(MINI_SCALES_BOARD)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'Mini Scales 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = MINI_SCALES_BOARD;
        profile.unitExample = unitExample;
      } else if (unitExample === MODULE_LLM_EXAMPLE_ID) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(MODULE_LLM_EXAMPLE_BOARD)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'Module LLM 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.unitExample = unitExample;
      } else if ([AUDIO_MODULE_ID,PDM_UNIT_ID].includes(unitExample)) {
        const board = unitExample === PDM_UNIT_ID ? PDM_UNIT_BOARD : AUDIO_MODULE_BOARD;
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', '音频附件需使用匹配的 CoreS3 编程固件和浏览器内核。');
        Object.assign(profile,{board,unitExample});
      } else if (env) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(env)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'ENV 模块需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = env;
        profile.unitExample = unitExample;
      } else if (faces) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(faces.board)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'FACES 模块需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = faces.board;
        profile.unitExample = unitExample;
      } else if (unitExample === QRCODE_MODULE_ID) {
        requireValue(profile.deviceId === 'cores3' && this.availableProfiles?.includes(QRCODE_MODULE_BOARD)
          && firmwareInputSha256 === QRCODE_MODULE_FIRMWARE,
          'browser_attachment_mismatch', 'QRCode Module 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = QRCODE_MODULE_BOARD;
        profile.unitExample = unitExample;
      } else if (unitExample !== undefined) {
        requireValue(unitExample === DUAL_KMETER_EXAMPLE_ID && profile.deviceId === 'cores3' &&
          this.availableProfiles?.includes(ESP32SIM_DUAL_KMETER_BOARD) && firmwareInputSha256 === DUAL_KMETER_FIRMWARE_SHA256,
          'browser_attachment_mismatch', 'Dual Kmeter 需使用匹配的 CoreS3 编程固件和浏览器内核。');
        profile.board = ESP32SIM_DUAL_KMETER_BOARD;
        profile.unitExample = unitExample;
      }
      if (capExample !== undefined || sx1262Example !== undefined) {
        const cc1101 = ['cc1101-rf-tx','cc1101-rf-rx'].includes(capExample) && sx1262Example === undefined;
        const lora = capExample === undefined && /^(lora1262|lora868)-rf-(tx|rx)$/.exec(sx1262Example);
        const protocol = cc1101 ? 'cc1101' : lora?.[1];
        const radioBoard = esp32simCapRadioBoard(protocol);
        requireValue(radioBoard && profile.deviceId === 'cardputer-adv' && this.availableProfiles?.includes(radioBoard)
          && getUIFlowWorkbenchFirmware(this.workbenchProfiles,profile.deviceId,firmwareInputSha256),
          'browser_attachment_mismatch', '无线例程需使用匹配的 Cardputer-ADV 编程固件和浏览器内核。');
        Object.assign(profile,{board:radioBoard,capRadioProtocol:protocol,capPeer:cc1101,sx1262Example});
      }
      const bootloader = CHIP_LAYOUT[profile.chip].bootloader;
      const revision3 = tab5 && (input[bootloader+15] | input[bootloader+16]<<8) >= 300;
      if (revision3) profile.board = profile.rev3Board;
      const sidecar = tab5 ? await readTab5Sidecar(sidecarArchive) : null;
      active();
      const legacy = profile.legacy;
      const runtimeName = legacy ? 'esp32sim-legacy' : 'esp32sim';
      const sourceCommit = legacy ? ESP32SIM_LEGACY_COMMIT : ESP32SIM_SOURCE_COMMIT;
      const manifestUrl = assetUrl(`platform/runtime/${runtimeName}/runtime.json`, this.root);
      const response = await this.fetchImpl(manifestUrl, {signal:this.controller.signal,credentials:'omit',referrerPolicy:'no-referrer'});
      requireValue(response.ok, 'browser_runtime_missing', '浏览器内核尚未准备；请先构建带 runtime 的站点。');
      const manifest = await response.json();
      requireValue(manifest.schema_version === 1 && manifest.source?.commit === sourceCommit && manifest.profiles?.includes(profile.board), 'browser_runtime_mismatch', '浏览器内核来源或设备配置不匹配。');
      const resource = async (entry, maxBytes) => {
        requireValue(entry && /^[a-f0-9]{64}$/.test(entry.sha256) && typeof entry.path === 'string' && /^[a-zA-Z0-9_.-]+$/.test(entry.path), 'invalid_runtime_manifest', '浏览器内核资源清单无效。');
        return this.downloadImpl(new URL(entry.path, manifestUrl).href, {signal:this.controller.signal,expectedSha256:entry.sha256,maxBytes,fetchImpl:this.fetchImpl});
      };
      const wasm = await resource(manifest.wasm, 16 * 1024 * 1024); active();
      const fetchRom = async chip => {
        const layout = CHIP_LAYOUT[chip];
        const entry = chip === 'esp32s3' ? manifest.rom : manifest.extra_roms?.[chip];
        requireValue(entry?.path === layout.rom && entry.sha256 === layout.sha256, 'rom_mismatch', '芯片 ROM 与已审阅版本不匹配。');
        const rom = await resource(entry, 2 * 1024 * 1024); active();
        requireValue(rom.sha256 === layout.sha256, 'rom_mismatch', '芯片 ROM 与已审阅版本不匹配。');
        return rom;
      };
      const rom = await fetchRom(revision3 ? 'esp32p4-rev3' : profile.romChip ?? profile.chip);
      const c6Rom = tab5 ? await fetchRom('esp32c6') : null;
      const flash = new Uint8Array(profile.flashMb * 1024 * 1024);
      flash.fill(0xff);
      flash.set(input);
      const firmwareRuntimeSha256 = sha256Bytes(flash);
      const sd = !legacy && await loadQemuSdExample(this.sdExamples, profile.deviceId, firmwareInputSha256,
        {root:this.root,signal:this.controller.signal,loadAsset:loadVerifiedRuntimeAsset,fetchImpl:this.fetchImpl});
      active();
      this.workbench = getUIFlowWorkbenchFirmware(this.workbenchProfiles, profile.deviceId, firmwareRuntimeSha256);
      const stockRepl = profile.deviceId === 'corematrix'
        && firmwareRuntimeSha256 === '5562f685a8f3ed07d04ec7d7f58fa4435be8438fbf135c6fd61ff6e906783c07';
      this.replReadyMarker = this.workbench?.readyMarker || (stockRepl ? 'Type "help()" for more information.' : null);
      this.uartChannel = profile.chip === 'esp32' || this.workbench?.files['boot.py'].path.endsWith('/boot_uart.py') ? 'uart0' : 'usb';
      this.receipt = {deviceId:profile.deviceId,sourceCommit:manifest.source.commit,wasmSha256:wasm.sha256,romSha256:rom.sha256,
        firmwareSha256:firmwareRuntimeSha256,firmwareInputSha256,firmwareRuntimeSha256,
        normalization:{kind:input.length === flash.length ? 'exact' : 'pad-ff',inputBytes:input.length,runtimeBytes:flash.length},
        jit:profile.jit,build:manifest.build,profile:profile.board};
      if (this.workbench) this.receipt.uiflowWorkbench = {baseSha256:this.workbench.baseSHA256,
        composerCommit:this.workbenchProfiles.composer_commit, exampleId:this.workbench.exampleId};
      if (stockRepl) this.receipt.stockRepl = true;
      if (profile.unitExample) this.receipt.unitExample = profile.unitExample;
      if (networkFixture) this.receipt.networkFixture = networkFixture;
      if (docsWifi || arduinoRtc) this.receipt.networkFixture = docsWifi ? WIFI_NTP_FIXTURE : ARDUINO_RTC_EXAMPLE_ID;
      if (profile.capRadioProtocol) this.receipt.capRadioProtocol = profile.capRadioProtocol;
      if (sd) this.receipt.sd = sd.identity;
      if (sidecar) this.receipt.sidecar = {archiveSha256:sidecar.archiveSHA256,flashSha256:sidecar.flashSHA256,romSha256:c6Rom.sha256};
      const worker = this.workerFactory(assetUrl(`platform/web/vendor/esp32sim/${legacy ? 'legacy/' : ''}worker.js`, this.root));
      this.worker = worker;
      worker.onmessage = event => { if (generation === this.generation && this.worker === worker) this.receive(event.data); };
      worker.onerror = () => { if (generation === this.generation && this.worker === worker) this.fail(new BrowserRuntimeError('browser_worker_error', '浏览器执行线程出错，请查看串口或重新启动。')); };
      await this.ask('ready', {op:'init',wasm:wasm.bytes,frameAck:true}, [wasm.bytes]); active();
      requireValue((await this.ask('created', {op:'create',board:profile.board,flash_mb:profile.flashMb,psram_mb:profile.psramMb,jit:profile.jit})).created, 'browser_create_failed', '无法创建所选浏览器板模型。');
      requireValue((await this.ask('load:5', {op:'load',kind:5,data:flash.buffer}, [flash.buffer])).ok, 'firmware_load_failed', '浏览器内核拒绝该固件。'); active();
      requireValue((await this.ask('load:0', {op:'load',kind:0,data:rom.bytes}, [rom.bytes])).ok, 'rom_load_failed', '浏览器内核拒绝该 ROM。'); active();
      if (sd) {
        requireValue((await this.ask('load:8', {op:'load',kind:8,data:sd.image}, [sd.image])).ok,
          'sd_load_failed', '浏览器内核无法挂接示例 microSD 镜像。');
        active();
      }
      if (sidecar) {
        requireValue((await this.ask('load:256', {op:'load',kind:256,data:c6Rom.bytes}, [c6Rom.bytes])).ok,
          'c6_rom_load_failed', '浏览器内核拒绝 Tab5 C6 ROM。'); active();
        requireValue((await this.ask('load:261', {op:'load',kind:261,data:sidecar.flash}, [sidecar.flash])).ok,
          'c6_firmware_load_failed', '浏览器内核拒绝 Tab5 C6 固件。'); active();
        // The pinned hosted build has the same baseband calibration shim as Device Service.
        this.worker.postMessage({op:'stub',spec:'c6:0x4208084c=0'});
      }
      if (networkFixture===WLAN_AP_EXAMPLE_ID) worker.postMessage({op:'wifi-station',spec:'ssid=M5CoreS3AP'});
      if (networkFixture===TCP_SERVER_EXAMPLE_ID) worker.postMessage({op:'review-server'});
      else if (networkFixture===EASY_TCP_SERVER_EXAMPLE_ID) worker.postMessage({op:'review-server',mode:'easy-tcp'});
      else if (networkFixture===MODBUS_TCP_SERVER_EXAMPLE_ID) worker.postMessage({op:'review-server',mode:'modbus'});
      else if (networkFixture===LABEL_PLUS_EXAMPLE_ID) {
        const source=networkFixtureSource(networkFixture);
        const asset=await loadVerifiedRuntimeAsset(source.url,{
          signal:this.controller.signal,fetchImpl:this.fetchImpl,
          expectedSha256:source.sha256,expectedBytes:source.bytes,maxBytes:source.bytes,
        });
        active();
        const address=labelPlusEndpoint(new TextDecoder('utf-8',{fatal:true}).decode(asset.bytes));
        requireValue(address, 'browser_attachment_mismatch', '官方 LabelPlus 例程缺少可用的虚拟对端。');
        worker.postMessage({op:'review-tcp',mode:networkFixture,address});
      } else if (usesExampleStation(networkFixture)&&!usesWorkbenchTls(networkFixture)) {
        worker.postMessage({op:'review-tcp',mode:networkFixture});
      }
      if (usesWorkbenchTls(networkFixture)) {
        const runtimeUrl = assetUrl('platform/runtime/workbench-tls/runtime.json', this.root);
        const descriptor = await this.fetchImpl(runtimeUrl, {signal:this.controller.signal});
        requireValue(descriptor.ok, 'browser_fixture_unavailable', '缺少虚拟 TLS 对端。');
        const tls = await descriptor.json();
        const wasmSource = tls.schema_version === 1 && tls.assets?.['fixture.wasm'];
        requireValue(wasmSource && Number.isInteger(wasmSource.bytes) && wasmSource.bytes > 0,
          'browser_fixture_unavailable', 'HTTPS 对端信息无效。');
        const fixture = await loadVerifiedRuntimeAsset(assetUrl('platform/runtime/workbench-tls/fixture.wasm', this.root), {
          signal:this.controller.signal,fetchImpl:this.fetchImpl,maxBytes:12*1024*1024,
          expectedSha256:wasmSource.sha256,expectedBytes:wasmSource.bytes,
        });
        active();
        const image = peerImage?.slice(0);
        const ready = await this.ask('review-tls-ready',
          {op:'review-tls',mode:networkFixture,wasm:fixture.bytes,...(image ? {image} : {})},
          image ? [fixture.bytes,image] : [fixture.bytes]);
        requireValue(ready.ok, 'browser_fixture_unavailable', '无法启动虚拟 TLS 对端。');
        if (networkFixture === MQTT_SSL_EXAMPLE_ID) this.fixtureCertificate = ready.certificate;
      }
      if (docsWifi) {
        // The local SNTP server advances this wall-clock seed using guest time.
        const epoch = Math.floor(Date.now() / 1000);
        worker.postMessage({op:'wifi',spec:`ssid=${docsWifi.ssid},psk=${docsWifi.psk},epoch=${epoch}`});
        this.receipt.networkEpochSeconds = epoch;
      } else if (arduinoRtc) worker.postMessage({op:'wifi',spec:ARDUINO_RTC_WIFI});
      if (profile.camera) await this.queueInput({t:'camera-pattern',enabled:1});
      requireValue((await this.ask('started', {op:'start',appDirect:false})).started, 'browser_boot_failed', '客体启动失败，请查看串口。'); active();
      this.guestStarted = true;
      this.state(this.replReadyMarker && !this.readyMarkerObserved ? 'booting' : 'running');
      return this.observe();
    } catch (error) {
      if (generation === this.generation) {
        if (error.name === 'AbortError') this.stop();
        else { this.signalCleanup?.(); this.controller?.abort(); this.fail(error); }
      }
      throw error;
    }
  }

  async pause() {
    requireValue(this.status === 'running', 'not_running', '请先启动浏览器固件。');
    await this.ask('stopped', {op:'stop'}); this.audioPlayer?.setActive(false); this.state('paused'); return this.observe();
  }
  async resume() {
    requireValue(this.status === 'paused', 'not_paused', '浏览器固件没有暂停。');
    requireValue((await this.ask('resumed', {op:'resume'})).resumed, 'resume_failed', '无法继续客体执行。');
    this.audioPlayer?.setActive(true);
    this.state('running'); return this.observe();
  }
  reset() {
    requireValue(this.saved, 'not_running', '没有可以重启的固件。');
    const player = this.audioPlayer;
    this.audioPlayer = null;
    player?.setActive(false);
    return this.start({...this.saved,audio:{player}}).finally(() => {
      if (this.audioPlayer === player) player?.setActive(true);
    });
  }
  stop() {
    this.powerKeyHold = null;
    this.fixtureCertificate = null;
    this.generation++; this.consoleEpoch++; this.uartOwner = null; this.controller?.abort(); this.signalCleanup?.(); this.signalCleanup = null;
    this.worker?.terminate(); this.worker = null;
    this.audioPlayer?.close(); this.audioPlayer = null;
    this.rejectPending(new DOMException('浏览器会话已停止。', 'AbortError'));
    this.state('stopped'); return this.observe();
  }
  async input(event) {
    if (event?.type === 'reset') return this.reset();
    const release = (['touch','touch-contact'].includes(event?.type) && event.down === false) || (event?.type === 'button' && (event.down ?? event.pressed) === false);
    requireValue(this.worker && (this.status === 'running' || this.status === 'paused' && release), 'not_running', '请先启动或继续浏览器固件。');
    let message;
    if (event?.kind === 'chain-input') {
      requireValue(this.profile.deviceId === 'chain-captain', 'unsupported_control', '该设备没有 Chain UART 接口。');
      requireValue(Object.hasOwn(CHAIN_INPUT_FIELDS, event.accessory), 'invalid_input', '未知的 Chain 配件。');
      message = {t:'chain-input',accessory:event.accessory};
      for (const [name, [min, max]] of Object.entries(CHAIN_INPUT_FIELDS[event.accessory])) {
        const value = event[name];
        requireValue(Number.isInteger(value) && value >= min && value <= max, 'invalid_input', `${name} 必须是 ${min} 到 ${max} 之间的整数。`);
        message[name] = value;
      }
    } else if (['touch','touch-contact'].includes(event?.type)) {
      requireValue(this.profile.inputs?.touch !== false && this.profile.display, 'unsupported_control', '该设备没有触摸屏。');
      const {width,height} = this.profile.display;
      requireValue(Number.isInteger(event.x) && Number.isInteger(event.y) && event.x >= 0 && event.y >= 0 && event.x < width && event.y < height && typeof event.down === 'boolean', 'invalid_input', '触摸坐标必须位于设备原生屏幕内。');
      message = {t:event.type,x:event.x,y:event.y,down:event.down ? 1 : 0};
      if (event.type === 'touch-contact') {
        requireValue(this.profile.deviceId === 'corep4x', 'unsupported_control', '该设备不支持多点触摸。');
        requireValue(Number.isInteger(event.slot) && event.slot >= 0 && event.slot < 5, 'invalid_input', '触点编号必须为 0 到 4。');
        message.slot = event.slot;
      }
    } else if (event?.type === 'button') {
      const pins = {'button-a':2,'btnA':2,'a':2,'button-b':1,'btnB':1,'b':1};
      const down = event.down ?? event.pressed;
      requireValue(typeof down === 'boolean', 'invalid_input', '按键需要明确的按下或释放状态。');
      if (this.profile.inputs?.powerKey && ['power','p','btnPWR'].includes(event.id)) {
        if (this.profile.deviceId === 'cores3') {
          if (down) {
            this.powerKeyHold ??= {id:event.id,startedAt:performance.now()};
            return {accepted:true,delivery:'timed'};
          }
          if (this.powerKeyHold?.id !== event.id) return {accepted:true,delivery:'timed'};
          const elapsed = Math.round(performance.now() - this.powerKeyHold.startedAt);
          this.powerKeyHold = null;
          const duration = Math.min(CORES3_POWER_KEY_MAX_MS,Math.max(CORES3_POWER_KEY_SHORT_MS,elapsed));
          message = {t:'power-key',duration_ms:duration};
        } else {
          if (!down) return {accepted:true,delivery:'timed'};
          message = {t:'power-key'};
        }
      } else if (Object.hasOwn(this.profile.inputs?.plcKeys || {}, event.id)) {
        message = {t:'plc-key',key:this.profile.inputs.plcKeys[event.id],down:down ? 1 : 0};
      } else if (this.profile.deviceId === 'corematrix' && ['a','b','c'].includes(event.id)) {
        message = {t:'matrix-key',key:event.id,down:down ? 1 : 0};
      } else if (this.profile.inputs?.encoderButton === event.id && event.id) {
        message = {t:'knobpress',v:down ? 1 : 0};
      } else if (['cardputer', 'cardputer-adv'].includes(this.profile.deviceId)) {
        if (['boot','g0','f12'].includes(event.id)) message = {t:'btn',pin:0,v:down ? 1 : 0};
        else {
          // K132 uses Menu and right Alt QCodes for its physical Fn and Opt
          // switches. ADV uses Compose and Meta for the same positions.
          const originalAliases = {menu:'compose',alt_r:'meta_l',delete:'backspace'};
          const qcode = this.profile.deviceId === 'cardputer'
            && Object.hasOwn(originalAliases,event.id) ? originalAliases[event.id] : event.id;
          const key = cardputerAdvBoardKey(qcode);
          requireValue(key, 'unsupported_control', '该浏览器板型不支持此按键。');
          const fnWasDown = this.advKeys.has('fn') || this.advFnKeys.size > 0;
          if (key.fn) {
            if (down) this.advFnKeys.add(event.id);
            else this.advFnKeys.delete(event.id);
          }
          const owners = this.advKeys.get(key.name) || new Set();
          const wasDown = owners.size > 0;
          if (down) owners.add(event.id);
          else owners.delete(event.id);
          if (owners.size) this.advKeys.set(key.name, owners);
          else this.advKeys.delete(key.name);
          const fnDown = this.advKeys.has('fn') || this.advFnKeys.size > 0;
          const queued = [];
          if (fnWasDown !== fnDown && fnDown) queued.push(this.queueInput({t:'matrix-key',key:'fn',down:1}));
          if (key.name !== 'fn' && wasDown !== !!owners.size)
            queued.push(this.queueInput({t:'matrix-key',key:key.name,down:down ? 1 : 0}));
          if (fnWasDown !== fnDown && !fnDown) queued.push(this.queueInput({t:'matrix-key',key:'fn',down:0}));
          await Promise.all(queued);
          return {accepted:true,delivery:'queued'};
        }
      } else {
        const buttons = this.profile.inputs?.buttons || (this.profile.legacy && this.profile.deviceId === 'stopwatch' ? pins : {});
        requireValue(Object.hasOwn(buttons,event.id), 'unsupported_control', '该浏览器板型不支持此按键。');
        message = {t:'btn',pin:buttons[event.id],v:down ? 1 : 0};
      }
    } else if (event?.type === 'capacitive-touch') {
      requireValue(this.profile.inputs?.capacitiveTouch, 'unsupported_control', '该设备没有机身触摸区。');
      requireValue(Number.isInteger(event.zone) && event.zone >= 1 && event.zone <= 3
        && typeof event.down === 'boolean', 'invalid_input', '机身触摸区或按压状态无效。');
      message = {t:'head-touch',zone:event.zone - 1,level:event.down ? 3 : 0};
    } else if (event?.type === 'encoder') {
      requireValue(this.profile.inputs?.encoder, 'unsupported_control', '该设备没有旋转编码器。');
      requireValue(Number.isInteger(event.delta) && Math.abs(event.delta) >= 1 && Math.abs(event.delta) <= 64, 'invalid_input', '编码器步数无效。');
      message = {t:'knob',d:event.delta};
    } else if (event?.type === 'camera-picture') {
      requireValue(this.profile.inputs?.camera, 'unsupported_control', '该设备没有浏览器相机输入。');
      const {width, height, rgba} = event;
      requireValue(width === 320 && height === 240 && rgba instanceof Uint8ClampedArray && rgba.length === width * height * 4,
        'invalid_input', '相机输入必须为 320 × 240 像素。');
      const packet = new Uint8Array(5 + rgba.length);
      packet[0] = 3;
      const header = new DataView(packet.buffer);
      header.setUint16(1,width,true);
      header.setUint16(3,height,true);
      packet.set(rgba,5);
      this.worker.postMessage({op:'bin',data:packet.buffer},[packet.buffer]);
      return {accepted:true,delivery:'queued'};
    } else if (event?.type === 'mic-wav') {
      requireValue(this.status === 'running' && this.profile.inputs?.microphone,
        'unsupported_control', '该设备没有可用的浏览器麦克风输入。');
      requireValue(event.bytes instanceof ArrayBuffer && event.bytes.byteLength >= 44 && event.bytes.byteLength <= 2 * 1024 * 1024,
        'invalid_input', '请选择不超过 2 MiB 的 PCM16 WAV 文件。');
      const packet = new Uint8Array(1 + event.bytes.byteLength);
      packet[0] = 6;
      packet.set(new Uint8Array(event.bytes),1);
      const reply = await this.ask('mic-input',{op:'bin',data:packet.buffer},[packet.buffer]);
      requireValue(reply.ok === true, 'invalid_mic_input', reply.message || '麦克风输入失败。');
      return {accepted:true,delivery:'i2s-source'};
    } else if (event?.type === 'module-llm') {
      requireValue(this.profile.deviceId === 'cores3' && !this.profile.legacy,
        'unsupported_control', '该设备没有 Module LLM 串口附件。');
      const {action, asr, llm} = event;
      requireValue(['attach','detach','utterance'].includes(action), 'invalid_input', 'Module LLM 操作无效。');
      message = {t:'module-llm',action};
      if (action === 'utterance') {
        requireValue(typeof asr === 'string' && typeof llm === 'string', 'invalid_input', '请输入 ASR 和 LLM 文本。');
        const bytes = new TextEncoder().encode(JSON.stringify({asr,llm}));
        requireValue(bytes.length <= 512, 'invalid_input', 'Module LLM 输入过长。');
        message.fixture = Array.from(bytes, byte => byte.toString(16).padStart(2,'0')).join('');
      }
      const reply = await this.ask('module-llm',{op:'text',data:JSON.stringify(message)});
      requireValue(reply.ok === true, 'module_llm_unavailable', 'Module LLM 未就绪。');
      return {accepted:true,delivery:'uart-peer'};
    } else if (event?.type === 'cap-radio-frame') {
      requireValue(validEsp32simCapRadioFrame(event.frameHex,this.profile.capRadioProtocol),
        'invalid_cap_radio_frame', '无线数据与当前附件不匹配。');
      const t = 'cap-radio-frame';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,frameHex:event.frameHex})});
      return {accepted:reply.ok === true,delivery:'radio-packet'};
    } else if (event?.type === 'finger-input' || event?.type === 'fingerprint2-input') {
      const {type:t,action} = event;
      const attachment = t === 'finger-input' ? FINGER_ID : FINGERPRINT2_ID;
      requireValue(this.status === 'running' && this.profile.unitExample === attachment
        && ['sample-a','sample-b','release'].includes(action),
        'invalid_fingerprint2_action', '请选择当前会话的合成指纹样本。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,action})});
      return {accepted:reply.ok === true,delivery:'uart-peer'};
    } else if (event?.type === 'drive-module-sample') {
      const {type:t,step,rpm,frequency} = event;
      const uint16 = value=>Number.isInteger(value) && value >= 0 && value <= 65535;
      const valid = this.profile?.unitExample === 'dc-motor-module'
        ? Number.isInteger(step) && step >= -32768 && step <= 32767 && rpm === undefined && frequency === undefined
        : this.profile?.unitExample === 'fan-module' && step === undefined && uint16(rpm) && uint16(frequency);
      requireValue(this.status === 'running' && valid, 'invalid_drive_sample', '请为当前 M-Bus 模块设置有效的反馈值。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,step,rpm,frequency})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'usb-module-input') {
      const {type:t,action,value} = event;
      requireValue(this.status === 'running' && isUsbModuleInput(this.profile.unitExample,action,value),
        'invalid_usb_module_input', '请选择当前 USB Module 例程支持的输入。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,action,value})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'port-b-key') {
      const {type:t,action} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === 'key-unit' && ['press','release'].includes(action),
        'invalid_port_b_key', '需要在 CoreS3 Key 例程操作按键。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,action})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'port-b-adc') {
      const {type:t,raw} = event;
      requireValue(this.status === 'running' && portBUnitExample(this.profile.unitExample)?.adc
        && Number.isInteger(raw) && raw >= 0 && raw <= 4095,
        'invalid_port_b_adc', 'ADC 输入应为 0 到 4095 的整数。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,raw})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'display-module-frame') {
      const t=event.type;
      requireValue(this.status==='running' && this.profile.unitExample===DISPLAY_MODULE_ID,
        'browser_attachment_mismatch', '此会话未连接 Display Module。');
      const reply=await this.ask(t,{op:'text',data:JSON.stringify({t})});
      requireValue(hasDisplayUnitFrame(displayUnitExample(DISPLAY_MODULE_ID),reply.value),
        'invalid_display_frame', '显示模块尚无可读取的画面。');
      return reply.value;
    } else if (event?.type === 'thermal-scene') {
      const {type:t,scene} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === THERMAL_ID && ['left','right'].includes(scene),
        'invalid_thermal_scene', '请选择已连接的 Thermal Unit 的左侧或右侧热源。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,scene})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'cores3-sensor-sample') {
      const {type:t,sample} = event;
      const sensor = cores3SensorExample(this.profile.unitExample)?.sensor;
      requireValue(this.status === 'running' && sensor && ['a','b'].includes(sample),
        'invalid_cores3_sensor_sample', '请选择本例程的板载传感器采样。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,sensor,sample})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'uart-example-sample') {
      const {type:t,sample} = event;
      const isEcg = this.profile.unitExample === ECG_MODULE_ID;
      const validSample = isEcg ? ['sample-a','sample-b'].includes(sample)
        : this.profile.unitExample === ASR_UNIT_ID && ['hello','up'].includes(sample);
      requireValue(this.status === 'running' && validSample, isEcg ? 'invalid_ecg_sample' : 'invalid_asr_sample',
        isEcg ? '请选择 ECG Module 的采样。' : '请选择已连接的 ASR Unit 的命令样本。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,sample})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'weight-unit-sample') {
      const {type:t,raw} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === 'weight-unit' && isWeightSample(raw),
        'invalid_weight_sample', '请在 Weight Unit 例程中输入有符号 24 位 ADC 整数。');
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,raw})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'dof-sample') {
      const {sample} = event;
      requireValue(this.status === 'running' && dofBoard(this.profile.unitExample) && ['a','b'].includes(sample),
        'invalid_dof_sample', '请在 DoF 或 BMM350 例程中选择采样。');
      const t = 'dof-sample';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,sample})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'unit-example-value') {
      const example = portAUnitExample(this.profile?.unitExample);
      const {value} = event;
      requireValue(this.status === 'running' && example && Number.isInteger(value) && value >= example.minimum && value <= example.maximum,
        'invalid_unit_example_value', '请输入当前附件支持的整数。');
      const t = 'unit-example-value';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,unit:example.attachment,value:String(value)})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'hall-magnet') {
      const {action} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === HALL_EFFECT_ID
        && ['present','remove'].includes(action), 'invalid_hall_input', '请在磁感应例程中放置或移开磁铁。');
      const t = 'hall-magnet';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,action})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'instrument-sample') {
      const {sample} = event;
      requireValue(this.status === 'running' && instrumentSamplesAvailable(this.profile.unitExample)
        && ['a','b'].includes(sample), 'invalid_instrument_sample', '请选择采样 A 或 B。');
      const t = event.type;
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,sample})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'rs232-line') {
      const {line} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === 'rs232-module'
        && typeof line === 'string' && /^[ -~]{1,64}$/.test(line),
        'invalid_rs232_line', '请输入 1 到 64 个可打印 ASCII 字符。');
      const t = event.type;
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,line})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'nbiot-mqtt-message' || event?.type === 'mqtt-unit-message') {
      const {message} = event;
      const attachment = serialMqttAttachment(this.profile.unitExample);
      requireValue(this.status === 'running' && attachment?.event === event.type
        && typeof message === 'string' && /^[ -~]{1,64}$/.test(message)
        && (event.type !== 'mqtt-unit-message' || !message.includes('"')),
        'invalid_serial_mqtt_message', '请输入此 MQTT 例程接受的 1 到 64 个可打印 ASCII 字符。');
      const t = event.type;
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,message})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'espnow-peer') {
      const {action}=event;
      requireValue(this.status === 'running' && espNowExample(this.profile.unitExample)
        && ['attach','detach'].includes(action), 'invalid_espnow_peer', '请先运行 ESP-NOW 例程。');
      const t=event.type;
      const reply=await this.ask(t,{op:'text',data:JSON.stringify({t,action})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'gateway-h2-join') {
      requireValue(this.status === 'running' && gatewayH2Example(this.profile.unitExample),
        'invalid_gateway_h2_input', '请先运行 Gateway H2 例程。');
      const t=event.type;
      const reply=await this.ask(t,{op:'text',data:JSON.stringify({t})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'rui3-payload') {
      const {payload} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === RUI3_MODULE_ID
        && typeof payload === 'string' && /^[ -~]{1,64}$/.test(payload),
        'invalid_rui3_payload', '请输入 1 到 64 个可打印 ASCII 字符。');
      const t = 'rui3-payload';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,payload})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'mini-scales-adc') {
      const {adc} = event;
      requireValue(this.status === 'running' && this.profile.unitExample === MINI_SCALES_ID
        && Number.isInteger(adc) && adc >= 0 && adc <= 0xffffff,
        'invalid_mini_scales_adc', '请输入 0 到 16777215 之间的整数。');
      const t = event.type;
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,adc})});
      return {accepted:reply.ok === true,delivery:'i2c-source'};
    } else if (event?.type === 'env-sample') {
      const {temperature,humidity} = event;
      requireValue(this.status === 'running' && envBoard(this.profile.unitExample)
        && Number.isInteger(temperature) && temperature >= 0 && temperature <= 6000
        && Number.isInteger(humidity) && humidity >= 0 && humidity <= 10000,
        'invalid_env_sample', '请输入 0 到 60 °C 和 0 到 100% RH。');
      const t = event.type;
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,temperature,humidity})});
      return {accepted:reply.ok === true,delivery:'i2c-source'};
    } else if (event?.type === 'faces-input') {
      const {action,value,state} = event;
      const faces = facesModuleExample(this.profile.unitExample);
      const gamepad = this.profile.unitExample === 'faces-gamepad';
      const valid = gamepad ? action === 'button' && ['up','down'].includes(value) && ['up','down'].includes(state)
        : action === 'key' && typeof value === 'string' && /^[ -~]$/.test(value) && state === undefined;
      requireValue(this.status === 'running' && faces && valid, 'invalid_faces_input', '请输入与 FACES 模块匹配的按键。');
      const t = event.type;
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,action,value,state})});
      return {accepted:reply.ok === true,delivery:'i2c-source'};
    } else if (event?.type === 'rtu-peer') {
      const {action} = event;
      requireValue(this.profile.unitExample === 'modbus-rtu-slave' && ['read-holding','write-single'].includes(action),
        'invalid_rtu_request', '请选择当前 Modbus RTU 从站的读写操作。');
      const t = 'rtu-peer';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,action})});
      return {accepted:reply.ok === true,delivery:'uart-peer'};
    } else if (event?.type === 'usb-hid-host') {
      const {action} = event;
      requireValue(usbHidExample(this.profile.unitExample) && ['attach','poll','detach'].includes(action),
        'invalid_hid_host_action', '该会话不支持此 USB HID 操作。');
      const reply = await this.ask('usb-hid-host',{op:'usb-hid-host',action});
      requireValue(reply.ok === true, 'usb_hid_host_error', reply.error || '虚拟 USB 主机操作失败。');
      return {accepted:true,endpoint:reply.endpoint,reportHex:reply.reportHex};
    } else if (event?.type === 'cardkb-key') {
      const {key} = event;
      requireValue(this.profile.unitExample === 'usb-hid-keyboard' && typeof key === 'string' && /^[ -~]$/.test(key),
        'invalid_cardkb_key', '请输入单个可打印 ASCII 字符。');
      const t = 'cardkb-key';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,key})});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'review-http-data') {
      const {type,payload} = event;
      requireValue(this.receipt.networkFixture === LABEL_PLUS_EXAMPLE_ID && typeof payload === 'string'
        && /^[A-Za-z0-9 -]{1,32}$/.test(payload), 'invalid_http_fixture_data', '请输入 1 到 32 个字母、数字、空格或连字符。');
      const reply = await this.ask(type,{op:type,data:payload});
      return {accepted:reply.ok === true};
    } else if (event?.type === 'review-server-send') {
      const {payload} = event;
      const fixture=this.receipt.networkFixture;
      const valid=fixture===MODBUS_TCP_SERVER_EXAMPLE_ID
        ? ['read-holding','write-single'].includes(payload)
        : usesTextTcpPeer(fixture) && typeof payload==='string' && /^[ -~]{1,64}$/.test(payload);
      requireValue(valid, 'invalid_tcp_peer_payload', fixture===MODBUS_TCP_SERVER_EXAMPLE_ID
        ? '请选择 Modbus TCP 读写操作。' : '请输入 1 到 64 个可打印 ASCII 字符。');
      const reply=await this.ask('review-server-send',{op:'review-server-send',payload});
      return {accepted:reply.ok===true};
    } else if (event?.type === 'qrcode-module-result') {
      const {payload} = event;
      requireValue(this.profile.unitExample === QRCODE_MODULE_ID && typeof payload === 'string' && /^[ -~]{1,64}$/.test(payload),
        'invalid_qrcode_result', '请输入 1 到 64 个可打印 ASCII 字符。');
      const t = 'qrcode-module-result';
      const reply = await this.ask(t,{op:'text',data:JSON.stringify({t,payload})});
      return {accepted:reply.ok === true,delivery:'uart-peer'};
    } else if (event?.type === 'example-distance') {
      const {millimeters} = event;
      requireValue(this.profile.unitExample === 'ultrasonic-i2c' && Number.isInteger(millimeters)
        && millimeters >= 20 && millimeters <= 4500, 'invalid_distance', '请为 Ultrasonic-I2C 输入 20 到 4500 mm。');
      const type = 'ultrasonic-distance';
      const reply = await this.ask(type,{op:'text',data:JSON.stringify({t:type,millimeters})});
      requireValue(reply.ok === true, 'invalid_distance', 'Ultrasonic-I2C 未接收距离。');
      return {accepted:true,delivery:'i2c-source'};
    } else if (event?.type === 'example-temperature') {
      const {temperatureCentiC} = event;
      requireValue(this.profile.unitExample === DUAL_KMETER_EXAMPLE_ID && Number.isInteger(temperatureCentiC)
        && temperatureCentiC >= -20000 && temperatureCentiC <= 135000,
        'invalid_temperature', '所选工作台没有匹配的 Dual Kmeter 或温度超出范围。');
      const type = 'dual-kmeter-temperature';
      const reply = await this.ask(type,{op:'text',data:JSON.stringify({t:type,centi_c:temperatureCentiC})});
      requireValue(reply.ok === true, 'invalid_temperature', 'Dual Kmeter 未接收温度。');
      return {accepted:true,delivery:'i2c-source'};
    } else if (event?.type === 'uart') {
      requireValue(!this.uartOwner, 'uart_busy', '串口正由另一项操作使用，请等待其完成。');
      requireValue(typeof event.text === 'string' && new TextEncoder().encode(event.text).length <= 128, 'invalid_input', '串口输入每次最多 128 字节。');
      message = {t:'key',src:event.channel === 'usb' ? 'usb' : 'uart0',data:event.text};
    } else throw new BrowserRuntimeError('unsupported_control', '浏览器板型尚不支持此输入。');
    return this.queueInput(message);
  }
  async irEnvelope() {
    requireValue(this.worker && this.status === 'running' && this.profile.deviceId === 'cardputer-adv' && !this.profile.legacy,
      'unsupported_control', '该设备没有 GPIO44 红外包络记录。');
    const reply = await this.ask('ir-envelope',{op:'text',data:JSON.stringify({t:'ir-envelope'})});
    return reply.value;
  }
  async queueInput(message) {
    const inputId = ++this.inputSequence;
    const receipt = await this.ask(`input:${inputId}`, {op:'text',inputId,data:JSON.stringify(message)});
    return {accepted:true,delivery:'queued',guestTime:receipt.time};
  }
}
