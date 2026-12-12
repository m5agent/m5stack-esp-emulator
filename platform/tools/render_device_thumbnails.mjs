#!/usr/bin/env node
// Generate UI assets from the checked-in photos and pinned model library.
// From the repo root, install platform/tests dependencies and Chromium,
// then run: node platform/tools/render_device_thumbnails.mjs
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, mkdir, writeFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {extname, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const require = createRequire(new URL('../tests/package.json', import.meta.url));
const {chromium} = require('playwright');
const root = fileURLToPath(new URL('../../', import.meta.url));
const vendor = 'platform/web/vendor/m5stack-models';
const output = resolve(process.argv[2] ?? resolve(root, 'platform/web/assets/device-thumbnails'));
const readJSON = async path => JSON.parse(await readFile(resolve(root, path), 'utf8'));
const {devices} = await readJSON('devices/catalog.json');
const {products} = await readJSON(vendor + '/catalog/products.json');
const {source_commit: modelCommit} = await readJSON(vendor + '/vendor-manifest.json');
const sources = new Map(products.filter(row => row.category === 'controller' && row.entry)
  .map(row => [row.id, {kind: 'model', path: vendor + '/' + row.entry}]));
for (const device of devices) {
  const details = await readJSON('devices/' + device.path + '/device.json');
  const photo = details.shell?.reference_image;
  if (photo?.startsWith('/platform/web/assets/reference'))
    sources.set(device.id, {kind: 'photo', path: photo.slice(1)});
}
const mime = {'.js':'text/javascript','.mjs':'text/javascript','.json':'application/json',
  '.png':'image/png','.webp':'image/webp','.jpg':'image/jpeg','.svg':'image/svg+xml'};
const harness = `<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{
  "three":"/platform/web/vendor/three/three.module.js","three/addons/":"/platform/web/vendor/three/addons/"
}}</script><style>html,body{margin:0} #preview{width:144px;height:144px}</style><div id="preview"></div>`;
const server = createServer(async (request, response) => {
  try {
    if (request.url === '/') return response.writeHead(200, {'Content-Type':'text/html'}).end(harness);
    const pathname = new URL(request.url, 'http://local.invalid').pathname;
    const asset = resolve(root, '.' + decodeURIComponent(pathname));
    if (![resolve(root, 'platform/web/vendor') + sep, resolve(root, 'platform/web/assets') + sep]
      .some(directory => asset.startsWith(directory))) return response.writeHead(404).end();
    const content = await readFile(asset);
    return response.writeHead(200, {'Content-Type':mime[extname(asset)] || 'application/octet-stream'}).end(content);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done, fail) => server.once('error', fail).listen(0, '127.0.0.1', done));
const origin = 'http://127.0.0.1:' + server.address().port;
let browser;
try {
  browser = await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const page = await browser.newPage({viewport:{width:144,height:144},deviceScaleFactor:1});
  await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
  await page.goto(origin);
  await page.evaluate(async vendor => {
    const {DeviceViewer} = await import('/' + vendor + '/src/core/DeviceViewer.js');
    const {loadModel} = await import('/' + vendor + '/src/loaders.js');
    window.loadModel = loadModel;
    window.viewer = new DeviceViewer(document.querySelector('#preview'), {keyboard:false, shadows:false});
    window.viewer.pauseRendering();
  }, vendor);

  const images = new Map();
  const manifest = {dimension:144, model_commit:modelCommit, images:{}};
  for (const [id, source] of [...sources].sort(([a], [b]) => a < b ? -1 : Number(a > b))) {
    if (source.kind === 'model') {
      await page.evaluate(async id => {
        const model = await window.loadModel(id);
        // Set the viewing angle directly because the thumbnail viewer is paused.
        model.root.rotation.set(0.42, -0.62, 0.1, 'YXZ');
        window.viewer.mount(model);
        window.viewer.fit({padding:1.18});
      }, id);
      // Model textures can begin fetching after the module finishes importing.
      await page.waitForLoadState('networkidle');
    }
    const encoded = await page.evaluate(async source => {
      const image = new Image();
      image.src = source.kind === 'photo' ? '/' + source.path : window.viewer.screenshot();
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 144;
      const ctx = canvas.getContext('2d');
      const scale = Math.min(canvas.width / image.width, canvas.height / image.height);
      const width = image.width * scale, height = image.height * scale;
      ctx.drawImage(image, (canvas.width - width) / 2, (canvas.height - height) / 2, width, height);
      const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
      const colors = new Set();
      for (let i = 0; i < pixels.length; i += 4)
        if (pixels[i + 3] > 127) colors.add((pixels[i] << 16) | (pixels[i + 1] << 8) | pixels[i + 2]);
      if (colors.size < 12) throw new Error('Blank thumbnail');
      return canvas.toDataURL('image/webp', 0.84);
    }, source);
    assert.match(encoded, /^data:image\/webp;base64,/);
    const image = Buffer.from(encoded.split(',')[1], 'base64');
    assert.ok(image.length <= 20 * 1024, id + ': thumbnail exceeds 20 KiB');
    images.set(id, image);
    manifest.images[id] = {...source, bytes:image.length, sha256:createHash('sha256').update(image).digest('hex')};
    if (source.kind === 'model') await page.evaluate(() => {
      const {viewer} = window;
      const model = viewer.device;
      viewer.unmount(model);
      model.dispose();
    });
  }
  const bytes = [...images.values()].reduce((total, image) => total + image.length, 0);
  assert.ok(bytes <= 1024 * 1024, 'thumbnail set exceeds 1 MiB');
  await mkdir(output, {recursive:true});
  for (const [id, image] of images) await writeFile(resolve(output, id + '.webp'), image);
  await writeFile(resolve(output, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
  console.log(JSON.stringify({images:images.size, bytes, max:Math.max(...[...images.values()].map(image => image.length)), chromium:browser.version()}));
} finally {
  await browser?.close();
  await new Promise(done => server.close(done));
}
