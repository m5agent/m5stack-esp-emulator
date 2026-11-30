const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

const displays = {
  glass: {
    name:'GLASS', path:'unit/glass/cores3_glass_example.py', width:128, height:64, bytes:1067,
    sha256:'da89f78e176ccfb18c181fd45d747f27e074627fb507e0b21d3d07ebcc3de3ee',
  },
  glass2: {
    name:'GLASS2', path:'unit/glass2/cores3_glass2_example.py', width:128, height:64, bytes:1075,
    sha256:'7ddc3c43ca010b15e4ba4ba030666e95a02d4c95469ca6e633f1075ed9bc46cf',
  },
  'mini-oled': {
    name:'MiniOLED', path:'unit/minioled/cores3_minioled_example.py', width:72, height:40, bytes:1086,
    sha256:'e7dbcdba44e6bfbd1b4ae2e126d99082e75f815f8a7018aa4594acbb8887593d',
  },
  oled: {
    name:'OLED', path:'unit/oled/cores3_oled_example.py', width:64, height:128, bytes:1044,
    sha256:'551dae9fc2e919894c87e830749cc79524edbbe3bfbd4f3a44b5af23110abc03',
  },
};

export function oledUnitExample(id) {
  const row = Object.hasOwn(displays, id) ? displays[id] : null;
  return row && {...row, attachment:id, board:`m5stack-cores3+${id}`, url:root+row.path};
}

export function drawOledUnitFrame(canvas, {width,height,frame}) {
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(width,height);
  for (let pixel=0; pixel<width*height; pixel++) {
    const level = frame[pixel>>3] & (1 << (pixel&7)) ? 255 : 0;
    const rgb = pixel*4;
    image.data[rgb] = image.data[rgb+1] = image.data[rgb+2] = level;
    image.data[rgb+3] = 255;
  }
  ctx.putImageData(image,0,0);
}
