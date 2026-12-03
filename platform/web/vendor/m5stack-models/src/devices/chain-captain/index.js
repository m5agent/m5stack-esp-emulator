import * as THREE from 'three';
import { Button, Device, Display, Led, Port, materials } from '../../core/index.js';
import { addCadParts } from '../../modeling/cad.js';
import { chainSocket } from '../../modeling/chain-socket.js';
import { usbC } from '../../modeling/connectors.js';
import { FACE, mesh, portQuaternion, slab } from '../../modeling/parts.js';
import geometry from './geometry.js';

export const spec = {
  name: 'Chain Captain', sku: 'C160', size: [56, 40, 17],
  display: { driver: 'JD9853A', width: 240, height: 240 },
};

const extPins = [
  'GND', '5VOUT', 'G13', 'G12', 'G11', 'G10', 'G9', 'G8', 'G43', 'G44',
  'G0_BOOT', 'CHIP_EN', '3V3_L2', 'VBAT', '5VIN',
];

function extension(host) {
  const position = [0, -19.5, 2.05];
  const quaternion = portQuaternion('bottom');
  const frame = new THREE.Group();
  frame.name = '15-position extension receptacle';
  frame.position.fromArray(position);
  frame.quaternion.copy(quaternion);
  host.body.add(frame);
  const plastic = materials.plastic(0x25262a);
  const metal = materials.metal(0xb4a36f);
  const box = (size, at, material, name) =>
    mesh(frame, new THREE.BoxGeometry(...size), material, at, name);
  for (const z of [-1.1, 1.1]) box([38.5, 4, 0.4], [0, -2, z], plastic, 'Receptacle rail');
  box([38.5, 0.5, 1.8], [0, -3.75, 0], plastic, 'Pin well stop');
  for (let i = 0; i <= 15; i++) {
    box([0.4, 4, 1.8], [(i - 7.5) * 2.54, -2, 0], plastic, 'Pin well wall');
  }
  for (let i = 0; i < 15; i++) {
    box([0.65, 2, 0.32], [(7 - i) * 2.54, -2.7, 0], metal, 'Contact ' + extPins[i]);
  }
  host.add(new Port({
    id: 'ext-15p', label: 'Ext.Port', connector: 'ext-15p', position, quaternion,
    hitSize: [38.5, 1, 2.6], pins: extPins.map((name, i) => ({ n: i + 1, name })),
  }));
}

export class Model extends Device {
  static meta = {
    id: 'm5stack.chain-captain', name: spec.name, sku: spec.sku, size: spec.size,
    vendor: 'M5Stack', keymap: { KeyA: 'a', KeyB: 'b', KeyC: 'c', KeyP: 'power' },
  };

  build() {
    const gray = materials.plastic(0xc6c9ca, { roughness: 0.73 });
    const steel = materials.metal(0xb8b9ba);
    const dark = materials.plastic(0x25272b);
    const paint = () => materials.plastic(0x666a6d);
    const parts = addCadParts(this, geometry, {
      front: gray, rear: gray, a: paint(), b: paint(), c: paint(),
      power: materials.plastic(0xe93d52),
    });
    for (const [id, label, x, y] of [
      ['a', 'OK', 18.5, 7], ['b', 'PREV', -18.5, -7],
      ['c', 'NEXT', 18.5, -7], ['power', 'Power', -18.5, 7],
    ]) {
      this.add(new Button({ id, label, mesh: parts[id], travel: 0.3 }));
      slab(this.body, 4, 5, 1.6, 0.3, [x, y, 4.3], dark).name = label + ' switch body';
    }
    slab(this.body, 44, 31, 0.85, 2, [0, 0, 2.2], materials.plastic(0x235249)).name = 'Main PCB';
    slab(this.body, 30, 26, 4.6, 2, [0, 0, -6.2], steel).name = '800 mAh pouch battery';
    slab(this.body, 12, 10, 1, 0.4, [17, 0, 0.9], steel).name = 'ESP32-S3R8 shield';
    slab(this.body, 13, 10, 1.7, 1, [-16, 12, -3], dark).name = 'Speaker enclosure';
    for (const x of [-24, 24]) for (const y of [-16, 16]) {
      mesh(this.body, new THREE.CylinderGeometry(2.6, 2.6, 0.85, 32).rotateX(Math.PI / 2),
        steel, [x, y, -7.95], 'Rear magnet');
      mesh(this.body, new THREE.CylinderGeometry(1.72, 1.72, 0.6, 32).rotateX(Math.PI / 2),
        steel, [x, y, 7.9], 'Front fastener');
      slab(this.body, 4.5, 4.5, 8.5, 1, [x, y, -7.65], gray).name = 'Case support post';
    }
    slab(this.body, 36.2, 27.5, 0.24, 0.6, [0, 0, -8.48],
      materials.plastic(0xd9dad6, { roughness: 0.82 })).name = 'Rear label carrier';
    for (const x of [-14.2, 14.2]) for (const y of [-16.2, 16.2]) {
      slab(this.body, 10.1, 2.95, 0.46, 0.65, [x, y, -8.72], dark).name = 'Rear grip pad';
    }
    slab(this.body, 27.65, 27.65, 1.3, 0.35, [0, 0, 6.28], dark).name = 'LCD backing and cover carrier';
    this.add(new Display({
      id: 'lcd', label: '1.54-inch LCD', width: 240, height: 240,
      size: [27.66, 27.66], position: [0, 0, 7.61], touch: false,
      meta: { driver: spec.display.driver, role: 'external-framebuffer' },
    }));

    usbC(this, { position: [-27.15, 0, 0.95], face: 'left', w: 8.1, h: 2.65, depth: 4 });
    chainSocket(this, { id: 'chain', label: 'Port Chain', position: [24.65, 0, -6.35],
      face: 'back', roll: -Math.PI / 2, pins: ['GND', '5V', 'G18', 'G17'] });
    chainSocket(this, { id: 'grove', label: 'Port A', position: [-24.65, 0, -6.35],
      face: 'back', roll: Math.PI / 2, pins: ['GND', '5V', 'G6', 'G7'], color: 0xe7e7e2 });
    extension(this);
    slab(this.body, 4.9, 2.7, 1.4, 0.25, [23.25, 0, 6.77],
      materials.plastic(0x242329)).name = 'IR receiver window';
    for (const [id, label, color, position, face = 'front'] of [
      ['rgb', 'RGB', 0x91bbff, [0, -17.6, 7.75]],
      ['charging', 'Charging', 0xff241c, [-27.35, 5.25, 1.8], 'left'],
      ['status', 'Operating status', 0x28ff53, [-27.35, -5.25, 1.8], 'left'],
    ]) {
      const lens = new THREE.Mesh(new THREE.BoxGeometry(0.55, 1.15, 0.55),
        materials.plastic(0x42464b));
      this.add(new Led({ id, label, color, position, quaternion: FACE[face], mesh: lens, radius: 0.34, glowSize: 2 }));
    }
  }
}

export default Model;
