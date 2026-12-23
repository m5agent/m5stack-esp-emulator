import {renderSerialChannelSelect} from './serial-channel-state.js';
import {renderUIFlowCloudStatus, renderUIFlowPushDownload} from './uiflow-cloud-status.js';
import {composeUIFlowWorkbenchFirmware,loadUIFlowWorkbenchProfiles,getUIFlowWorkbenchExample,getUIFlowWorkbenchFirmware} from './public-uiflow-firmware.js';
import {openQemuPeerPair,newQemuPeerCode} from './public-qemu-peer-pair.js';
import {capGpsExample} from './public-cap-gps-examples.js';
import {GNSS_EXAMPLE_ID,supportsQemuGnssWorkbench} from './public-qemu-gnss-example.js';
import {ARDUINO_RTC_EXAMPLE_ID,WIFI_NTP_FIXTURE,IMAGEPLUS_HTTPS_EXAMPLE_ID,IMAGEPLUS_PEER_IMAGE,LAN_MODULE_EXAMPLE_ID,MODBUS_TCP_SERVER_EXAMPLE_ID,LABEL_PLUS_EXAMPLE_ID,MQTT_SSL_EXAMPLE_ID,NETWORK_STATION_PREP,networkFixtureSource,usesExampleStation,usesTextTcpPeer,usesWorkbenchTls} from './public-network-fixtures.js';
import {QRCODE_MODULE_ID,QRCODE_MODULE_BOARD,QRCODE_MODULE_FIRMWARE,qrcodeModuleExample} from './public-qrcode-module.js';
import {FINGER_ID,FINGERPRINT2_ID,fingerprint2Example} from './public-fingerprint2-examples.js';
import {SERVOS8_ID,servos8Example} from './public-8servos-examples.js';
import {portAUnitExample} from './public-port-a-examples.js';
import {HALL_EFFECT_ID,SSR_GPIO_ATTACHMENT,gpioUnitExample} from './public-gpio-unit-examples.js';
import {driveModuleExample} from './public-drive-module-examples.js';
import {usbModuleExample} from './public-usb-module-examples.js';
import {portBUnitExample} from './public-port-b-examples.js';
import {pwmUnitExample} from './public-pwm-unit-examples.js';
import {THERMAL_ID, thermalExample} from './public-thermal-example.js';
import {ASR_UNIT_ID, ECG_MODULE_ID, uartUnitExample} from './public-uart-unit-examples.js';
import {cores3SensorExample} from './public-cores3-sensor-examples.js';
import {DISPLAY_MODULE_ID, drawDisplayUnitFrame, displayUnitExample} from './public-display-unit-examples.js';
import {serialSensorExample} from './public-serial-sensor-examples.js';
import {dofBoard,dofExample} from './public-dof-examples.js';
import {moduleRadioExample,moduleRadioAttachment} from './public-module-radio-examples.js';
import {instrumentExample,instrumentSamplesAvailable} from './public-instrument-examples.js';
import {nbiotExample} from './public-nbiot-examples.js';
import {mqttUnitExample,serialMqttAttachment} from './public-mqtt-unit-examples.js';
import {espNowExample} from './public-espnow-example.js';
import {gatewayH2Example} from './public-gateway-h2-examples.js';
import {RUI3_MODULE_ID,rui3ModuleExample} from './public-rui3-module-example.js';
import {MINI_SCALES_ID,miniScalesExample} from './public-mini-scales.js';
import {MODULE_LLM_EXAMPLE_ID,moduleLlmExample} from './public-module-llm-example.js';
import {AUDIO_MODULE_ID,PDM_UNIT_ID,audioModuleExample} from './public-audio-module.js';
import {envBoard,envExample} from './public-env-examples.js';
import {facesModuleExample} from './public-faces-module.js';
import {MODBUS_RTU_FIRMWARE,modbusRtuExample} from './public-modbus-rtu.js';
import {USB_HID_FIRMWARE,usbHidExample} from './public-usb-hid-examples.js';
import {PublicMicroPythonRunner} from './public-micropython.js';
import {importWorkbenchFixtureCa,importWorkbenchResource} from './public-workbench-resources.js';
import {EMBED_PROTOCOL_VERSION, parseEmbedCommand, createEmbedReporter, preferredEmbedHeight, embedLabels} from './public-embed.js';
import {assetUrl, siteRoot, resolveDevice, parseLaunchConfig, buildStandaloneUrl, buildShareUrl, normalizeServiceUrl, selectExecutionLane} from './public-config.js';
import {downloadFirmware, normalizeFirmwareSha256, DEFAULT_MAX_FIRMWARE_BYTES, sha256Buffer} from './public-firmware.js';
import {loadVerifiedRuntimeAsset} from './public-verified-assets.js';
import {PublicDeviceService, deviceIdentityCapability, isServiceUnavailable} from './public-service.js';
import {claimPendingNativeCreate, nativeRecoveryLocksAvailable, newPendingNativeCreate, pendingNativeKey, readPendingNativeCreates,
  writePendingNativeCreates} from './public-run-recovery.js';
import {PublicBrowserRuntime, CHAIN_INPUT_FIELDS, getBrowserProfile, ESP32SIM_DUAL_KMETER_BOARD, ESP32SIM_CAP_RADIO_MAX_BYTES, esp32simCapRadioBoard, validEsp32simCapRadioFrame} from './public-browser-runtime.js';
import {browserFirmwareAvailability, browserReferences} from './public-browser-reference.js';
import {PublicQemuRuntime, browserQemuHistory} from './public-qemu-runtime.js';
import {DUAL_KMETER_EXAMPLE_ID,dualKmeterExampleSource} from './public-qemu-unit-examples.js';
import {CORES3_MIC_FIRMWARE_SHA,CORES3_WAV_SHA,CORES3_WAV_SD_SHA} from './public-qemu-audio.js';
import {createBrowserAudioPlayer} from './public-browser-audio.js';
import {TAB5_SIDECAR_URL, downloadTab5Sidecar} from './public-tab5-sidecar.js';
import {createQemuAudioPlayer} from './public-qemu-audio-player.js';
import {composeDemoFirmware, composeWallclockDemoFirmware, DEMO_FIRMWARE, WALLCLOCK_DEMO_FIRMWARE} from './public-demo-firmware.js';
import {loadQemuBrowserProfiles,getQemuBrowserProfile,resolveQemuFirmwareProfile,advanceQemuEncoderTarget,supportsQemuCc1101Workbench,validCc1101PeerFrame,supportsQemuSx1262Workbench,validSx1262PeerPacket,qemuSx1262ReceiveArmed} from './public-qemu-profiles.js';
import {composeQemuProbeFirmware} from './public-qemu-probe-firmware.js';
import {qemuOnboardVisualCommands} from './public-qemu-frame.js';
import {qemuServoVisualCommands,qemuServoDiagnostic} from './public-qemu-servo.js';
import {ensurePublicIsolation} from './public-coi.js';
import {PublicSessionController} from './public-session-controller.js';
import {createDeviceShell} from './device-shell-factory.js';
import {createVisualModelShell} from './model-shell.js';
import {createPublicUnitAssembly} from './public-unit-assembly.js';
import {PublicServiceProgram} from './public-service-program.js';

const $ = (id) => document.getElementById(id),
  root = siteRoot();
const state = {
  embedMode: false,
  embed: null,
  devices: [],
  units: [],
  config: {},
  selected: null,
  shell: null,
  selection: 0,
  runGeneration: 0,
  openGeneration: 0,
  serviceGeneration: 0,
  serviceSessionsGeneration: 0,
  run: null,
  abort: null,
  service: null,
  pendingNative: new Map(),
  recoveringNative: new Map(),
  nativeRecoveryOwners: new Map(),
  serviceDevices: [],
  inventory: null,
  picker: null,
  busy: false,
  serial: '',
  serialBytes: 0,
  browserUnavailableReason: '',
  browserServiceFallback: false,
  deviceFilter: 'all',
  unitFilter: 'all',
  selectedUnit: null,
  unitShell: null,
  unitPreviewGeneration: 0,
  browserModelsPaused: false,
  holds: new Map(),
  stopped: false,
};
const node = (tag, className, value) => {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (value != null) n.textContent = value;
  return n;
};
const bytes = (size) => (size >= 1048576 ? `${(size / 1048576).toFixed(1)} MiB` : `${size} B`);
const source = () => document.querySelector('input[name="firmwareSource"]:checked').value;
const firmwareSource = value => document.querySelector(`[name="firmwareSource"][value="${value}"]`);
const uploadBrowserLabel = '上传固件后可在浏览器运行';
const active = (run) => run && run === state.run && run.generation === state.runGeneration && !run.stopping;
const drawingExampleId = 'cores3-display';
const drawingExample = deviceId => getUIFlowWorkbenchExample(state.workbenchProfiles,deviceId,drawingExampleId);
const cc1101Roles=new Map([['cc1101-rf-tx','tx'],['cc1101-rf-rx','rx']]);
const cc1101Role=()=>cc1101Roles.get($('referenceExample').value);
const radioRoleLabel=role=>role==='tx'?'发送端':'接收端';
const sx1262Examples=new Map([
  ['lora1262-rf-tx',{protocol:'lora1262',name:'LoRa1262 Cap',role:'tx',program:'sender'}],
  ['lora1262-rf-rx',{protocol:'lora1262',name:'LoRa1262 Cap',role:'rx',program:'receiver'}],
  ['lora868-rf-tx',{protocol:'lora868',name:'LoRa868 Cap',role:'tx',program:'sender'}],
  ['lora868-rf-rx',{protocol:'lora868',name:'LoRa868 Cap',role:'rx',program:'receiver'}],
]);
const selectedSx1262=()=>$('referenceExample').value;
function sx1262Source(id) {
  const example=sx1262Examples.get(id);
  if(!example)return null;
  const row=state.config.browser_sx1262_examples?.[id];
  const name=`cardputer_adv_${example.protocol}_cap_${example.program}_example.py`;
  return row?.path===`platform/runtime/qemu-probe/fixture/${name}`
    && /^[0-9a-f]{64}$/.test(row.sha256) && Number.isInteger(row.bytes) && row.bytes>0 && row.bytes<=8192 ? row : null;
}
function radioExampleAvailable(profile,protocol) {
  return typeof BroadcastChannel==='function'&&profile?.deviceId==='cardputer-adv'
    && (state.config.browser_runtime_engine==='qemu-wasm' ||
        state.config.browser_esp32sim_profiles?.includes(esp32simCapRadioBoard(protocol)));
}
function sx1262Available(profile,workbench,id) {
  return radioExampleAvailable(profile,sx1262Examples.get(id)?.protocol)
    && supportsQemuSx1262Workbench(workbench)&&sx1262Source(id);
}
function cc1101Source(role) {
  if(!['tx','rx'].includes(role))return null;
  const row=state.config.browser_cc1101_examples?.[role];
  return row?.path===`platform/runtime/qemu-probe/fixture/cc1101_cap_rf_${role}_example.py`
    && /^[0-9a-f]{64}$/.test(row.sha256) && Number.isInteger(row.bytes) && row.bytes>0 && row.bytes<=8192 ? row : null;
}
function cc1101Available(profile,workbench,role) {
  return radioExampleAvailable(profile,'cc1101')
    && supportsQemuCc1101Workbench(workbench)&&cc1101Source(role);
}
function message(id, text = '', {stage = false} = {}) {
  const output = $(id);
  if (id === 'errorBanner' || id === 'launchNotice') {
    const host = $(stage && !state.embedMode ? 'stageNotices' : 'workbenchNotices');
    if (output.parentElement !== host) host.append(output);
  }
  output.textContent = text;
  output.hidden = !text;
}
function error(error, placement) {
  if (error?.name === 'AbortError') return;
  const detail = error?.message || String(error);
  message('errorBanner', detail, placement);
  reportEmbedStatus('error', detail);
}
function browserProfile(id, engine = state.config.browser_runtime_engine) {
  if (state.config.browser_board_execution !== true || (state.browserUnavailableReason && engine === state.config.browser_runtime_engine)) return null;
  if (engine === 'qemu-wasm') return state.qemuProfiles ? getQemuBrowserProfile(id,state.qemuProfiles,{allowCandidateProfiles:state.config.publication_eligible===false}) : null;
  return getBrowserProfile(id,state.config.browser_esp32sim_profiles || []);
}
function startupReferences(device, engine = state.config.browser_runtime_engine) {
  return browserReferences(device, browserProfile(device?.id, engine), {
    engine, qemu:state.qemuProfiles?.profiles.find(row => row.deviceId === device?.id),
    workbench:state.workbenchProfiles?.profiles.find(row => row.deviceId === device?.id),
    composer:state.config.browser_firmware_composer, wallclock:state.config.browser_wallclock_example,
  });
}
function defaultBrowserEngine(id, config = state.config, registry = state.qemuProfiles) {
  const profile = getBrowserProfile(id,config.browser_esp32sim_profiles || []);
  return (!profile || profile.preferQemu) && registry && getQemuBrowserProfile(id,registry)
    ? 'qemu-wasm' : 'esp32sim';
}
function deviceBrowserAvailability(device) {
  const engine = state.followBrowserDefaults ? defaultBrowserEngine(device.id) : state.config.browser_runtime_engine;
  return browserFirmwareAvailability(startupReferences(device, engine));
}
function availableDualKmeterSource(profile, workbench) {
  if (profile?.deviceId !== 'cores3') return null;
  if (state.config.browser_runtime_engine === 'qemu-wasm')
    return dualKmeterExampleSource(profile,workbench,state.config.browser_dual_kmeter_example);
  if (!state.config.browser_esp32sim_profiles?.includes(ESP32SIM_DUAL_KMETER_BOARD) || !state.qemuProfiles) return null;
  return dualKmeterExampleSource(getQemuBrowserProfile('cores3',state.qemuProfiles),workbench,state.config.browser_dual_kmeter_example);
}
function documentedAttachmentExample(id) {
  return espNowExample(id) || gatewayH2Example(id) || mqttUnitExample(id) || nbiotExample(id) || instrumentExample(id) || uartUnitExample(id) || portAUnitExample(id) || moduleRadioExample(id) || driveModuleExample(id) || usbModuleExample(id) || displayUnitExample(id) || pwmUnitExample(id) || portBUnitExample(id) || serialSensorExample(id) || dofExample(id) || thermalExample(id) || cores3SensorExample(id) || audioModuleExample(id) || gpioUnitExample(id) || rui3ModuleExample(id) || capGpsExample(id) || moduleLlmExample(id) || fingerprint2Example(id) || miniScalesExample(id) || servos8Example(id) || envExample(id) || facesModuleExample(id) || qrcodeModuleExample(id);
}
function availableAttachmentSource(profile, workbench, id) {
  const example=documentedAttachmentExample(id);
  return example && profile?.deviceId===(example.deviceId||'cores3')
    && workbench?.firmwareSHA256===(example.firmware||QRCODE_MODULE_FIRMWARE)
    && state.config.browser_runtime_engine==='esp32sim' && state.config.browser_esp32sim_profiles?.includes(example.board||QRCODE_MODULE_BOARD)
    ? example : null;
}
function availableModbusRtuSource(profile, workbench, id) {
  const rtu=modbusRtuExample(id);
  return rtu && profile?.deviceId==='cores3' && workbench?.firmwareSHA256===MODBUS_RTU_FIRMWARE
    && state.config.browser_runtime_engine==='esp32sim' && state.config.browser_esp32sim_profiles?.includes(rtu.board)
    ? rtu : null;
}
function availableUsbHidSource(profile, workbench, id) {
  const usb=usbHidExample(id);
  return usb&&profile?.deviceId==='cores3'&&workbench?.firmwareSHA256===USB_HID_FIRMWARE
    && state.config.browser_runtime_engine==='esp32sim'&&state.config.browser_esp32sim_profiles?.includes(usb.board)
    ? usb : null;
}
function reference(device = state.selected) {
  const profile=browserProfile(device?.id);
  if ($('referenceExample').value===drawingExampleId) {
    const example=profile&&drawingExample(device?.id);
    return example ? {name:`CoreS3 绘图 · UIFlow2 v${example.version}`,
      composedWorkbench:true,exampleId:example.id,sha256:example.firmwareSHA256} : null;
  }
  if ($('referenceExample').value==='uiflow-cloud') {
    const startup=serviceCloudStartup(device?.id);
    return startup ? {name:`${device.name} · 官方 UIFlow2 · 云端配对`,nativeCloud:true,sha256:startup.reference_sha256} : null;
  }
  const workbench=state.workbenchProfiles?.profiles.find(row=>row.deviceId===device?.id);
  const usbHidId=$('referenceExample').value;
  if(usbHidExample(usbHidId)){
    const usbHidSource=availableUsbHidSource(profile,workbench,usbHidId);
    return usbHidSource ? {name:`CoreS3 ${usbHidSource.name} · UIFlow2 v2.5.3`,composedWorkbench:true,
      usbHidId,usbHidSource,sha256:workbench.firmwareSHA256} : null;
  }
  const networkId=$('referenceExample').value, networkSource=networkFixtureSource(networkId);
  if (networkSource) {
    if(profile?.deviceId!=='cores3'||workbench?.firmwareSHA256!==QRCODE_MODULE_FIRMWARE
      ||usesWorkbenchTls(networkId)&&!state.config.browser_esp32sim_workbench_tls
      ||state.config.browser_runtime_engine!=='esp32sim')return null;
    return {name:`CoreS3 ${networkSource.name} · UIFlow2 v2.5.3`,composedWorkbench:true,networkFixture:networkId,
      sha256:workbench.firmwareSHA256};
  }
  const modbusId=$('referenceExample').value;
  if (modbusRtuExample(modbusId)) {
    const modbusSource=availableModbusRtuSource(profile,workbench,modbusId);
    return modbusSource ? {name:`CoreS3 ${modbusSource.name} · UIFlow2 v2.5.3`,composedWorkbench:true,
      modbusId,modbusSource,sha256:workbench.firmwareSHA256} : null;
  }
  if (documentedAttachmentExample($('referenceExample').value)) {
    const moduleSource=availableAttachmentSource(profile,workbench,$('referenceExample').value);
    return moduleSource ? {name:`${moduleSource.deviceId ? device.name : 'CoreS3'} ${moduleSource.name||'QRCode Module'} · UIFlow2 v2.5.3`,composedWorkbench:true,
      moduleSource,sha256:workbench.firmwareSHA256} : null;
  }
  if ($('referenceExample').value===DUAL_KMETER_EXAMPLE_ID) {
    const dualKmeterSource=availableDualKmeterSource(profile,workbench);
    return dualKmeterSource ? {name:'CoreS3 Dual Kmeter · UIFlow2 v2.5.3',
      composedWorkbench:true,dualKmeterSource,sha256:workbench.firmwareSHA256} : null;
  }
  if ($('referenceExample').value===GNSS_EXAMPLE_ID)
    return profile&&supportsQemuGnssWorkbench(workbench) ? {name:'LoRa Cap 定位 · UIFlow2 v2.5.3',
      composedWorkbench:true,gnssExample:GNSS_EXAMPLE_ID,sha256:workbench.firmwareSHA256} : null;
  const role=cc1101Role();
  if(role)return cc1101Available(profile,workbench,role) ? {name:`CC1101 Cap ${radioRoleLabel(role)} · UIFlow2 v2.5.3`,
    composedWorkbench:true,cc1101Role:role,sha256:workbench.firmwareSHA256} : null;
  const sxId=selectedSx1262(), sx=sx1262Examples.get(sxId);
  if(sx)return sx1262Available(profile,workbench,sxId) ? {name:`${sx.name} ${radioRoleLabel(sx.role)} · UIFlow2 v2.5.3`,
    composedWorkbench:true,sx1262Example:sxId,sha256:workbench.firmwareSHA256} : null;
  const startup = startupReferences(device);
  const networkedStock = autoNetworkedStockUIFlow(device, startup);
  if (networkedStock) return networkedStock;
  if (lane(device)==='service' && serviceProgrammingDevice(device?.id) && $('referenceExample').value==='uiflow')
    return {name:`${device.name} · 本地 MicroPython 编程`,nativeWorkbench:true};
  if (profile) {
    const selected = startup[$('referenceExample').value];
    if (selected || lane(device) !== 'service') return selected || null;
  }
  const firmware = device?.uiflow2?.firmware;
  return (state.config.browser_runtime_engine !== 'qemu-wasm' && device?.browser?.reference)
    || (firmware?.download_url ? {url:firmware.download_url, name:`UIFlow2 ${firmware.version}`} : null);
}
function serviceProgrammingDevice(id=state.selected?.id) {
  return state.serviceDevices.some(row=>row.device_id===id&&row.creatable&&row.reference_available!==false&&row.program_modes?.includes('uiflow-live'));
}
function serviceDefaultStation(deviceId) {
  return state.serviceDevices.some(row => row.device_id === deviceId && row.creatable
    && row.native_network?.default_station?.profile === 'esp32sim-sta'
    && row.native_network.default_station.mode === 'restricted');
}
function autoNetworkedStockUIFlow(device, startup) {
  if ($('runtimeMode').value !== 'auto' || source() !== 'reference'
      || $('referenceExample').value !== 'uiflow' || !serviceDefaultStation(device?.id)
      || selectedAttachments().length) return null;
  return (startup ?? startupReferences(device)).stockUIFlow;
}
function serviceCloudStartup(id=state.selected?.id) {
  const row=state.serviceDevices.find(row=>row.device_id===id&&row.creatable), startup=row?.uiflow_startup;
  return startup?.modes?.includes('cloud')&&startup.runtime==='esp32sim'&&/^[a-f0-9]{64}$/.test(startup.reference_sha256||'') ? startup : null;
}
function serviceCloudIdentity(id=state.selected?.id) {
  const capability=deviceIdentityCapability(state.serviceDevices.find(row=>row.device_id===id&&row.creatable));
  return capability?.selectors.includes('key')&&capability.selectors.includes('mac')&&capability.cloud_default==='persistent-key';
}
function updateReferenceDefault() {
  if (!state.referenceExplicit && source()==='reference' && !$('firmwareSha').value.trim())
    $('referenceExample').value=serviceCloudStartup()&&!nativeLaunchBlock()&&!['browser','model'].includes($('runtimeMode').value)
      && !($('runtimeMode').value==='auto' && prefersBrowserReference(state.selected))?'uiflow-cloud'
      : startupReferences(state.selected).defaultExample || 'uiflow';
}
function prefersBrowserReference(device) {
  return state.config.browser_runtime_engine === 'esp32sim'
    && browserFirmwareAvailability(startupReferences(device)) === 'reference';
}
function selectedAttachments() {
  try {
    return state.picker?.attachments(state.selected?.id) || [];
  } catch {
    return [];
  }
}
function lane(device = state.selected) {
  const mode = $('runtimeMode').value;
  const nativeBlocked = nativeLaunchBlock();
  if (state.docsNetworkKind !== undefined) {
    return mode === 'browser' && state.config.browser_runtime_engine === 'esp32sim'
      && browserProfile(device?.id) && !selectedAttachments().length ? 'browser' : null;
  }
  const drawing = source()==='reference'&&$('referenceExample').value===drawingExampleId;
  if(drawing&&mode!=='model')return mode!=='service'&&drawingExample(device?.id)
    &&browserProfile(device?.id)&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&$('referenceExample').value===DUAL_KMETER_EXAMPLE_ID&&mode!=='model')
    return mode!=='service'&&reference(device)?.dualKmeterSource&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&networkFixtureSource($('referenceExample').value)&&mode!=='model')
    return mode!=='service'&&reference(device)?.networkFixture&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&documentedAttachmentExample($('referenceExample').value)&&mode!=='model')
    return mode!=='service'&&reference(device)?.moduleSource&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&modbusRtuExample($('referenceExample').value)&&mode!=='model')
    return mode!=='service'&&reference(device)?.modbusSource&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&usbHidExample($('referenceExample').value)&&mode!=='model')
    return mode!=='service'&&reference(device)?.usbHidSource&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&$('referenceExample').value===GNSS_EXAMPLE_ID&&mode!=='model')
    return mode!=='service'&&reference(device)?.gnssExample&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&cc1101Role()&&mode!=='model')
    return mode!=='service'&&reference(device)?.cc1101Role&&!selectedAttachments().length?'browser':null;
  if(source()==='reference'&&sx1262Examples.has(selectedSx1262())&&mode!=='model')
    return mode!=='service'&&reference(device)?.sx1262Example&&!selectedAttachments().length?'browser':null;
  if (source()==='reference' && $('referenceExample').value==='uiflow-cloud' && mode!=='model')
    return mode!=='browser'&&!nativeBlocked&&serviceCloudStartup(device?.id)?'service':null;
  if (!nativeBlocked && autoNetworkedStockUIFlow(device)) return 'service';
  if (mode === 'auto' && prefersBrowserReference(device) && !selectedAttachments().length) return 'browser';
  const serviceReady = !nativeBlocked && state.serviceDevices.some((item) => item.device_id === device?.id && item.creatable);
  return selectExecutionLane({mode,serviceReady,browserAvailable:!!browserFirmwareAvailability(startupReferences(device)),
    hasAttachments:selectedAttachments().length>0});
}
function deviceRuntimeLabel(device) {
  const available = deviceBrowserAvailability(device);
  if (available === 'reference') return '浏览器运行';
  if (available === 'upload') return uploadBrowserLabel;
  if (
    state.serviceDevices.some(
      (item) => item.device_id === device?.id && item.creatable,
    )
  )
    return '服务可运行';
  if (device?.visual_only || (state.config.browser_runtime_engine === 'qemu-wasm' && device?.browser_only)) return '仅模型';
  return '连接服务';
}
function showSerialView(view) {
  const output = $('serialOutput');
  const sameChannel = $('serialChannel').value === view.channel;
  if (!sameChannel || output.textContent !== view.text) {
    if (sameChannel && output.firstChild?.nodeType === Node.TEXT_NODE && view.text.startsWith(output.firstChild.data)) {
      output.firstChild.appendData(view.text.slice(output.firstChild.length));
    } else {
      output.textContent = view.text;
    }
    if ($('serialDrawer').open && !output.contains(document.getSelection()?.anchorNode)) output.scrollTop = output.scrollHeight;
  }
  state.serial = view.text; state.serialBytes = view.bytes;
  const source = state.run?.kind === 'service' ? state.run.controller?.serialChannels : null;
  state.serialSource = typeof source?.slice === 'function' ? source : null;
  $('serialCount').textContent = bytes(view.bytes);
  renderSerialChannelSelect($('serialChannel'), {view: () => view});
  $('serialCopy').hidden = !view.text || !navigator.clipboard?.writeText || state.run?.kind !== 'service';
  $('serialByteFormat').hidden = !view.escaped;
  state.serialDownload = view.downloadable ? state.run?.controller : null;
  $('serialDownload').hidden = !state.serialDownload;
}

