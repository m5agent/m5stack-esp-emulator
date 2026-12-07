export const ASR_UNIT_ID = 'asr-unit';
export const ECG_MODULE_ID = 'ecg-module';
const base = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';
const sources = new Map([
  ['laser-tx',['Laser TX Unit','unit/laser/lasertx_cores3_example.py',1211,
    'b444e9e21d98b97b7033b619a93f32bdd0352a36b28ffee75abffb102543be6d']],
  ['midi-unit',['MIDI Unit','unit/midi/midi_cores3_example.py',1232,
    '2e32830e35e28637e1a1544b766a3fa1a7d5588482795cc939bf7c3a26e39cf3']],
  ['synth-unit',['Synth Unit','unit/synth/synth_cores3_example.py',923,
    '34fa01475a2d6885b75f60135dd6d55d59d0fe7457cc6042050929cd763e0818']],
  [ASR_UNIT_ID,['ASR Unit','unit/asr/asr_cores3_example.py',2017,
    '0fa39f33b6e300c569ed9c35fc8085738c0412b88a3e2fc8e88276693da2f944']],
  [ECG_MODULE_ID,['ECG Module','module/ecg/cores3_ecg_module_base_example.py',3415,
    '69f251d984242f07c2d2360e31186ff0116a2d21052d6d7b608b34ca1f216705']],
].map(([attachment,[name,path,bytes,sha256]]) => [attachment,Object.freeze({
  name, attachment, board:'m5stack-cores3+'+attachment, url:base+path, bytes, sha256,
})]));

export function uartUnitExample(id) {
  return sources.get(id) || null;
}
