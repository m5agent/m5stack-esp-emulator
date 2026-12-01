export const AUDIO_MODULE_ID = 'audio-module';
export const AUDIO_MODULE_BOARD = 'm5stack-cores3+audio-module';
export const PDM_UNIT_ID = 'pdm-unit';
export const PDM_UNIT_BOARD = 'm5stack-cores3+pdm-unit';

const officialSource = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/module/audio/';
const examples = new Map([
  ['audio-module-controls',{name:'Audio Module 暂停与继续',url:officialSource+'cores3_playback_controls_example.py',
    bytes:1065,sha256:'a2f05dd6c77a5edf3bf6af7995cc7e97c43f56669975a3c0437dd15f23e09782'}],
  ['audio-module-record',{name:'Audio Module 录音',url:officialSource+'cores3_record_audio_example.py',
    bytes:1123,sha256:'8e71816f43cd886320dd30c48e7fae0d148215862b7e58d96d3e2c1885396329'}],
  ['audio-module-wav',{name:'Audio Module WAV',url:officialSource+'cores3_play_wav_example.py',
    bytes:976,sha256:'a5d70514d75fb2e9b23bbc7403b9b943ef81a64ef7f6a2bea7a34eb697b94312'}],
]);
for (const example of examples.values()) Object.assign(example,{attachment:AUDIO_MODULE_ID,board:AUDIO_MODULE_BOARD});

examples.set(PDM_UNIT_ID,{
  attachment:PDM_UNIT_ID, board:PDM_UNIT_BOARD, name:'PDM Unit',
  url:new URL('../../unit/pdm/pdm_cores3_example.py',officialSource).href, bytes:1863,
  sha256:'d4e4bc2a87e3421cabeff9711bd16db35b3f7da89e4da4f8a3e51c692550de72',
});

export function audioModuleExample(id) { return examples.get(id) || null; }
