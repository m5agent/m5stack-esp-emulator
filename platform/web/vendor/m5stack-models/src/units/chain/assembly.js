import * as THREE from 'three';
import { Button, Led, VisualJoint, materials } from '../../core/index.js';
import { addCadParts } from '../../modeling/cad.js';
import { chainSocket } from '../../modeling/chain-socket.js';
import { mesh, slab } from '../../modeling/parts.js';
import { JoystickPress, JoystickTilt } from '../joystick/JoystickInput.js';

const colors = { shell: 0xcfd0cc, dark: 0x28292c, red: 0xe33550, pcb: 0x254b3a };
const solid = (name, object) => { object.name = name; return object; };

function cylinder(parent, radius, depth, position, material, name) {
  return mesh(parent, new THREE.CylinderGeometry(radius, radius, depth, 48).rotateX(Math.PI / 2),
    material, position, name);
}

function ring(parent, radius, depth, position, material, name, holes) {
  const shape = new THREE.Shape().absarc(0, 0, radius, 0, Math.PI * 2, false);
  for (const [x, y, r] of holes) shape.holes.push(new THREE.Path().absarc(x, y, r, 0, Math.PI * 2, true));
  return mesh(parent, new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 32 }),
    material, position, name);
}

// Mouse rotation follows the actual knob, around its own fixed shaft.
// The same joint remains available to the downstream visual command API.
class ChainDial extends VisualJoint {
  get interactive() { return true; }
  get cursor() { return 'grab'; }

  pointerAngle({ ray, point }) {
    this.object3d.updateWorldMatrix(true, false);
    const localOrigin = this.object3d.getWorldPosition(new THREE.Vector3());
    const normal = new THREE.Vector3(0, 0, 1).transformDirection(this.object3d.matrixWorld);
    const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, localOrigin);
    const hit = ray ? ray.intersectPlane(plane, new THREE.Vector3()) : point?.clone();
    if (!hit) return null;
    hit.sub(localOrigin);
    return Math.hypot(hit.x, hit.y) > 0.2 ? Math.atan2(hit.y, hit.x) : null;
  }

  onPointerDown(info) {
    const angle = this.pointerAngle(info);
    if (angle !== null && !this.drag) this.drag = { id: info.pointerId, angle };
  }

  onPointerMove(info) {
    if (this.drag?.id !== info.pointerId) return;
    const angle = this.pointerAngle(info);
    if (angle === null) return;
    const difference = angle - this.drag.angle;
    this.drag.angle = angle;
    const delta = THREE.MathUtils.radToDeg(Math.atan2(Math.sin(difference), Math.cos(difference)));
    const next = this.angleDeg + delta;
    this.setAngle(this.limitsDeg ? THREE.MathUtils.clamp(next, ...this.limitsDeg) : next);
    this.input('change', { source: 'pointer', angleDeg: this.angleDeg });
  }

  onPointerUp(info) {
    if (this.drag?.id === info.pointerId) this.drag = null;
  }

  onPointerCancel(info) { this.onPointerUp(info); }
}