function appendSerial(text) {
  if (!text) return;
  state.serialBytes += new TextEncoder().encode(text).byteLength;
  state.serial = (state.serial + text).slice(-65536);
  $('serialOutput').textContent = state.serial;
  $('serialCount').textContent = bytes(state.serialBytes);
  if ($('serialDrawer').open) $('serialOutput').scrollTop = $('serialOutput').scrollHeight;
}
function updateBrowserBoot(value) {
  const label=$('browserBootStatus'), boot=value?.boot;
  const next={assetsReady:String(boot?.assetsReady??false),guestStarted:String(boot?.guestStarted??false),
    firstFrameSequence:String(boot?.firstFrameSequence??''),applicationReady:boot?.applicationReady??'unknown'};
  Object.assign(label.dataset,next);
  if(!boot) { message('browserBootStatus'); return; }
  const ended=['stopped','error'].includes(value.status);
  let phase;
  if(boot.guestStarted)phase='客体已开始执行';
  else if(boot.assetsReady)phase=ended?'WASM 和 ROM 已就绪，客体未开始执行':'WASM 和 ROM 已就绪，正在启动客体';
  else phase=ended?'WASM 和 ROM 未就绪':'正在准备 WASM 和 ROM';
  const frame=boot.firstFrameSequence!==null?'首帧已收到':value.runtime?.frameTransport===null?'设备无屏幕':ended?'未取得首帧':'等待首帧';
  const app={confirmed:'已收到应用就绪标记',waiting:ended?'未收到应用就绪标记':'等待应用就绪标记',unknown:'应用就绪未确认'};
  const text=`${phase} · ${frame} · ${app[boot.applicationReady]}`;
  if(label.textContent!==text)message('browserBootStatus',text);
}
function updateFirmwareIdentity(receipt) {
  $('firmwareIdentity').hidden=!receipt;
  $('firmwareInputSha256').textContent=receipt?.firmwareInputSha256??'';
  $('firmwareRuntimeSha256').textContent=receipt?.firmwareRuntimeSha256??'';
  if(!receipt) { $('firmwareNormalization').textContent=''; return; }
  const {kind,inputBytes,runtimeBytes}=receipt.normalization;
  $('firmwareNormalization').textContent=kind==='pad-ff'
    ?`运行前用 0xFF 从 ${bytes(inputBytes)} 补齐到 ${bytes(runtimeBytes)}。`
    :`输入已达到 ${bytes(runtimeBytes)} Flash 容量，直接使用。`;
}
function browserEvidenceState(status,text) {
  $('browserEvidenceStatus').dataset.evidenceState=status;
  message('browserEvidenceStatus',text);
}
function updateBrowserEvidence() {
  const controller=state.lastBrowserController;
  const ready=!!controller?.receipt;
  $('browserEvidenceBtn').hidden=!ready;
  const label=$('browserEvidenceStatus');
  const session=ready?controller.sessionId:'';
  if(label.dataset.sessionId===session)return;
  label.dataset.sessionId=session;
  browserEvidenceState(ready?'ready':'unavailable',ready?'本地运行记录可下载。':'');
}
function updateBrowserUnitExample(run) {
  const controller=active(run)&&run.kind==='browser'?run.controller:null;
  const kind=controller?.profile?.unitExample;
  const meterAttached=controller?.receipt?.profile===ESP32SIM_DUAL_KMETER_BOARD && kind===DUAL_KMETER_EXAMPLE_ID;
  const live=kind&&['booting','running','paused'].includes(controller.status);
  const panel=$('browserExampleUnitPanel'), input=$('browserExampleDistance'), output=$('browserExampleUnitState');
  const temperature=$('browserExampleTemperature');
  const reading=live?controller.lastUnitExampleState:null;
  const qrcode=live&&kind===QRCODE_MODULE_ID;
  const qrcodeInput=$('browserQrCodePayload');
  $('browserQrCodeModulePanel').hidden=!qrcode;
  $('browserQrCodePresent').disabled=!qrcode||controller.status!=='running'||!!run?.qrcodePending;
  if(qrcode && qrcodeInput.dataset.sessionId!==controller.sessionId){
    qrcodeInput.dataset.sessionId=controller.sessionId;
    qrcodeInput.value='';
  }
  $('browserQrCodeStatus').textContent=qrcode?run.qrcodeStatus||'':'';
  const usb=live&&!!usbHidExample(kind);
  const keyboard=usb&&kind==='usb-hid-keyboard';
  const usbReady=usb&&controller.status==='running'&&!run.usbHidPending;
  $('browserUsbHidPanel').hidden=!usb;
  $('browserUsbHidAttach').disabled=!usbReady||!!run.usbHidAttached;
  $('browserUsbHidPoll').disabled=$('browserUsbHidDetach').disabled=!usbReady||!run.usbHidAttached;
  $('browserCardKbControl').hidden=$('browserCardKbSend').hidden=!keyboard;
  $('browserCardKbSend').disabled=!keyboard||!usbReady||!run.usbHidAttached;
  const keyInput=$('browserCardKbKey');
  if(keyboard&&keyInput.dataset.sessionId!==controller.sessionId){
    keyInput.dataset.sessionId=controller.sessionId;
    keyInput.value='';
  }
  $('browserUsbHidStatus').textContent=usb?run.usbHidStatus||'':'';
  const rtu=live&&kind==='modbus-rtu-slave';
  const canRequest=rtu&&controller.status==='running'&&!run.rtuPending;
  $('browserModbusRtuPanel').hidden=!rtu;
  $('browserModbusRtuRead').disabled=$('browserModbusRtuWrite').disabled=!canRequest;
  $('browserModbusRtuStatus').textContent=rtu?run.rtuStatus||'':'';
  const faces=live&&facesModuleExample(kind);
  const gamepad=kind==='faces-gamepad';
  const facesDisabled=!faces||controller.status!=='running'||!!run?.facesPending;
  $('browserFacesModulePanel').hidden=!faces;
  $('browserFacesText').hidden=gamepad;
  $('browserFacesGamepad').hidden=!gamepad;
  $('browserFacesSend').disabled=facesDisabled;
  $('browserFacesStatus').textContent=faces?run.facesStatus||'':'';
  for(const [button,id] of [['up','browserFacesUp'],['down','browserFacesDown']]){
    $(id).disabled=facesDisabled;
    $(id).setAttribute('aria-pressed',String(!!(faces&&run.facesButtons?.[button])));
  }
  const fingerprint=live&&[FINGER_ID,FINGERPRINT2_ID].includes(kind);
  const fingerprintReady=fingerprint&&controller.status==='running'&&!run.fingerprintPending;
  $('browserFingerprintPanel').hidden=!fingerprint;
  $('browserFingerprintA').disabled=$('browserFingerprintB').disabled=$('browserFingerprintRelease').disabled=!fingerprintReady;
  $('browserFingerprintStatus').textContent=fingerprint?run.fingerprintStatus||'':'';
  const servos=live&&kind===SERVOS8_ID;
  $('browser8ServosPanel').hidden=!servos;
  const servoState=servos?reading:null;
  if(servoState?.kind===SERVOS8_ID){
    const color=servoState.rgb[0].map(n=>n.toString(16).padStart(2,'0')).join('');
    $('browser8ServosState').textContent=`通道 3 · ${servoState.angle[3]}°｜通道 7 · ${servoState.angle[7]}°｜RGB 通道 0 · #${color}`;
  } else $('browser8ServosState').textContent='';
  const hall=live&&kind===HALL_EFFECT_ID;
  $('browserHallPanel').hidden=!hall;
  $('browserHallPresent').disabled=$('browserHallRemove').disabled=!hall||controller.status!=='running'||!!run?.hallPending;
  $('browserHallStatus').textContent=hall?run.hallStatus||'':'';
  const driveModule=live&&driveModuleExample(kind);
  const driveState=driveModule&&reading?.kind===kind?reading:null;
  const motor=driveModule&&kind==='dc-motor-module';
  $('browserDriveModulePanel').hidden=!driveModule;
  $('browserDriveEncoderControls').hidden=!motor;
  $('browserDriveFanControls').hidden=!driveModule||!!motor;
  $('browserDriveApply').disabled=!driveModule||controller.status!=='running'||!!run?.drivePending;
  $('browserDriveModuleState').textContent=!driveState?'':motor
    ? `通道 1 · 速度命令 ${driveState['motor-1-command']} · 计数 ${driveState['encoder-1-count']}`
    : `风扇 ${driveState.enabled?'开启':'关闭'} · PWM ${driveState['pwm-duty-percent']}% · ${driveState['tach-rpm']} RPM`;
  if(driveModule){
    for(const id of ['browserDriveEncoderStep','browserDriveFanRpm','browserDriveFanFrequency']){
      const input=$(id);
      if(input.dataset.sessionId!==controller.sessionId){
        input.dataset.sessionId=controller.sessionId;
        input.value=input.defaultValue;
      }
    }
  }
  $('browserDriveModuleStatus').textContent=driveModule?run.driveStatus||'':'';
  const usbModule=live&&usbModuleExample(kind);
  const moduleState=usbModule&&reading?.kind===kind?reading:null;
  const moduleAvailable=usbModule&&controller.status==='running'&&!run.usbModulePending;
  const usbGpio=usbModule&&kind==='usb-module-gpio';
  const usbMouse=usbModule&&kind==='usb-module-mouse';
  $('browserUsbModulePanel').hidden=!usbModule;
  $('browserUsbModuleGpio').hidden=!usbGpio;
  $('browserUsbModuleApply').disabled=!moduleAvailable||!usbGpio;
  $('browserUsbModuleConnect').hidden=$('browserUsbModuleDisconnect').hidden=!usbModule||!!usbGpio;
  $('browserUsbModuleConnect').disabled=!moduleAvailable||moduleState?.connected===true;
  $('browserUsbModuleDisconnect').disabled=!moduleAvailable||moduleState?.connected!==true;
  $('browserUsbModuleLeft').hidden=$('browserUsbModuleRight').hidden=!usbMouse;
  $('browserUsbModuleLeft').disabled=$('browserUsbModuleRight').disabled=!moduleAvailable||moduleState?.configured!==true;
  $('browserUsbModuleState').textContent=!moduleState?'':usbGpio
    ? `GPIO 输入 ${moduleState['gpio-in']} · 输出 ${moduleState['gpio-out']}`
    : moduleState.configured?'USB 设备已就绪':moduleState.connected?'等待来宾配置 USB 设备':'USB 设备未连接';
  $('browserUsbModuleStatus').textContent=usbModule?run.usbModuleStatus||'':'';
  const serialSensor=live&&serialSensorExample(kind);
  const weight=serialSensor&&kind==='weight-unit';
  $('browserSerialSensorPanel').hidden=!serialSensor;
  $('browserWeightInput').hidden=!weight;
  $('browserWeightApply').disabled=!weight||controller.status!=='running'||!!run.weightPending;
  $('browserWeightStatus').textContent=weight?run.weightStatus||'':'';
  if(serialSensor){
    const sensorState=reading?.kind===kind?reading:null;
    const payload=bytes=>String.fromCharCode(...bytes);
    if(kind==='uhf-rfid-unit') {
      $('browserSerialSensorState').textContent=sensorState?.inventories
        ? `标签扫描 ${sensorState.inventories} · 读 ${sensorState.reads} · 写 ${sensorState.writes}`
        : '等待标签扫描';
    } else $('browserSerialSensorState').textContent=weight
      ? (sensorState?.['last-transferred']!=null?`来宾已读取 ADC ${sensorState['last-transferred']}`:'等待 ADC 读数')
      : sensorState?.configured
        ? `UART${sensorState.uart} · 单播 ${sensorState.directed} ${payload(sensorState['last-directed'])} · 广播 ${sensorState.broadcasts} ${payload(sensorState['last-broadcast'])}`
        : '等待来宾配置 Zigbee';
  }
  const portB=live&&portBUnitExample(kind);
  const portBState=portB&&reading?.kind===kind?reading:null;
  const key=portB&&kind==='key-unit';
  const portBAdc=portB?.adc===true;
  const portBReady=portB&&controller.status==='running'&&!run.portBPending;
  $('browserPortBUnitPanel').hidden=!portB;
  $('browserPortBKey').hidden=!key;
  $('browserPortBFader').hidden=!portBAdc;
  $('browserPortBKeyPress').disabled=!portBReady||!key||portBState?.pressed===true;
  $('browserPortBKeyRelease').disabled=!portBReady||!key||portBState?.pressed!==true;
  $('browserPortBAdcApply').disabled=!portBReady||!portBAdc;
  const led=portBState?.leds?.[0];
  const keyColor=led?.length===3?led.map(value=>value.toString(16).padStart(2,'0')).join(''):'';
  $('browserPortBUnitState').textContent=!portBState?''
    :key?`GPIO8 · ${portBState.pressed?'已按下':'已松开'}${keyColor ? ` · RGB #${keyColor}` : ''}`
    :portB.rmt?`GPIO9 · ${portBState.frames} 帧 · ${portBState.payload.map(value=>value.toString(16).padStart(2,'0')).join(' ')}`
    :portBAdc?`ADC ${portBState['adc-raw']} / 4095${portB.output
      ? ` · ${portB.output} ${portBState['output-high']?'高电平':'低电平'}` : ''}`
    :`GPIO9 · ${portBState['output-high']?'高电平':'低电平'} · 上次脉冲 ${((portBState['last-high-us']??0)/1000).toFixed(1)} ms`;
  $('browserPortBUnitStatus').textContent=portB?run.portBStatus||'':'';
  const pwm=live&&pwmUnitExample(kind);
  $('browserPwmUnitPanel').hidden=!pwm;
  const activePwm=pwm&&reading?.kind===kind?reading:null;
  const frequency=activePwm?.['frequency-hz'] ?? activePwm?.['last-frequency-hz'];
  const high=activePwm?.['high-time-us'] ?? activePwm?.['last-high-time-us'];
  const burst=activePwm?.['last-burst-ms'];
  $('browserPwmUnitState').textContent=pwm&&frequency!=null
    ? `GPIO ${pwm.pin} · ${frequency.toFixed(1)} Hz · ${high.toFixed(1)} μs${burst!=null?` · ${burst.toFixed(1)} ms`:''}`
    : pwm?'等待 PWM 信号':'';
  const displayUnit=live&&displayUnitExample(kind);
  $('browserOledPanel').hidden=!displayUnit;
  const hdmi=displayUnit&&kind===DISPLAY_MODULE_ID;
  const hdmiButton=$('browserDisplayModuleSnapshot');
  hdmiButton.hidden=$('browserDisplayModuleStatus').hidden=!hdmi;
  hdmiButton.disabled=!hdmi||controller.status!=='running'||reading?.kind!==kind||!reading['draw-commands']||!!run.hdmiPending;
  $('browserDisplayModuleStatus').textContent=hdmi?run.hdmiError||'':'';
  if(displayUnit){
    $('browserOledTitle').textContent=displayUnit.name;
    const canvas=$('browserOledCanvas');
    const frame=hdmi?run.hdmiFrame:reading?.kind===kind?reading:null;
    canvas.hidden=!frame;
    if(frame&&run.oledFrame!==frame){
      drawDisplayUnitFrame(canvas,frame);
      run.oledFrame=frame;
    }
  }
  const thermal=live&&kind===THERMAL_ID;
  const thermalState=thermal&&reading?.kind===kind?reading:null;
  $('browserThermalPanel').hidden=!thermal;
  $('browserThermalLeft').disabled=$('browserThermalRight').disabled=!thermal||controller.status!=='running'||!!run.thermalPending;
  $('browserThermalStatus').textContent=!thermal?'':run.thermalError
    || (thermalState?.subpages ? `I²C 已读取 ${thermalState.subpages} 个子页` : '等待来宾读取图像');
  const uartUnit = live && uartUnitExample(kind);
  const uartState = uartUnit && reading?.kind === kind ? reading : null;
  const asr = uartUnit && kind === ASR_UNIT_ID;
  const ecg = uartUnit && kind === ECG_MODULE_ID;
  $('browserUartUnitPanel').hidden = !uartUnit;
  $('browserAsrUnitControls').hidden = !asr;
  $('browserAsrUnitHello').disabled = $('browserAsrUnitUp').disabled = !asr || controller.status !== 'running' || !!run.uartSamplePending;
  $('browserAsrUnitError').textContent = asr ? run.uartSampleError || '' : '';
  $('browserEcgModuleControls').hidden = !ecg;
  $('browserEcgModuleA').disabled = $('browserEcgModuleB').disabled = !ecg || controller.status !== 'running' || !!run.uartSamplePending;
  $('browserEcgModuleStatus').textContent = ecg ? run.uartSampleError || '' : '';
  $('browserUartUnitState').textContent = uartState
    ? 'TX ' + uartState['tx-bytes'] + ' B · RX ' + uartState['rx-bytes'] + ' B' +
      (uartState['tx-tail-hex'] ? ' · ' + uartState['tx-tail-hex'] : '')
    : uartUnit ? '等待来宾 UART 数据' : '';
  const cores3Sensor=live&&cores3SensorExample(kind);
  const sampling=live&&(!!dofBoard(kind)||!!cores3Sensor);
  $('browserDofPanel').hidden=!sampling;
  $('browserDofA').textContent=cores3Sensor?.labels[0]||'传感器采样 A';
  $('browserDofB').textContent=cores3Sensor?.labels[1]||'传感器采样 B';
  $('browserDofA').disabled=$('browserDofB').disabled=!sampling||controller.status!=='running'||!!run?.dofPending;
  $('browserDofStatus').textContent=sampling?run.dofStatus||'':'';
  const portAUnit=live&&portAUnitExample(kind);
  const portAInput=portAUnit?.inputLabel;
  const unitValue=$('browserPortAUnitValue');
  $('browserPortAUnitPanel').hidden=!portAInput;
  if(portAInput&&unitValue.dataset.unit!==kind){
    unitValue.dataset.unit=kind;
    unitValue.min=portAUnit.minimum;
    unitValue.max=portAUnit.maximum;
    unitValue.value=portAUnit.defaultValue;
    $('browserPortAUnitLabel').textContent=portAUnit.inputLabel;
  } else if(!portAInput){
    delete unitValue.dataset.unit;
  }
  unitValue.disabled=$('browserPortAUnitApply').disabled=!portAInput||controller.status!=='running'||!!run?.portAUnitPending;
  $('browserPortAUnitStatus').textContent=portAInput?run.portAUnitStatus||'':'';
  const instrument=live&&instrumentSamplesAvailable(kind);
  const instrumentReady=instrument&&controller.status==='running'&&!run.instrumentPending;
  $('browserInstrumentPanel').hidden=!instrument;
  $('browserInstrumentSampleA').disabled=$('browserInstrumentSampleB').disabled=!instrumentReady;
  $('browserInstrumentStatus').textContent=instrument?run.instrumentStatus||'':'';
  const rs232=live&&kind==='rs232-module';
  $('browserRs232Panel').hidden=!rs232;
  $('browserRs232Send').disabled=!rs232||controller.status!=='running'||!!run.rs232Pending;
  const rs232Line=$('browserRs232Line');
  if(rs232&&rs232Line.dataset.sessionId!==controller.sessionId){
    rs232Line.dataset.sessionId=controller.sessionId;
    rs232Line.value='';
  }
  $('browserRs232Status').textContent=rs232?run.rs232Status||'':'';
  const nbiot=live&&serialMqttAttachment(kind);
  const subscribed=nbiot&&reading?.kind===kind&&reading.listening;
  $('browserNbiotPanel').hidden=!nbiot;
  if(nbiot)$('browserNbiotTopicLabel').textContent=`发布到 ${nbiot.topic}`;
  const nbiotMessage=$('browserNbiotMessage');
  if(nbiot&&nbiotMessage.dataset.sessionId!==controller.sessionId){
    nbiotMessage.dataset.sessionId=controller.sessionId;
    nbiotMessage.value='';
  }
  $('browserNbiotSend').disabled=!subscribed||controller.status!=='running'||!!run?.nbiotPending;
  $('browserNbiotStatus').textContent=nbiot?run.nbiotStatus||(subscribed?'客体已订阅。':'等待客体订阅。'):'';
  const espnow=live&&espNowExample(kind);
  $('browserEspNowPanel').hidden=!espnow;
  $('browserEspNowToggle').disabled=!espnow||controller.status!=='running'||!!run?.espnowPending;
  $('browserEspNowToggle').textContent=espnow&&run.espnowAttached?'断开虚拟对端':'连接虚拟对端';
  $('browserEspNowStatus').textContent=espnow?run.espnowError||'':'';
  const gateway=live&&gatewayH2Example(kind);
  const gatewayState=gateway&&reading?.kind===kind?reading:null;
  $('browserGatewayH2Panel').hidden=!gateway;
  $('browserGatewayH2Join').disabled=!gatewayState?.ready||gatewayState.joined
    ||controller.status!=='running'||!!run?.gatewayH2Pending;
  $('browserGatewayH2Status').textContent=gateway?run.gatewayH2Error||(gatewayState?.bound
    ?(gatewayState.light?'灯具已开启。':'灯具已关闭。')
    :gatewayState?.joined?'灯具正在绑定。':gatewayState?.ready?'网络已就绪。':'等待客体建立网络。'):'';
  const rui3=live&&kind===RUI3_MODULE_ID;
  const rui3Listening=rui3&&reading?.kind===RUI3_MODULE_ID&&reading.listening;
  const payload=$('browserRui3Payload');
  $('browserRui3Panel').hidden=!rui3;
  $('browserRui3Send').disabled=!rui3Listening||controller.status!=='running'||!!run?.rui3Pending;
  $('browserRui3State').textContent=rui3?run.rui3Status||(rui3Listening?'正在监听。':'等待客体开始监听。'):'';
  if(rui3&&payload.dataset.sessionId!==controller.sessionId){
    payload.dataset.sessionId=controller.sessionId;
    payload.value='';
  }
  const scale=live&&kind===MINI_SCALES_ID;
  const adc=$('browserMiniScalesAdc');
  $('browserMiniScalesPanel').hidden=!scale;
  $('browserMiniScalesApply').disabled=!scale||controller.status!=='running'||!!run?.miniScalesPending;
  $('browserMiniScalesStatus').textContent=scale?run.miniScalesStatus||'':'';
  if(scale&&adc.dataset.sessionId!==controller.sessionId){
    adc.dataset.sessionId=controller.sessionId;
    adc.value=adc.defaultValue;
  }
  const moduleLlm=live&&kind===MODULE_LLM_EXAMPLE_ID;
  const moduleLlmAsr=$('browserModuleLlmAsr');
  if(moduleLlm&&moduleLlmAsr.dataset.sessionId!==controller.sessionId){
    const reply=$('browserModuleLlmReply');
    moduleLlmAsr.dataset.sessionId=controller.sessionId;
    moduleLlmAsr.value=moduleLlmAsr.defaultValue;
    reply.value=reply.defaultValue;
    run.moduleLlmAttached=false;
    run.moduleLlmStatus='';
  }
  const moduleLlmReady=moduleLlm&&controller.status==='running'&&!run.moduleLlmPending;
  $('browserModuleLlmPanel').hidden=!moduleLlm;
  $('browserModuleLlmAttach').disabled=!moduleLlmReady||!!run.moduleLlmAttached;
  $('browserModuleLlmDetach').disabled=$('browserModuleLlmSend').disabled=!moduleLlmReady||!run.moduleLlmAttached;
  $('browserModuleLlmStatus').textContent=moduleLlm?run.moduleLlmStatus||'':'';
  const env=live&&envBoard(kind);
  const envInput=$('browserEnvTemperature');
  $('browserEnvPanel').hidden=!env;
  $('browserEnvApply').disabled=!env||controller.status!=='running'||!!run?.envPending;
  if(env&&envInput.dataset.sessionId!==controller.sessionId){
    envInput.dataset.sessionId=controller.sessionId;
    envInput.value=envInput.defaultValue;
    $('browserEnvHumidity').value=$('browserEnvHumidity').defaultValue;
  }
  $('browserEnvStatus').textContent=env?run.envStatus||'':'';
  panel.hidden=!live||qrcode||!!faces||!!env||!!modbusRtuExample(kind)||usb||scale||fingerprint||moduleLlm||usbModule||driveModule||displayUnit||pwm||portB||serialSensor||thermal||uartUnit||sampling||portAUnit||[AUDIO_MODULE_ID,PDM_UNIT_ID].includes(kind)||!!moduleRadioAttachment(kind);
  panel.dataset.kind=live?kind:'';
  $('browserExampleDistanceControl').hidden=!live||kind!=='ultrasonic-i2c';
  input.disabled=!reading||controller.status!=='running'||!!run?.unitDistancePending;
  $('browserExampleTemperatureControl').hidden=!live||kind!==DUAL_KMETER_EXAMPLE_ID;
  temperature.disabled=!(reading?.kind===DUAL_KMETER_EXAMPLE_ID||meterAttached)||controller.status!=='running'||!!run?.unitTemperaturePending;

  if(!reading)delete input.dataset.sessionId;
  if(reading?.kind==='ultrasonic-i2c'&&input.dataset.sessionId!==controller.sessionId){
    input.value=String(reading.distanceMm);
    input.dataset.sessionId=controller.sessionId;
  }
  if(reading?.kind!==DUAL_KMETER_EXAMPLE_ID&&!meterAttached)delete temperature.dataset.sessionId;
  else if(temperature.dataset.sessionId!==controller.sessionId){
    temperature.value=reading?(reading.temperatureCentiC/100).toFixed(2):temperature.defaultValue;
    temperature.dataset.sessionId=controller.sessionId;
  }
  const text=reading?.kind==='ultrasonic-i2c'?`I²C 距离 ${reading.distanceMm} mm`
    : reading?.kind==='relay'?`Port B 继电器 · GPIO ${reading.level?'高电平':'低电平'}`
    : reading?.kind===DUAL_KMETER_EXAMPLE_ID?`M-Bus 温度 ${(reading.temperatureCentiC/100).toFixed(2)} °C`
    : live&&meterAttached?'Dual Kmeter 已接入 M-Bus I²C':live?'等待虚拟 Unit 状态':'';
  if(output.textContent!==text)output.textContent=text;
}
function updateBrowserGnssExample(run) {
  const controller=active(run)&&run.kind==='browser'?run.controller:null;
  const live=controller?.profile?.gnssExample&&['booting','running','paused'].includes(controller.status);
  const locked=!live||controller.status!=='running'||Boolean(run.gnssPending);
  $('browserGnssPanel').hidden=!live;
  $('browserGnssPositionA').disabled=locked;
  $('browserGnssPositionB').disabled=locked;
  $('browserGnssState').textContent=live&&run.gnssEpoch===controller.consoleEpoch ? run.gnssMessage : '';
}
function browserRadio(run) {
  const profile=run?.controller?.profile;
  const module=run?.moduleSource;
  if(module?.role&&module.attachment===profile?.unitExample&&module.protocol===profile.capRadioProtocol)
    return {...module,source:module};
  const sx=run?.sx1262Example&&profile?.sx1262Example===run.sx1262Example
    ? sx1262Examples.get(run.sx1262Example) : null;
  if(sx)return {...sx,source:sx1262Source(run.sx1262Example)};
  if(run?.cc1101Role&&profile?.capPeer)
    return {protocol:'cc1101',name:'CC1101 Cap',role:run.cc1101Role,source:cc1101Source(run.cc1101Role)};
  return null;
}
function closeBrowserRadioPair(run) {
  if(!run?.radioPair)return;
  const {connection}=run.radioPair;
  run.radioPair=null;
  connection?.close();
  run.radioMessage='';
}
function updateBrowserRadioPair(run) {
  const radio=active(run)?browserRadio(run):null;
  const controller=radio?run.controller:null;
  const live=controller&&['booting','running','paused'].includes(controller.status);
  if(!live||run.radioPair&&run.radioPair.epoch!==controller.consoleEpoch)closeBrowserRadioPair(run);
  const ready=live&&controller.status==='running';
  $('browserCc1101Panel').hidden=!live;
  $('browserRadioCapName').textContent=live?radio.name:'';
  $('browserCc1101Role').textContent=live?radioRoleLabel(radio.role):'';
  $('browserCc1101NewCode').disabled=$('browserCc1101Connect').disabled=!ready||!!run.radioPair;
  $('browserCc1101Code').disabled=!ready||!!run.radioPair;
  $('browserCc1101Disconnect').disabled=!run?.radioPair;
  $('browserCc1101State').textContent=live?run.radioMessage||'':'';
}
function connectBrowserRadioPair(){
  const run=state.run,controller=run?.controller;
  const radio=browserRadio(run);
  if(!active(run)||run.radioPair||!radio||controller.status!=='running')return;
  const isCc1101=radio.protocol==='cc1101';
  const isEsp32sim=controller instanceof PublicBrowserRuntime;
  const pair={epoch:controller.consoleEpoch};
  run.radioPair=pair;
  const labels={waiting:'等待另一标签页…',paired:'已配对',disconnected:'配对已断开',
    timeout:'接收端未确认，请重新配对。',unavailable:`无法读取 ${radio.name}，请重新启动。`,
    'receiver-rejected':'接收端暂未就绪。'};
  try{
    pair.connection=openQemuPeerPair({
      protocol:isEsp32sim?`esp32sim-${radio.protocol}`:radio.protocol,
      role:radio.role,code:$('browserCc1101Code').value,scope:root.pathname,
      ...(isEsp32sim?{maxFrameBytes:ESP32SIM_CAP_RADIO_MAX_BYTES}:{}),
      canUse:()=>active(run)&&run.radioPair===pair&&controller.status==='running'&&controller.consoleEpoch===pair.epoch,
      readState:async()=>{
        if(isEsp32sim)return controller.readCapRadioPeerState();
        if(isCc1101){
          const model=await controller.readCc1101PeerState();
          return radio.role==='rx' ? {epoch:model.reset_epoch,armed:model.rx_armed} :
            {epoch:model.reset_epoch,sequence:model.tx_sequence,frameHex:model.tx_fifo_hex};
        }
        const model=await controller.readSx1262PeerState();
        return radio.role==='rx' ? {epoch:model.reset_edges,armed:qemuSx1262ReceiveArmed(model)} :
          {epoch:model.reset_edges,sequence:model.tx_sequence,frameHex:model.tx_hex};
      },
      validateFrame:isEsp32sim?frameHex=>validEsp32simCapRadioFrame(frameHex,radio.protocol):
        isCc1101?validCc1101PeerFrame:validSx1262PeerPacket,
      receiveFrame:frameHex=>controller.input(isEsp32sim?{type:'cap-radio-frame',frameHex}:
        isCc1101?{type:'cc1101-peer-frame',frameHex}:{type:'sx1262-peer-packet',packetHex:frameHex}),
      onStatus:({state:phase,accepted})=>{
        if(!active(run)||run.radioPair!==pair)return;
        if(['disconnected','timeout','unavailable'].includes(phase))run.radioPair=null;
        run.radioMessage=accepted?`${labels[phase]} · 已转交 ${accepted} 帧`:labels[phase];
        updateBrowserRadioPair(run);
      },
    });
  }catch(cause){
    run.radioPair=null;
    run.radioMessage=cause.message;
    updateBrowserRadioPair(run);
  }
}
function updateUIFlowCloudStatus(session) {
  const run = state.run;
  renderUIFlowCloudStatus($('uiflowCloudStatus'), session, {cloudExpected: !!run?.cloudStartup});
  renderUIFlowPushDownload({
    panel: $('uiflowPushDownload'), toggle: $('uiflowPushDownloadSwitch'),
    enableHint: $('uiflowPushDownloadEnable'), retry: $('uiflowPushDownloadRetry'),
  }, run?.kind === 'service' && !run.stopping ? session : null, run?.pushDownloadPending);
}

