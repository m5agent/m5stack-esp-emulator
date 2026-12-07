import { BoxGeometry, CylinderGeometry, Group } from 'three';
import { materials } from '../../core/index.js';
import { printedArtwork } from '../../modeling/artwork.js';
import { header, mesh, screw, slab } from '../../modeling/parts.js';

// Visible assembly reconstructed from C157 gallery 05, 06 and 08 and the
// dimension drawing. Coordinates use the front view's +X right and +Y up.
export function addRearAssembly(host) {
  const board = new Group();
  board.name = 'Core P4X rear PCB assembly';
  board.position.z = -6.35;
  host.body.add(board);
  const black = materials.plastic(0x252726, { roughness: .85 });
  const chip = materials.plastic(0x242526, { roughness: .72 });
  const gold = materials.metal(0xc59a42, { roughness: .36 });
  const steel = materials.metal(0xb6b7b8, { roughness: .42 });
  const white = materials.plastic(0xe8e5de);
  const red = materials.plastic(0xbd2b30);
  const mounts = [-22.25, 22.25].flatMap(x => [-22, 22].map(y => [x, y]));
  const roundHole = (cx, cy, r) => ({ cx, cy, w: 2*r, h: 2*r, r });
  const holes = mounts.map(([x,y]) => roundHole(x,y,2.65));
  const pcb = slab(board, 50.8, 51, 1.2, 3.5, [0,0,0], black, holes, .06);
  pcb.name = 'Core P4X rear main PCB';

  for (const [x,y] of mounts) {
    slab(board, 4.8, 4.8, 3, 2.4, [x,y,-4.7], gold, [roundHole(0,0,1.5)], .06)
      .name = 'Recessed M3 brass insert';
  }
  for (const [x,y] of [[24.5,-17.2],[23.4,.8],[24.5,17.9],[-24.3,-6.4],[-24.3,18.1]]) {
    screw(board,[x,y,-3.5],'back',1.28).name = 'PCB retention screw';
  }

  const bus = header(board,{ position:[18.95,0,-4.28], cols:2, rows:15 });
  bus.name = 'M5-Bus 2 × 15 rear header';
  slab(board, 5.6, 38.6, 2.2, .45, [18.95,0,-2.7], black).name = 'M5-Bus base';

  const module = slab(board, 21.7, 31.4, .9, 1.15, [-.2,7,-.9], black, [], .08);
  module.name = 'Stamp-P4X module PCB';
  const cpu = slab(board, 10, 10, .85, .45, [-2,5.2,-1.75], chip, [], .06);
  cpu.name = 'ESP32-P4 package';
  slab(board, 4.5, 4.7, .7, .22, [6.5,.8,-1.6], chip).name = 'Flash package';
  slab(board, 3.8, 1.8, .75, .22, [.6,13.6,-1.65], steel).name = 'Crystal package';

  // The rear-facing castellated pads are geometry and remain with artwork off.
  for (const x of [-10.15,10.15]) {
    for (let y=-2; y<=18.4; y+=2.54) {
      slab(board, 1.35, 1.35, .16, .675, [x,y,-1.06], gold,
        [roundHole(0,0,.38)], .012).name = 'Stamp-P4X castellated pad';
    }
  }
  const pin = new BoxGeometry(.42,.65,.14);
  for (let x=-9.6; x<=9.7; x+=1) mesh(board,pin,gold,[x,-8.15,-1.04],'Stamp-P4X edge pad');
  for (const [x,y,width,height] of [
    [13.9,10,1.7,3.3],[13.6,6.75,1.8,2.4],[13.7,-6.4,1.8,2.35],
    [-14.2,16.5,2.9,2.7],[-18.35,16.1,3,3],[-17.8,11.7,2.5,2.8],
    [-13.95,5,2.4,2.4],[-15.7,-1,2.7,3],[-8,-10.6,2.8,1.4],
    [-2.3,-7,3.7,2],[.6,-7.1,2.2,2.5],[3,10.9,1.75,1.6],
    [1.4,-11.6,3.9,3.5],[5.4,-10.8,1.75,3.2],[9.2,-10.4,2.2,3.6],
  ]) {
    slab(board,width,height,.46,.16,[x,y,-.48],chip,[],.045).name = 'Rear surface-mount package';
    for (const side of [-1,1]) {
      for (let dy=-height/2+.35; dy<height/2; dy+=.7) {
        mesh(board,pin,steel,[x+side*(width/2+.1),y+dy,-.18],'Surface-mount lead');
      }
    }
  }

  // Gallery 08 shows the vertical Wi-Fi socket beside the top USB-C
  // shield and the horizontal camera socket below the ESP32-P4 package.
  const socketContact = new BoxGeometry(.26, .16, .12);
  for (const { name, x, y, length, contacts, rotation } of [
    { name: 'Stamp-P4X Wi-Fi (SDIO) socket', x: -7.1, y: 19.2, length: 6.5, contacts: 10, rotation: 0 },
    { name: 'Stamp-P4X MIPI CSI socket', x: -5.6, y: -2.7, length: 5.7, contacts: 8, rotation: Math.PI / 2 },
  ]) {
    const socket = new Group();
    socket.name = name;
    socket.position.set(x, y, -.9);
    socket.rotation.z = rotation;
    board.add(socket);
    slab(socket, 2.5, length, .24, .22, [0,0,-.24], black, [], .04).name = 'Socket floor';
    slab(socket, 2.5, length, .62, .22, [0,0,-.86], chip,
      [{w:1.7,h:length-1.05,r:.18}], .04).name = 'Recessed socket housing';
    slab(socket, .56, length-1.55, .52, .15, [0,0,-.76], black, [], .04)
      .name = 'Socket center strip';
    for (const side of [-1,1]) {
      slab(socket, 2.5, .28, .15, .1, [0,side*(length/2-.25),-.88], steel, [], .025)
        .name = 'Socket end reinforcement';
      for (let contact = 0; contact < contacts; contact++) {
        const contactY = (contact-(contacts-1)/2)*.4;
        mesh(socket,socketContact,gold,[side*.39,contactY,-.68],'Strip contact');
        mesh(socket,socketContact,steel,[side*1.34,contactY,-.08],'Surface-mount terminal');
      }
    }
  }

  for (const [x,y,width,height,depth,material,name] of [
    [8.4,-18.45,16.1,13.7,4.75,steel,'Ethernet shield'],
    [-9.6,-20.4,13.15,9.6,3.5,steel,'USB-A shield'],
    [0,21.15,8.9,7.7,2.5,steel,'Top USB-C shield'],
    [-22.4,0,5.85,9.1,2.75,steel,'Debug USB-C shield'],
  ]) slab(board,width,height,depth,.55,[x,y,-depth],material,[],.12).name = name;

  for (const [x,y,w,h,material,name] of [
    [-21,-13.6,6.5,8.9,red,'Port A rear housing'],
    [-21.3,-6.15,4.4,3.1,white,'Battery socket'],
    [-21.2,7.3,5.8,3.35,white,'USB breakout socket'],
    [23.65,-10.3,2.8,8.8,white,'Base PwrCom socket'],
    [-20.6,13.2,2.5,3.8,gold,'Rear plug contacts'],
  ]) {
    slab(board,w,h,2.5,.36,[x,y,-2.5],material,[
      {w:w-1.1,h:h-1.1,r:.22},
    ],.06).name = name;
    for (let pinY=-h/2+1; pinY<h/2-.5; pinY+=1.3) {
      mesh(board,pin,gold,[x,y+pinY,-1.6],'Recessed connector contact');
    }
  }

  mesh(board,new CylinderGeometry(3.2,3.2,3.25,40).rotateX(Math.PI/2),
    steel,[-14.5,-6.9,-1.625],'Rear electrolytic capacitor');

  for (const [target,url,size,position,name] of [
    [pcb,new URL('./artwork/rear-board.png',import.meta.url).href,[3.2,10],[13.45,.5,-6.35],'Core P4 board identification'],
    [cpu,new URL('./artwork/rear-cpu.png',import.meta.url).href,[8.4,4.6],[-2,5.2,-8.1],'ESP32-P4 package identification'],
  ]) {
    printedArtwork(host,{
      target,url,
      size,position,face:'back',artworkKind:'reference-redraw',name,
    });
  }
}