function housing(host, spec, shell, dark, bodyFront) {
  if (spec.geometry) {
    addCadParts(host, spec.geometry, { front: shell, rear: shell });
    return;
  }
  const z0 = bodyFront - 16;
  const frontHoles = spec.control === 'tof'
    ? [{ w: 9, h: 8, r: 2 }, { w: 0.9, h: 2.1, r: 0.42, cy: -10.7 }]
    : [{ w: 9.6, h: 9.6, r: 1.8 }, { w: 0.9, h: 2.1, r: 0.42, cy: -10.7 }];
  solid('Front shell with sensor or control aperture',
    slab(host.body, 23.9, 23.9, 1.4, 1.1, [0, 0, bodyFront - 1.4], shell, frontHoles, 0.15));
  solid('Recessed back floor', slab(host.body, 22, 23.9, 1.4, 1, [0, 0, z0], shell, [
    ...[-1, 1].map(sign => ({ w: 5.2, h: 5.2, cx: 0, cy: sign * 8.1, r: 2.6 })),
    ...[-1, 1].map(sign => ({ w: 6, h: 10.4, cx: sign * 7.6, cy: 0, r: 0.3 })),
  ], 0.1));
  for (const sign of [-1, 1]) {
    mesh(host.body, new THREE.BoxGeometry(23.6, 1.2, 13.2), shell,
      [0, sign * 11.35, z0 + 8], 'End wall');
    mesh(host.body, new THREE.BoxGeometry(1.4, 23.6, 6.3), shell,
      [sign * 11.25, 0, bodyFront - 4.55], 'Side wall above Chain cable recess');
    for (const y of [-8.5, 8.5]) {
      mesh(host.body, new THREE.BoxGeometry(1.4, 6.6, 7.2), shell,
        [sign * 11.25, y, z0 + 3.6], 'Side foot');
    }
    ring(host.body, 3.25, 4.4, [0, sign * 8.1, z0], shell,
      'Rear mounting sleeve', [[0, 0, 2.6]]);
    cylinder(host.body, 2.6, 0.7, [0, sign * 8.1, z0 + 4.7], dark, 'Mounting sleeve stop');
  }
}

