import * as THREE from 'three';
import { Port, materials } from '../core/index.js';
import { mesh, portQuaternion } from './parts.js';

// HY2.0-4P keyed receptacle, following the mechanical contact and cable
// convention used by Unit 8Servos2-Chain. Local +Y points out of the mouth.
export function chainSocket(host, { id, label, face, position, pins, roll = 0, color = 0x1495a6 }) {
  const quaternion = portQuaternion(face).multiply(
    new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), roll));
  const frame = new THREE.Group();
  frame.name = label + ' HY2.0-4P receptacle';
  frame.position.fromArray(position);
  frame.quaternion.copy(quaternion);
  host.body.add(frame);

  const plastic = materials.plastic(color, { roughness: 0.62 });
  const metal = materials.metal(0xbdbca6);
  const part = (name, size, at, material = plastic) =>
    mesh(frame, new THREE.BoxGeometry(...size), material, at, name);

  for (const sign of [-1, 1]) {
    part('Side wall', [0.65, 5.9, 4.5], [sign * 4.675, -2.95, 0]);
    part('Keyed rail', [0.7, 5.9, 0.65], [sign * 4.0, -2.95, 1.925]);
  }
  part('Socket floor', [8.7, 5.9, 0.65], [0, -2.95, -1.925]);
  part('Dielectric backstop', [8.7, 0.65, 3.2], [0, -5.575, 0]);
  part('Latch bridge', [4.7, 1, 0.55], [0, -2.9, 1.975]);
  for (let i = 0; i < 4; i++) {
    const x = (i - 1.5) * 2;
    part('Contact ' + (i + 1), [0.42, 4.1, 0.42], [x, -3.15, -0.15], metal);
  }

  return host.add(new Port({
    id, label, connector: 'grove', position, quaternion, hitSize: [10, 1, 4.5],
    pinGrid: { cols: 4, rows: 1, pitch: 2, center: [0, -0.15], order: col => col + 1 },
    pins: pins.map((name, i) => ({ n: i + 1, name })),
    meta: { role: 'visual-connector', face, physicalFamily: 'HY2.0-4P' },
  }));
}
