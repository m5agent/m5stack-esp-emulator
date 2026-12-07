import { BoxGeometry, Group } from 'three';
import { Device, Display, materials } from '../../core/index.js';
import { addCadParts } from '../../modeling/cad.js';
import { physicalButton } from '../../modeling/actuators.js';
import { FACE, grove, mesh, slab, socket } from '../../modeling/parts.js';
import { printedArtwork } from '../../modeling/artwork.js';
import { addRearAssembly } from './rear.js';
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

  constructor(options = {}) {
    super(options);
    if (options.interactivePower === false) {
      for (const [key, target] of Object.entries(this.keymap)) {
        if (target === 'power') delete this.keymap[key];
      }
    }
  }

  build({ touch = true, interactivePower = true } = {}) {
    const parts = addCadParts(this, housing, {
      aluminum: materials.metal(0xbabdc1, { roughness: .47 }),
      polymer: materials.plastic(0xd0d1cf, { roughness: .72 }),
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

    const powerPosition = [-26.8, 13.3, -2.4];
    const capGroup = new Group();
    const cap = slab(capGroup, 6.3, 7.1, 1.1, 1.3, [0, 0, -.65],
      materials.plastic(0xc9cbcc), [], .12);
    cap.name = 'Left power button';
    if (interactivePower) {
      physicalButton(this, {
        id: 'power', label: cap.name, mesh: capGroup, position: powerPosition, quaternion: FACE.left,
      });
    } else {
      capGroup.position.fromArray(powerPosition);
      capGroup.quaternion.copy(FACE.left);
      this.body.add(capGroup);
    }

    socket(this, { id: 'usb-debug', label: 'USB-C debug', position: [-26.8, 0, -.6], face: 'left', w: 9.04, h: 3.26 });
    grove(this, { position: [-26.8, -14, -2.5], face: 'left', w: 10.2, h: 5.23, color: 0x9c1629 });
    socket(this, { id: 'usb-host', label: 'USB-C host', position: [0, 26.8, -2.5], face: 'top', w: 9.05, h: 3.27 });

    this.addEdgePorts();
    addRearAssembly(this);
    const flanks = [parts['corep4x-mid-frame'], parts['corep4x-rear-frame']];
    for (const [face, url, size, position, rotation] of [
      ['left', new URL('./artwork/left.png', import.meta.url).href, [40.5,5.6], [-27,0,2.2], 0],
      ['right', new URL('./artwork/right.png', import.meta.url).href, [40.5,15.4], [27,0,-2.75], 0],
      ['bottom', new URL('./artwork/bottom.png', import.meta.url).href, [40.6,3.45], [0,-27,-8.92], 0],
      ['top', new URL('./artwork/top.png', import.meta.url).href, [40.5,8.15], [0,27,-3.98], Math.PI],
    ]) {
      printedArtwork(this, {
        target: flanks, url, size, position, face, rotation, depth: .7,
        name: `Core P4X ${face} label`, artworkKind: 'reference-redraw',
      });
    }
  }

  addEdgePorts() {
    const shield = materials.metal(0xa7a9aa, { roughness: .43 });
    const plastic = materials.plastic(0x16181a);
    const white = materials.plastic(0xd6d3cc);
    const gold = materials.metal(0xc9a55b, { roughness: .44 });
    for (const [name, x, z, width, height, tongue, pins] of [
      ['USB-A host', -10.3, -3.55, 13.7, 6.1, white, 4],
      ['Ethernet jack', 8.0, -1.32, 16.3, 11.55, plastic, 8],
    ]) {
      const port = new Group();
      port.name = name;
      port.position.set(x,-26.85,z);
      port.quaternion.copy(FACE.bottom);
      this.body.add(port);
      slab(port,width,height,2.15,.45,[0,0,-2.15],shield,
        [{w:width-1.2,h:height-1.35,r:.34}],.08);
      slab(port,width-1.4,height-1.6,.6,.32,[0,0,-2.4],plastic,[],.06);
      mesh(port,new BoxGeometry(width-2.8,1,1.6),tongue,[0,-height*.2,-1.25]);
      for (let i=0; i<pins; i++) {
        mesh(port,new BoxGeometry(.36,.4,1.25),gold,[(i-(pins-1)/2)*.9,height*.18,-1.25]);
      }
    }
    for (const [face,x,y,z,width,height] of [
      ['top',6.8,26.2,2.35,12.3,1.5],
      ['top',-11,26.2,4,2.2,3.7],
      ['top',-15.35,26.2,4.2,.94,2.7],
      ['top',15.35,26.2,4.2,.94,2.7],
      ['bottom',-13.3,-26.2,2.4,1.35,2.9],
      ['bottom',-10.3,-26.2,2.4,1.35,2.9],
      ['bottom',-7.3,-26.2,2.4,1.35,2.9],
    ]) {
      const insert = slab(this.body,width,height,1,Math.min(width,height)/2,
        [x,y,z],plastic,[],.08);
      insert.quaternion.copy(FACE[face]);
    }
  }
}
