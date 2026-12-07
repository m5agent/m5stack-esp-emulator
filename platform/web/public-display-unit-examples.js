const root = 'https://raw.githubusercontent.com/m5stack/uiflow-micropython/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/examples/';

export const DISPLAY_MODULE_ID = 'display-module';

const displays = {
  [DISPLAY_MODULE_ID]: {
    name:'Display Module', path:'module/display/cores3_display_example.py', width:1280, height:720,
    bytes:1169, format:'rgb-runs',
    sha256:'82aa4ce1a286bd335e6b20c08b9c3f2bb871734a4602438d1bc11cc93b3d3ae5',
  },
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
  'lcd-unit': {
    name:'LCD', path:'unit/lcd/cores3_lcd_example.py', width:135, height:240, bytes:1038, format:'rgb565le',
    sha256:'1e8ab0e965823995a84c440b743c1c7fa2bc2fca82e597d3a7b498c67012dbc6',
  },
  oled: {
    name:'OLED', path:'unit/oled/cores3_oled_example.py', width:64, height:128, bytes:1044,
    sha256:'551dae9fc2e919894c87e830749cc79524edbbe3bfbd4f3a44b5af23110abc03',
  },
};

export function displayUnitExample(id) {
  const row = Object.hasOwn(displays, id) ? displays[id] : null;
  return row && {...row, attachment:id, board:`m5stack-cores3+${id}`, url:root+row.path};
}

export function hasDisplayUnitFrame(display, state) {
  if (state?.width !== display.width || state.height !== display.height) return false;
  const pixels = display.width * display.height;
  if (display.format === 'rgb-runs') {
    const runs=state['rgb-runs'];
    if (!Array.isArray(runs) || runs.length>8192) return false;
    let count=0;
    for (const run of runs) {
      if (!Array.isArray(run) || run.length!==2) return false;
      const [length,color]=run;
      if (!Number.isInteger(length) || length<1 || !Number.isInteger(color) || color<0 || color>0xffffff) return false;
      count+=length;
      if (count>pixels) return false;
    }
    return count===pixels;
  }
  if (display.format === 'rgb565le') {
    const frame = state['frame-rgb565le'];
    return typeof frame === 'string' && frame.length === pixels * 4 && /^[0-9a-f]+$/.test(frame);
  }
  return Array.isArray(state.frame) && state.frame.length === pixels / 8 &&
    state.frame.every(byte => Number.isInteger(byte) && byte >= 0 && byte <= 255);
}

export function drawDisplayUnitFrame(canvas, {width,height,frame,'frame-rgb565le':rgb565le,'rgb-runs':rgbRuns}) {
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(width,height);
  if (rgbRuns) {
    let offset=0;
    for (const [length,color] of rgbRuns) {
      const [r,g,b]=[color>>16,(color>>8)&255,color&255];
      for (let pixel=0; pixel<length; pixel++) {
        image.data[offset++]=r;
        image.data[offset++]=g;
        image.data[offset++]=b;
        image.data[offset++]=255;
      }
    }
    ctx.putImageData(image,0,0);
    return;
  }
  for (let pixel=0; pixel<width*height; pixel++) {
    const rgb = pixel*4;
    if (rgb565le) {
      const offset = pixel*4;
      const low = parseInt(rgb565le.slice(offset, offset+2),16);
      const high = parseInt(rgb565le.slice(offset+2, offset+4),16);
      const color = (high << 8) | low;
      image.data[rgb] = (color >> 11) * 255 / 31;
      image.data[rgb+1] = ((color >> 5) & 63) * 255 / 63;
      image.data[rgb+2] = (color & 31) * 255 / 31;
    } else {
      const level = frame[pixel>>3] & (1 << (pixel&7)) ? 255 : 0;
      image.data[rgb] = image.data[rgb+1] = image.data[rgb+2] = level;
    }
    image.data[rgb+3] = 255;
  }
  ctx.putImageData(image,0,0);
}
