import { getBrowserReference } from './public-browser-runtime.js';
import { DEMO_FIRMWARE, WALLCLOCK_DEMO_FIRMWARE } from './public-demo-firmware.js';
import { normalizeFirmwareUrl } from './public-firmware.js';

const sha256 = /^[a-f0-9]{64}$/;
const probeFixtures = new Set(['xtensa-board-display-v1', 'xtensa-board-led-v1', 'riscv-board-display-v1']);

function pinnedDownload(reference) {
  if (!reference?.name || !sha256.test(reference.sha256)) return null;
  try { return {...reference, url: normalizeFirmwareUrl(reference.url)}; }
  catch { return null; }
}

export function browserReferences(device, profile, {engine, qemu, workbench, composer, wallclock} = {}) {
  if (!profile) return {};
  const isQemu = engine === 'qemu-wasm';
  const published = isQemu ? profile.reference : qemu?.reference;
  const stock = isQemu ? pinnedDownload(published) : pinnedDownload(getBrowserReference(device, profile, published))
    || (profile.legacy ? pinnedDownload(device.browser?.reference) : null);
  const fixture = isQemu ? profile : qemu;
  const composeProbe = composer && probeFixtures.has(fixture?.fixture?.id)
    && (isQemu || profile.probeSha256 === fixture.fixture.firmwareSHA256);
  const probe = composeProbe ? {
    name: `${device.name} · ${profile.display ? '屏幕与输入' : 'RGB 与按键'}示例`,
    composedProbe: true, probeProfile: fixture, sha256: fixture.fixture.firmwareSHA256,
  } : !isQemu ? pinnedDownload({...profile.probeReference, sha256: profile.probeDownloadSha256}) : null;
  const demo = isQemu && composer && device.id === 'cores3' ? {
    name: 'CoreS3 LVGL + PIR（原始程序，正常时钟）', composed: true, sha256: DEMO_FIRMWARE.firmwareSHA256,
  } : null;
  const uiflow = composer && workbench ? {
    name: `${device.name} · 本地 MicroPython 编程`, composedWorkbench: true, sha256: workbench.firmwareSHA256,
  } : (isQemu ? probe || demo : null) || stock;
  return {
    defaultExample: !isQemu && composeProbe ? 'probe' : 'uiflow',
    uiflow,
    stockUIFlow: !isQemu && stock && uiflow === stock && device.uiflow2?.supported
      && profile.referenceVersion && !profile.referenceName ? stock : null,
    probe: probe || demo,
    'stock-div8': demo,
    'wallclock-candidate': demo && wallclock ? {
      name: 'CoreS3 LVGL + PIR（正常速度，候选修复）', composed: true, wallclockCandidate: true,
      sha256: WALLCLOCK_DEMO_FIRMWARE.firmwareSHA256,
    } : null,
    upload: profile.uploadFirmware,
  };
}

export function browserFirmwareAvailability(references) {
  if (references[references.defaultExample]) return 'reference';
  return references.upload?.name && sha256.test(references.upload.sha256) ? 'upload' : null;
}