export function buildChainUnit(host, spec) {
  const material = name => materials.plastic(colors[name], { roughness: 0.72 });
  const shell = material('shell'), dark = material('dark'), red = material('red');
  const { control, size } = spec;
  const front = spec.geometry ? size[2] - 14.3 : size[2] / 2;
  const bodyFront = spec.geometry ? 4.2 : 16 - front;
  const rear = spec.geometry ? -14.3 : -front;
  housing(host, spec, shell, dark, bodyFront);

  solid('Main PCB', slab(host.body, 20.4, 20.4, 0.8, 1,
    [0, 0, bodyFront - 6.4], material('pcb')));
  solid('STM32G031G8U6 package', slab(host.body, 4, 4, 0.65, 0.15,
    [0, 6, bodyFront - 5.6], dark));
  for (const x of [-8.6, 8.6]) for (const y of [-8.6, 8.6]) {
    cylinder(host.body, 1, bodyFront - rear - 6.4, [x, y, (rear + bodyFront - 6.4) / 2],
      shell, 'PCB standoff');
  }
  for (const [id, label, x, pins] of [
    ['grove', 'Chain IN', -7.6, ['GND', '5V', 'RX1', 'TX1']],
    ['out', 'Chain OUT', 7.6, ['GND', '5V', 'TX2', 'RX2']],
  ]) {
    chainSocket(host, { id, label, face: 'back', position: [x, 0, rear + 0.8], roll: Math.sign(-x) * Math.PI / 2, pins, color: 0xe3e3db });
  }

  for (const [idx, x] of (control === 'key' ? [-3, 3] : [0]).entries()) {
    const key = control === 'key';
    const lens = new THREE.Mesh(new THREE.BoxGeometry(key ? 1.6 : 0.75, key ? 1.6 : 1.9, 0.55),
      materials.plastic(0xc3ccd0));
    host.add(new Led({
      id: key ? 'rgb' + (idx + 1) : 'rgb', label: 'WS2812C', color: 0x71c7ff,
      position: [x, key ? 2.5 : -10.7, bodyFront - 0.3], mesh: lens, radius: 0.45, glowSize: 2,
    }));
  }

  if (control === 'tof') {
    solid('VL53L0C carrier', slab(host.body, 7.8, 6.4, 1.1, 0.9, [0, 0, bodyFront - 2.1], dark));
    for (const x of [-1.4, 1.4]) {
      cylinder(host.body, 0.78, 0.32, [x, 0, bodyFront - 0.88],
        materials.plastic(0x48404f, { roughness: 0.22 }), 'Optic');
    }
    return;
  }

  solid('Fixed actuator receiver', slab(host.body, 9, 9, 4, 1,
    [0, 0, bodyFront - 4.7], dark));
  if (control === 'key') {
    const key = new THREE.Group();
    solid('Switch stem', slab(key, 5.4, 5.4, 7.4, 0.4, [0, 0, bodyFront - 1.3], dark));
    solid('Red keycap', slab(key, 17.7, 17.7, 8.1, 2, [0, 0, front - 10.5], red));
    solid('Keycap cover', slab(key, 17.7, 17.7, 2.4, 2, [0, 0, front - 2.4],
      materials.plastic(0xe99aa5, { roughness: 0.23, transmission: 0.33, thickness: 2.4 })));
    host.add(new Button({ id: 'press', label: 'Key', mesh: key, travel: 1.5 }));
    return;
  }
  if (control === 'joystick') {
    const frame = new THREE.Group();
    frame.position.z = bodyFront + 0.8;
    host.body.add(frame);
    const stick = new JoystickTilt({
      position: [0, 0, 0], label: 'Chain Joystick XY', dragPlaneZ: front - frame.position.z,
      dragLever: front - frame.position.z,
    });
    host.add(stick, frame);
    const cap = new THREE.Group();
    cylinder(cap, 2.2, front - frame.position.z - 3, [0, 0, (front - frame.position.z - 3) / 2],
      dark, 'Stick shaft');
    const profile = [[0, 0], [7.7, 0], [9.3, 0.9], [9.5, 1.7], [9.25, 2.7],
      [8.5, 3.4], [7.1, 3.22], [4.2, 2.65], [0, 2.45]];
    const skin = new THREE.LatheGeometry(profile.map(([r, z]) => new THREE.Vector2(r, z)), 56)
      .rotateX(Math.PI / 2);
    mesh(cap, skin, red, [0, 0, front - frame.position.z - 3.4], 'Dished thumb cap');
    host.add(new JoystickPress(stick, { id: 'press', label: 'Stick press', mesh: cap, travel: 0.45 }),
      stick.object3d);
    return;
  }

  const isEncoder = control === 'encoder';
  const rotor = new THREE.Group();
  const knobHoles = isEncoder ? [-1, 1].flatMap(x => [-1, 1].map(y => [x * 4.9, y * 4.9, 2.5])) : [];
  const cap = ring(rotor, isEncoder ? 11.7 : 9.6, isEncoder ? 9.4 : 9.12, [0, 0, front - 9.4], red, 'Knob', knobHoles);
  cylinder(rotor, 3.6, front - bodyFront - 9.4, [0, 0, (front + bodyFront - 9.4) / 2],
    dark, 'Rotating shaft');
  const pointer = isEncoder ? null : solid('Molded angle pointer',
    slab(rotor, 4.8, 0.85, 0.34, 0.35, [-6.3, 0, front - 0.34], red, [], 0.1));

  const turn = host.add(new ChainDial({
    id: 'rotation', label: isEncoder ? 'Encoder rotation' : 'Angle knob',
    continuous: isEncoder, limitsDeg: isEncoder ? null : [-140, 140],
  }));
  if (isEncoder) {
    class EncoderPress extends Button {
      onPointerDown(info) {
        if (info.event?.shiftKey) super.onPointerDown(info);
        else turn.onPointerDown(info);
      }
      onPointerMove(info) { turn.onPointerMove(info); }
      onPointerUp(info) { super.onPointerUp(info); turn.onPointerUp(info); }
      onPointerCancel(info) { super.onPointerCancel(info); turn.onPointerCancel(info); }
    }
    host.add(new EncoderPress({ id: 'press', label: 'Encoder press', mesh: rotor, travel: 0.45 }),
      turn.object3d);
  } else {
    turn.object3d.add(rotor);
    turn.hit(cap);
    turn.hit(pointer);
  }
}
