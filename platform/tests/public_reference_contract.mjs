import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {browserFirmwareAvailability, browserReferences} from '../web/public-browser-reference.js';
import {getBrowserProfile, getBrowserReference} from '../web/public-browser-runtime.js';

const root = new URL('../../', import.meta.url);
const exportPath = process.env.M5_PUBLIC_REFERENCE_EXPORT;
const read = async path => JSON.parse(await readFile(exportPath ? join(exportPath,path) : new URL(path,root), 'utf8'));
const hash = /^[a-f0-9]{64}$/;

export async function checkBrowserReferences() {
  const {devices} = await read('devices/catalog.json');
  const {devices:browser} = await read('platform/web/browser-profiles.json');
  const qemu = await read('platform/web/qemu-browser-profiles.json');
  const workbench = await read('platform/web/uiflow-workbench-profiles.json');
  const registry = await read('platform/web/esp32sim-browser-boards.json');
  const config = exportPath ? await read('platform/web/site-config.json') : {
    browser_esp32sim_profiles: [...registry.map(row => row.board), 'm5stack-cores3','m5stack-cardputer-adv','m5stack-cardputer'],
    browser_qemu_available: true, browser_firmware_composer: true,
  };
  const rows = new Map(browser.map(device => [device.id, device]));
  for (const device of devices) {
    const detail = await read(`devices/${device.path}/device.json`);
    assert.deepEqual(device.uiflow2?.firmware, detail.uiflow2?.firmware, `${device.id}: catalog firmware drift`);
    rows.set(device.id, {...device, ...detail, browser:rows.get(device.id)?.browser});
  }
  const published = [];
  let references = 0, uploads = 0;
  for (const [id, device] of rows) {
    const qemuProfile = qemu.profiles.find(row => row.deviceId === id && row.admission === 'public');
    const esp32sim = getBrowserProfile(id, config.browser_esp32sim_profiles);
    const workbenchProfile = workbench.profiles.find(row => row.deviceId === id);
    for (const [engine, profile] of [
      ['esp32sim', esp32sim], ['qemu-wasm', config.browser_qemu_available && qemuProfile],
    ]) {
      if (!profile) continue;
      const source = browserReferences(device, profile, {
        engine, qemu:qemuProfile, workbench:workbenchProfile,
        composer:config.browser_firmware_composer, wallclock:config.browser_wallclock_example,
      });
      const availability = browserFirmwareAvailability(source);
      assert.ok(availability, `${engine}/${id} needs a pinned one-click reference or an explicit upload fixture`);
      if (availability === 'upload') {
        assert.equal(engine, 'esp32sim');
        assert.equal(source[source.defaultExample], null);
        uploads++;
        continue;
      }
      references++;
      if (engine === 'esp32sim' && profile.referenceSha256) {
        const stock = getBrowserReference(device, profile, qemuProfile?.reference);
        assert.ok(stock?.url, `${id}: pin and published version must resolve to a download`);
        published.push({id, engine, reference:stock});
      }
      if (engine === 'esp32sim' && profile.probeSha256 && qemuProfile?.fixture?.id) {
        assert.equal(source.probe?.sha256, profile.probeSha256, `${id}: browser probe pin drift`);
      }
      for (const reference of new Set([source.uiflow, source.probe, source['wallclock-candidate']])) {
        if (!reference) continue;
        assert.match(reference.sha256, hash);
        if (!reference.url) {
          assert.ok(config.browser_firmware_composer);
          assert.ok(qemuProfile?.reference?.url, `${id}: composition requires a published base`);
          assert.match(qemuProfile.reference.sha256, hash);
          if (reference.composedWorkbench) assert.equal(workbenchProfile.baseSHA256, qemuProfile.reference.sha256);
        }
        published.push({id, engine, reference});
      }
    }
  }
  assert(references > 0, 'no admitted one-click references were checked');
  const tab5 = rows.get('tab5');
  const tab5Profile = getBrowserProfile('tab5');
  assert(tab5Profile.stockFirmwareSha256.includes(tab5Profile.referenceSha256));
  const drift = {...tab5, uiflow2:{firmware:{...tab5.uiflow2.firmware, version:'v99'}}};
  assert.equal(browserFirmwareAvailability(browserReferences(drift,tab5Profile)), null);
  assert.equal(browserFirmwareAvailability(browserReferences(tab5,{...tab5Profile,referenceUrl:'http://invalid.example/fw.bin'})), null);
  assert.equal(browserFirmwareAvailability(browserReferences(tab5,{...tab5Profile,referenceSha256:'bad'})), null);
  console.log(`browser reference configuration passed (${references} runnable profiles, ${uploads} upload-only profiles)`);
  if (exportPath) await checkPublishedBytes(published);
}

async function checkPublishedBytes(published) {
  const site = process.env.M5_PUBLIC_REFERENCE_SITE;
  assert(site, 'set M5_PUBLIC_REFERENCE_SITE to the served export');
  const {chromium} = await import('playwright');
  const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
  try {
    const page = await browser.newPage();
    await page.goto(new URL('site-config.json',site).href);
    const checked = new Set();
    for (const row of published) {
      const ref = row.reference;
      const key = ref.url ? `${ref.url} ${ref.sha256}` : ref.sha256;
      if (checked.has(key)) continue;
      const label = `${row.engine}/${row.id} ${ref.name}`;
      try {
        const result = await page.evaluate(async ({site,id,reference}) => {
          const module = name => import(new URL(`platform/web/${name}.js`,site).href);
          const signal = AbortSignal.timeout(90000);
          if (reference.url) {
            const {downloadFirmware} = await module('public-firmware');
            return (await downloadFirmware(reference.url,{signal,expectedSha256:reference.sha256})).sha256;
          }
          if (reference.composedProbe) {
            const {composeQemuProbeFirmware} = await module('public-qemu-probe-firmware');
            return (await composeQemuProbeFirmware({profile:reference.probeProfile,root:site,signal})).sha256;
          }
          if (reference.composedWorkbench) {
            const {composeUIFlowWorkbenchFirmware} = await module('public-uiflow-firmware');
            return (await composeUIFlowWorkbenchFirmware({deviceId:id,root:site,signal})).sha256;
          }
          const {composeDemoFirmware,composeWallclockDemoFirmware} = await module('public-demo-firmware');
          const compose = reference.wallclockCandidate ? composeWallclockDemoFirmware : composeDemoFirmware;
          return (await compose({signal})).sha256;
        },{site,id:row.id,reference:ref});
        assert.equal(result,ref.sha256);
      } catch (cause) {
        throw new Error(`Published firmware check failed for ${label}`, {cause});
      }
      checked.add(key);
      console.log(`verified ${label} ${ref.sha256}`);
    }
    const sidecar = await page.evaluate(async site => {
      const {downloadTab5Sidecar, readTab5Sidecar} = await import(new URL('platform/web/public-tab5-sidecar.js',site));
      const signal = AbortSignal.timeout(90000);
      return (await readTab5Sidecar(await downloadTab5Sidecar(signal))).archiveSHA256;
    }, site);
    console.log(`verified Tab5 ESP-Hosted C6 archive ${sidecar}`);
    console.log(`${checked.size} published firmware identities verified`);
  } finally {
    await browser.close();
  }
}
