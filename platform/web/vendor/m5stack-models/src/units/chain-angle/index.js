import { Device, Module } from '../../core/index.js';
import { buildGroveModuleAssembly } from '../../modeling/grove-cable.js';
import { buildChainUnit } from '../chain/assembly.js';

export const spec = { name: 'Chain Angle', sku: 'U208', size: [23.9, 23.9, 28.2],
  control: 'angle' };
const build = host => buildChainUnit(host, spec);

export class Model extends Device {
  static meta = { id: 'm5stack.unit.chain-angle', name: spec.name, sku: spec.sku,
    vendor: 'M5Stack', size: spec.size };
  build() { build(this); }
}
export class GroveModule extends Module {
  static meta = { id: 'm5stack.unit.chain-angle.grove', name: spec.name, sku: spec.sku,
    connector: 'grove', inputPort: 'grove' };
  build(options) { buildGroveModuleAssembly(this, build, options); }
}
export default Model;