async function setUIFlowPushDownload(enabled) {
  const run = state.run;
  const controller = run?.controller;
  const session = controller?.current;
  const id = session?.session_id;
  if (run?.kind !== 'service' || run.stopping || run.pushDownloadPending
      || session?.state !== 'running' || typeof session.uiflow_push_download !== 'boolean') return;
  const current = () => active(run) && controller.current?.session_id === id;
  run.pushDownloadPending = true;
  updateUIFlowCloudStatus(session);
  try {
    const receipt = await controller.service.setUIFlowPushDownload(id, enabled);
    if (receipt?.session_id !== id || receipt.uiflow_push_download !== enabled)
      throw new Error('服务未确认 UIFlow 推送下载开关状态。');
    if (current() && controller.current.state === 'running'
        && typeof controller.current.uiflow_push_download === 'boolean') {
      controller.current.uiflow_push_download = enabled;
      if (enabled) delete controller.current.uiflow_push_download_blocked;
    }
  } catch (cause) {
    if (current()) error(cause, {stage: true});
  } finally {
    run.pushDownloadPending = false;
    if (current()) updateUIFlowCloudStatus(controller.current);
  }
}

function status(status, detail, session = state.run?.controller?.current) {
  updateChainControls();
  const labels = {
    loading: '正在加载固件',
    booting: '设备启动中',
    provisioning: '正在创建设备',
    flashing: '正在写入固件',
    running: '固件运行中',
    paused: '固件已暂停',
    sleeping: '设备睡眠中',
    stopped: '运行已停止',
    stopping: '正在停止会话',
    stop_pending: '停止结果未确认',
    error: '运行未完成',
    model: '模型预览',
  };
  const badge = $('runtimeStatus');
  if (badge.dataset.status !== status) {
    badge.replaceChildren(node('i'), document.createTextNode(state.embedLabels?.[status] || labels[status] || status));
    badge.dataset.status = status;
  }
  if (state.embedMode || state.docsNetworkKind !== undefined) {
    const fixture = state.run?.controller?.receipt?.networkFixture;
    $('embedNetwork').hidden = !['running', 'paused'].includes(status)
      || ![WIFI_NTP_FIXTURE, ARDUINO_RTC_EXAMPLE_ID].includes(fixture);
  }
  const embedStatus = {loading:'booting', booting:'booting', running:'running', stopped:'stopped', error:'error'}[status];
  if (embedStatus) reportEmbedStatus(embedStatus, detail || labels[status]);
  if (detail) $('frameStatus').textContent = detail;
  updateUIFlowCloudStatus(session);
  updatePythonControls(status);
  $('pauseBtn').hidden = !state.run || state.run.kind !== 'browser' || !['running', 'paused'].includes(status);
  $('pauseBtn').textContent = status === 'paused' ? '继续' : '暂停';
  $('nativeScreenBtn').hidden = state.selected?.id === 'corep4x' || !(state.run?.controller?.profile?.display && (state.run.controller instanceof PublicQemuRuntime || state.run.controller instanceof PublicBrowserRuntime));
  $('browserPirPanel').hidden = !(state.run?.controller instanceof PublicQemuRuntime && !!state.run.controller.profile?.inputs.pir);
  $('browserPir').disabled = status !== 'running';
  updateBrowserUnitExample(state.run);
  updateBrowserGnssExample(state.run);
  updateBrowserRadioPair(state.run);
  updateBrowserEvidence();
  updateNativeRecoveryControls();
}
const pythonPhases={connecting:'正在连接 MicroPython…',uploading:'正在传输代码…',running:'代码正在运行',complete:'运行完成',error:'代码执行出现异常',interrupted:'已中断',failed:'运行未完成',noRepl:'当前固件未响应网页 MicroPython REPL 握手'};
function browserEditor(controller) {
  if (controller instanceof PublicQemuRuntime) return controller.profile?.inputs.uart;
  return controller instanceof PublicBrowserRuntime && Boolean(controller.receipt?.uiflowWorkbench || controller.receipt?.stockRepl);
}
function pythonUnavailableReason() {
  const device=state.selected;
  if (state.run?.cloudStartup || state.run?.controller?.current?.uiflow_startup?.mode==='cloud')
    return '官方 UIFlow2 云端配对模式：在设备屏幕查看配对码，完成绑定后通过 UIFlow 编程。网页编辑器请另选“本地 MicroPython 编程”。';
  if (state.run?.kind==='service') return '当前固件未启用网页编程。选择“本地 MicroPython 编程”后重新启动。';
  if (lane()==='service'&&serviceProgrammingDevice()) return '启动本地 MicroPython 编程环境后即可运行代码';
  if(device?.uiflow2?.supported===false)return '此型号不支持 UIFlow2，当前网页编程不可用';
  if(device?.visual_only || (state.config.browser_runtime_engine==='qemu-wasm'&&device?.browser_only&&!browserProfile(device.id)))
    return '当前浏览器仅提供此型号的模型预览，不能运行网页代码';
  if(state.browserUnavailableReason||state.config.browser_board_execution!==true)return '本站浏览器运行暂不可用，可浏览模型或连接仿真服务';
  if(!browserProfile(device?.id))return '此型号尚未取得浏览器运行准入，网页编程不可用';
  return '启动浏览器中的本地 MicroPython 编程环境后即可运行';
}
function updateStageFirmwareNotice(currentStatus, uiflowReady) {
  const starting = ['loading', 'provisioning', 'flashing', 'booting'].includes(currentStatus);
  const cloud=state.run?.cloudStartup || state.run?.controller?.current?.uiflow_startup?.mode==='cloud';
  const cloudWaiting=cloud&&currentStatus==='running'&&!state.run?.controller?.frameReady;
  const phase = cloud&&(starting||cloudWaiting) ? 'cloud-starting' : starting ? 'starting' : currentStatus === 'running' && uiflowReady ? 'ready' : '';
  const notice = $('stageFirmwareNotice');
  if (notice.dataset.phase === phase) return;
  notice.dataset.phase = phase;
  notice.hidden = !phase;
  $('stageFirmwareTitle').textContent = phase==='cloud-starting' ? '正在启动官方 UIFlow2' : starting ? '正在启动固件' : phase ? 'MicroPython 已就绪' : '';
  const readyDetail = state.selected?.display
    ? '现在可以运行 MicroPython。程序绘图后，设备屏幕会更新。'
    : '现在可以运行 MicroPython，并在下方查看代码输出。';
  $('stageFirmwareDetail').textContent = phase==='cloud-starting' ? '正在等待设备画面。联网与配对状态以固件屏幕和串口为准。' : starting ? '正在准备设备，请稍候。' : phase ? readyDetail : '';
  $('stageFirmwareEditor').hidden = phase !== 'ready';
}
function updatePythonControls(currentStatus=state.run?.controller?.status || state.run?.controller?.current?.state) {
  const run=state.run, native=active(run)&&run.kind==='service'&&!!run.python;
  const browserUsb=active(run)&&run.controller instanceof PublicQemuRuntime&&run.controller.receipt?.usbSerialJtag;
  if (browserUsb) showSerialView(run.controller.serialView());
  else if (!active(run) || run.kind !== 'service' || !run.controller.current) $('serialChannel').disabled = true;
  const supported=active(run)&&(run.kind==='browser' ? browserEditor(run.controller) : native&&(run.python.ready||run.python.busy));
  const receipt=run?.controller?.receipt;
  const programming=!!receipt?.uiflowWorkbench&&receipt.deviceId===state.selected?.id
    &&!!getUIFlowWorkbenchFirmware(state.workbenchProfiles,receipt.deviceId,receipt.firmwareSha256);
  const resource=run?.preparingResource, network=run?.preparingNetwork;
  const pythonBusy=!!run?.python?.busy,busy=pythonBusy||!!run?.serialSending||!!run?.loadingExample||!!resource||!!network;
  const replace=pythonBusy&&run.python.canReplace===true&&run.pythonPhase==='running';
  const fixtureId=receipt?.networkFixture;
  const modbusTcp=fixtureId===MODBUS_TCP_SERVER_EXAMPLE_ID;
  const httpData=fixtureId===LABEL_PLUS_EXAMPLE_ID;
  const tcpPeer=active(run)&&run.kind==='browser'&&(usesTextTcpPeer(fixtureId)||modbusTcp||httpData);
  const tcpInput=$('browserTcpPeerText');
  const peerReady=tcpPeer&&pythonBusy&&run.pythonPhase==='running'&&!run.tcpPeerPending;
  $('browserTcpPeerPanel').hidden=!tcpPeer;
  $('browserTcpPeerTextLabel').hidden=tcpInput.hidden=$('browserTcpPeerSend').hidden=modbusTcp;
  $('browserTcpPeerTextLabel').textContent=httpData?'虚拟 HTTP 响应数据':'虚拟 TCP 客户端';
  tcpInput.maxLength=httpData?32:64;
  $('browserTcpPeerSend').textContent=httpData?'设置数据':'发送';
  $('browserTcpPeerSend').disabled=!peerReady||modbusTcp;
  $('browserModbusTcpRead').hidden=$('browserModbusTcpWrite').hidden=!modbusTcp;
  $('browserModbusTcpRead').disabled=$('browserModbusTcpWrite').disabled=!peerReady||!modbusTcp;
  $('browserTcpPeerStatus').textContent=tcpPeer?run.tcpPeerStatus||'':'';
  if(tcpPeer&&tcpInput.dataset.sessionId!==run.controller.sessionId){
    tcpInput.dataset.sessionId=run.controller.sessionId;
    tcpInput.value='';
  }
  $('pythonRunBtn').disabled=!supported||currentStatus!=='running'||busy&&!replace;
  if (state.embed) {
    const codeReady = !!(programming && supported && currentStatus === 'running');
    if (codeReady !== state.embed.codeReady) {
      state.embed.codeReady = codeReady;
      if (codeReady) reportEmbedStatus('running', 'MicroPython ready');
    }
  }
  const exampleButton=$('loadWorkbenchExampleBtn');
  const radio=browserRadio(run);
  const fixture=programming&&networkFixtureSource(receipt.networkFixture);
  const meter=programming&&receipt.unitExample===DUAL_KMETER_EXAMPLE_ID&&run.dualKmeterSource;
  const usb=programming&&receipt.unitExample===run.usbHidId&&run.usbHidSource;
  const rtu=programming&&receipt.unitExample===run.modbusId&&run.modbusSource;
  const module=programming&&run.moduleSource&&receipt.unitExample===(run.moduleSource.attachment||QRCODE_MODULE_ID);
  exampleButton.hidden=!(programming&&receipt.uiflowWorkbench.exampleId===drawingExampleId||radio?.source||meter||module||rtu||fixture||usb);
  exampleButton.textContent=usb?`载入 ${usb.name} 官方例程`:fixture?`载入 ${fixture.name} 官方例程`:rtu?`载入 ${rtu.name} 官方例程`:module?`载入 ${run.moduleSource.name||'QRCode Module'} 官方例程`:meter?'载入 Dual Kmeter 官方例程'
    :radio?.source?`载入 ${radio.protocol==='cc1101'?'CC1101':radio.name} 官方例程`:'载入绘图例程';
  exampleButton.disabled=currentStatus!=='running'||busy;
  $('pythonInterruptBtn').disabled=!supported||currentStatus!=='running'||!!resource||!!network||!pythonBusy||run.pythonPhase!=='running'||run.python?.canInterrupt===false;
  $('pythonInterruptBtn').title=run?.python?.canInterrupt===false?'此旧会话不提供中断；新建 UIFlow 编程环境可使用中断。':'';
  $('pauseBtn').disabled=!!resource||!!network||!!run?.serialSending||pythonBusy&&run.pythonPhase!=='running';
  const usbReceiveOnly=browserUsb&&run.controller.serialChannel==='usb-serial-jtag';
  $('serialInput').disabled=$('serialSendBtn').disabled=!!native||!supported||currentStatus!=='running'||busy||!!usbReceiveOnly;
  if(native&&!supported)$('pythonStatus').textContent='正在同步服务中的 UIFlow 编程环境…';
  else if(!supported)$('pythonStatus').textContent=pythonUnavailableReason();
  else if(currentStatus==='paused')$('pythonStatus').textContent='设备已暂停，请先继续';
  else if(currentStatus==='error')$('pythonStatus').textContent='设备运行未完成，请停止或重新启动';
  else if(currentStatus==='sleeping')$('pythonStatus').textContent='设备已休眠，请唤醒后运行代码';
  else if(currentStatus==='booting')$('pythonStatus').textContent=programming?'正在启动 MicroPython…':'正在启动固件…';
  else if(currentStatus==='running')$('pythonStatus').textContent=network?'正在连接本次会话的虚拟网络…':resource?`正在准备官方例程素材${resource.progress === undefined ? '…' : ` · ${resource.progress}%`}`:
    pythonPhases[run.pythonPhase]||(native||programming?'MicroPython 已就绪':'当前固件的 MicroPython REPL 未验证，运行代码时尝试连接');
  const readyWorkbench = currentStatus === 'running' && supported && (programming || (native && run.owned !== false && run.python.ready));
  updateStageFirmwareNotice($('runtimeStatus').dataset.status, readyWorkbench && !busy && !run.pythonPhase);
}
async function loadWorkbenchExample() {
  const run=state.run,button=$('loadWorkbenchExampleBtn');
  if(!active(run)||button.hidden||button.disabled)return;
  const receipt=run.controller.receipt;
  const exampleSource=networkFixtureSource(receipt.networkFixture)||run.usbHidSource||run.modbusSource||run.moduleSource||browserRadio(run)?.source||(receipt.unitExample===DUAL_KMETER_EXAMPLE_ID
    ? run.dualKmeterSource : drawingExample(receipt.deviceId)?.source);
  if(!exampleSource)return;
  const editor=$('pythonSource'), previous=editor.value, epoch=run.controller.consoleEpoch;
  run.loadingExample=true;
  const signal=state.abort?.signal;
  let failure;
  updatePythonControls();
  try {
    const {path,sha256,bytes}=exampleSource;
    const url=exampleSource.url||assetUrl('platform/runtime/qemu-probe/fixture/'+path.split('/').at(-1),root);
    const asset=await loadVerifiedRuntimeAsset(url,{signal,expectedSha256:sha256,expectedBytes:bytes,maxBytes:bytes});
    if(!active(run)||signal?.aborted||run.controller.consoleEpoch!==epoch)return;
    if(editor.value!==previous)throw new Error('编辑器内容已变化，请再次载入例程。');
    editor.value=new TextDecoder('utf-8',{fatal:true}).decode(asset.bytes);
    editor.focus();
  } catch(cause) {
    failure=cause;
  } finally {
    run.loadingExample=false;
    if(active(run)){
      updatePythonControls();
      if(failure&&!signal?.aborted)$('pythonStatus').textContent=failure.message;
    }
  }
}
async function runPython() {
  const run=state.run;
  if(!active(run)||$('pythonRunBtn').disabled||(!run.python&&!browserEditor(run.controller)))return;
  run.python ||= new PublicMicroPythonRunner(run.controller);
  if(run.preparingVirtualMic||run.preparingNetwork||run.python.busy&&!(run.python.canReplace===true&&run.pythonPhase==='running')||run.serialSending||run.loadingExample)return;
  const epoch=run.controller.consoleEpoch, click=run.pythonClick=(run.pythonClick||0)+1;
  const current=()=>active(run)&&run.pythonClick===click&&run.controller.consoleEpoch===epoch;
  $('pythonOutput').textContent='';
  const code=$('pythonSource').value;
  let releaseMic;
  try {
    if(usesExampleStation(run.controller.receipt?.networkFixture)&&run.networkEpoch!==epoch){
      run.preparingNetwork=true;
      updatePythonControls();
      try {
        const {stdout,stderr}=await run.python.run(NETWORK_STATION_PREP,{signal:state.abort?.signal,timeoutMs:90000});
        if(!current())return;
        if(stderr||!/M5_FIXTURE_STA 10\.0\.2\.15/.test(stdout))throw new Error('无法连接虚拟网络。');
        if (run.controller.receipt.networkFixture === MQTT_SSL_EXAMPLE_ID) {
          await importWorkbenchFixtureCa(run.controller.fixtureCertificate, run.python, {signal:state.abort?.signal,current});
          if(!current())return;
        }
        run.networkEpoch=epoch;
      } finally {
        run.preparingNetwork=false;
      }
    }
    const resources = run.controller.editorResources?.(code);
    if (resources?.length) {
      const preparing = run.preparingResource = {};
      updatePythonControls();
      try {
        for (const [index, resource] of resources.entries()) {
          await importWorkbenchResource(resource, run.python, {signal:state.abort?.signal, current,
            onProgress:progress=>{
              preparing.progress = Math.round((100 * index + progress) / resources.length);
              if (current()) updatePythonControls();
            }});
        }
      } finally {
        if (run.preparingResource === preparing) run.preparingResource = null;
      }
      if (!current()) return;
    }
    if (run.controller.receipt?.audio?.example === 'mic') {
      run.preparingVirtualMic = true;
      try { releaseMic = await run.controller.armVirtualMic(code); }
      finally { run.preparingVirtualMic = false; }
      if (!current()) return;
    }
    await run.python.run(code,{
      onPhase:phase=>{if(current()){run.pythonPhase=phase;$('pythonStatus').textContent=pythonPhases[phase];updatePythonControls();}},
      onOutput:text=>{if(current()){const out=$('pythonOutput');out.textContent=(out.textContent+text).slice(-65536);out.scrollTop=out.scrollHeight;}},
    });
  }catch(cause){if(current()){
    run.pythonPhase=cause.code==='micropython_repl_timeout'?'noRepl':'failed';
    $('pythonStatus').textContent=pythonPhases[run.pythonPhase];
    $('pythonOutput').textContent+=`\n${cause.message}`;
  }}finally{
    if (releaseMic) await releaseMic().catch(cause => { if (current() && cause.name !== 'AbortError') error(cause); });
    if(current())updatePythonControls();
  }
}
function browserAudioExample() {
  const profile = browserProfile(state.selected?.id);
  const moduleAudio = source()==='reference'&&[AUDIO_MODULE_ID,PDM_UNIT_ID].includes(reference()?.moduleSource?.attachment);
  if ((moduleAudio || profile?.referenceSha256 || profile?.speaker) && lane() === 'browser') return 'speaker';
  if (state.config.browser_cores3_audio !== true || state.selected?.id !== 'cores3' || lane() !== 'browser') return null;
  if (source() === 'reference' && $('referenceExample').value === 'uiflow' && reference()?.sha256 === CORES3_MIC_FIRMWARE_SHA) return 'mic';
  if (source() === 'local' && state.config.browser_sd_examples?.some(row =>
    row.device === 'cores3' && row.firmware_sha256 === CORES3_WAV_SHA && row.sha256 === CORES3_WAV_SD_SHA)) return 'wav';
  return null;
}
function chainSession() {
  const controller = state.run?.controller;
  if (controller instanceof PublicBrowserRuntime) {
    return controller.profile?.deviceId === 'chain-captain' && controller.status === 'running';
  }
  const session = state.run?.controller?.current;
  return session?.device_id === 'chain-captain' && session.runtime === 'esp32sim' &&
    session.state === 'running';
}
function updateChainControls() {
  const ready = chainSession();
  $('chainSend').disabled = !ready;
  $('chainUnavailable').hidden = ready;
}
function renderChainFields() {
  const labels = {count: '计数', delta: '增量', button: '按键', x: 'X', y: 'Y', value: '数值', mm: '距离（mm）'};
  const fields = Object.entries(CHAIN_INPUT_FIELDS[$('chainAccessory').value]);
  $('chainFields').replaceChildren(...fields.map(([name, [min, max]]) => {
    const label = node('label', 'public-label', labels[name] || name);
    const input = node('input', 'public-field');
    Object.assign(input, {name, type: 'number', min, max, step: 1, value: 0, required: true});
    label.append(input);
    return label;
  }));
}
function updateCapability() {
  $('chainPanel').hidden = state.selected?.id !== 'chain-captain';
  updateChainControls();
  const device = state.selected,
    mode = $('runtimeMode').value,
    selectedLane = lane(),
    supported = !!browserFirmwareAvailability(startupReferences(device)),
    modelOnly = device?.visual_only || (state.config.browser_runtime_engine==='qemu-wasm'&&device?.browser_only&&!supported);
  $('capabilityTitle').textContent =
    selectedLane === 'browser'
      ? '浏览器本地运行'
      : selectedLane === 'service'
        ? '通过仿真服务运行'
        : selectedLane === 'model'
          ? '仅浏览模型'
          : modelOnly
            ? '仅浏览模型'
            : supported
              ? '请选择浏览器运行'
              : '此设备需要仿真服务';
  $('capabilityText').textContent =
    selectedLane === 'browser'
      ? device?.id === 'corep4x'
        ? '固件在当前浏览器中执行，支持最多五个同时触点。'
        : '固件在当前浏览器中执行，屏幕与串口来自模拟器。不同固件的兼容性仍有边界。'
      : selectedLane === 'service'
        ? device?.id === 'corep4x'
          ? '固件运行在设备服务中，板级 contact 命令支持最多五个带索引的触点。'
          : '固件运行在你连接的原生设备服务中，画面与输入绑定本次会话。'
        : selectedLane === 'model'
          ? '可旋转、缩放并探索模型；本模式不执行固件。'
          : modelOnly
            ? '当前浏览器尚未接入本型号的固件运行。可旋转、缩放并探索模型。'
            : '现在可以浏览 3D 模型。连接兼容服务后，可启动此设备的固件。';
  if (selectedLane === 'browser' && state.config.browser_runtime_engine==='qemu-wasm') {
    let p=browserProfile(device?.id);
    const runningProfile=active(state.run)&&state.run.controller instanceof PublicQemuRuntime
      ?state.run.controller.profile:null;
    const referenceHash=source()==='reference'?reference(device)?.sha256:null;
    if (runningProfile?.deviceId===device?.id) p=runningProfile;
    else if (p&&referenceHash) p=resolveQemuFirmwareProfile(p,referenceHash);
    const wallclock=p?.firmwareVariant?.schedulerCandidate==='sdk-python-single-schedule-v1';
    $('capabilityText').textContent=`C/QEMU 在浏览器执行 ${device.name}。${p?.admission==='candidate'?'候选预览，尚未公开准入。':''}${wallclock?'本示例采用正常时钟和 LVGL 调度候选修复。':p?.clockDivisor>1?`虚拟时间与看门狗按 1/${p.clockDivisor} 慢放。`:'采用正常虚拟时钟。'}刷新不保存 Flash。`;
    if (p?.display===null) $('capabilityText').textContent += '无屏设备，RGB 与按键状态从本次模拟器读取。';
  }
  if (selectedLane === 'browser' && source() === 'reference' && $('referenceExample').value === 'uiflow'
      && startupReferences(device).stockUIFlow) {
    $('capabilityText').textContent = '官方 UIFlow2 在浏览器中本地启动。此固件的默认配网与云端连接需要原生设备服务。';
  }
  if (!selectedLane && (mode === 'auto' || mode === 'browser') && state.browserUnavailableReason) {
    $('capabilityTitle').textContent = '浏览器运行不可用';
    $('capabilityText').textContent = state.browserUnavailableReason;
  }
  // Same project URL in a top-level tab, where the Service Worker can isolate.
  if (source()==='reference' && $('referenceExample').value==='uiflow-cloud') {
    $('capabilityTitle').textContent=selectedLane==='service'?'官方 UIFlow2 · 原生服务运行':'云端配对需要原生设备服务';
    $('capabilityText').textContent=selectedLane==='service'
      ? '设备运行官方启动界面，并自行连接 UIFlow 云端。配对状态请查看设备屏幕。'
      : '请连接支持此型号云端启动的服务并选择自动或服务运行；浏览器编程请选择“本地 MicroPython 编程”。';
  }
  if(source()==='reference'&&$('referenceExample').value===drawingExampleId&&mode==='service'){
    $('capabilityTitle').textContent='绘图例程需要浏览器运行';
    $('capabilityText').textContent='请选择浏览器运行，或切换到支持仿真服务的启动环境。';
  }
  if(source()==='reference'&&$('referenceExample').value===DUAL_KMETER_EXAMPLE_ID&&mode==='service'){
    $('capabilityTitle').textContent='Dual Kmeter 例程需要浏览器运行';
    $('capabilityText').textContent='请选择浏览器运行方式。';
  }
  if(source()==='reference'&&$('referenceExample').value===GNSS_EXAMPLE_ID&&mode==='service'){
    $('capabilityTitle').textContent='LoRa Cap 定位例程需要浏览器运行';
    $('capabilityText').textContent='请选择浏览器运行，再载入官方 GPS 例程。';
  }
  if(source()==='reference'&&(cc1101Role()||sx1262Examples.has(selectedSx1262()))&&mode==='service'){
    $('capabilityTitle').textContent=`${sx1262Examples.get(selectedSx1262())?.name||'CC1101'} 配对需要浏览器运行`;
    $('capabilityText').textContent='请选择浏览器运行，并在另一标签页启动另一角色。';
  }
  if (selectedAttachments().length && !['service','model'].includes(selectedLane)) {
    $('capabilityTitle').textContent = '所选 Unit 需要服务运行';
    $('capabilityText').textContent = '浏览器内核尚未接入这些 Unit。请选择自动或服务运行，或取消已连接的 Unit。';
  }
  const assembly=state.picker?.snapshot?.(),invalidAssembly=assembly?.valid===false;
  if(invalidAssembly){
    $('capabilityTitle').textContent='请调整 Unit 连线';
    $('capabilityText').textContent=assembly.issues?.[0]?.message||'当前装配草稿与设备接口不兼容。';
  }
  const inputNeeded = selectedLane === 'browser' && missingBrowserFirmware();
  const upload = inputNeeded && startupReferences(device).upload;
  if (upload && !invalidAssembly) {
    $('capabilityTitle').textContent = uploadBrowserLabel;
    $('capabilityText').textContent = `已验证固件 ${upload.name} · SHA-256 ${upload.sha256}`;
  }
  const recoveryNotice = nativeFallbackNotice();
  if (recoveryNotice && (selectedLane === 'browser' || !selectedLane))
    $('capabilityText').textContent += ` ${recoveryNotice}`;
  const serviceReference = source() === 'reference' && reference(device);
  $('serviceNetworkOption').hidden = selectedLane !== 'service' || !serviceDefaultStation(device?.id)
    || !!serviceReference?.nativeCloud;
  $('serviceNetworkEnabled').disabled = state.busy;
  $('openServiceBtn').hidden = !!selectedLane || !!modelOnly || mode === 'browser';
  $('startBtn').disabled = state.busy || (state.stopUnconfirmed && !(selectedLane === 'browser' && canKeepNativeRecovery()))
    || invalidAssembly || !device || !state.shell || !selectedLane || inputNeeded;
  $('embedResetBtn').disabled = $('startBtn').disabled || !state.run;
  updateNativeRecoveryControls();
  updateNativeRecoveryStage();
  $('startBtn').textContent = state.embedMode ? state.embedLabels.run :
    selectedLane === 'model' ? '浏览设备模型 →' : state.busy ? '正在加载…' : state.run ? '重新运行 →' : '开始运行 →';
  $('cancelLoadBtn').hidden = !state.busy;
  const audioExample = browserAudioExample();
  $('browserAudioSetting').hidden = !audioExample;
  const micEnabled = state.config.browser_runtime_engine === 'esp32sim' && state.run?.kind === 'browser'
    && state.run.controller.status === 'running' && state.run.controller.profile?.inputs?.microphone;
  $('browserMicSetting').hidden = !micEnabled;
  const cameraEnabled = state.config.browser_runtime_engine === 'esp32sim' && state.run?.kind === 'browser'
    && state.run.controller.status === 'running' && state.run.controller.profile?.inputs?.camera;
  $('browserCameraInput').hidden = !cameraEnabled;
  if (cameraEnabled) $('browserCameraPanel').hidden = false;
  $('browserImagePlusSetting').hidden = selectedLane !== 'browser' || reference()?.networkFixture !== IMAGEPLUS_HTTPS_EXAMPLE_ID;
  $('browserImagePlusDownload').href = IMAGEPLUS_PEER_IMAGE.url;
  $('browserImagePlusFile').disabled = state.busy;
  $('browserSidecarSetting').hidden = selectedLane !== 'browser' || device?.id !== 'tab5'
    || state.config.browser_runtime_engine !== 'esp32sim';
  $('browserSidecarFile').disabled = state.busy;
  $('browserAudioOptIn').disabled = state.busy;
  if (!audioExample) $('browserAudioOptIn').checked = false;
  $('browserAudioHelp').textContent = audioExample === 'speaker' ? '播放虚拟设备扬声器的 PCM 输出。' : audioExample === 'mic'
    ? '仅原始官方麦克风 Python 例程使用合成测试音。'
    : '需要原始 Arduino WAV 固件和匹配的示例 microSD 素材。';
  $('addSelectedUnitBtn').disabled = unitAddDisabled();
  const identitySupported=serviceCloudIdentity();
  $('cloudIdentityFields').hidden = source() !== 'reference' || !reference()?.nativeCloud || selectedLane !== 'service' || !identitySupported;
  $('cloudIdentityMac').disabled = state.busy || !!state.run || !identitySupported;
}
const devicePickerStorageKey = 'm5stack-device-picker-v1';
const deviceGrouping = $('deviceGrouping');
const deviceLibrary = $('deviceLibrary');
const desktopPickerViewport = globalThis.matchMedia?.('(min-width: 1024px)');
const desktopDeviceSummary = $('desktopDeviceSummary');
const devicePickerDialog = $('devicePickerDialog');
const devicePickerFailure = $('devicePickerFailure');
let devicePickerRetry = null;
const openDevicePickerButton = $('openDevicePicker');
const deviceLibraryContent = $('deviceLibraryContent');
let pickerPreferences = {};
try {
  pickerPreferences = JSON.parse(localStorage.getItem(devicePickerStorageKey)) || {};
} catch {}
const validGroups = [...deviceGrouping.options].map(option => option.value);
deviceGrouping.value = validGroups.includes(pickerPreferences.mode) ? pickerPreferences.mode : 'series';
let recentDevices = Array.isArray(pickerPreferences.recent)
  ? [...new Set(pickerPreferences.recent.filter(id => typeof id === 'string'))].slice(0, 5) : [];
