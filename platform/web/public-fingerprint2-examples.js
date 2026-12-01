export const FINGERPRINT2_ID = 'fingerprint2';
export const FINGERPRINT2_BOARD = 'm5stack-cores3+fingerprint2';
export const FINGER_ID = 'finger-unit';
export const FINGER_BOARD = 'm5stack-cores3+finger-unit';
const source = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/unit/fingerprint2/';
const unit = { attachment:FINGERPRINT2_ID, board:FINGERPRINT2_BOARD };
const examples = new Map([
  [FINGER_ID, {
    attachment:FINGER_ID, board:FINGER_BOARD, name:'CoreS3 Finger Unit',
    url:new URL('../finger/cores3_finger_example.py',source).href, bytes:4448,
    sha256:'96d8c1726b262057c56e77977e9b8607fa30b072bc7e8c3fa078f52b0084a4ac',
  }],
  ['fingerprint2-basic', {
    ...unit, name:'Fingerprint2 基础', url:source+'m5cores3_fp2_basic_example.py', bytes:9422,
    sha256:'57407fa13b60d2d97eb0cf8fc5c78b78275089c81a62971636d773623b7d1919',
  }],
  ['fingerprint2-template', {
    ...unit, name:'Fingerprint2 模板传输', url:source+'m5cores3_fp2_template_upload_download_example.py', bytes:14819,
    sha256:'48549992e85f733039a3587ace4ba9f61c7d2cafd3d3a25ca1ca5777cc0279f5',
  }],
  ['fingerprint2-image', {
    ...unit, name:'Fingerprint2 图像传输', url:source+'m5cores3_fp2_upload_image_example.py', bytes:2990,
    sha256:'818f182344fe4d80355e22bda7891a40a7537568bac852331b3b06738c279445',
  }],
]);
export function fingerprint2Example(id) { return examples.get(id) || null; }
