import {downloadFirmware} from './public-firmware.js';
import {sha256Bytes} from './sha256.js';
import manifest from './uiflow-workbench-resources.json' with {type:'json'};

const encoder = new TextEncoder();
const indent = source => source.split('\n').map(line => '    ' + line).join('\n');

export function workbenchResources(receipt, source) {
  if (!receipt?.uiflowWorkbench || source.length > 65536) return [];
  const exampleSha256 = sha256Bytes(encoder.encode(source));
  return manifest.resources.filter(row => row.deviceId === receipt.deviceId &&
    row.firmwareSha256 === receipt.firmwareSha256 && row.exampleSha256 === exampleSha256);
}

export async function importWorkbenchResource(resource, runner, {signal, current, onProgress = () => {}}) {
  const active = () => {
    signal?.throwIfAborted();
    if (!current()) throw new DOMException('设备会话已改变。', 'AbortError');
  };
  const {guestPath, sha256, bytes, url} = resource;
  const target = JSON.stringify(guestPath);
  const folder = JSON.stringify(guestPath.slice(0, guestPath.lastIndexOf('/')));
  const staging = JSON.stringify(`${guestPath}.m5-import`);
  const expected = `M5_RESOURCE ${sha256}`;
  // Define the helper inside a function so its imports and working variables
  // do not leak into the subsequent editor program.
  const hashFile = (path) => `import hashlib, binascii
h = hashlib.sha256()
with open(${path}, 'rb') as f:
    while True:
        b = f.read(4096)
        if not b: break
        h.update(b)
return binascii.hexlify(h.digest()).decode()`;
  const run = async (body) => {
    active();
    const source = `def _m5_import_resource():\n${indent(body)}\ntry:\n    _m5_import_resource()\nfinally:\n    del _m5_import_resource\n`;
    const {stdout, stderr} = await runner.run(source, {signal});
    active();
    if (stderr) throw new Error(`LittleFS 素材导入失败：${stderr.trim()}`);
    return stdout.trim();
  };
  const found = await run(`def digest():
${indent(hashFile(target))}
try:
    print('M5_RESOURCE', digest())
except OSError as error:
    if error.args[0] != 2: raise
    print('M5_RESOURCE_MISSING')`);
  if (found === expected) return;

  // Fetch directly from the pinned upstream source. No distributable asset or
  // persistent copy is created by the workbench.
  const fetched = await downloadFirmware(url, {signal, expectedSha256:sha256, maxBytes:bytes});
  active();
  if (fetched.size !== bytes) throw new Error('官方素材长度与清单不符。');
  const data = new Uint8Array(fetched.bytes);
  await run(`import os
for folder in ('/flash/res', ${folder}):
    try: os.mkdir(folder)
    except OSError as error:
        if error.args[0] != 17: raise
with open(${staging}, 'wb'):
    pass`);

  // Use bounded raw-paste commands and write through the guest's file API.
  // The real target is replaced only after the staged file hashes correctly.
  const chunkSize = 24 * 1024;
  for (let offset = 0; offset < data.length; offset += chunkSize) {
    const chunk = data.subarray(offset, offset + chunkSize);
    const encoded = btoa(String.fromCharCode(...chunk));
    const wrote = await run(`import binascii
with open(${staging}, 'ab') as f:
    print(f.write(binascii.a2b_base64(b'${encoded}')))`);
    if (wrote !== String(chunk.length)) throw new Error('LittleFS 素材写入不完整。');
    onProgress(Math.round(100 * (offset + chunk.length) / bytes));
  }
  const installed = await run(`import os
def digest():
${indent(hashFile(staging))}
actual = digest()
if actual != '${sha256}': raise ValueError('resource SHA-256 mismatch')
os.rename(${staging}, ${target})
print('M5_RESOURCE', actual)`);
  if (installed !== expected) throw new Error('LittleFS 素材校验未完成。');
}


// This CA belongs to the current restricted MQTT peer and only goes into its
// guest's volatile LittleFS. Validate the staged bytes before replacing the file.
export async function importWorkbenchFixtureCa(pem,runner,{signal,current}) {
  if (typeof pem!=='string' || pem.length>2048 ||
      !/^-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=]+\n-----END CERTIFICATE-----\n$/.test(pem)) {
    throw new Error('虚拟 MQTT CA 无效。');
  }
  signal?.throwIfAborted();
  if (!current()) throw new DOMException('设备会话已改变。','AbortError');
  const bytes=encoder.encode(pem);
  const expected=sha256Bytes(bytes);
  const encoded=btoa(String.fromCharCode(...bytes));
  const {stdout,stderr}=await runner.run(`def _m5_install_fixture_ca():
    import os, binascii, hashlib
    folder = "/flash/certificate"
    dest = folder + "/emqxsl-ca.crt"
    staged = dest + ".fixture"
    try: os.mkdir(folder)
    except OSError as error:
        if error.args[0] != 17: raise
    with open(staged,"wb") as f:
        f.write(binascii.a2b_base64(b'${encoded}'))
    with open(staged,"rb") as f:
        digest = binascii.hexlify(hashlib.sha256(f.read()).digest()).decode()
    if digest != "${expected}": raise ValueError("fixture CA digest mismatch")
    os.rename(staged,dest)
    print("M5_TLS_CA",digest)
try:
    _m5_install_fixture_ca()
finally:
    del _m5_install_fixture_ca
`,{signal});
  if (!current()) throw new DOMException('设备会话已改变。','AbortError');
  if (stderr || stdout.trim()!==`M5_TLS_CA ${expected}`) throw new Error('虚拟 MQTT CA 导入失败。');
}