let desktopPickerExpanded = pickerPreferences.expanded === true;
let activeDeviceGroup = '';
let deviceThumbnails = {};

function saveDevicePicker() {
  try {
    localStorage.setItem(devicePickerStorageKey, JSON.stringify({
      mode: deviceGrouping.value,
      recent: recentDevices,
      expanded: desktopPickerExpanded,
    }));
  } catch {}
}

function openDevicePicker() {
  if (desktopDeviceSummary.hidden || devicePickerDialog.open) return;
  const rootElement = document.documentElement;
  rootElement.style.setProperty('--device-picker-scroll-gutter', `${innerWidth - rootElement.clientWidth}px`);
  devicePickerDialog.showModal();
  openDevicePickerButton.setAttribute('aria-expanded', 'true');
  $('search').focus({preventScroll: true});
  desktopPickerExpanded = true;
  saveDevicePicker();
}

function clearDevicePickerFailure() {
  devicePickerRetry = null;
  devicePickerFailure.hidden = true;
  $('devicePickerError').textContent = '';
}

function closeDevicePicker() {
  desktopPickerExpanded = false;
  saveDevicePicker();
  if (!devicePickerDialog.open) return;
  devicePickerDialog.close();
  clearDevicePickerFailure();
  openDevicePickerButton.setAttribute('aria-expanded', 'false');
  openDevicePickerButton.focus({preventScroll: true});
  const bounds = openDevicePickerButton.getBoundingClientRect();
  if (bounds.top < 0 || bounds.bottom > innerHeight)
    openDevicePickerButton.scrollIntoView({block: 'nearest'});
}

function syncDevicePickerLayout() {
  const desktop = !!desktopPickerViewport?.matches && !!state.selected && !state.embedMode;
  if (desktop === !desktopDeviceSummary.hidden) return;
  const restoreFocus = devicePickerDialog.open || desktopDeviceSummary.contains(document.activeElement);
  const inlinePickerFocused = deviceLibrary.contains(document.activeElement);
  desktopDeviceSummary.hidden = !desktop;
  deviceLibrary.hidden = desktop;
  if (desktop) {
    $('devicePickerDialogPanel').append(deviceLibraryContent);
    if (desktopPickerExpanded) openDevicePicker();
    else if (inlinePickerFocused) openDevicePickerButton.focus({preventScroll: true});
  } else {
    if (devicePickerDialog.open) {
      devicePickerDialog.close();
      clearDevicePickerFailure();
    }
    openDevicePickerButton.setAttribute('aria-expanded', 'false');
    deviceLibrary.append(deviceLibraryContent);
    deviceLibrary.open = !matchMedia('(max-width: 800px)').matches;
    if (restoreFocus) $('deviceLibrarySummary').focus({preventScroll: true});
  }
}

desktopPickerViewport?.addEventListener('change', syncDevicePickerLayout);
openDevicePickerButton.addEventListener('click', openDevicePicker);
$('closeDevicePicker').addEventListener('click', closeDevicePicker);
devicePickerDialog.addEventListener('cancel', event => {
  event.preventDefault();
  closeDevicePicker();
});
devicePickerDialog.addEventListener('click', event => {
  if (event.target === devicePickerDialog) closeDevicePicker();
});
devicePickerDialog.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || event.isComposing) return;
  event.preventDefault();
  closeDevicePicker();
}, {capture: true});
devicePickerDialog.addEventListener('keydown', event => {
  if (event.key !== 'Tab' || event.defaultPrevented) return;
  const controls = [...devicePickerDialog.querySelectorAll('button, input, select')]
    .filter(control => !control.disabled && control.tabIndex >= 0 && control.getClientRects().length);
  const first = controls[0];
  const last = controls.at(-1);
  if (document.activeElement !== (event.shiftKey ? first : last)) return;
  event.preventDefault();
  (event.shiftKey ? last : first).focus();
});
document.addEventListener('keydown', event => {
  if (event.key !== '/' || event.defaultPrevented || event.repeat || event.isComposing ||
      event.ctrlKey || event.altKey || event.metaKey || desktopDeviceSummary.hidden || devicePickerDialog.open ||
      event.target.closest?.('input, select, textarea, [contenteditable], #deviceMount, #rawFrameCanvas, #serialDrawer')) return;
  event.preventDefault();
  openDevicePicker();
});

$('retryDevicePicker').addEventListener('click', () => {
  if (devicePickerRetry) chooseDevice(devicePickerRetry);
});

function rememberDevice(id) {
  recentDevices = [id, ...recentDevices.filter(recent => recent !== id)].slice(0, 5);
  saveDevicePicker();
}

function chooseDevice(device) {
  if (devicePickerRetry && devicePickerRetry !== device) clearDevicePickerFailure();
  const pending = selectDevice(device.id, {fromPicker: true});
  const selection = state.selection;
  void pending.catch(cause => {
    if (selection !== state.selection || cause?.name === 'AbortError') return;
    if (!devicePickerDialog.open) {
      error(cause);
      return;
    }
    devicePickerRetry = device;
    devicePickerFailure.hidden = false;
    $('devicePickerError').textContent = cause?.message || String(cause);
    devicePickerFailure.scrollIntoView({block: 'nearest'});
  });
}

function renderDeviceChoice(device, compact = false) {
  const item = node('button', compact ? 'device-recent-choice' : 'device-choice');
  item.type = 'button';
  item.dataset.deviceId = device.id;
  item.setAttribute('aria-pressed', String(state.selected?.id === device.id));
  item.addEventListener('click', () => chooseDevice(device));
  if (compact) {
    item.textContent = device.name;
    return item;
  }

  item.append(...deviceChoiceDetails(device));
  return item;
}

function deviceChoiceDetails(device) {
  const media = node('span', 'device-choice-media');
  media.setAttribute('aria-hidden', 'true');
  const icon = node('span', 'device-choice-icon');
  media.append(icon);
  if (Object.hasOwn(deviceThumbnails, device.id)) {
    const img = node('img');
    img.alt = '';
    img.loading = 'lazy';
    img.decoding = 'async';
    img.addEventListener('load', () => {
      icon.hidden = true;
      img.classList.add('is-loaded');
    }, {once: true});
    img.src = assetUrl(`platform/web/assets/device-thumbnails/${device.id}.webp`);
    media.append(img);
  }

  const info = node('span', 'device-choice-info');
  info.append(node('strong', '', device.name), node('small', '', device.hardware?.soc || device.group_label));
  const badges = node('span', 'device-choice-badges');
  badges.append(node('span', '', deviceRuntimeLabel(device)));
  if (device.uiflow2?.supported === true) badges.append(node('span', '', 'UIFlow2'));
  if (state.serviceDevices.some(row => row.device_id === device.id && row.creatable && row.features?.network === true))
    badges.append(node('span', '', '联网'));
  info.append(badges);
  return [media, info];
}

function deviceGroups(devices, mode) {
  const groups = new Map();
  for (const device of devices) {
    let key;
    let label;
    if (mode === 'series') {
      key = state.series[device.series] ? device.series : 'other';
      label = state.series[key];
    } else if (mode === 'chip') {
      label = key = device.hardware?.soc || device.group_label || '其他';
    } else {
      const runtime = deviceRuntimeLabel(device);
      label = key = ['连接服务', '服务可运行'].includes(runtime) ? '原生服务' : runtime;
    }
    if (!groups.has(key)) groups.set(key, {key, label, devices: []});
    groups.get(key).devices.push(device);
  }
  const order = mode === 'series' ? Object.keys(state.series) : ['浏览器运行', uploadBrowserLabel, '原生服务', '仅模型'];
  return [...groups.values()].sort((a, b) => mode === 'chip'
    ? a.label.localeCompare(b.label)
    : order.indexOf(a.key) - order.indexOf(b.key));
}

function renderDevices({resetScroll = false} = {}) {
  const terms = $('search').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const filtered = state.devices.filter(device => {
    const series = state.series[device.series] || state.series.other;
    const text = [
      device.name, device.id, device.sku, device.hardware?.soc, device.group, device.group_label, device.series, series,
    ].filter(Boolean).join(' ').toLowerCase();
    return terms.every(term => text.includes(term)) && (state.deviceFilter !== 'browser' || deviceBrowserAvailability(device));
  });
  const nav = $('deviceNav');
  const chips = $('deviceGroupChips');
  const groupSelect = $('deviceGroupSelect');
  const current = $('deviceCurrent');
  const recent = $('deviceRecent');
  const listScroll = nav.scrollTop;
  const focus = document.activeElement;
  const focusRegion = [nav, chips, current, recent].find(region => region.contains(focus));
  const mode = deviceGrouping.value;
  const groups = mode === 'flat' ? [] : deviceGroups(filtered, mode);
  const group = groups.find(group => group.key === activeDeviceGroup);
  const visible = (group?.devices || filtered).slice().sort((a, b) =>
    Number(b.id === state.selected?.id) - Number(a.id === state.selected?.id) ||
    a.name.localeCompare(b.name, 'en', {numeric: true}));
  const pinned = state.devices.find(device => device.id === state.selected?.id && !visible.includes(device));
  $('deviceLibrarySelection').textContent = state.selected?.name || '';
  $('desktopDeviceSelection').replaceChildren(...(state.selected ? deviceChoiceDetails(state.selected) : []));

  current.replaceChildren();
  current.hidden = !pinned;
  if (pinned) current.append(node('p', '', '当前设备'), renderDeviceChoice(pinned));

  const recentRows = recentDevices.map(id => state.devices.find(device => device.id === id)).filter(Boolean);
  recent.replaceChildren();
  recent.hidden = !recentRows.length;
  if (recentRows.length) recent.append(node('span', '', '最近使用'), ...recentRows.map(device => renderDeviceChoice(device, true)));

  chips.replaceChildren();
  chips.hidden = !groups.length;
  $('deviceGroupSelectWrap').hidden = !groups.length;
  groupSelect.replaceChildren();
  const allGroupsLabel = {series: '全部系列', chip: '全部芯片', runtime: '全部运行能力'}[mode];
  const focusedGroup = focusRegion === chips && !resetScroll ? focus.dataset.deviceGroup : undefined;
  const tabGroup = focusedGroup === '' || groups.some(group => group.key === focusedGroup)
    ? focusedGroup : group?.key || '';
  if (groups.length) for (const {key, label} of [{key: '', label: allGroupsLabel}, ...groups]) {
    const chip = node('button', '', label);
    const selected = key === (group?.key || '');
    chip.type = 'button';
    chip.dataset.deviceGroup = key;
    chip.setAttribute('aria-controls', nav.id);
    chip.setAttribute('aria-pressed', String(selected));
    chip.tabIndex = key === tabGroup ? 0 : -1;
    chip.addEventListener('click', () => filterDeviceGroup(key));
    chips.append(chip);
    groupSelect.add(new Option(label, key, false, selected));
  }

  nav.replaceChildren();
  if (visible.length) {
    const items = node('div', 'device-group-items');
    items.append(...visible.map(device => renderDeviceChoice(device)));
    nav.append(items);
  } else nav.append(node('p', 'empty-list', '没有匹配设备。试试产品名、芯片或系列。'));

  nav.scrollTop = resetScroll ? 0 : listScroll;
  $('deviceResults').textContent = `${group ? group.label + ' · ' : ''}${visible.length} 个匹配设备`;
  if (focusRegion) {
    const replacement = [...focusRegion.querySelectorAll('button')].find(button =>
      focusRegion === chips ? button.dataset.deviceGroup === focus.dataset.deviceGroup
        : button.dataset.deviceId === focus.dataset.deviceId);
    (replacement || (focusRegion === current ? nav.querySelector('[aria-pressed="true"]') : null) || $('search'))
      .focus({preventScroll: true});
  }
}
function filterDeviceGroup(key) {
  activeDeviceGroup = key;
  renderDevices({resetScroll: true});
}

