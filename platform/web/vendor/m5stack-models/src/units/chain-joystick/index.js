import { Device, Module } from '../../core/index.js';
import { buildGroveModuleAssembly } from '../../modeling/grove-cable.js';
import { buildChainUnit } from '../chain/assembly.js';
import geometry from './geometry.js';

export const spec = { name: 'Chain Joystick', sku: 'U205', size: [23.9, 23.9, 30.4],
  control: 'joystick', geometry };
const build = host => buildChainUnit(host, spec);

export class Model extends Device {
  static meta = { id: 'm5stack.unit.chain-joystick', name: spec.name, sku: spec.sku,
    vendor: 'M5Stack', size: spec.size };
  build() { build(this); }
}
export class GroveModule extends Module {
  static meta = { id: 'm5stack.unit.chain-joystick.grove', name: spec.name, sku: spec.sku,
    connector: 'grove', inputPort: 'grove' };
  build(options) { buildGroveModuleAssembly(this, build, options); }
}
export default Model;
