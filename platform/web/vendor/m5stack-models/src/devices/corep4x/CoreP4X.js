import { Group } from 'three';
import { Device, Display, materials } from '../../core/index.js';
import { addCadParts } from '../../modeling/cad.js';
import { physicalButton } from '../../modeling/actuators.js';
import { FACE, grove, slab, socket } from '../../modeling/parts.js';
import housing from './geometry-data.js';
import { DIM } from './dimensions.js';

export class CoreP4X extends Device {
  static meta = {
    id: 'm5stack.corep4x',
    name: 'Core P4X',
    sku: 'C157',
    vendor: 'M5Stack',
    size: DIM.size,
    keymap: { KeyP: 'power' },
  };

  build({ touch = true } = {}) {
    addCadParts(this, housing, {
      silver: materials.metal(0xc9cccf, { roughness: 0.48 }),
    });

    const front = DIM.size[2] / 2;
    slab(this.body, DIM.glass.size, DIM.glass.size, 0.08, DIM.glass.radius,
      [0, 0, front], materials.glossy(0x090b0e), [], 0.025);
    this.add(new Display({
      id: 'lcd',
      label: '2.64-inch LCD · 480×480',
      width: DIM.lcd.pixels,
      height: DIM.lcd.pixels,
      size: [DIM.lcd.size, DIM.lcd.size],
      position: [0, 0, front + 0.08],
      touch,
      meta: { role: 'external-framebuffer' },
    }));

    const cap = slab(new Group(), 7.2, 7.0, 0.65, 1.4, [0, 0, 0],
      materials.plastic(0x26282b), [], 0.1);
    physicalButton(this, {
      id: 'power',
      label: 'Left power button',
      mesh: cap,
      position: [-27, 13.3, -2.4],
      quaternion: FACE.left,
    });

    // Simplified connector inserts. The surrounding cutouts are in the CAD housing.
    socket(this, { id: 'usb-debug', label: 'USB-C debug', position: [-26.8, 0, -0.6], face: 'left', w: 9.04, h: 3.26 });
    grove(this, { position: [-26.8, -14, -2.5], face: 'left', w: 10.2, h: 5.23, color: 0x9c1629 });
    socket(this, { id: 'usb-host', label: 'USB-C host', position: [0, 26.8, -2.5], face: 'top', w: 9.05, h: 3.27 });

    // Recessed inserts give the card slot and host connectors visible depth.
    for (const [face, position, width, height, radius] of [
      ['top', [6.8, 26.3, 2.35], 12.3, 1.5, 0.3],
      ['bottom', [-10, -26.3, -3.55], 13, 5.5, 0.6],
      ['bottom', [8.3, -26.3, -1.35], 15.5, 10.5, 0.5],
    ]) {
      const insert = slab(this.body, width, height, 0.8, radius, position,
        materials.cavity(), [], 0.08);
      insert.quaternion.copy(FACE[face]);
    }
  }
}