$('deviceGroupSelect').addEventListener('change', event => filterDeviceGroup(event.currentTarget.value));
$('deviceGroupChips').addEventListener('keydown', event => {
  const chips = [...event.currentTarget.querySelectorAll('button')];
  const index = chips.indexOf(event.target);
  const delta = {ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1}[event.key];
  if (index < 0 || !delta && !['Home', 'End'].includes(event.key)) return;
  event.preventDefault();
  const next = event.key === 'Home' ? 0 : event.key === 'End' ? chips.length - 1
    : (index + delta + chips.length) % chips.length;
  chips[index].tabIndex = -1;
  chips[next].tabIndex = 0;
  chips[next].focus();
});
deviceGrouping.addEventListener('change', () => {
  activeDeviceGroup = '';
  saveDevicePicker();
  renderDevices({resetScroll: true});
});
function renderDetails() {
  const device = state.selected,
    list = node('dl');
  const qemu=state.config.browser_runtime_engine==='qemu-wasm',profile=browserProfile(device?.id);
  const startup = startupReferences(device);
  const legacy=qemu?null:device.browser;
  const workbench=state.workbenchProfiles?.profiles.find(row=>row.deviceId===device.id);
  const range=browserFirmwareAvailability(startup)==='upload' ? uploadBrowserLabel : qemu
    ? profile?(workbench?'浏览器本地运行 · MicroPython 编程':'浏览器候选预览 · 屏幕与按键示例')
      : device.visual_only||device.browser_only?'当前浏览器仅供模型预览':'浏览器尚未准入；需连接支持本型号的仿真服务'
    : profile?.referenceSha256 ? 'esp32sim · 浏览器本地运行' : legacy?.description||device.runtime?.execution||'独立视觉模型';
  const limits=[...(profile?.limitations||legacy?.limitations||[]),...(device.runtime?.blockers||[])];
  if(qemu&&device.browser_only&&!profile)limits.unshift('此型号的旧浏览器演示不属于当前运行内核，当前站点不提供其固件运行。');
  if(qemu&&profile)limits.unshift('完整 UIFlow2 API、任意固件及物理硬件行为未验证。');
  if(qemu&&profile&&['stopwatch','sticks3','papercolor','papermono'].includes(device.id))
    limits.unshift('模型电源键遵循 PM1 应用配置；接收 BtnPWR 事件需在应用中配置按键事件模式。');
  if(device.uiflow2?.supported===false)limits.unshift('此型号不支持 UIFlow2，当前网页编程不可用。');
  if(device.runtime?.reason)limits.push(device.runtime.reason);
  const display = device.hardware?.display || device.display;
  for (const [label, value] of [
    ['芯片', device.hardware?.soc || device.group_label],
    [
      '屏幕',
      display ? `${display.width} × ${display.height} · ${display.driver || display.type || ''}` : '无板载显示屏',
    ],
    ['运行范围', range],
  ])
    if (value) list.append(node('dt', '', label), node('dd', '', value));
  $('deviceDetails').replaceChildren(list);
  for (const text of limits)
    $('deviceDetails').append(node('p', '', text));
  const ref = reference();
  $('referenceExampleFields').hidden = !serviceCloudStartup() && !serviceProgrammingDevice()
    && (!startup.probe || startup.probe === startup.uiflow) && !startup.uiflow?.composedWorkbench;
  $('referenceExample').querySelector('[value="uiflow"]').textContent =
    startup.uiflow?.composedWorkbench || (lane(device) === 'service' && serviceProgrammingDevice(device.id)
      && !autoNetworkedStockUIFlow(device, startup)) ? '本地 MicroPython 编程' : '参考固件';
  for(const option of $('referenceExample').options)option.hidden=option.value==='probe'
    ? !startup.probe : option.value==='uiflow-cloud'
    ? !serviceCloudStartup() : usbHidExample(option.value)
      ? !availableUsbHidSource(profile,workbench,option.value) : networkFixtureSource(option.value)
      ? profile?.deviceId!=='cores3'||workbench?.firmwareSHA256!==QRCODE_MODULE_FIRMWARE||state.config.browser_runtime_engine!=='esp32sim'
        ||usesWorkbenchTls(option.value)&&!state.config.browser_esp32sim_workbench_tls : modbusRtuExample(option.value)
      ? !availableModbusRtuSource(profile,workbench,option.value) : documentedAttachmentExample(option.value)
      ? !availableAttachmentSource(profile,workbench,option.value) : option.value===DUAL_KMETER_EXAMPLE_ID
      ? !availableDualKmeterSource(profile,workbench) : option.value===drawingExampleId
      ? !profile||!drawingExample(device?.id) : option.value===GNSS_EXAMPLE_ID
        ? !profile||!supportsQemuGnssWorkbench(workbench) : cc1101Roles.has(option.value)
          ? !cc1101Available(profile,workbench,cc1101Roles.get(option.value)) : sx1262Examples.has(option.value)
            ? !sx1262Available(profile,workbench,option.value)
            : ['wallclock-candidate','stock-div8'].includes(option.value) && !startup[option.value];
  $('referenceTitle').textContent = ref?.name || '此型号暂无参考固件';
  $('referenceDescription').textContent = ref?.limit || (ref?.nativeCloud
    ? '保留官方 UIFlow2 开机流程，在原生服务中联网申请配对码。请在设备屏幕查看云端返回的配对码。'
    : ref?.nativeWorkbench
    ? '通过当前服务运行 MicroPython，Unit、屏幕和网页代码共用同一设备会话。此编程启动环境不运行官方云端配对界面。'
    : ref?.exampleId
    ? '启动后载入官方绘图例程，运行代码查看图形与二维码。'
    : ref?.dualKmeterSource
    ? '启动后载入并运行官方例程，再调整模拟温度观察屏幕读数。'
    : ref?.usbHidSource
    ? '运行官方例程后连接虚拟 USB 主机。输入 CardKB 按键或操作触屏，然后读取 HID 报文。'
    : ref?.networkFixture
    ? (ref.networkFixture===LAN_MODULE_EXAMPLE_ID?'运行原例程，通过虚拟有线端口读取 HTTPS 响应。'
      : usesExampleStation(ref.networkFixture)?'运行例程前，工作台会连接本次会话的虚拟网络。':'启动后载入并运行官方例程。虚拟客户端会连接来宾的热点。')
    : ref?.modbusSource
    ? (ref.modbusId==='acssr-rtu'?'运行官方例程后，触摸来宾屏幕上的开关。'
      :'加载并运行官方例程。主站连接虚拟从站，从站可接收虚拟主站的读写请求。')
    : ref?.moduleSource
    ? (capGpsExample(ref.moduleSource.attachment)?'运行官方例程后，点击地点 A 或 B，查看来宾屏幕的坐标和时间。'
      :ref.moduleSource.attachment===MODULE_LLM_EXAMPLE_ID?'运行原语音助手例程后挂接模块，再发送模拟结果。'
      :[FINGER_ID,FINGERPRINT2_ID].includes(ref.moduleSource.attachment)?'运行官方例程后使用来宾屏幕选择操作，在提示时放置或移开合成样本。'
      :ref.moduleSource.attachment===SERVOS8_ID?'运行官方例程后，在工作台查看 I²C 控制的舵机角度或 RGB 颜色。'
      :ref.moduleSource.attachment===HALL_EFFECT_ID?'运行官方例程后，放置或移开模拟磁铁，查看来宾画面的颜色变化。'
      :ref.moduleSource.attachment===SSR_GPIO_ATTACHMENT?'运行官方例程后，在工作台查看 Port B 的 GPIO 输出。'
      :driveModuleExample(ref.moduleSource.attachment)?'运行原例程后设置 M-Bus 反馈，查看来宾显示。'
      :usbModuleExample(ref.moduleSource.attachment)?'运行例程后，设置 GPIO 输入或连接虚拟 USB 设备。'
      :portBUnitExample(ref.moduleSource.attachment)?.rmt?'运行原例程后按电源键，查看 Port B 的 RMT 输出。'
      :portBUnitExample(ref.moduleSource.attachment)?'运行例程后操作可用的 Port B 输入，查看来宾读数或输出。'
      :pwmUnitExample(ref.moduleSource.attachment)?'运行官方例程，查看 Unit 引脚的 PWM 输出。'
      :ref.moduleSource.attachment===DISPLAY_MODULE_ID?'运行官方例程并读取显示模块画面。'
      :displayUnitExample(ref.moduleSource.attachment)?'运行官方例程后，在工作台查看通过 I²C 绘制的 Unit 画面。'
      :thermalExample(ref.moduleSource.attachment)?'运行官方例程并切换模拟热源位置。'
      :ref.moduleSource.attachment===ASR_UNIT_ID?'运行官方例程，发送模拟的 ASR 命令。'
      :ref.moduleSource.attachment===ECG_MODULE_ID?'运行官方例程后发送采样 A 或 B，查看波形和数值。'
      :uartUnitExample(ref.moduleSource.attachment)?'运行官方例程，在工作台查看来宾 UART 数据。'
      :cores3SensorExample(ref.moduleSource.attachment)?'运行官方例程并切换板载传感器采样。'
      :serialSensorExample(ref.moduleSource.attachment)?'运行官方例程并查看已连接附件的读写结果。'
      :dofBoard(ref.moduleSource.attachment)?'运行官方例程后选择采样 A 或 B，查看来宾的传感器读数。'
      :moduleRadioAttachment(ref.moduleSource.attachment)?'在两个标签页运行同一模块的发送端与接收端，使用相同配对码连接。'
      :portAUnitExample(ref.moduleSource.attachment)?.inputLabel?'运行官方例程后调整附件输入，查看来宾画面。'
      :portAUnitExample(ref.moduleSource.attachment)?'运行官方例程，查看来宾的速度显示。'
      :instrumentSamplesAvailable(ref.moduleSource.attachment)?'选择虚拟采样，查看来宾画面读数。'
      :ref.moduleSource.attachment==='rs232-module'?'从 RS232 发送一行，查看来宾串口输出。'
      :serialMqttAttachment(ref.moduleSource.attachment)?'运行官方例程，待客体订阅后发布消息。'
      :espNowExample(ref.moduleSource.attachment)?'连接虚拟对端后，在串口输出中查看原版例程收到的数据。'
      :gatewayH2Example(ref.moduleSource.attachment)?'运行原版例程后加入虚拟灯具，再按设备电源键切换灯具。'
      :ref.moduleSource.attachment===RUI3_MODULE_ID?'运行官方例程并触摸来宾屏幕。模块开始监听后，发送一条模拟消息。'
      :ref.moduleSource.attachment===MINI_SCALES_ID?'启动后载入并运行官方例程，再调整模拟 ADC 读数。'
      :[AUDIO_MODULE_ID,PDM_UNIT_ID].includes(ref.moduleSource.attachment)?'启动时打开声音，载入并运行官方例程。录音例程可先导入麦克风 WAV。'
      :envBoard(ref.moduleSource.attachment)?'启动后载入并运行官方例程，再调整温度和湿度。'
      :ref.moduleSource.attachment?'启动后载入并运行官方例程，再使用 FACES 模块控件。'
      :'启动后载入并运行官方例程，再向模块呈现扫码结果。连续和脉冲模式使用电源键触发。')
    : ref?.gnssExample
    ? '载入并运行官方 LoRa1262 或 LoRa868 GPS 例程后，点击地点 A 或 B 模拟定位。'
    : ref?.cc1101Role
    ? '运行官方例程，在同一工作台的另一标签页启动另一角色，再使用相同配对码连接。'
    : ref?.sx1262Example
    ? '在同一工作台的两个标签页分别运行同型号的收发例程，使用相同配对码连接。发送端输入文字后按 Enter。'
    : ref?.composedWorkbench
    ? '官方 UIFlow2 运行时配网页编程启动脚本，就绪后可在下方运行 MicroPython；不运行官方云端配对界面。'
    : ref?.wallclockCandidate
    ? '在官方 UIFlow2 基底中加入明确的 LVGL 调度候选修复，用于本交互示例。'
    : ref?.composedProbe
    ? ({'cardputer-adv':'点击模型键盘，或先点击模型再用电脑键盘输入；屏幕显示按键状态和累计次数。',
        cardputer:'按机身的 G0 键，或聚焦模型后按 F12，观察屏幕计数和标记变化。',
        'atoms3-lite':'按住模型正面的按钮，RGB 指示灯变绿；松开后恢复蓝色。也可先点击模型，再按空格键。',
        'atom-lite':'按住模型正面的 USER 按钮，RGB 指示灯变绿；松开后恢复蓝色。也可先点击模型，再按空格键。',
        'atom-matrix':'按住模型正面的 USER 按钮，25 个 RGB 灯同时变绿；松开后恢复蓝色。当前示例仅验证同色输出，IMU 轴向待核验。',
        'atom-matrix-v11':'按住模型正面的 USER 按钮，25 个 RGB 灯同时变绿；松开后恢复蓝色。当前示例仅验证同色输出，IMU 轴向待核验。',
        'stickc':'按模型正面的 A 键，观察计数和屏幕标记变化；也可先点击模型，再按空格键。',
        'stickc-plus-se':'按模型正面的 A 键，观察计数和屏幕标记变化；也可先点击模型，再按空格键。',
        'stickc-plus2':'分别按模型上的 A、B 和电源键，观察各自的计数与屏幕变化。',
        papermono:'点击屏幕下方的触摸区域，观察计数和电子纸刷新；区域外点击不计数。',
        papercolor:'按模型正面的 A 键，观察计数和六色电子纸刷新。',
        stopwatch:'点击圆屏，观察计数和屏幕标记变化。'}[device.id]
      || '点击模型上的按键或触摸屏，观察设备屏幕中的计数变化。')
    : ref
    ? '已为当前设备选择对应固件。也可以使用自己的链接或本地文件。'
    : '请选择固件链接或本地 .bin 文件。');
}
function sourceChanged() {
  const uploadOnly = lane() === 'browser'
    && browserFirmwareAvailability(startupReferences(state.selected)) === 'upload';
  firmwareSource('reference').disabled = uploadOnly;
  if (uploadOnly && source() === 'reference') {
    firmwareSource('local').checked = true;
    state.automaticUploadSource = true;
  } else if (!uploadOnly && state.automaticUploadSource && source() === 'local' && !$('firmwareFile').files.length) {
    firmwareSource('reference').checked = true;
    state.automaticUploadSource = false;
    updateReferenceDefault();
  }
  for (const [name, value] of [
    ['referenceFields', 'reference'],
    ['urlFields', 'url'],
    ['localFields', 'local'],
  ])
    $(name).hidden = source() !== value;
  updateFirmwareSelection();
  $('shareStatus').textContent = '';
  updateCapability();
}
function updateFirmwareSelection() {
  const selectedSource=source(), file=$('firmwareFile').files[0];
  $('firmwareSetup').dataset.firmwareSource=selectedSource;
  $('firmwareSetup').dataset.firmwareSelected=String(selectedSource==='local'&&!!file);
  $('localFileName').textContent=file?.name||'选择 .bin 固件';
  const upload = lane() === 'browser' ? startupReferences(state.selected).upload : null;
  $('firmwareFileStatus').textContent=file?`已选择 ${bytes(file.size)}，启动时校验。`
    : upload ? `已验证固件 ${upload.name} · SHA-256 ${upload.sha256}` : '等待选择 .bin 固件';
}
function missingBrowserFirmware() {
  if (source() === 'reference') return !reference();
  if (source() === 'local') return !$('firmwareFile').files[0]?.size;
  return !$('firmwareUrl').value.trim();
}
function clearBrowserFrame() {
  $('rawFramePanel').hidden=true;
  const canvas=$('rawFrameCanvas');
  canvas.width=canvas.height=0;
  delete canvas.dataset.frameSequence;
  $('deviceMount').classList.remove('has-raw-frame');
  delete $('deviceMount').dataset.frameSequence;
  state.shell?.display?.fill('#000000');
  state.shell?.viewer?.requestRender();
}
function view(mode) {
  state.shell?.setViewMode?.(mode);
  for (const button of document.querySelectorAll('[data-view]'))
    button.setAttribute('aria-pressed', String(button.dataset.view === mode));
}
function normalizeDevice(device) {
  return {
    ...device,
    hardware: device.hardware || {display: device.display, soc: device.group_label || 'M5Stack', controls: []},
    shell: {
      ...(typeof device.shell === 'object' ? device.shell : {preset: 'core'}),
      ...(device.shell?.reference_image ? {reference_image: assetUrl(device.shell.reference_image, root)} : {}),
    },
  };
}
async function selectDevice(id, {openGeneration, fromPicker = false} = {}) {
  if(openGeneration===undefined)state.openGeneration++;
  else if(openGeneration!==state.openGeneration)return;
  const selection = ++state.selection,
    row = state.devices.find((d) => d.id === id);
  if (!row) return;
  await stopRun();
  if (selection !== state.selection) return;
  message('errorBanner');
  if (fromPicker && state.followBrowserDefaults && defaultBrowserEngine(id) !== state.config.browser_runtime_engine) {
    rememberDevice(id);
    if (devicePickerDialog.open) closeDevicePicker();
    const url = new URL(location.href);
    url.searchParams.set('device', id);
    for (const key of ['firmware', 'sha256', 'autostart']) url.searchParams.delete(key);
    location.assign(url);
    return;
  }
  if(state.selected?.id!==row.id) {
    state.lastBrowserController=null;
    updateBrowserEvidence();
  }
  state.inventory = state.localUnitInventory;
  await state.picker?.attachShell(null);
  if(selection!==state.selection)return;
  await state.picker?.updateInventory(state.localUnitInventory);
  if(selection!==state.selection)return;
  await state.picker?.setDevice(id);
  if(selection!==state.selection)return;
  if(state.selected?.id!==row.id){$('firmwareSha').value='';$('cloudIdentityMac').value='';}
  state.referenceExplicit=false;
  $('referenceExample').value='uiflow';
  state.selected = row;
  if (id === 'chain-captain') renderChainFields();
  updateReferenceDefault();
  if (fromPicker) rememberDevice(id);
  renderDevices({resetScroll: true});
  if (fromPicker && desktopPickerViewport?.matches) closeDevicePicker();
  syncDevicePickerLayout();
  if (globalThis.matchMedia?.('(max-width: 800px)')?.matches) {
    $('deviceLibrary').open = false;
    if (fromPicker) {
      const summary = $('deviceLibrarySummary');
      summary.focus({preventScroll: true});
      const bounds = summary.getBoundingClientRect();
      if (bounds.top < 0 || bounds.bottom > window.innerHeight)
        summary.scrollIntoView({block: 'nearest'});
    }
  }
  $('stageTitle').textContent = row.name;
  $('stageSub').textContent = `${row.sku || ''} · ${row.hardware?.soc || row.group_label || 'M5STACK DEVICE'}`;
  state.shell?.dispose();
  state.shell = null;
  $('deviceMount').replaceChildren(node('p', 'stage-loading', '正在准备设备模型…'));
  clearBrowserFrame();
  updateBrowserBoot(null);
  updateFirmwareIdentity(null);
  const device = row.path
    ? {...row, ...(await json(assetUrl(`devices/${row.path}/device.json`))), browser: row.browser}
    : row;
  if (selection !== state.selection) return;
  state.selected = normalizeDevice(device);
  sourceChanged();
  renderDetails();
  const mount = node('div', 'device-render-mount');
  let shell;
  try {
    shell = row.visual_only
      ? await createVisualModelShell(mount, id)
      : await createDeviceShell(mount, state.selected, {live: true});
  } catch (cause) {
    if (selection === state.selection) {
      message('errorBanner', `设备模型加载失败：${cause.message}。可重新选择型号后重试。`);
      $('deviceMount').replaceChildren(node('p', 'stage-loading', '模型暂时不可用'));
    }
    return;
  }
  if (selection !== state.selection) {
    shell.dispose();
    return;
  }
  state.shell = shell;
  await state.picker?.attachShell(shell);
  if(selection!==state.selection){shell.dispose();return;}
  $('deviceMount').replaceChildren(mount);
  shell.viewer?.resize();
  shell.resetView?.();
  view('shell');
  document.querySelector('[data-view="shell"]').textContent = shell.model ? '3D' : '屏幕';
  $('resetViewBtn').disabled = !shell.model;
  const photo = !!state.selected.shell?.reference_image;
  document.querySelector('[data-view="photo"]').disabled = !photo;
  shell.on?.(
    'control',
    (event) => void deliverInput({type: 'button', id: event.key || event.id, down: event.down}, event),
  );
  shell.on?.(
    'touch',
    event => {
      const profile = state.run?.kind === 'browser' ? state.run.controller.profile : null;
      const [x,y] = profile?.nativeRasterRotation === 90
        ? [event.y,profile.display.height - 1 - event.x] : [event.x,event.y];
      if (indexedTouch()) {
        updateContact('shell', event.pointerId, event.phase ?? event.action, {x,y});
        return;
      }
      if (event.phase === 'lost') return;
      void deliverInput({type:'touch',x,y,down:event.down ?? !['end','cancel'].includes(event.action)},event);
    },
  );
  shell.on?.('encoder', event => void deliverEncoderInput(event));
  shell.on?.('reset', event => void deliverInput({type:'reset', down:true}, event));
  shell.on?.('capacitive-touch', event => void deliverInput({type:'capacitive-touch', zone:event.zone, down:event.down}, event));
  shell.on?.('unit-input', event => {
    const run=state.run;
    if(active(run)&&run.kind==='service'&&!state.busy)void run.controller.unitPanel?.handleInput(event);
  });
  status(
    'model',
    browserProfile(id) ? '选择固件后即可开始' : row.visual_only ? '此型号目前仅有视觉模型' : '尚未运行固件',
  );
  $('deviceMount').dataset.deviceId = id;
  updateCapability();
  renderUnits();
  if (state.service) await loadServiceUnits(selection);
}
const contacts = new Map();
const pendingContactReleases = new Set();
function indexedTouch() {
  return state.run?.kind === 'browser' && state.run.controller.profile?.deviceId === 'corep4x';
}
async function sendContact(contact, point, down) {
  const command = {type:'touch-contact', slot:contact.slot, ...point, down};
  const key = `touch-contact-${contact.slot}`;
  if (down) state.holds.set(key, command);
  else state.holds.delete(key);
  contact.point = point;
  contact.last = performance.now();
  return contact.run.controller.input(command).catch(cause => {
    if (active(contact.run)) error(cause);
  });
}
function flushContact(contact) {
  clearTimeout(contact.timer);
  contact.timer = null;
  if (!contact.pending) return;
  const point = contact.pending;
  contact.pending = null;
  void sendContact(contact, point, true);
}
function endContact(key, contact) {
  contacts.delete(key);
  flushContact(contact);
  const release = sendContact(contact, contact.point, false).finally(() => {
    pendingContactReleases.delete(release);
  });
  pendingContactReleases.add(release);
  return release;
}
function updateContact(surface, pointerId, action, point) {
  if (!Number.isInteger(pointerId)) return false;
  const key = `${surface}:${pointerId}`;
  const contact = contacts.get(key);
  if (action === 'start') {
    if (contact || !active(state.run) || state.busy || state.run.releasingInputs
        || state.run.controller.status !== 'running') return false;
    const used = new Set([...contacts.values()].map(entry => entry.slot));
    const slot = [0,1,2,3,4].find(index => !used.has(index));
    if (slot === undefined) return false;
    const next = {slot, run:state.run, timer:null};
    contacts.set(key, next);
    void sendContact(next, point, true);
    return true;
  }
  if (!contact || contact.run !== state.run) return false;
  if (action === 'move') {
    contact.pending = point;
    const remaining = 8 - (performance.now() - contact.last);
    if (remaining <= 0) flushContact(contact);
    else if (contact.timer === null) contact.timer = setTimeout(() => flushContact(contact), Math.ceil(remaining));
  } else {
    void endContact(key, contact);
  }
  return true;
}
async function releaseInputs(run = state.run, timeoutMs) {
  for (const [key, contact] of contacts) {
    if (contact.run === run) endContact(key, contact);
  }
  const held = [...state.holds.values()];
  state.holds.clear();
  const settled = Promise.allSettled([
    ...pendingContactReleases,
    ...held.map(async command => run?.controller.input({...command, down: false})),
  ]);
  if (timeoutMs === undefined) return settled;
  let timer;
  try {
    await Promise.race([settled, new Promise(resolve => { timer = setTimeout(resolve, timeoutMs); })]);
  } finally {
    clearTimeout(timer);
  }
}
async function deliverInput(command, original = {}) {
  const run = state.run;
  if (!active(run) || state.busy) return;
  try {
    if (run.kind === 'browser') {
      if (command.type==='touch' && (run.controller.profile?.inputs?.touch === false || run.controller instanceof PublicQemuRuntime && !run.controller.profile?.inputs?.touch)) return;
      if (command.type === 'reset') {
        closeBrowserRadioPair(run);
        run.releasingInputs = true;
        try {
          await releaseInputs(run);
          if (active(run)) await run.controller.input(command);
        } finally {
          run.releasingInputs = false;
        }
        return;
      }
      if (command.type === 'capacitive-touch') {
        const key = `capacitive-touch-${command.zone}`;
        if (command.down) state.holds.set(key, command);
        else state.holds.delete(key);
      } else if (command.type === 'button') {
        if (command.down) state.holds.set(command.id, command);
        else state.holds.delete(command.id);
      } else if (command.type === 'touch') {
        if (command.down) state.holds.set('touch', command);
        else state.holds.delete('touch');
      }
      // Natural power-off may finish before the pointer's release arrives.
      // Drop that trailing release after clearing the held-input bookkeeping.
      if (command.down === false && ['stopped', 'error'].includes(run.controller.status)) return;
      await run.controller.input(command);
    } else if (command.type === 'reset')
      await run.controller.reset();
    else if (command.type === 'button')
      await run.controller.input({kind: 'key', key: command.id, action: command.down ? 'down' : 'up'});
    else if (command.type === 'touch' && command.down && (!original.action || original.action === 'start'))
      await run.controller.input({kind: 'touch', x: command.x, y: command.y});
  } catch (cause) {
    if (active(run)) error(cause);
  }
}
async function deliverEncoderInput(event) {
  const run = state.run;
  if (!active(run) || state.busy || run.kind !== 'browser'
    || !run.controller.profile?.inputs.encoder) return;
  try {
    if (run.controller instanceof PublicBrowserRuntime) {
      const angle = (run.encoderRemainder || 0) + event.deltaDegrees;
      const degreesPerPosition = 360 / 16;
      const delta = Math.trunc(angle / degreesPerPosition);
      run.encoderRemainder = angle - delta * degreesPerPosition;
      if (delta) await run.controller.input({type:'encoder',delta});
      return;
    }
    const next = advanceQemuEncoderTarget(run.controller.profile,
      run.encoderGesture || {target:0, remainderDegrees:0}, event.deltaDegrees);
    // This is pointer intent only. Observed guest counts remain serial/frame
    // data from the original RotaryIRQ; acknowledgements never set a count.
    run.encoderGesture = next.state;
    if (next.command) await run.controller.input(next.command);
  } catch (cause) { if (active(run)) error(cause); }
}
async function stopRun() {
  if (state.stopping) return state.stopping;
  const generation = ++state.runGeneration;
  state.browserServiceFallback = false;
  message('browserAudioStatus');
  const abort = state.abort;
  state.abort = null;
  const run = state.run;
  if (!run) {
    abort?.abort();
    setBrowserModelsPaused(false);
    state.busy = false;
    await state.picker?.setLocked(false);
    status('stopped', '保留最后显示帧');
    message('runProgress');
    updateCapability();
    return;
  }
  closeBrowserRadioPair(run);
  run.stopping = true;
  run.stopGeneration = generation;
  state.busy = true;
  status('stopping', '正在保留记录并停止当前会话…');
  updateCapability();
  const attempt = (async () => {
    try {
      try {
        // The esp32sim abort listener terminates its Worker synchronously.
        await releaseInputs(run, 250);
      } finally {
        abort?.abort();
      }
      const lastSession = run.controller.current;
      const result=await run.controller.stop();
      if (run.controller instanceof PublicQemuRuntime) {
        updateBrowserBoot(result);
        renderBrowserHistory();
      }
      if (state.run === run) state.run = null;
      if (run.recovery) forgetPendingNative(run.recovery);
      state.stopUnconfirmed = false;
      await state.picker?.setLocked(false);
      await state.picker?.attachShell(state.shell);
      clearBrowserOutputs(run.controller.outputProfile || run.controller.profile);
      status('stopped', run.controller.profile?.display===null?'无屏设备已停止，末次输出保留在运行记录'
        :result?.boot?.firstFrameSequence===null?'未取得屏幕帧':'保留最后显示帧',
        run.kind === 'service' ? {...lastSession, ...result, state: 'stopped'} : null);
      message('runProgress');
    } catch (cause) {
      state.stopUnconfirmed = true;
      status('stop_pending', '当前会话仍保留，请重试停止');
      $('stopBtn').textContent = '重试停止';
      const failure = new Error(`停止结果未确认。请重试停止当前会话：${cause.message}`);
      error(failure);
      throw failure;
    } finally {
      setBrowserModelsPaused(false);
      state.busy = false;
      if (state.stopping === attempt) state.stopping = null;
      updateCapability();
    }
  })();
  state.stopping = attempt;
  return attempt;
}
function canKeepNativeRecovery(run = state.run) {
  return !!run?.recovery && state.pendingNative.get(pendingNativeKey(run.recovery))?.key === run.recovery.key;
}
async function stopForNewWork(keepPending) {
  const run = state.run;
  try {await stopRun();}
  catch (cause) {
    if (!keepPending || state.run !== run || !canKeepNativeRecovery(run)) throw cause;
    // stop() fences local polling and input before attempting remote teardown.
    // Keep the durable record and its tab lock when leaving that controller.
    state.run = null;
    state.stopUnconfirmed = false;
    await state.picker?.setLocked(false);
    await state.picker?.attachShell(state.shell);
    clearBrowserOutputs(run.controller.outputProfile || run.controller.profile);
  }
}
function recoveryServiceUrl() {
  if (state.service) return state.service.url;
  try {return normalizeServiceUrl($('serviceUrl').value.trim());}
  catch {return '';}
}
function pendingNative(url = recoveryServiceUrl()) {
  const instanceId = state.service?.url === url ? state.service.workbenchInstanceId : null;
  if (instanceId) return state.pendingNative.get(instanceId) || state.pendingNative.get(url);
  return [...state.pendingNative.values()].find(record => record.url === url);
}
function nativeLaunchBlock() {
  const pending = pendingNative();
  if (pending && (state.run?.recovery?.key !== pending.key || state.stopUnconfirmed)) return 'pending';
  if (state.service && ((!state.service.workbenchInstanceId && (state.service.workbenchCreateRecovery
      || state.service.legacyWorkbenchRecovery || state.pendingNative.size))
      || [...state.pendingNative.values()].some(record => !record.instanceId))) return 'instance';
  if (state.service?.workbenchCreateRecovery && !nativeRecoveryLocksAvailable()) return 'locks';
  return null;
}
function nativeFallbackNotice() {
  return {
    pending: '上次原生会话可能仍在运行。请重新连接原服务确认停止，本地浏览器运行仍可使用。',
    instance: '无法确认目标服务与待恢复会话是否属于同一实例。可使用本地浏览器运行。',
    locks: '当前浏览器缺少 Web Locks，无法验证原生会话的标签页所有权。可使用本地浏览器运行。',
  }[nativeLaunchBlock()] || '';
}
function refreshNativeRecoveryNotice() {
  if (!state.nativeRecoveryNotice || $('launchNotice').textContent !== state.nativeRecoveryNotice) return;
  state.nativeRecoveryNotice = nativeFallbackNotice();
  message('launchNotice', state.nativeRecoveryNotice, {stage: true});
}
function updateNativeRecoveryControls() {
  const pending = pendingNative();
  $('stopBtn').hidden = !state.run && !pending && !(state.embedMode && state.busy);
  $('stopBtn').textContent = state.embedMode ? state.embedLabels.stop
    : state.stopUnconfirmed || (!state.run && pending) ? '重试停止' : state.run?.owned===false ? '停止查看' : '停止';
  const retry = (state.stopUnconfirmed && state.run?.kind === 'service') || (!!pending && state.run?.recovery?.key !== pending.key);
  const notice = $('mobileRunNotice'), action = $('mobileRunNoticeAction');
  const text = retry ? '上次原生会话可能仍在运行' : state.browserServiceFallback ? '已改用浏览器运行' : '';
  notice.hidden = state.embedMode || !text;
  notice.dataset.recovery = String(retry);
  if ($('mobileRunNoticeText').textContent !== text) $('mobileRunNoticeText').textContent = text;
  action.textContent = retry ? '重试停止' : '停止';
  action.disabled = retry && (state.busy || (!!pending && state.recoveringNative.has(pendingNativeKey(pending))));
}
function updateNativeRecoveryStage() {
  if (state.run || state.busy) return;
  const pending = pendingNative();
  if (pending) {
    if (state.recoveringNative.has(pendingNativeKey(pending))) status('stopping', '正在确认上次创建的原生会话…');
    else status('stop_pending', '请连接原服务后重试停止。');
  } else if (['stopping', 'stop_pending'].includes($('runtimeStatus').dataset.status)) {
    status('model', '等待本次运行的屏幕帧');
  }
}
function forgetPendingNative(pending) {
  const key = pendingNativeKey(pending);
  if (state.pendingNative.get(key)?.key !== pending.key) return;
  state.pendingNative.delete(key);
  writePendingNativeCreates(state.pendingNative);
  state.nativeRecoveryOwners.get(pending.key)?.();
  state.nativeRecoveryOwners.delete(pending.key);
  refreshNativeRecoveryNotice();
}
async function recoverReloadedNative(url = recoveryServiceUrl()) {
  const pending = pendingNative(url);
  if (!pending) return;
  const key = pendingNativeKey(pending);
  if (state.recoveringNative.has(key)) return state.recoveringNative.get(key);
  const visible = () => !state.run && recoveryServiceUrl() === url;
  const token = $('serviceToken').value;
  const serviceUrl = pending.instanceId && state.service?.url === url
    && state.service.workbenchInstanceId === pending.instanceId ? url : pending.url;
  const operation = Promise.resolve().then(async () => {
    try {
      if (!state.nativeRecoveryOwners.has(pending.key) && nativeRecoveryLocksAvailable()) {
        const release = await claimPendingNativeCreate(pending);
        if (release) state.nativeRecoveryOwners.set(pending.key, release);
      }
      const recovery = {instanceId:pending.instanceId, terminalOnly:!state.nativeRecoveryOwners.has(pending.key)};
      if (visible()) status('stopping', '正在确认上次创建的原生会话…');
      const service = new PublicDeviceService(serviceUrl, {token});
      const controller = new PublicSessionController({service});
      await controller.recoverCreate(pending.key, pending.deviceId, recovery);
      try {await controller.stop();}
      catch (cause) {
        if (cause.status !== 404) throw cause;
        await controller.recoverCreate(pending.key, pending.deviceId, recovery);
        await controller.stop();
      }
      forgetPendingNative(pending);
      if (visible()) {
        message('errorBanner');
        status('stopped', '上次原生会话已确认清理。');
      }
    } catch (cause) {
      if (visible() && pendingNative(url)) {
        $('serviceConnection').open = true;
        status('stop_pending', '请连接原服务后重试停止。');
        error(new Error(`上次原生会话未确认停止：${cause.message.replace(/[。.]$/, '')}。`, {cause}), {stage: true});
      }
    } finally {
      state.recoveringNative.delete(key);
      updateCapability();
    }
  });
  state.recoveringNative.set(key, operation);
  updateNativeRecoveryControls();
  return operation;
}
async function firmware(signal, runGeneration) {
  const selectedSource = source(),
    ref = reference(),
    expected = normalizeFirmwareSha256(
      $('firmwareSha').value.trim() || (selectedSource === 'reference' ? ref?.sha256 : null),
    );
  if (selectedSource === 'reference' && ref?.composedWorkbench) {
    const result=await composeUIFlowWorkbenchFirmware({deviceId:state.selected.id,registry:state.workbenchProfiles,root,signal,exampleId:ref.exampleId,
      onProgress:progress=>{if(runGeneration===state.runGeneration)message('runProgress',progress.phase==='compose'?'正在准备 UIFlow 编程环境…':'正在校验 UIFlow 固件…');}});
    if(expected&&expected!==result.sha256)throw new Error('UIFlow 固件 SHA-256 与预期不一致。');
    return {bytes:result.bytes,sha256:result.sha256,name:result.fileName,size:result.bytes.byteLength,provenance:result.provenance};
  }
  if (selectedSource === 'reference' && ref?.composedProbe) {
    const result=await composeQemuProbeFirmware({profile:ref.probeProfile || browserProfile(state.selected.id),root,signal,onProgress:()=>message('runProgress','正在本地组合设备示例')});
    if(expected&&expected!==result.sha256)throw new Error('设备示例 SHA-256 与预期不一致。');
    return {...result,name:result.fileName||`${state.selected.id}-probe.bin`,size:result.bytes.byteLength};
  }
  if (selectedSource === 'reference' && ref?.composed) {
    const phases = {'load-composer':'加载本地固件组合器','download-base':'下载官方固件基底','verify-base':'校验官方固件','compose':'写入示例源码','verify-result':'校验最终 Flash'};
    const compose=ref.wallclockCandidate?composeWallclockDemoFirmware:composeDemoFirmware;
    const result = await compose({signal,onProgress:(p)=>message('runProgress',phases[p.phase]||'正在准备浏览器示例')});
    if (expected && expected !== result.sha256) throw new Error('示例 SHA-256 与预期不一致。');
    return {...result,name:result.fileName||'cores3-lvgl-pir.bin',size:result.bytes.byteLength};
  }
  if (selectedSource !== 'local') {
    const url = selectedSource === 'reference' ? ref?.url : $('firmwareUrl').value.trim();
    if (!url) throw new Error('请先选择一个固件文件或填写公开固件地址。');
    return downloadFirmware(url, {
      signal,
      expectedSha256: expected,
      maxBytes: state.config.max_firmware_bytes || DEFAULT_MAX_FIRMWARE_BYTES,
      onProgress: (p) => {
        if (runGeneration === state.runGeneration)
          message('runProgress', `正在下载固件 · ${bytes(p.received)}${p.total ? ` / ${bytes(p.total)}` : ''}`);
      },
    });
  }
  const file = $('firmwareFile').files[0];
  if (!file?.size) throw new Error('请先选择非空的 .bin 固件文件。');
  if (file.size > (state.config.max_firmware_bytes || DEFAULT_MAX_FIRMWARE_BYTES))
    throw new Error('固件文件超过 64 MiB 上限。');
  const buffer = await file.arrayBuffer();
  const sha256 = await sha256Buffer(buffer, {signal});
  if (signal.aborted) throw new DOMException('已取消加载', 'AbortError');
  if (expected && expected !== sha256) throw new Error('固件 SHA-256 与预期不一致，未加载固件。');
  return {bytes: buffer, name: file.name, size: file.size, sha256};
}
function clearBrowserOutputs(profile) {
  message('actuatorStatus');
  $('browserCameraPanel').hidden = true;
  $('browserCameraCanvas').hidden = true;
  message('browserCameraStatus');
  $('deviceMount').dataset.outputKnown='false';
  if (profile?.deviceId === 'stackchan' && !profile.outputs) {
    state.shell?.applyVisualState?.(['yaw','pitch'].map(target=>({type:'joint',target,known:false})));
    return;
  }
  if (!profile?.outputs) return;
  const commands=profile.outputs.kind==='stackchan-scs-qom-v1'
    ? ['yaw','pitch'].map(target=>({type:'joint',target,known:false}))
    : [...(profile.outputs.ledTargets||[profile.outputs.ledTarget]).map(target=>({type:'led',target,known:false})),
      {type:'button-state',target:profile.outputs.buttonTarget,pressed:false}];
  state.shell?.applyVisualState?.(commands);
  $('deviceMount').dataset.outputKnown='false';
}
function applyBrowserDeviceState(value, run, profile = run.controller.profile) {
  if (!active(run)) return;
  const servo=profile.outputs?.kind==='stackchan-scs-qom-v1';
  let transitionMs=0;
  if(servo){
    // QOM updates are discrete present-position samples. Smooth only the 3D
    // exhibit between adjacent observations; labels and evidence stay raw.
    const now=performance.now(), previous=run.servoPresentation;
    if(previous&&value.packets>=previous.packets){
      const observedGap=now-previous.observedAt;
      if(observedGap>=40)transitionMs=Math.min(1200,Math.max(80,observedGap*.9));
    }
    run.servoPresentation={observedAt:now,packets:value.packets};
  }
  const commands=servo?qemuServoVisualCommands(profile,value,transitionMs)
    :qemuOnboardVisualCommands(profile,value);
  state.shell.applyVisualState(commands);
  state.shell.viewer?.requestRender();
  const mount=$('deviceMount');
  mount.dataset.outputKnown='true';
  mount.dataset.outputSource=run.kind==='service'?'native-service-qom-v1':'browser-qemu-qom';
  if (servo) {
    const [yaw,pitch]=commands;
    mount.dataset.servoYawTicks=String(value.servos[0].present_position);
    mount.dataset.servoPitchTicks=String(value.servos[1].present_position);
    mount.dataset.servoPowered=String(value.powered);
    mount.dataset.servoPackets=String(value.packets);
    const diagnostic=qemuServoDiagnostic(profile,value);
    $('actuatorStatus').dataset.code=diagnostic.code;
    message('actuatorStatus',diagnostic.message);
    mount.dataset.outputLabel=`舵机 · 左右 ${yaw.angleDeg.toFixed(1)}° · 抬头 ${pitch.angleDeg.toFixed(1)}°${value.powered?'':' · 未供电'}`;
    $('frameStatus').textContent=mount.dataset.outputLabel;
  } else {
    const color=Array.isArray(value.led_rgb)?value.led_rgb.every(color=>color===value.led_rgb[0])
      ?`25 灯 · RGB #${value.led_rgb[0].toString(16).padStart(6,'0').toUpperCase()}`:'25 灯 · 多色帧已读取，空间顺序待验证'
      :`RGB #${value.led_rgb.toString(16).padStart(6,'0').toUpperCase()}`;
    $('frameStatus').textContent = `${color} · RMT ${value.led_frames} 帧 · 按键${value.pressed?'按下':'松开'}`;
    mount.dataset.outputFrames=String(value.led_frames);
  }
}
function applyBrowserPresentation(value, run = state.run) {
  if (!active(run)) return;
  const display = value?.display || null;
  state.shell?.setDeviceRotation?.(display?.deviceRotationDeg || 0);
  const panel = $('rawFramePanel');
  const portrait=display?.orientation==='portrait';
  const rotation=portrait?String(display.deviceRotationDeg===90?90:-90):undefined;
  const rotationChanged=panel.dataset.portraitRotationDeg!==rotation;
  if (portrait) {
    panel.dataset.orientation='portrait';
    panel.dataset.portraitRotationDeg=rotation;
  } else {
    delete panel.dataset.orientation;
    delete panel.dataset.portraitRotationDeg;
  }
  // Panel orientation can arrive independently of frame updates.
  // Repaint retained real pixels when static glass needs a new presentation.
  const frame = run.controller.lastFrame;
  if (frame) {
    const canvas=$('rawFrameCanvas');
    if (rotationChanged||canvas.width!==(portrait?frame.height:frame.width)||canvas.height!==(portrait?frame.width:frame.height))
      applyBrowserFrame(frame,run);
  }
}
function applyBrowserFrame(frame, run) {
  if (!active(run)) return;
  if (state.config.browser_runtime_engine==='qemu-wasm' || run.controller instanceof PublicBrowserRuntime) {
    const canvas = $('rawFrameCanvas');
    const portrait = run.controller.display?.orientation === 'portrait';
    canvas.width = portrait ? frame.height : frame.width;
    canvas.height = portrait ? frame.width : frame.height;
    const context = canvas.getContext('2d'),
      image = context.createImageData(frame.width, frame.height);
    for (let i = 0, p = 0; i < frame.pixels.length; i += 2, p += 4) {
      const value = frame.pixels[i] | (frame.pixels[i + 1] << 8);
      image.data[p] = (((value >> 11) & 31) * 255) / 31;
      image.data[p + 1] = (((value >> 5) & 63) * 255) / 63;
      image.data[p + 2] = ((value & 31) * 255) / 31;
      image.data[p + 3] = 255;
    }
    if (!portrait) context.putImageData(image, 0, 0);
    else {
      const clockwise=run.controller.display.deviceRotationDeg!==90;
      const rotated = context.createImageData(frame.height, frame.width);
      for (let y = 0; y < frame.height; y++) for (let x = 0; x < frame.width; x++) {
        const from = (y * frame.width + x) * 4;
        // Canvas Y grows down, so its angle is opposite the 3D Z rotation.
        const to = (clockwise ? x * frame.height + frame.height - 1 - y
          : (frame.width - 1 - x) * frame.height + y) * 4;
        rotated.data.set(image.data.subarray(from, from + 4), to);
      }
      context.putImageData(rotated, 0, 0);
    }
    const touch=run.controller.profile?.inputs?.touch !== false;
    $('rawFrameDescription').textContent = portrait
      ? `竖屏应用 · ${frame.height} × ${frame.width} · 设备视图已同步旋转`
      : `完整 ${frame.width} × ${frame.height} 固件帧 · ${touch?'支持触摸':'请使用设备按键'}`;
    if (['stopwatch', 'corep4x'].includes(state.selected.id) && !(run.controller instanceof PublicQemuRuntime)) {
      const first = $('rawFramePanel').hidden;
      $('rawFramePanel').hidden = false;
      $('deviceMount').classList.add('has-raw-frame');
      if (first) {
        state.shell?.viewer?.resize();
        state.shell?.resetView?.();
      }
      if (state.selected.id === 'stopwatch') {
        $('frameStatus').textContent = `原始屏幕帧 ${frame.width} × ${frame.height} · 帧 ${frame.sequence}`;
        canvas.dataset.frameSequence = frame.sequence;
        return;
      }
    }
    canvas.dataset.frameSequence = frame.sequence;
  }
  let applied;
  if (state.shell.setFrameLE) applied = state.shell.setFrameLE(frame.pixels, frame.width, frame.height, frame.sequence,
    {nativeRasterRotation:run.controller.profile?.nativeRasterRotation});
  else {
    const be = frame.pixels.slice();
    for (let i = 0; i < be.length; i += 2) [be[i], be[i + 1]] = [be[i + 1], be[i]];
    applied = state.shell.setFrame(be, frame.width, frame.height, frame.sequence);
  }
  if (applied !== false) {
    $('frameStatus').textContent = `实际屏幕 · ${frame.width} × ${frame.height} · 帧 ${frame.sequence}${run.controller.profile?.outputs?.kind==='stackchan-scs-qom-v1'&&$('deviceMount').dataset.outputKnown==='true'?' · '+$('deviceMount').dataset.outputLabel:''}`;
    $('deviceMount').dataset.frameSequence = frame.sequence;
  } else error(new Error(`固件输出 ${frame.width} × ${frame.height} 与当前模型屏幕不匹配。`));
}
async function startRun(audio) {
  if (state.busy || (state.stopUnconfirmed && !(canKeepNativeRecovery() && lane() === 'browser'))) return;
  const selection = state.selection;
  const keepPending = canKeepNativeRecovery() && ['auto', 'browser'].includes($('runtimeMode').value);
  await stopForNewWork(keepPending);
  if (selection !== state.selection) return;
  message('errorBanner');
  message('launchNotice');
  message('browserAudioStatus');
  const assembly=state.picker?.snapshot?.();
  if(assembly?.valid===false){error(new Error(assembly.issues?.[0]?.message||'请先调整 Unit 连线。'));updateCapability();return;}
  let kind = lane();
  state.nativeRecoveryNotice = kind === 'browser' ? nativeFallbackNotice() : '';
  if (state.nativeRecoveryNotice) message('launchNotice', state.nativeRecoveryNotice, {stage: true});
  if (kind === 'browser' && missingBrowserFirmware()) {
    updateCapability();
    return;
  }
  if (kind === 'model') {
    view('shell');
    status('model', '模型交互不执行固件');
    return;
  }
  if (!kind) {
    error(new Error(nativeFallbackNotice() || '当前设备需要兼容运行时。请连接仿真服务，或选择支持浏览器运行的设备。'));
    $('serviceConnection').open = true;
    return;
  }
  const generation = ++state.runGeneration,
    abort = (state.abort = new AbortController());
  const service = kind === 'service' ? state.service : null;
  const current = () => generation === state.runGeneration && selection === state.selection;
  state.busy = true;
  await state.picker?.setLocked(true, '停止当前运行后可修改 Unit 连线。');
  if (kind === 'browser') setBrowserModelsPaused(true);
  clearBrowserFrame();
  updateBrowserBoot(null);
  updateFirmwareIdentity(null);
  state.lastBrowserController=null;
  state.serial = '';
  state.serialBytes = 0;
  $('serialOutput').textContent = '';
  $('serialCount').textContent = '0 B';
  $('serialChannel').disabled = true;
  $('serialCopy').hidden = $('serialDownload').hidden = true;
  $('serialByteFormat').hidden = true;
  message('serialDownloadStatus');
  state.serialDownload = null;
  state.serialSource = null;
  const consoleOption = document.createElement('option');
  consoleOption.value = 'console'; consoleOption.textContent = '默认控制台';
  $('serialChannel').replaceChildren(consoleOption);
  delete $('serialChannel').dataset.channels;
  status('loading', '等待本次运行的屏幕帧');
  updateCapability();
  let run;
  try {
    const ref=reference(), nativeWorkbench=kind==='service'&&source()==='reference'&&ref?.nativeWorkbench;
    const nativeCloud=kind==='service'&&source()==='reference'&&ref?.nativeCloud;
    const uiflowStartup=nativeCloud?{mode:'cloud',reference_sha256:ref.sha256}:undefined;
    const network = !$('serviceNetworkOption').hidden && !$('serviceNetworkEnabled').checked
      ? null : undefined;
    const identitySupported=nativeCloud&&serviceCloudIdentity();
    const identityMac=identitySupported?$('cloudIdentityMac').value.trim():'';
    const deviceIdentity=identitySupported?(identityMac?{mac:identityMac}:{key:`uiflow-cloud-${state.selected.id}`}):undefined;
    if((nativeWorkbench||nativeCloud)&&$('firmwareSha').value.trim())throw new Error('此启动环境使用服务绑定的 UIFlow 固件。请清空自定义 SHA-256，或选择链接／本地文件校验指定固件。');
    let loaded, imported, createTicket;
    try {
      if (service) await service.devices({signal: abort.signal});
      if (!current()) return;
      if (service && nativeLaunchBlock()) throw Object.assign(new Error(nativeFallbackNotice()), {code:'workbench_recovery_blocked'});
      loaded = nativeWorkbench||nativeCloud ? {name:ref.name,size:0} : await firmware(abort.signal, generation);
      if (!current()) return;
      if (service && !nativeWorkbench && !nativeCloud) {
        message('runProgress', `已校验 ${loaded.name} · ${bytes(loaded.size)}，正在导入固件…`);
        imported = await service.importFirmware(new File([loaded.bytes], loaded.name, {type: 'application/octet-stream'}),
          state.selected.id, {signal: abort.signal});
      }
      if (service?.workbenchCreateRecovery && !nativeWorkbench)
        createTicket = await service.prepareCreate({signal:abort.signal});
    } catch (cause) {
      const unavailable = isServiceUnavailable(cause) || cause.code === 'workbench_instance_mismatch';
      if (!service || !current() || (!unavailable && cause.code !== 'workbench_recovery_blocked')) throw cause;
      if (unavailable) invalidateService(service);
      const browserRef = source() === 'reference' ? reference() : null;
      const sameFirmware = source() !== 'reference'
        || !!ref?.sha256 && ref.sha256 === browserRef?.sha256 && ref.url && ref.url === browserRef?.url;
      // This boundary precedes every native session or Preview create.
      if ($('runtimeMode').value !== 'auto' || lane() !== 'browser' || !sameFirmware || missingBrowserFirmware()) throw cause;
      kind = 'browser';
      setBrowserModelsPaused(true);
      state.browserServiceFallback = true;
      state.nativeRecoveryNotice = nativeFallbackNotice();
      message('launchNotice', state.nativeRecoveryNotice || '设备服务不可达，已改用浏览器运行（无服务端联网）。', {stage: true});
      updateNativeRecoveryControls();
      loaded ??= await firmware(abort.signal, generation);
    }
    if (!current()) return;
    clearBrowserOutputs(browserProfile(state.selected.id));
    message('runProgress', nativeCloud ? '正在启动官方 UIFlow2，联网与配对进度请查看设备屏幕…' : nativeWorkbench ? '正在启动本地 MicroPython 并连接所选 Unit…' : `已校验 ${loaded.name} · ${bytes(loaded.size)}，正在启动…`);
    run = {kind, generation, controller: null,cloudStartup:!!nativeCloud,
      cc1101Role:source()==='reference'?ref?.cc1101Role:undefined,sx1262Example:source()==='reference'?ref?.sx1262Example:undefined,
      dualKmeterSource:source()==='reference'?ref?.dualKmeterSource:undefined,
      networkFixture:source()==='reference'?ref?.networkFixture:undefined,
      moduleSource:source()==='reference'?ref?.moduleSource:undefined,
      modbusId:source()==='reference'?ref?.modbusId:undefined,modbusSource:source()==='reference'?ref?.modbusSource:undefined,
      usbHidId:source()==='reference'?ref?.usbHidId:undefined,usbHidSource:source()==='reference'?ref?.usbHidSource:undefined};
    const callbacks = {
      onSerial: (text) => {
        if (active(run)&&run.kind==='browser'&&!(run.controller instanceof PublicQemuRuntime&&run.controller.receipt?.usbSerialJtag)) appendSerial(text);
      },
      onSerialView: view => {if (active(run)) showSerialView(view);},
      onError: (cause) => {
        if (active(run)) {
          if (kind === 'browser') setBrowserModelsPaused(false);
          error(cause);
          status('error', '请查看错误信息或串口输出');
        } else if (run.stopping && run.stopGeneration === state.runGeneration) error(cause);
      },
    };
    if (kind === 'browser') {
      const BrowserRuntime = state.config.browser_runtime_engine==='qemu-wasm' ? PublicQemuRuntime : PublicBrowserRuntime;
      run.controller = new BrowserRuntime({
        ...callbacks,
        root,profiles:state.qemuProfiles,availableProfiles:state.config.browser_esp32sim_profiles,
        workbenchProfiles:state.workbenchProfiles,allowCandidateProfiles:state.config.publication_eligible===false,
        sdExamples:state.config.browser_sd_examples,
        onFrame: (frame) => applyBrowserFrame(frame, run),
        onCamera: ({width,height,rgb}) => {
          if (!active(run)) return;
          const canvas = $('browserCameraCanvas');
          if (canvas.width !== width || canvas.height !== height) {
            canvas.width = width;
            canvas.height = height;
          }
          const context = canvas.getContext('2d');
          const pixels = context.createImageData(width,height);
          for (let i=0,p=0;i<rgb.length;i+=3,p+=4) {
            pixels.data.set(rgb.subarray(i,i+3),p);
            pixels.data[p+3] = 255;
          }
          context.putImageData(pixels,0,0);
          canvas.hidden = false;
          $('browserCameraPanel').hidden = false;
        },
        onServo: ({yaw,pitch,packets}) => {
          if (!active(run)) return;
          state.shell?.applyVisualState?.([
            {type:'joint',target:'yaw',angleDeg:yaw},
            {type:'joint',target:'pitch',angleDeg:pitch},
          ]);
          state.shell?.viewer?.requestRender();
          $('deviceMount').dataset.outputKnown = 'true';
          $('deviceMount').dataset.outputSource = 'browser-esp32sim-serial-servo';
          $('deviceMount').dataset.servoPackets = String(packets);
          message('actuatorStatus',`舵机 · 左右 ${yaw.toFixed(1)}° · 抬头 ${pitch.toFixed(1)}°`);
        },
        onLeds: command => {
          if (!active(run)) return;
          state.shell?.applyVisualState?.(command);
          state.shell?.viewer?.requestRender();
          const hex = command.color.toString(16).padStart(6,'0').toUpperCase();
          $('frameStatus').textContent = `RGB #${hex}`;
        },
        onDeviceState: (value) => applyBrowserDeviceState(value, run),
        onUnitExampleState: () => {if(active(run))updateBrowserUnitExample(run);},
        onState: (value) => {
          if (active(run)) {
            const statusChanged = $('runtimeStatus').dataset.status !== value.status;
            if (run.controller instanceof PublicBrowserRuntime && run.consoleEpoch !== value.consoleEpoch) {
              run.consoleEpoch = value.consoleEpoch;
              run.python = null;
              run.pythonPhase = undefined;
              run.preparingResource = null;
            }
            applyBrowserPresentation(value);
            if (value.boot || run.controller instanceof PublicBrowserRuntime && value.runtime) updateFirmwareIdentity(value.runtime);
            if(value.boot) {
              updateBrowserBoot(value);
              const playback = value.runtime?.audio?.playback;
              if (playback === 'unavailable') message('browserAudioStatus','当前浏览器未能启动音频输出。');
            }
            status(value.status);
            if (statusChanged && run.controller instanceof PublicBrowserRuntime) updateCapability();
            if (value.status==='stopped'||value.status==='error') clearBrowserOutputs(run.controller.profile);
            if (['running', 'paused', 'error', 'stopped'].includes(value.status)) setBrowserModelsPaused(false);
          }
        },
      });
      if (run.controller instanceof PublicQemuRuntime) {
        state.lastBrowserController = run.controller;
        $('browserPir').checked = false;
        $('browserPirState').textContent = 'QOM: CLEAR';
      }
      state.run = run;
      state.shell?.focusInput?.();
      const gnssOptions=source()==='reference'&&ref?.gnssExample?{gnssExample:ref.gnssExample}:{};
      const radioOptions=run.cc1101Role?{capExample:`cc1101-rf-${run.cc1101Role}`,capPeer:true}:
        run.sx1262Example?{sx1262Example:run.sx1262Example}:{};
      const sidecarFile = state.selected.id === 'tab5' && $('browserSidecarFile').files[0];
      if (sidecarFile && sidecarFile.size > 1024 * 1024) throw new Error('Tab5 C6 ZIP 文件超过 1 MiB。');
      const sidecarArchive = sidecarFile ? await sidecarFile.arrayBuffer()
        : state.selected.id === 'tab5' ? await downloadTab5Sidecar(abort.signal) : undefined;
      let peerImage;
      if (run.networkFixture === IMAGEPLUS_HTTPS_EXAMPLE_ID) {
        const file = $('browserImagePlusFile').files[0];
        if (!file || file.size !== IMAGEPLUS_PEER_IMAGE.bytes) throw new Error('请选择官方 Image+ PNG。');
        peerImage = await file.arrayBuffer();
        if (await sha256Buffer(peerImage, {signal:abort.signal}) !== IMAGEPLUS_PEER_IMAGE.sha256)
          throw new Error('Image+ PNG 的 SHA-256 不匹配。');
      }
      if (!active(run) || abort.signal.aborted) return;
      await run.controller.start({device: state.selected.id,firmware:loaded.bytes,signal:abort.signal,...gnssOptions,...radioOptions,
        ...(sidecarArchive ? {sidecarArchive} : {}),
        ...(peerImage ? {peerImage} : {}),
        ...(run.dualKmeterSource ? {unitExample:DUAL_KMETER_EXAMPLE_ID} : {}),
        ...(run.networkFixture ? {networkFixture:run.networkFixture} : {}),
        ...(state.docsNetworkKind !== undefined && run.controller instanceof PublicBrowserRuntime
          ? {docsNetworkKind:state.docsNetworkKind} : {}),
        ...(run.moduleSource ? {unitExample:run.moduleSource.attachment||QRCODE_MODULE_ID} : {}),
        ...(run.modbusSource ? {unitExample:run.modbusId} : {}),
        ...(run.usbHidSource ? {unitExample:run.usbHidId} : {}),
        ...(audio ? {audio} : {})});
      if (audio && active(run) && run.controller instanceof PublicQemuRuntime && !run.controller.receipt?.audio) {
        message('browserAudioStatus','本次固件和素材未匹配已验证的声音示例。');
      }
    } else {
      const units = state.picker?.attachments(state.selected.id) || [];
      let outputProfile = null;
      if (state.selected.id === 'stackchan') {
        try {
          const registry = state.qemuProfiles || await loadQemuBrowserProfiles({root, signal: abort.signal});
          const board = registry.profiles.find(profile => profile.deviceId === 'stackchan');
          if (board?.outputs?.kind === 'stackchan-scs-qom-v1' && typeof imported?.sha256 === 'string' && /^[a-f0-9]{64}$/.test(imported.sha256)) outputProfile = {
            deviceId: board.deviceId, board: board.board, outputs: structuredClone(board.outputs), firmwareSHA256: imported.sha256,
          };
        } catch (cause) {
          if (abort.signal.aborted) throw cause;
        }
      }
      if (generation !== state.runGeneration) return;
      if (nativeLaunchBlock()) throw new Error(nativeFallbackNotice());
      clearBrowserOutputs(outputProfile);
      if (state.selected.id === 'stackchan' && !outputProfile) message('actuatorStatus', '当前服务的舵机状态尚未绑定。');
      if (createTicket) {
        const pending = newPendingNativeCreate(service, state.selected.id, createTicket);
        const release = await claimPendingNativeCreate(pending);
        if (!release) throw new Error('原生会话创建标识已由另一标签页使用。');
        if (!current()) {release(); return;}
        if (nativeLaunchBlock()) {
          release();
          throw new Error(nativeFallbackNotice());
        }
        const pendingKey = pendingNativeKey(pending);
        state.pendingNative.set(pendingKey, pending);
        const storage = writePendingNativeCreates(state.pendingNative);
        if (!storage) {
          state.pendingNative.delete(pendingKey);
          release();
          throw new Error('浏览器无法记录待恢复会话，无法安全启动原生设备。');
        }
        state.nativeRecoveryOwners.set(pending.key, release);
        run.recovery = pending;
        if (storage === 'history') message('launchNotice', '会话存储不可用。刷新后将从本页历史恢复，重新连接服务后可确认租约。', {stage: true});
      }
      run.controller = new PublicSessionController({
        ...callbacks,
        service,
        ...(run.recovery ? {createKey:()=>run.recovery.key} : {}),
        shell: state.shell,
        outputProfile,
        onDeviceState: value => applyBrowserDeviceState(value, run, outputProfile),
        onOutputState: value => {
          if (!active(run) || value.status === 'available') return;
          clearBrowserOutputs(outputProfile);
          message('actuatorStatus', value.status === 'pending' ? '正在等候新的舵机状态。' : '暂未取得可验证的舵机状态，可重置会话后重试。');
        },
        unitContainer: $('runtimeUnitPanel'),
        onState: (value) => {
          if (active(run)) {
            run.python?.bindSession(value.session);
            if (['stopped', 'failed'].includes(value.status)) clearBrowserOutputs(outputProfile);
            status(value.status, value.frameReady ? '实际会话屏幕已更新' : '等待应用显示帧', value.session);
          }
        },
      });
      state.run = run;
      if(nativeWorkbench) {
        run.python=new PublicServiceProgram({service,controller:run.controller,
          onState:()=>{if(active(run))updatePythonControls();}});
        status('booting', '正在连接本地 MicroPython 编程环境');
        await run.python.start({deviceId:state.selected.id,network,units,signal:abort.signal});
      } else await run.controller.start({deviceId:state.selected.id,...(nativeCloud?{uiflowStartup,deviceIdentity}:{firmwareId:imported.firmware_id,network}),units,signal:abort.signal});
    }
    if (active(run)) message('runProgress', nativeCloud ? '已创建官方 UIFlow2 会话，启动和配对进度请查看设备屏幕。' : nativeWorkbench ? `已启动 ${loaded.name}` : `已加载 ${loaded.name} · ${bytes(loaded.size)}`);
  } catch (cause) {
    if (generation === state.runGeneration) {
      const unavailable = service && isServiceUnavailable(cause);
      if (unavailable) invalidateService(service);
      if (run?.kind === 'service' && state.run === run && (run.controller.createIntent?.uncertain
          || run.python?.createIntent?.uncertain || (unavailable && run.controller.current))) {
        state.stopUnconfirmed = true;
        status('stop_pending', '会话分配或停止状态未确认，请恢复服务后重试停止');
        error(new Error(`原生会话状态未确认。请恢复服务后点击「重试停止」：${cause.message}`, {cause}), {stage: true});
        return;
      }
      if (run?.controller && state.run === run) {
        try {
          await stopRun();
        } catch {
          return;
        } // The retained native session must be stopped before retrying.
      }
      error(cause);
      status(cause.name === 'AbortError' ? 'stopped' : 'error', '可修改固件或运行选项后重试');
      setBrowserModelsPaused(false);
      state.busy = false;
      if(!state.run)await state.picker?.setLocked(false);
      updateCapability();
    }
  } finally {
    if (generation === state.runGeneration) {
      setBrowserModelsPaused(false);
      state.busy = false;
      updateCapability();
    }
  }
}
function updateServiceLinks() {
  for (const link of document.querySelectorAll('[data-service-console]')) {
    if (state.service) {
      link.href = new URL(link.dataset.serviceConsole, state.service.url + '/').href;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.title = '打开已连接服务的控制台';
    } else {
      link.href = '#serviceConnection';
      link.removeAttribute('target');
      link.removeAttribute('rel');
      link.title = '连接仿真服务后打开控制台';
    }
  }
}
function invalidateService(service) {
  if (state.service !== service) return;
  state.service = null;
  state.serviceDevices = [];
  updateServiceLinks();
  void refreshServiceSessions();
  message('serviceStatus', '设备服务不可达，请重新连接。');
  renderDevices();
}
async function connectService() {
  const generation = ++state.serviceGeneration;
  $('connectServiceBtn').disabled = true;
  message('serviceStatus', '正在连接…');
  let service;
  try {
    const url = normalizeServiceUrl($('serviceUrl').value.trim());
    service = new PublicDeviceService(url, {token: $('serviceToken').value});
    const result = await service.devices();
    if (generation !== state.serviceGeneration) return;
    if (
      !Array.isArray(result.devices) ||
      result.devices.some((device) => !device || typeof device.device_id !== 'string' || typeof device.creatable !== 'boolean') ||
      new Set(result.devices.map((device) => device.device_id)).size !== result.devices.length
    )
      throw new Error('服务返回的设备目录无效。');
    // Keep the current service until the candidate is admitted. If a remote
    // stop fails, its durable recovery record stays scoped to that service.
    if (state.stopUnconfirmed || state.busy || state.run?.kind === 'service') await stopForNewWork(true);
    if (generation !== state.serviceGeneration) return;
    state.service = service;
    state.serviceDevices = result.devices;
    refreshNativeRecoveryNotice();
    $('cloudIdentityMac').value='';
    updateReferenceDefault();
    $('serviceUrl').value = service.url;
    try {history.replaceState({...history.state, workbenchServiceUrl: service.url}, '');} catch {}
    message('errorBanner');
    updateServiceLinks();
    message('serviceStatus', `仿真服务已连接 · ${state.serviceDevices.filter((d) => d.creatable).length} 个可运行设备；设备联网状态请查看屏幕。`);
    updateNativeRecoveryStage();
    if (pendingNative(service.url)) await recoverReloadedNative(service.url);
    if (generation !== state.serviceGeneration) return;
    updateReferenceDefault();
    await loadServiceUnits(state.selection);
    renderDetails();
    updateCapability();
    renderDevices();
    void refreshServiceSessions();
  } catch (cause) {
    if (generation === state.serviceGeneration) {
      if (service && state.service?.url === service.url && state.service.token === service.token && isServiceUnavailable(cause))
        invalidateService(state.service);
      if (state.service) {
        $('serviceUrl').value = state.service.url;
        $('serviceToken').value = state.service.token;
      } else {
        state.serviceDevices = [];
        state.inventory = state.localUnitInventory;
        await state.picker?.updateInventory(state.localUnitInventory);
      }
      message('serviceStatus', `连接失败：${cause.message}${state.service ? '；已保留原服务连接与 Unit 配置。' : ''}`);
      updateServiceLinks();
      renderUnits();
      updateCapability();
    }
  } finally {
    if (generation === state.serviceGeneration) $('connectServiceBtn').disabled = false;
  }
}
async function loadServiceUnits(selection) {
  const service = state.service,
    deviceId = state.selected?.id;
  if (!service || !state.serviceDevices.some((d) => d.device_id === deviceId && d.creatable)) {
    state.inventory = state.localUnitInventory;
    await state.picker?.updateInventory(state.localUnitInventory);
    renderUnits();
    return;
  }
  try {
    const inventory = await service.units(deviceId);
    if (selection !== state.selection || service !== state.service) return;
    state.inventory = inventory;
    await state.picker?.updateInventory(inventory);
    renderUnits();
  } catch (cause) {
    if (selection !== state.selection || service !== state.service) return;
    if (isServiceUnavailable(cause)) {
      invalidateService(service);
      updateCapability();
      return;
    }
    const detail = `服务已连接，Unit 目录读取失败：${cause.message}`;
    message('serviceStatus', detail);
    state.picker?.reportError(new Error(detail));
  }
}
async function refreshServiceSessions() {
  const service=state.service, generation=++state.serviceSessionsGeneration;
  const current=()=>service===state.service&&generation===state.serviceSessionsGeneration;
  if(!service){$('serviceSessionList').replaceChildren();$('sessionsStatus').textContent='连接仿真服务后，可在这里查看已有会话。';return;}
  try {
    const result=await service.request('/api/v1/sessions');
    if(!current())return;
    const sessions=[...new Map((result.sessions||[]).map(session=>[session.session_id,session])).values()], rows=[];
    $('sessionsStatus').textContent=`${sessions.length} 个会话 · 打开已有会话不会重新创建设备。`;
    for(const session of sessions) {
      const row=node('div','workbench-session');
      row.append(node('strong','',state.devices.find(d=>d.id===session.device_id)?.name||session.device_id),
        node('small','',`${session.state} · ${session.session_id.slice(0,8)}`));
      if(['running','booting'].includes(session.state)) {
        const button=node('button','text-button','在工作台打开');button.type='button';
        button.addEventListener('click',()=>{if(service===state.service)void openServiceSession(session.session_id).catch(error);});row.append(button);
      }
      rows.push(row);
    }
    $('serviceSessionList').replaceChildren(...rows);
  } catch(cause){if(current())$('sessionsStatus').textContent=`会话读取失败：${cause.message}`;}
}
async function openServiceSession(id) {
  if (pendingNative() && !state.run) throw new Error('请先确认上次原生会话已停止。');
  if(state.run?.kind==='service'&&state.run.controller.current?.session_id===id&&!state.run.stopping) {
    state.openGeneration++;
    $('deviceMount').scrollIntoView({block:'center'});return;
  }
  const service=state.service, openGeneration=++state.openGeneration, session=await service.session(id);
  const current=()=>service===state.service&&openGeneration===state.openGeneration;
  if(!current())return;
  if(!state.devices.some(d=>d.id===session.device_id))throw new Error('当前工作台尚无此设备模型。');
  await selectDevice(session.device_id,{openGeneration});
  if(!current()||state.selected?.id!==session.device_id)return;
  await state.picker?.attachShell(null);
  if(!current())return;
  const run={kind:'service',generation:++state.runGeneration,owned:false,cloudStartup:session.uiflow_startup?.mode==='cloud'};
  run.controller=new PublicSessionController({service,shell:state.shell,unitContainer:$('runtimeUnitPanel'),
    onSerialView:view=>{if(active(run))showSerialView(view);},onError:cause=>{if(active(run))error(cause);},
    onState:value=>{if(active(run)){run.python?.bindSession(value.session);status(value.status,value.frameReady?'实际会话屏幕已更新':'等待应用显示帧',value.session);}}});
  state.run=run;await state.picker?.setLocked(true,'当前显示已创建的会话，停止查看后可修改装配草稿。');
  if(!current()||!active(run))return;
  if(session.management_binding||session.program_transport==='uart-repl'){
    run.python=new PublicServiceProgram({service,controller:run.controller,onState:()=>{if(active(run))updatePythonControls();}});
    await run.python.attach(session);
  } else await run.controller.adoptSession(session,{owned:false});
  if(!current()||!active(run)){await run.controller.stop();return;}
  status(session.state,'已打开现有会话；停止查看不会结束原会话');
  $('stopBtn').textContent='停止查看';
  $('deviceMount').scrollIntoView({block:'center'});
}
function chainAccessory(id) {
  const accessory = id?.startsWith('chain-') ? id.slice(6) : '';
  return Object.hasOwn(CHAIN_INPUT_FIELDS, accessory) ? accessory : null;
}
function unitAvailability(id) {
  if (chainAccessory(id)) {
    if (state.selected?.id !== 'chain-captain') return '本机未接入';
    if (lane() === 'browser' && state.config.browser_runtime_engine === 'esp32sim') return '本机可运行';
    const device = state.serviceDevices.find(row => row.device_id === 'chain-captain');
    return device?.creatable && device.runtimes?.esp32sim?.backend_ready
      ? '本机可运行' : '需可用的 esp32sim 服务';
  }
  const unit = state.inventory?.units?.find(row => row.id === id);
  if (!['implemented', 'validated'].includes(unit?.runtime?.status)) return '仅模型';
  const deviceId = state.selected?.id;
  if (!unit.runtime.hosts?.includes(deviceId) || unit.host_admission?.admitted === false) return '本机未接入';
  const device = state.serviceDevices.find(row => row.device_id === deviceId);
  if (!state.service || !device?.creatable ||
      !device.runtimes?.esp32sim?.backend_ready) {
    return '需可用的 esp32sim 服务';
  }
  return '本机可运行';
}
function runnableUnit(id) {
  return unitAvailability(id) === '本机可运行';
}
function renderUnits() {
  const query = $('unitSearch').value.trim().toLowerCase(),
    filtered = state.units.filter(
      (unit) =>
        `${unit.name} ${unit.id} ${unit.sku || ''}`.toLowerCase().includes(query) &&
        (state.unitFilter !== 'runtime' || runnableUnit(unit.id)),
    );
  $('unitResults').textContent =
    `${filtered.length} 个匹配${state.unitFilter === 'runtime' && !state.service ? ' · 先连接服务以确认运行支持' : ''}`;
  $('unitList').replaceChildren();
  for (const unit of filtered) {
    const button = node('button', 'unit-choice');
    button.type = 'button';
    button.dataset.unitModel = unit.id;
    button.setAttribute('aria-pressed', String(state.selectedUnit === unit.id));
    button.append(
      node('strong', '', unit.name),
      node('small', '', `${unit.sku || unit.id} · ${unitAvailability(unit.id)}`),
    );
    button.addEventListener('click', () => void selectUnit(unit.id).catch(error));
    $('unitList').append(button);
  }
  if (!filtered.length)
    $('unitList').append(
      node(
        'p',
        'empty-list',
        state.unitFilter === 'runtime'
          ? '当前没有已确认可运行的 Unit。可以浏览全部模型，或连接兼容服务。'
          : '没有匹配的 Unit。试试型号或 SKU。',
      ),
    );
  renderSelectedUnit();
}
function unitAddDisabled() {
  if (!state.selectedUnit || state.busy) return true;
  if (chainAccessory(state.selectedUnit)) return state.selected?.id !== 'chain-captain';
  return !state.picker || !!state.run;
}
function renderSelectedUnit() {
  const unit = state.units.find(row => row.id === state.selectedUnit);
  if (!unit) return;
  $('unitTitle').textContent = unit.name;
  $('unitCapability').textContent = unitAvailability(unit.id);
  $('addSelectedUnitBtn').disabled = unitAddDisabled();
  $('addSelectedUnitBtn').textContent = chainAccessory(unit.id) ? '打开 Chain 配件控制' : '添加到当前设备';
  $('unitPreviewNote').textContent = `下方为独立目录模型，不连接运行中的设备。添加到 ${state.selected?.name || '所选设备'} 后可在上方主机模型中查看连线；运行能力以所选后端为准。`;
}
function setBrowserModelsPaused(paused) {
  state.browserModelsPaused = paused;
  for (const shell of [state.shell, state.unitShell]) {
    if (paused) shell?.pauseRendering?.();
    else shell?.resumeRendering?.();
  }
}
function disposeUnitPreview() {
  state.unitPreviewGeneration++;
  state.unitShell?.dispose();
  state.unitShell = null;
  $('unitModelMount').replaceChildren();
  delete $('unitModelMount').dataset.unitId;
}
async function selectUnit(id) {
  const unit = state.units.find((unit) => unit.id === id);
  if (!unit) return;
  disposeUnitPreview();
  const generation = state.unitPreviewGeneration;
  state.selectedUnit = id;
  renderUnits();
  $('unitDetailBody').replaceChildren();
  for (const text of [unit.sku, ...(unit.limitations || []), unit.nextAction].filter(Boolean))
    $('unitDetailBody').append(node('p', '', text));
  $('unitDetails').hidden = false;
  $('unitDetails').open = false;
  const mount = node('div', 'unit-render-mount');
  $('unitModelMount').replaceChildren(node('p', 'stage-loading', '正在准备 Unit 模型…'));
  let shell;
  try {
    shell = await createVisualModelShell(mount, id);
  } catch (cause) {
    if (generation !== state.unitPreviewGeneration) return;
    $('unitModelMount').replaceChildren(node('p', 'stage-loading', 'Unit 模型暂时不可用，请重新选择后重试。'));
    throw cause;
  }
  if (generation !== state.unitPreviewGeneration) {
    shell.dispose();
    return;
  }
  state.unitShell = shell;
  $('unitModelMount').replaceChildren(mount);
  $('unitModelMount').dataset.unitId = id;
  shell.viewer?.resize();
  shell.resetView?.();
  if (state.browserModelsPaused) shell.pauseRendering?.();
}
async function share() {
  try {
    const selectedSource = source(),
      ref = reference(),
      firmwareUrl =
        selectedSource === 'url' ? $('firmwareUrl').value.trim() : selectedSource === 'reference' ? ref?.url : null;
    const url = buildShareUrl(
      {
        deviceId: state.selected.id,
        firmware: firmwareUrl,
        sha256: $('firmwareSha').value.trim() || (selectedSource === 'reference'&&!ref?.nativeCloud ? ref?.sha256 : null),
        serviceUrl: $('serviceUrl').value.trim(),
        mode: selectedSource==='reference'&&(ref?.exampleId||ref?.gnssExample||ref?.cc1101Role||ref?.sx1262Example||ref?.dualKmeterSource||ref?.moduleSource||ref?.modbusSource||ref?.networkFixture||ref?.usbHidSource)&&$('runtimeMode').value==='auto'?'browser':$('runtimeMode').value,
        autostart: $('runtimeMode').value !== 'model'&&!(selectedSource==='reference'&&(ref?.nativeCloud||ref?.gnssExample||ref?.cc1101Role||ref?.sx1262Example||ref?.dualKmeterSource||ref?.moduleSource||ref?.modbusSource||ref?.networkFixture||ref?.usbHidSource)),
      },
      new URL(root),
    );
    if (state.config.browser_qemu_available && state.config.browser_esp32sim_profiles?.length &&
        state.config.browser_runtime_engine === 'qemu-wasm') url.searchParams.set('engine','qemu-wasm');
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(url);
      $('shareStatus').textContent =
        selectedSource === 'reference'&&ref?.nativeCloud
          ? '已复制设备链接。连接支持云端配对的服务后，可启动官方 UIFlow2。'
          : selectedSource === 'reference'&&ref?.gnssExample
          ? '已复制设备和固件链接。打开后选择「LoRa Cap 定位」。'
          : selectedSource === 'reference'&&ref?.cc1101Role
          ? '已复制工作台链接。打开后选择 CC1101 角色，并输入当前配对码。'
          : selectedSource === 'reference'&&ref?.sx1262Example
          ? '已复制工作台链接。打开后选择对应的 LoRa Cap 和角色，再输入当前配对码。'
          : selectedSource === 'reference'&&ref?.dualKmeterSource
          ? '已复制工作台链接。打开后选择「CoreS3 Dual Kmeter」。'
          : selectedSource === 'reference'&&ref?.moduleSource
          ? '已复制工作台链接。打开后选择对应的 CoreS3 模块例程。'
          : selectedSource === 'reference'&&ref?.modbusSource
          ? '已复制工作台链接。打开后选择对应的 CoreS3 Modbus RTU 角色。'
          : selectedSource === 'local'
          ? '已复制设备链接。本地文件需由对方重新选择。'
          : '已复制链接，打开即可加载对应设备与固件。';
    } else $('shareStatus').textContent = `分享链接：${url}`;
  } catch (cause) {
    error(cause);
  }
}
async function json(url, fallback) {
  const response = await fetch(url);
  if (!response.ok) {
    if (fallback !== undefined) return fallback;
    throw new Error(`站点资源读取失败（${response.status}）。`);
  }
  return response.json();
}
function sendEmbed(type, fields = {}) {
  if (state.embed) {
    window.parent.postMessage({type: `m5emu:${type}`, version: EMBED_PROTOCOL_VERSION, ...fields}, state.embed.origin);
  }
}

function reportEmbedStatus(status, message, fields = {}) {
  state.embed?.reporter.status(status, message, state.embed.codeReady, fields);
}

function configureEmbed(launch, programming) {
  const toolbar = $('embedToolbar');
  toolbar.prepend($('startBtn'), $('stopBtn'));
  toolbar.append($('embedNetwork'), $('runtimeStatus'), $('openStandalone'));
  const labels = state.embedLabels;
  $('embedResetBtn').textContent = labels.reset;
  $('embedSerialBtn').textContent = labels.serial;
  $('openStandalone').textContent = labels.full;
  toolbar.hidden = false;
  if (programming) $('serialDrawer').querySelector('.console-content').append($('pythonOutput'));
  const serial = $('serialDrawer');
  serial.addEventListener('toggle', () => $('embedSerialBtn').setAttribute('aria-expanded', String(serial.open)));
  $('embedSerialBtn').addEventListener('click', () => {
    serial.open = !serial.open;
    if (serial.open) $('serialOutput').scrollTop = $('serialOutput').scrollHeight;
  });
  $('embedResetBtn').addEventListener('click', () => {
    if (!$('embedResetBtn').disabled) $('startBtn').click();
  });

  if (window.parent === window || !launch.parentOrigin) return;
  state.embed = {origin: launch.parentOrigin, codeReady: false, reporter: createEmbedReporter(sendEmbed)};
  window.addEventListener('message', event => {
    const command = parseEmbedCommand(event, window.parent, state.embed.origin);
    if (!command) return;
    if (command.type === 'm5emu:stop') {
      void stopRun().then(() => reportEmbedStatus('stopped', '', {command: 'stop'})).catch(error);
    } else if (command.type === 'm5emu:start') {
      if (!state.run && !$('startBtn').disabled) $('startBtn').click();
    } else if (programming && state.embed.codeReady && !$('pythonRunBtn').disabled
      && state.run?.controller?.receipt?.firmwareInputSha256 === launch.sha256) {
      $('pythonSource').value = command.code;
      void runPython();
    }
  });
  sendEmbed('ready');
  const reportSize = () => {
    const width = document.documentElement.clientWidth;
    const toolbarHeight = toolbar.getBoundingClientRect().height;
    state.embed.reporter.resize(preferredEmbedHeight(launch.device.id, width, toolbarHeight));
  };
  const resize = new ResizeObserver(reportSize);
  resize.observe(toolbar);
  reportSize();
}

async function init() {
  state.pendingNative = readPendingNativeCreates();
  const params = new URLSearchParams(location.search);
  state.embedMode = params.get('embed') === '1';
  if (state.embedMode) {
    const language = params.get('lang');
    state.embedLabels = embedLabels(language);
    document.documentElement.lang = language === 'zh_CN' ? 'zh-CN' : language === 'ja' ? 'ja' : 'en';
    document.documentElement.classList.add('public-embed-root');
    document.body.classList.add('public-embed');
  }
  for (const item of document.querySelectorAll('[data-site-link]')) item.href = assetUrl(item.dataset.siteLink, root);
  updateServiceLinks();
  for (const item of document.querySelectorAll('[data-asset]')) item.src = assetUrl(item.dataset.asset, root);
  const [catalog, visual, browser, config, thumbnails] = await Promise.all([
    json(assetUrl('devices/catalog.json')),
    json(assetUrl('platform/web/vendor/m5stack-models/catalog/products.json')),
    json(assetUrl('platform/web/browser-profiles.json'), {devices: []}),
    json(assetUrl('platform/web/site-config.json'), {}),
    json(assetUrl('platform/web/assets/device-thumbnails/manifest.json'), {images: {}}),
  ]);
  deviceThumbnails = thumbnails.images;
  const engines = $('browserEngine');
  const mixed = config.browser_qemu_available && config.browser_esp32sim_profiles?.length;
  if (mixed) {
    state.followBrowserDefaults = !['qemu-wasm','esp32sim'].includes(params.get('engine'));
    try { state.qemuProfiles = await loadQemuBrowserProfiles({root}); }
    catch { /* A missing secondary runtime must not block esp32sim or model browsing. */ }
    let engine = params.get('engine');
    if (state.followBrowserDefaults) {
      const requested = params.get('device');
      let row;
      try { if (requested) row = resolveDevice(requested, [...catalog.devices, ...browser.devices]); }
      catch { /* The launch parser reports an unknown device below. */ }
      engine = defaultBrowserEngine(row?.id || 'cores3',config);
    }
    config.browser_runtime_engine = engine;
    $('browserEngineFields').hidden = false;
    engines.value = config.browser_runtime_engine;
    engines.addEventListener('change', () => {
      const url = new URL(location.href);
      url.searchParams.set('engine',engines.value);
      if (state.selected) url.searchParams.set('device',state.selected.id);
      url.searchParams.set('autostart','0');
      location.assign(url);
    });
  }
  state.config = config;
  if (config.browser_runtime_engine === 'esp32sim' && config.browser_esp32sim_workbench === true) {
    try { state.workbenchProfiles = await loadUIFlowWorkbenchProfiles({root}); }
    catch { /* Stock and uploaded firmware can run without programming profiles. */ }
  }
  if (config.browser_runtime_engine === 'qemu-wasm') {
    try {
      [state.qemuProfiles,state.workbenchProfiles]=await Promise.all([state.qemuProfiles || loadQemuBrowserProfiles({root}),loadUIFlowWorkbenchProfiles({root})]);
      const isolation = await ensurePublicIsolation({root});
      if (isolation.reloading) return;
    } catch (cause) {
      state.browserUnavailableReason = cause.code === 'coi_isolation_failed' && window.parent !== window
        ? '此嵌入页面未能启用固件所需的共享内存，可能是浏览器不支持嵌入隔离。请在新标签页直接打开模拟器。'
        : `${cause.message} 仍可浏览模型或连接 HTTPS 仿真服务。`;
    }
    renderBrowserHistory();
  }
  const rows = new Map(catalog.devices.map((d) => [d.id, {...d}]));
  for (const model of visual.products.filter((m) => m.category === 'controller'))
    if (!rows.has(model.id))
      rows.set(model.id, {
        id: model.id,
        name: model.name,
        sku: model.sku,
        visual_only: true,
        display: model.display,
        hardware: {display: model.display, controls: []},
        shell: {preset: 'core'},
        runtime: {status: 'visual-only'},
      });
  for (const profile of browser.devices) {
    const native = rows.get(profile.id);
    // An experimental browser profile cannot overwrite a native device's
    // wiring, path, or admission. Its complete row can replace a preview.
    if (native && !native.visual_only) {
      rows.set(profile.id, {...native, browser:profile.browser});
    } else if (config.browser_runtime_engine === 'qemu-wasm' && native && browserProfile(profile.id)) {
      rows.set(profile.id, {...native, visual_only:false, browser:profile.browser,
        runtime:{status:'browser-runtime'}});
    } else {
      rows.set(profile.id, profile);
    }
  }
  state.series = catalog.series;
  state.devices = [...rows.values()];
  state.units = visual.products.filter((model) => model.category === 'unit');
  const [unitCatalog,hostPorts,runtimeProfiles]=await Promise.all([
    json(assetUrl('platform/units/catalog.json')),json(assetUrl('platform/units/host-ports.json')),
    json(assetUrl('platform/units/runtime-profiles.json'))]);
  state.localUnitInventory={units:unitCatalog.units.map(unit=>({...unit,runtime:runtimeProfiles.units[unit.id]||{}})),hosts:hostPorts.hosts};
  state.inventory=state.localUnitInventory;
  state.picker=await createPublicUnitAssembly($('unitAssemblyPanel'),{deviceId:'cores3',catalog:state.localUnitInventory,
    onChange:()=>updateCapability(),onError:error});
  $('deviceCount').textContent = `${state.devices.length} 个设备及模型`;
  $('unitCount').textContent = `${state.units.length} 个 Unit 模型`;
  $('catalogChip').textContent = `${state.devices.length} 个设备及模型 / ${state.units.length} 个 Unit 模型`;
  let launch;
  if (!params.has('device')) params.set('device', config.browser_esp32sim_profiles?.[0] === 'papers3' ? 'stopwatch' : 'cores3');
  try {
    launch = parseLaunchConfig(params.toString(), state.devices);
  } catch (cause) {
    error(cause);
    launch = {device: null, warnings: [], mode: 'auto', serviceUrl: '', firmware: null};
  }
  if (!launch.device && params.get('embed') === '1') return;
  state.docsNetworkKind = launch.docsNetworkKind;
  if (state.embedMode || launch.docsNetworkKind !== undefined) {
    $('embedNetwork').textContent = (state.embedLabels || embedLabels(params.get('lang') ?? 'zh_CN')).wifiNtp;
  }
  $('runtimeMode').value = launch.mode;
  let previousServiceUrl;
  try {previousServiceUrl = normalizeServiceUrl(history.state?.workbenchServiceUrl); } catch {}
  const configuredServiceUrl = launch.serviceUrl || previousServiceUrl || config.service_url
    || (state.pendingNative.size === 1 ? state.pendingNative.values().next().value.url : '');
  $('serviceUrl').value = configuredServiceUrl;
  if(configuredServiceUrl&&new URL(configuredServiceUrl).origin===location.origin) {
    $('localObservatoryLink').hidden = false;
    try {$('serviceToken').value=sessionStorage.getItem('m5-service-token')||'';} catch {}
  }
  if (launch.firmware) {
    $('firmwareUrl').value = launch.firmware;
    document.querySelector('[name="firmwareSource"][value="url"]').checked = true;
  }
  if (launch.sha256) $('firmwareSha').value = launch.sha256;
  if (launch.warnings.length) message('launchNotice', launch.warnings.join(' '));
  renderDevices();
  renderUnits();
  if (launch.device) {
    await selectDevice(launch.device.id);
    const programming = !launch.firmware && getUIFlowWorkbenchFirmware(state.workbenchProfiles, launch.device.id, launch.sha256);
    if (programming) {
      state.referenceExplicit = true;
      $('referenceExample').value = programming.exampleId || 'uiflow';
    } else if (launch.sha256===DEMO_FIRMWARE.firmwareSHA256) $('referenceExample').value='stock-div8';
    else if (launch.sha256===WALLCLOCK_DEMO_FIRMWARE.firmwareSHA256)
      $('referenceExample').value=config.browser_wallclock_example ? 'wallclock-candidate' : 'stock-div8';
    else if(state.qemuProfiles?.profiles.some(row=>row.deviceId===launch.device.id&&row.fixture?.firmwareSHA256===launch.sha256))$('referenceExample').value='probe';
    if(launch.sha256)$('firmwareSha').value=launch.sha256;
    renderDetails();updateCapability();
    if (launch.embed && (config.browser_runtime_engine !== 'esp32sim' || !browserProfile(launch.device.id) || !(programming || launch.firmware))) {
      throw new Error('该设备或固件尚未取得 esp32sim 浏览器嵌入准入。');
    }
    if (launch.embed) configureEmbed(launch, programming);
    if (launch.embed || window.parent !== window) {
      $('openStandalone').href = buildStandaloneUrl(launch, {
        engine:params.get('engine'), language:params.get('lang'), pageUrl:location.href,
      });
      $('openStandalone').hidden = false;
    }
  }
  else {
    $('stageTitle').textContent = '请选择设备';
    $('deviceMount').replaceChildren(node('p', 'stage-loading', '链接中的设备无法确认，请从设备列表选择。'));
  }
  if (
    configuredServiceUrl &&
    launch.device &&
    !['browser', 'model'].includes(launch.mode)
  )
    await connectService();
  else if (pendingNative(configuredServiceUrl)) await recoverReloadedNative(configuredServiceUrl);
  const sharedReference = (reference()?.composed || reference()?.composedProbe || reference()?.composedWorkbench) && launch.sha256 === reference().sha256;
  if ((launch.firmware || sharedReference) && launch.autostart && launch.device) {
    if (lane()) await startRun();
    else if (launch.embed) throw new Error('设备的浏览器运行环境不可用。');
    else message('launchNotice', '已读取链接中的设备与固件。此设备需要仿真服务，连接后点击开始运行。');
  }
}
function renderBrowserHistory() {
  const rows = browserQemuHistory();
  $('browserHistory').hidden = rows.length === 0;
  $('browserHistoryText').textContent = rows.map(row=>`${row.stopped_at} · ${row.receipt.deviceId||'cores3'} · ${row.receipt.firmwareSha256.slice(0,12)} · ${row.cleanup.gracefulExit ? '正常退出' : '已释放浏览器容器'}`).join('\n');
}
$('search').addEventListener('input', () => {
  activeDeviceGroup = '';
  renderDevices({resetScroll: true});
});
$('unitSearch').addEventListener('input', renderUnits);
for (const button of document.querySelectorAll('[data-device-filter]'))
  button.addEventListener('click', () => {
    state.deviceFilter = button.dataset.deviceFilter;
    for (const b of document.querySelectorAll('[data-device-filter]'))
      b.setAttribute('aria-pressed', String(b === button));
    renderDevices({resetScroll: true});
  });
for (const button of document.querySelectorAll('[data-unit-filter]'))
  button.addEventListener('click', () => {
    state.unitFilter = button.dataset.unitFilter;
    for (const b of document.querySelectorAll('[data-unit-filter]'))
      b.setAttribute('aria-pressed', String(b === button));
    renderUnits();
  });
for (const input of document.querySelectorAll('[name="firmwareSource"]'))
  input.addEventListener('change', () => {
    state.automaticUploadSource = false;
    sourceChanged();
  });
$('referenceExample').addEventListener('change', () => {
  state.referenceExplicit=true;
  $('firmwareSha').value='';
  $('shareStatus').textContent='';
  renderDetails();updateCapability();
});
for (const button of document.querySelectorAll('[data-view]'))
  button.addEventListener('click', () => view(button.dataset.view));
$('resetViewBtn').addEventListener('click', () => {
  state.shell?.resetView?.();
  if (!state.shell?.resetView) state.shell?.viewer?.fit();
});
$('startBtn').addEventListener('click', () => {
  const request = $('browserAudioOptIn').checked ? browserAudioExample() : null;
  let player, unavailable = false;
  if (request) {
    try { player = request === 'speaker' ? createBrowserAudioPlayer() : createQemuAudioPlayer(); } catch { unavailable = true; }
  }
  void startRun(player ? {request,player} : undefined).catch(error).finally(() => {
    if (player && state.run?.controller?.audioPlayer !== player) player.close();
    if (unavailable && state.run?.kind === 'browser' && browserAudioExample() === request)
      message('browserAudioStatus','当前浏览器未能启动音频输出。');
  });
});
$('stopBtn').addEventListener('click', () => void (pendingNative() && !state.run ? recoverReloadedNative() : stopRun()).catch(error));
$('uiflowPushDownloadSwitch').addEventListener('change', event => void setUIFlowPushDownload(event.currentTarget.checked));
$('uiflowPushDownloadEnable').addEventListener('click', () => void setUIFlowPushDownload(true));
$('mobileRunNoticeAction').addEventListener('click', () => {
  const pending = pendingNative();
  const stop = pending && state.run?.recovery?.key !== pending.key && !(state.stopUnconfirmed && state.run?.kind === 'service')
    ? recoverReloadedNative() : stopRun();
  void stop.catch(error);
});
$('serviceUrl').addEventListener('input', () => {
  if (!state.service && !pendingNative()) message('errorBanner');
  updateCapability();
});
$('browserSidecarDownload').href = TAB5_SIDECAR_URL;
$('browserMicFile').addEventListener('change', async event => {
  const file = event.currentTarget.files[0], run = state.run;
  event.currentTarget.value = '';
  if (!file || !active(run) || !(run.controller instanceof PublicBrowserRuntime)) return;
  try {
    if (file.size > 2 * 1024 * 1024) throw new Error('请选择不超过 2 MiB 的 PCM16 WAV 文件。');
    const bytes = await file.arrayBuffer();
    if (!active(run)) return;
    await run.controller.input({type:'mic-wav',bytes});
    if (active(run)) message('browserAudioStatus','已将 WAV 送入虚拟麦克风。');
  } catch (cause) { if (active(run)) error(cause); }
});
$('browserCameraFile').addEventListener('change', async event => {
  const file = event.currentTarget.files[0], run = state.run;
  event.currentTarget.value = '';
  if (!file || !active(run) || !(run.controller instanceof PublicBrowserRuntime)) return;
  const epoch = run.controller.consoleEpoch;
  const selection = run.cameraSelection = (run.cameraSelection || 0) + 1;
  const current = () => active(run) && run.cameraSelection === selection && run.controller.consoleEpoch === epoch;
  try {
    if (!['image/png','image/jpeg'].includes(file.type) || file.size > 2 * 1024 * 1024)
      throw new Error('请选择不超过 2 MiB 的 PNG 或 JPEG 文件。');
    const image = await createImageBitmap(file,{resizeWidth:320,resizeHeight:240});
    try {
      if (!current()) return;
      const canvas = document.createElement('canvas');
      canvas.width = image.width;
      canvas.height = image.height;
      const context = canvas.getContext('2d');
      context.drawImage(image,0,0);
      const {data:rgba} = context.getImageData(0,0,canvas.width,canvas.height);
      await run.controller.input({type:'camera-picture',width:canvas.width,height:canvas.height,rgba});
      if (current()) message('browserCameraStatus','已发送相机图像。');
    } finally {
      image.close();
    }
  } catch (cause) {
    if (current()) message('browserCameraStatus',cause.message);
  }
});
$('cancelLoadBtn').addEventListener('click', () => void stopRun().catch(error));
$('runtimeMode').addEventListener('change', ()=>{updateReferenceDefault();sourceChanged();renderDetails();updatePythonControls();});
$('refreshSessionsBtn').addEventListener('click',()=>void refreshServiceSessions());
$('chainAccessory').addEventListener('change', renderChainFields);
$('chainPanel').addEventListener('submit', async event => {
  event.preventDefault();
  if (!chainSession()) return;
  const run = state.run;
  const fields = Object.fromEntries(Array.from(new FormData(event.currentTarget), ([name, value]) => [name, Number(value)]));
  try {
    const receipt = await run.controller.input({kind: 'chain-input', accessory: $('chainAccessory').value, ...fields});
    if (active(run)) message('chainStatus', receipt ? '已发送 UART 配件输入' : '');
  } catch (cause) {
    if (active(run)) message('chainStatus', cause.message);
  }
});
$('addSelectedUnitBtn').addEventListener('click',async()=>{
  const accessory = chainAccessory(state.selectedUnit);
  if (accessory && state.selected?.id === 'chain-captain') {
    $('chainAccessory').value = accessory;
    renderChainFields();
    $('chainPanel').scrollIntoView({block: 'center'});
    $('chainAccessory').focus({preventScroll: true});
    return;
  }
  try {await state.picker?.addUnit(state.selectedUnit);$('unitAssemblyPanel').scrollIntoView({block:'center'});}
  catch(cause){error(cause);}
});
$('connectServiceBtn').addEventListener('click', () => void connectService());
for (const link of document.querySelectorAll('[data-service-console]'))
  link.addEventListener('click', (event) => {
    if (state.service) return;
    event.preventDefault();
    $('serviceConnection').open = true;
    message('serviceStatus', '设备会话与 WebBurner 是仿真服务控制台，请先连接你有权使用的服务。');
    $('serviceUrl').focus();
    $('serviceConnection').scrollIntoView({block: 'center'});
  });
$('openServiceBtn').addEventListener('click', () => {
  $('serviceConnection').open = true;
  $('serviceUrl').focus();
});
$('shareBtn').addEventListener('click', () => void share());
$('pauseBtn').addEventListener('click', async () => {
  const run = state.run;
  if (!active(run) || run.kind !== 'browser') return;
  try {
    await releaseInputs(run);
    await (run.controller.status === 'paused' ? run.controller.resume() : run.controller.pause());
  } catch (cause) {
    if (active(run)) error(cause);
  }
});
$('firmwareFile').addEventListener('change', () => {
  updateFirmwareSelection();
  updateCapability();
});
$('firmwareUrl').addEventListener('input', updateCapability);
$('pythonRunBtn').addEventListener('click',()=>void runPython());
$('browserQrCodePresent').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserQrCodePresent').disabled)return;
  run.qrcodePending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'qrcode-module-result',payload:$('browserQrCodePayload').value});
    run.qrcodeStatus=accepted?'扫码结果已进入模块 UART 队列。':'模块尚未触发扫描或正在发送。';
  } catch(cause) {
    run.qrcodeStatus=cause.message;
  } finally {
    run.qrcodePending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
async function sendFacesInput(button) {
  const run=state.run;
  const control=button==='up'?'browserFacesUp':button==='down'?'browserFacesDown':'browserFacesSend';
  if(!active(run)||$(control).disabled)return;
  const press=button&&!run.facesButtons?.[button];
  const event=button?{action:'button',value:button,state:press?'down':'up'}
    :{action:'key',value:$('browserFacesKey').value};
  run.facesPending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'faces-input',...event});
    run.facesStatus=accepted?'输入已进入 FACES I²C 队列。':'FACES 未接收按键。';
    if(accepted&&button)run.facesButtons={...run.facesButtons,[button]:press};
    if(accepted&&!button&&active(run))$('browserFacesKey').value='';
  } catch(cause) {
    run.facesStatus=cause.message;
  } finally {
    run.facesPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
}
$('browserFacesSend').addEventListener('click',()=>void sendFacesInput());
$('browserFacesUp').addEventListener('click',()=>void sendFacesInput('up'));
$('browserFacesDown').addEventListener('click',()=>void sendFacesInput('down'));
for(const [id,action] of [['browserHallPresent','present'],['browserHallRemove','remove']]){
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.hallPending=true;
    updateBrowserUnitExample(run);
    try{
      const {accepted}=await run.controller.input({type:'hall-magnet',action});
      run.hallStatus=accepted?(action==='present'?'已放置模拟磁铁。':'已移开模拟磁铁。'):'磁感应附件未收到输入。';
    }catch(cause){
      run.hallStatus=cause.message;
    }finally{
      run.hallPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
$('browserDriveApply').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserDriveApply').disabled)return;
  run.drivePending=true;
  updateBrowserUnitExample(run);
  try {
    const sample=run.controller.profile.unitExample==='dc-motor-module'
      ? {step:$('browserDriveEncoderStep').valueAsNumber}
      : {rpm:$('browserDriveFanRpm').valueAsNumber,frequency:$('browserDriveFanFrequency').valueAsNumber};
    const {accepted}=await run.controller.input({type:'drive-module-sample',...sample});
    run.driveStatus=accepted?'已设置反馈':'无法设置反馈';
  } catch(cause) { run.driveStatus=cause.message; }
  finally {
    run.drivePending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
for (const [id,action,value] of [
  ['browserUsbModuleApply','gpio'],['browserUsbModuleConnect','attach'],['browserUsbModuleDisconnect','detach'],
  ['browserUsbModuleLeft','mouse','left'],['browserUsbModuleRight','mouse','right'],
]) {
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.usbModulePending=true;
    updateBrowserUnitExample(run);
    try {
      const input=action==='gpio'?$('browserUsbModuleBits').valueAsNumber:value;
      const {accepted}=await run.controller.input({type:'usb-module-input',action,value:input});
      run.usbModuleStatus=accepted?'输入已送达 USB Module。':'USB Module 未接受输入。';
    } catch(cause) { run.usbModuleStatus=cause.message; }
    finally {
      run.usbModulePending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
for (const [id,action] of [['browserPortBKeyPress','press'],['browserPortBKeyRelease','release'],['browserPortBAdcApply',null]]) {
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.portBPending=true;
    updateBrowserUnitExample(run);
    try {
      const event=action?{type:'port-b-key',action}:{type:'port-b-adc',raw:$('browserPortBAdc').valueAsNumber};
      const {accepted}=await run.controller.input(event);
      run.portBStatus=accepted?'已设置输入':'无法设置输入';
    } catch(cause) { run.portBStatus=cause.message; }
    finally {
      run.portBPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
$('browserDisplayModuleSnapshot').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserDisplayModuleSnapshot').disabled)return;
  run.hdmiPending=true;
  run.hdmiError='';
  updateBrowserUnitExample(run);
  try {
    run.hdmiFrame=await run.controller.input({type:'display-module-frame'});
  } catch(cause) { run.hdmiError=cause.message; }
  finally {
    run.hdmiPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
for (const [id,scene] of [['browserThermalLeft','left'],['browserThermalRight','right']]) {
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.thermalPending=true;
    run.thermalError='';
    updateBrowserUnitExample(run);
    try {
      const {accepted}=await run.controller.input({type:'thermal-scene',scene});
      if(!accepted)run.thermalError='无法切换模拟热源';
    } catch(cause) { run.thermalError=cause.message; }
    finally {
      run.thermalPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
for (const [id, sample] of [
  ['browserAsrUnitHello', 'hello'], ['browserAsrUnitUp', 'up'],
  ['browserEcgModuleA', 'sample-a'], ['browserEcgModuleB', 'sample-b'],
]) {
  $(id).addEventListener('click', async () => {
    const run = state.run;
    if (!active(run) || $(id).disabled) return;
    run.uartSamplePending = true;
    run.uartSampleError = '';
    updateBrowserUnitExample(run);
    try {
      const {accepted} = await run.controller.input({type:'uart-example-sample', sample});
      if (!accepted) run.uartSampleError = '无法发送命令';
    } catch (cause) { run.uartSampleError = cause.message; }
    finally {
      run.uartSamplePending = false;
      if (active(run)) updateBrowserUnitExample(run);
    }
  });
}
$('browserWeightApply').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserWeightApply').disabled)return;
  run.weightPending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'weight-unit-sample',raw:$('browserWeightRaw').valueAsNumber});
    run.weightStatus=accepted?'已设置 ADC 输入':'无法设置 ADC 输入';
  } catch(cause) { run.weightStatus=cause.message; }
  finally {
    run.weightPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
for(const [id,sample] of [['browserDofA','a'],['browserDofB','b']]){
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.dofPending=true;
    updateBrowserUnitExample(run);
    try {
      const sensor=cores3SensorExample(run.controller.receipt?.unitExample);
      const type=sensor?'cores3-sensor-sample':'dof-sample';
      const {accepted}=await run.controller.input({type,sample});
      run.dofStatus=accepted?`已设置采样 ${sample.toUpperCase()}`:'无法设置采样';
    } catch(cause) { run.dofStatus=cause.message; }
    finally {
      run.dofPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
$('browserPortAUnitPanel').addEventListener('submit',async(event)=>{
  event.preventDefault();
  const run=state.run;
  if(!active(run)||$('browserPortAUnitApply').disabled)return;
  const value=$('browserPortAUnitValue').valueAsNumber;
  run.portAUnitPending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'unit-example-value',value});
    run.portAUnitStatus=accepted?'已应用':'无法应用';
  } catch(cause) { run.portAUnitStatus=cause.message; }
  finally {
    run.portAUnitPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
for(const [id,sample] of [['browserInstrumentSampleA','a'],['browserInstrumentSampleB','b']]){
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.instrumentPending=true;
    updateBrowserUnitExample(run);
    try {
      const {accepted}=await run.controller.input({type:'instrument-sample',sample});
      run.instrumentStatus=accepted?`已设置采样 ${sample.toUpperCase()}`:'无法设置采样';
    } catch(cause) { run.instrumentStatus=cause.message; }
    finally {
      run.instrumentPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
$('browserRs232Panel').addEventListener('submit',async(event)=>{
  event.preventDefault();
  const run=state.run;
  if(!active(run)||$('browserRs232Send').disabled)return;
  const line=$('browserRs232Line').value;
  run.rs232Pending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'rs232-line',line});
    run.rs232Status=accepted?'已排队发送。':'暂时无法发送。';
  } catch(cause) { run.rs232Status=cause.message; }
  finally {
    run.rs232Pending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserNbiotPanel').addEventListener('submit',async(event)=>{
  event.preventDefault();
  const run=state.run;
  if(!active(run)||$('browserNbiotSend').disabled)return;
  const attachment=serialMqttAttachment(run.controller.profile?.unitExample);
  if(!attachment)return;
  const message=$('browserNbiotMessage').value;
  run.nbiotPending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:attachment.event,message});
    run.nbiotStatus=accepted?'已发布到本地对端。':'对端未接受消息。';
  } catch(cause) { run.nbiotStatus=cause.message; }
  finally {
    run.nbiotPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserEspNowToggle').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserEspNowToggle').disabled)return;
  const action=run.espnowAttached?'detach':'attach';
  run.espnowPending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'espnow-peer',action});
    if(accepted)run.espnowAttached=action==='attach';
    run.espnowError=accepted?'':'暂时无法切换对端连接。';
  } catch(cause) { run.espnowError=cause.message; }
  finally {
    run.espnowPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserGatewayH2Join').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserGatewayH2Join').disabled)return;
  run.gatewayH2Pending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'gateway-h2-join'});
    run.gatewayH2Error=accepted?'':'灯具暂时无法加入。';
  } catch(cause) { run.gatewayH2Error=cause.message; }
  finally {
    run.gatewayH2Pending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserRui3Send').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserRui3Send').disabled)return;
  const payload=$('browserRui3Payload').value;
  run.rui3Pending=true;
  updateBrowserUnitExample(run);
  try{
    const {accepted}=await run.controller.input({type:'rui3-payload',payload});
    run.rui3Status=accepted?'消息已送入虚拟模块。':'接收窗口已关闭，下次监听时可重新发送。';
  }catch(cause){
    run.rui3Status=cause.message;
  }finally{
    run.rui3Pending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserMiniScalesApply').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserMiniScalesApply').disabled)return;
  const adc=$('browserMiniScalesAdc').valueAsNumber;
  run.miniScalesPending=true;
  updateBrowserUnitExample(run);
  try{
    const {accepted}=await run.controller.input({type:'mini-scales-adc',adc});
    run.miniScalesStatus=accepted?'ADC 读数已更新。':'Mini Scales 未接收读数。';
  }catch(cause){
    run.miniScalesStatus=cause.message;
  }finally{
    run.miniScalesPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserEnvApply').addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$('browserEnvApply').disabled)return;
  const temperature=$('browserEnvTemperature').valueAsNumber;
  const humidity=$('browserEnvHumidity').valueAsNumber;
  run.envPending=true;
  updateBrowserUnitExample(run);
  try {
    const {accepted}=await run.controller.input({type:'env-sample',
      temperature:Math.round(temperature*100),humidity:Math.round(humidity*100)});
    run.envStatus=accepted?'采样值已更新。':'ENV 传感器未接收采样值。';
  } catch(cause) {
    run.envStatus=cause.message;
  } finally {
    run.envPending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
for(const [id,action] of [['browserFingerprintA','sample-a'],['browserFingerprintB','sample-b'],['browserFingerprintRelease','release']]){
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.fingerprintPending=true;
    updateBrowserUnitExample(run);
    try{
      const type=run.controller.profile.unitExample===FINGER_ID?'finger-input':'fingerprint2-input';
      const {accepted}=await run.controller.input({type,action});
      run.fingerprintStatus=accepted?$(id).textContent:'输入未送达。';
    }catch(cause){
      run.fingerprintStatus=cause.message;
    }finally{
      run.fingerprintPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
for (const [id,action] of [
  ['browserModuleLlmAttach','attach'],['browserModuleLlmDetach','detach'],['browserModuleLlmSend','utterance'],
]) {
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.moduleLlmPending=true;
    updateBrowserUnitExample(run);
    try{
      const event={type:'module-llm',action};
      if(action==='utterance'){
        event.asr=$('browserModuleLlmAsr').value;
        event.llm=$('browserModuleLlmReply').value;
      }
      await run.controller.input(event);
      if(action==='attach')run.moduleLlmAttached=true;
      if(action==='detach')run.moduleLlmAttached=false;
      run.moduleLlmStatus=action==='attach'?'模块已挂接。':action==='detach'?'模块已移除。':'模拟结果已送入 UART。';
    }catch(cause){
      run.moduleLlmStatus=cause.message;
    }finally{
      run.moduleLlmPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
$('loadWorkbenchExampleBtn').addEventListener('click',loadWorkbenchExample);
for (const [id,action] of [['browserModbusRtuRead','read-holding'],['browserModbusRtuWrite','write-single']]) {
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.rtuPending=true;
    updateBrowserUnitExample(run);
    try {
      const {accepted}=await run.controller.input({type:'rtu-peer',action});
      run.rtuStatus=accepted?'请求已进入 UART 队列。':'上一请求尚未结束。';
    } catch(cause) {
      run.rtuStatus=cause.message;
    } finally {
      run.rtuPending=false;
      updateBrowserUnitExample(run);
    }
  });
}
for(const [id,action] of [
  ['browserUsbHidAttach','attach'],['browserUsbHidPoll','poll'],
  ['browserUsbHidDetach','detach'],['browserCardKbSend','key'],
]){
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||$(id).disabled)return;
    run.usbHidPending=true;
    updateBrowserUnitExample(run);
    try{
      let result;
      if(action==='key'){
        result=await run.controller.input({type:'cardkb-key',key:$('browserCardKbKey').value});
        run.usbHidStatus=result.accepted?'按键已进入 CardKB I²C 队列。':'按键队列已满。';
      }else{
        result=await run.controller.input({type:'usb-hid-host',action});
        if(action==='attach')run.usbHidAttached=true;
        if(action==='detach')run.usbHidAttached=false;
        run.usbHidStatus=action==='attach'?`已连接 HID 端点 ${result.endpoint}`
          :action==='detach'?'虚拟 USB 主机已断开。'
          :result.reportHex?`HID 报文 ${result.reportHex}`:'当前没有 HID 报文。';
      }
    }catch(cause){
      run.usbHidStatus=cause.message;
    }finally{
      run.usbHidPending=false;
      if(active(run))updateBrowserUnitExample(run);
    }
  });
}
for (const [id,payload] of [
  ['browserTcpPeerSend',null],['browserModbusTcpRead','read-holding'],['browserModbusTcpWrite','write-single'],
]) $(id).addEventListener('click',async()=>{
  const run=state.run;
  if(!active(run)||$(id).disabled)return;
  run.tcpPeerPending=true;
  updatePythonControls();
  try{
    const http=run.controller.receipt.networkFixture===LABEL_PLUS_EXAMPLE_ID;
    const type=http?'review-http-data':'review-server-send';
    const {accepted}=await run.controller.input({type,payload:payload??$('browserTcpPeerText').value});
    run.tcpPeerStatus=http
      ? (accepted?'下次请求将返回已设置的数据。':'无法设置响应数据。')
      : (accepted?'数据已进入虚拟客户端的发送队列。':'上一条消息尚未完成。');
  }catch(cause){
    run.tcpPeerStatus=cause.message;
  }finally{
    run.tcpPeerPending=false;
    if(active(run))updatePythonControls();
  }
});
$('browserCc1101NewCode').addEventListener('click',()=>{
  $('browserCc1101Code').value=newQemuPeerCode();
  $('browserCc1101Code').select();
});
$('browserCc1101Connect').addEventListener('click',connectBrowserRadioPair);
$('browserCc1101Disconnect').addEventListener('click',()=>{
  closeBrowserRadioPair(state.run);
  updateBrowserRadioPair(state.run);
});
$('pythonInterruptBtn').addEventListener('click',async()=>{
  const run=state.run;
  try{await run?.python?.interrupt();if(active(run))$('pythonStatus').textContent='正在中断…';}catch(cause){error(cause);}
});
$('pythonClearBtn').addEventListener('click',()=>{$('pythonOutput').textContent='';});
$('pythonFile').addEventListener('change',async()=>{
  const file=$('pythonFile').files[0];if(!file)return;
  try{
    if(file.size>65536)throw new Error('Python 文件超过 64 KiB。');
    if(!file.name.toLowerCase().endsWith('.py'))throw new Error('请导入 .py 源码文件。');
    $('pythonSource').value=await file.text();$('pythonSource').focus();
  }catch(cause){$('pythonStatus').textContent=cause.message;}
  $('pythonFile').value='';
});
$('pythonSource').addEventListener('keydown',event=>{
  event.stopPropagation();
  if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)){event.preventDefault();if(!$('pythonRunBtn').disabled)void runPython();}
});
$('serialForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const run = state.run,
    text = $('serialInput').value;
  if (!active(run) || !text || run.controller instanceof PublicQemuRuntime&&run.controller.serialChannel==='usb-serial-jtag') return;
  if (run.kind !== 'browser') {
    error(new Error('当前服务未开放串口文本输入。'));
    return;
  }
  if(run.serialSending)return;
  let owner;
  const controller=run.controller,generation=controller.generation,sessionId=controller.sessionId,consoleEpoch=controller.consoleEpoch;
  try {
    if(run.python?.busy)throw new Error('代码运行期间请使用中断按钮。');
    run.serialSending=true;updatePythonControls();
    if(browserEditor(controller)){
      owner=controller.acquireUart();
      const encoded=new TextEncoder().encode(text+'\r\n');
      for(let i=0;i<encoded.length;i+=1024){
        if(!active(run)||controller.generation!==generation||controller.sessionId!==sessionId||controller.consoleEpoch!==consoleEpoch)
          throw new DOMException('串口所属设备已改变。','AbortError');
        await controller.writeUart(encoded.subarray(i,i+1024),owner);
      }
    }
    if (active(run)) $('serialInput').value = '';
  } catch (cause) {
    if(active(run))error(cause);
  } finally {
    if(owner)controller.releaseUart(owner);
    run.serialSending=false;if(active(run))updatePythonControls();
  }
});
$('browserPir').addEventListener('change', async (event) => {
  const run = state.run;
  if (!active(run) || !run.controller.profile?.inputs.pir) return;
  try { const receipt = await run.controller.input({type:'pir',motion:event.target.checked});
    $('browserPirState').textContent = receipt.result.motion ? 'QOM: MOTION' : 'QOM: CLEAR';
  } catch (cause) { error(cause); }
});
$('browserExampleDistance').addEventListener('change',async(event)=>{
  const run=state.run;
  if(!active(run)||run.controller.profile?.unitExample!=='ultrasonic-i2c'
     ||run.controller.status!=='running'||run.unitDistancePending)return;
  const millimeters=Number(event.target.value);
  run.unitDistancePending=true;
  updateBrowserUnitExample(run);
  try{
    await run.controller.input({type:'example-distance',millimeters});
  }catch(cause){
    if(active(run)){
      const reading=run.controller.lastUnitExampleState;
      if(reading)event.target.value=String(reading.distanceMm);
      error(cause);
    }
  }finally{
    run.unitDistancePending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('browserExampleTemperature').addEventListener('change',async(event)=>{
  const run=state.run, input=event.target;
  if(!active(run)||run.controller.profile?.unitExample!==DUAL_KMETER_EXAMPLE_ID
    ||run.controller.status!=='running'||run.unitTemperaturePending)return;
  try{
    if(!input.checkValidity()||!Number.isFinite(input.valueAsNumber))
      throw new Error('请输入 −200 到 1350 °C 之间、最多两位小数的温度。');
    const temperatureCentiC=Math.round(input.valueAsNumber*100);
    run.unitTemperaturePending=true;
    updateBrowserUnitExample(run);
    await run.controller.input({type:'example-temperature',temperatureCentiC});
  }catch(cause){
    if(active(run)){
      const reading=run.controller.lastUnitExampleState;
      if(reading)input.value=(reading.temperatureCentiC/100).toFixed(2);
      error(cause);
    }
  }finally{
    run.unitTemperaturePending=false;
    if(active(run))updateBrowserUnitExample(run);
  }
});
$('nativeScreenBtn').addEventListener('click',()=>{
  $('rawFramePanel').hidden=!$('rawFramePanel').hidden;
  $('nativeScreenBtn').textContent=$('rawFramePanel').hidden?'平面触屏':'收起平面触屏';
});
for (const [id,fix,label] of [['browserGnssPositionA','position-a','地点 A'],['browserGnssPositionB','position-b','地点 B']]) {
  $(id).addEventListener('click',async()=>{
    const run=state.run;
    if(!active(run)||!run.controller.profile?.gnssExample||run.gnssPending)return;
    run.gnssPending=true;
    run.gnssEpoch=run.controller.consoleEpoch;
    run.gnssMessage=`正在发送${label}…`;
    updateBrowserGnssExample(run);
    try {
      const result=await run.controller.applyGnssFix(fix);
      run.gnssMessage=result.bytesQueued===undefined
        ? `${label} · UART2 已读取 ${result.bytesConsumed} 字节`
        : `${label} · 已向 UART2 排队 ${result.bytesQueued} 字节`;
    } catch(cause) {
      run.gnssMessage='';
      if(active(run))error(cause);
    } finally {
      run.gnssPending=false;
      if(active(run))updateBrowserGnssExample(run);
    }
  });
}
$('browserEvidenceBtn').addEventListener('click', () => {
  const controller = state.lastBrowserController;
  if (!controller?.receipt) return;
  let url;
  try {
    url=URL.createObjectURL(new Blob([JSON.stringify(controller.evidence(),null,2)],{type:'application/json'}));
    const link=document.createElement('a');
    link.href=url;
    link.download=`${controller.receipt.deviceId||'cores3'}-${controller.sessionId}.json`;
    link.click();
    browserEvidenceState('download-requested','已请求浏览器下载，请查看下载列表。');
  } catch {
    browserEvidenceState('download-error','无法生成运行记录下载，请重试。');
  } finally {
    if(url)setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
});
$('unitExplorer').addEventListener('toggle', () => {
  if (!$('unitExplorer').open) disposeUnitPreview();
  else if (!state.unitShell && state.units[0]) void selectUnit(state.selectedUnit || state.units[0].id).catch(error);
});
for (const type of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'])
  $('rawFrameCanvas').addEventListener(type, (event) => {
    if (type === 'pointermove' && !event.buttons) return;
    const canvas = $('rawFrameCanvas'),
      rect = canvas.getBoundingClientRect();
    const shownX = Math.max(0, Math.min(canvas.width - 1, Math.floor(((event.clientX - rect.left) * canvas.width) / rect.width)));
    const shownY = Math.max(0, Math.min(canvas.height - 1, Math.floor(((event.clientY - rect.top) * canvas.height) / rect.height)));
    const panel = canvas.closest('#rawFramePanel');
    const portrait = panel?.dataset.orientation === 'portrait';
    const counterclockwise = panel?.dataset.portraitRotationDeg === '90';
    let x=shownX,y=shownY;
    if(portrait)[x,y]=counterclockwise?[canvas.height-1-shownY,shownX]:[shownY,canvas.width-1-shownX];
    if (indexedTouch()) {
      const action = type === 'pointerdown' ? 'start' : type === 'pointermove' ? 'move' : 'end';
      if (updateContact('raw', event.pointerId, action, {x,y}) && action === 'start')
        canvas.setPointerCapture(event.pointerId);
      return;
    }
    if (type === 'lostpointercapture') return;
    if (type === 'pointerdown') canvas.setPointerCapture(event.pointerId);
    void deliverInput({
      type: 'touch', x, y,
      down: ['pointerdown', 'pointermove'].includes(type),
    });
  });
window.addEventListener('blur', () => void releaseInputs());
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden') void releaseInputs();
});
// Stop, Restart and device changes can wait for release acknowledgements up to
// the timeout. Navigation is best-effort because the page can freeze first.
window.addEventListener('pagehide', () => {
  state.selection++;
  const {shell, picker} = state;
  state.shell = null;
  state.picker = null;
  void stopRun().catch(error);
  disposeUnitPreview();
  shell?.dispose();
  picker?.dispose();
});

$('serialChannel').addEventListener('change', () => {
  const run = state.run;
  if (active(run) && (run.kind==='service'||run.controller instanceof PublicQemuRuntime&&run.controller.receipt?.usbSerialJtag)) {
    try {
      run.controller.selectSerialChannel($('serialChannel').value);
      if (run.controller instanceof PublicQemuRuntime) updatePythonControls();
    } catch (cause) {error(cause);}
  }
});

function serialTextOffset(output, node, offset) {
  if (node === output) {
    let total = 0;
    for (let i = 0; i < offset && i < output.childNodes.length; i++) total += output.childNodes[i].textContent.length;
    return total;
  }
  if (node?.nodeType === Node.TEXT_NODE && node.parentNode === output) {
    let total = 0;
    for (const child of output.childNodes) {
      if (child === node) return total + offset;
      total += child.textContent.length;
    }
  }
  return null;
}
function serialClipboardItem(text, raw) {
  const item = {'text/plain': new Blob([text], {type: 'text/plain'})};
  if (raw) item['web application/octet-stream'] = new Blob([raw], {type: 'web application/octet-stream'});
  return new ClipboardItem(item);
}
async function writeSerialClipboard(text, raw) {
  if (raw && navigator.clipboard?.write && typeof ClipboardItem === 'function') {
    try {
      await navigator.clipboard.write([serialClipboardItem(text, raw)]);
      return;
    } catch {}
  }
  await navigator.clipboard?.writeText?.(text);
}
document.addEventListener('copy', event => {
  const selection = document.getSelection();
  const output = $('serialOutput');
  if (!selection?.rangeCount || selection.isCollapsed || !output.contains(selection.anchorNode)
      || !output.contains(selection.focusNode) || !event.clipboardData) return;
  const range = selection.getRangeAt(0);
  // Chromium's rendered selection can omit the final newline of a <pre>.
  let text = range.toString(), raw = null;
  if (state.serialSource) {
    const start = serialTextOffset(output, range.startContainer, range.startOffset);
    const end = serialTextOffset(output, range.endContainer, range.endOffset);
    if (start !== null && end !== null && end > start) {
      const slice = state.serialSource.slice(start, end);
      if (slice.bytes.length) {raw = slice.bytes; text = slice.text;}
    }
  }
  event.clipboardData.setData('text/plain', text);
  event.preventDefault();
  if (raw && navigator.clipboard?.write && typeof ClipboardItem === 'function') {
    // Chromium only preserves custom binary formats through the async Clipboard
    // API; keep the synchronous text/plain fallback when that write is denied.
    void navigator.clipboard.write([serialClipboardItem(text, raw)]).catch(() => {});
  }
});
$('serialCopy').addEventListener('click', () => {
  const text = state.serial, source = state.serialSource;
  const slice = source ? source.slice(0, text.length) : null;
  void writeSerialClipboard(text, slice?.bytes.length ? slice.bytes : null).catch(error);
});
$('serialDownload').addEventListener('click', async () => {
  const controller = state.serialDownload;
  if (!controller) return;
  const button = $('serialDownload');
  button.disabled = true;
  message('serialDownloadStatus', '正在读取完整串口日志…');
  try {
    const {channel, blob} = await controller.downloadSerial();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${channel}.log`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    message('serialDownloadStatus');
  } catch (cause) {
    message('serialDownloadStatus', `下载失败：${cause.message}`);
  } finally {
    button.disabled = false;
  }
});

void init().catch(error);
