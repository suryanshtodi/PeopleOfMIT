import * as T from 'three';
import {campusHeight, campusRotation} from './campus-surface.mjs';
import {palms,campusToWorld} from './campus-data.mjs';


function makeBoardTex(title, sub = '', bg = '#122636', fg = '#fff7e8', accent = '#f4b844', w = 512, h = 128) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const ctx = c.getContext('2d');
  ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = accent; ctx.lineWidth = 8; ctx.strokeRect(4, 4, w - 8, h - 8);
  ctx.textAlign = 'center';
  if (sub) {
    ctx.fillStyle = accent; ctx.font = '800 34px system-ui,sans-serif';
    ctx.fillText(title, w / 2, h * 0.44);
    ctx.fillStyle = fg; ctx.font = '600 22px system-ui,sans-serif';
    ctx.fillText(sub, w / 2, h * 0.78);
  } else {
    ctx.fillStyle = fg; ctx.font = '800 40px system-ui,sans-serif';
    ctx.fillText(title, w / 2, h * 0.62);
  }
  const tex = new T.CanvasTexture(c);
  tex.generateMipmaps = false;
  tex.minFilter = T.LinearFilter;
  tex.colorSpace = T.SRGBColorSpace;
  return tex;
}

export function buildCampusLandmarks(scene) {
  const root = new T.Group();
  root.name = 'Campus landmarks';
  scene.add(root);

  // One instanced draw for the avenues. Bend each folded frond from the crown.
  const vertices=[],tints=[];
  function face(a,b,c,color){
    vertices.push(...a,...b,...c);
    const tint=new T.Color(color);
    for(let i=0;i<3;i++)tints.push(tint.r,tint.g,tint.b);
  }
  for(let j=0;j<10;j++){
    const a=j*Math.PI/5, u=Math.cos(a),v=Math.sin(a);
    const tip=(r,h,d=0)=>[r*u-d*v,h,r*v+d*u];
    const next=(r,h)=>[r*Math.cos(a+Math.PI/5),h,r*Math.sin(a+Math.PI/5)];
    face(tip(.21,-.3),next(.21,-.3),tip(.11,8.4),0x806754);
    face(tip(.11,8.4),next(.21,-.3),next(.11,8.4),0x967960);
    const lift=j%2?1.45:.28;
    const top=tip(1.5,8.35+lift), end=tip(3.45,6.65+lift);
    for(const side of [-1,1]){
      const edge=tip(1.6,8+lift,.5*side);
      face([0,8.15,0],edge,top,j%2?0x68934a:0x326642);
      face(top,edge,end,side===1?0x4d8039:0x3d743d);
    }
  }
  const tree=new T.BufferGeometry();
  tree.setAttribute('position',new T.Float32BufferAttribute(vertices,3));
  tree.setAttribute('color',new T.Float32BufferAttribute(tints,3));
  tree.computeVertexNormals();
  const grove=new T.InstancedMesh(tree,new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide}),palms.length);
  const matrix=new T.Matrix4();
  let groveX=Infinity,groveZ=Infinity;
  root.add(grove);
  function updateTrees(px,pz,low){
    if((groveX-px)**2+(groveZ-pz)**2<144)return;
    groveX=px;groveZ=pz;
    let i=0;
    palms.forEach(({x,y,base},j)=>{
      const w=campusToWorld(x,y);
      if((px-w.x)**2+(pz-w.z)**2>(low?130:215)**2)return;
      matrix.makeRotationY(j*2.4).scale(new T.Vector3(1,.84+.28*(j%7)/6,1));
      grove.setMatrixAt(i++,matrix.setPosition(w.x,base,w.z));
    });
    grove.count=i;grove.instanceMatrix.needsUpdate=true;
    grove.computeBoundingSphere();
  }

  const gndY = (east, north) => {
    const w = campusToWorld(east, north);
    return Math.hypot(w.x, w.z) <= 32 ? 0 : (campusHeight(w.x, w.z, true) ?? 0);
  };

  function placeGroup(east, north, yOverride) {
    const w = campusToWorld(east, north);
    const y = yOverride !== undefined ? yOverride : gndY(east, north);
    const g = new T.Group();
    g.position.set(w.x, y, w.z);
    g.rotation.y = campusRotation;
    root.add(g);
    return g;
  }

  // Boards sit on the real fascia line of each streamed shell. Positions are
  // east/north, absolute height relative to SP, and angle of the outward normal.
  function frontage(title,x,y,z,width,deg,col,projection=.8){
    const r=deg*Math.PI/180;
    const g=placeGroup(x,y,z);
    g.rotation.y+=r;
    const board=new T.Mesh(new T.PlaneGeometry(width,Math.min(width*.132,1.42)),
      new T.MeshBasicMaterial({map:makeBoardTex(title,'',col)}));
    board.position.z=projection;
    g.add(board);
    return g;
  }
  // Use the same local axes as the modelled shop row. This keeps all
  // three boards clear of their individual angled fascia panels.
  const kioskAngle=18.8*Math.PI/180;
  for(const [i,title] of ['CLASSIC XEROX','MAGGI STALL','OM XEROX'].entries()){
    const u=(i-1)*20/3;
    frontage(title,-51+u*Math.cos(kioskAngle),484.6+u*Math.sin(kioskAngle),
      10.46,5.94,18.8,['#235779','#a75034','#25675c'][i],2.47);
  }
  frontage('CAMPUS CAFE',-11,491,9.75,6.5,18,'#6c3024',2.77);
  frontage('APOORVA MESS',129.805,-131.07,-2.35,6,12.1,'#7a3327');
  frontage('ADITHYA MESS',68.59,-78.815,2.55,6,101.8,'#224f43');
  frontage('ANANYA MESS',13,222,9.47,5.4,13,'#8f4435',6.3);
  frontage('ASHRAYA MESS',47,104,3.3,5.4,12,'#8f4435',6.3);
  frontage('SINDHI MESS',141.17,-25.97,-5.68,5.1,9.4,'#7a3327');
  frontage('ANNAPOORNA',203.15,-426.85,-.6,6,-77.9,'#6c3024');
  frontage('FOOD COURT 1',50.9,18.95,5.8,8,-77.3,'#20394a',0);
  frontage('FOOD COURT 2',361.5,-191.22,-9.43,6.5,101,'#88492c',0);

  // GPS Waypoint Beam (shown when player selects any destination on the interactive Campus Map).
  const waypointGroup = new T.Group();
  waypointGroup.visible = false;
  const beam = new T.Mesh(
    new T.CylinderGeometry(0.35, 1.35, 95, 12, 1, true),
    new T.MeshBasicMaterial({ color: 0xf4b844, transparent: true, opacity: 0.24, side: T.DoubleSide, depthWrite: false })
  );
  beam.position.y = 47.5;
  const wpRing = new T.Mesh(
    new T.RingGeometry(1.4, 2.2, 24),
    new T.MeshBasicMaterial({ color: 0xf4b844, transparent: true, opacity: 0.85, side: T.DoubleSide })
  );
  wpRing.rotation.x = -Math.PI / 2;
  wpRing.position.y = 0.22;
  waypointGroup.add(beam, wpRing);
  root.add(waypointGroup);

  function setWaypoint(lm) {
    if (!lm) { waypointGroup.visible = false; return; }
    const w = campusToWorld(lm.x, lm.y);
    const y = Math.hypot(w.x, w.z) <= 32 ? 0.6 : (campusHeight(w.x, w.z, true) ?? 0);
    waypointGroup.position.set(w.x, y, w.z);
    waypointGroup.visible = true;
  }

  const staticGroups=root.children.filter(g=>g.isGroup&&g!==waypointGroup);
  function update(px, pz, time, low) {
    updateTrees(px,pz,low);
    for (const g of staticGroups) {
      g.visible=(g.position.x-px)**2+(g.position.z-pz)**2<(low?125:185)**2;
    }
    if (waypointGroup.visible) {
      const pulse = 1 + 0.14 * Math.sin(time * 0.005);
      wpRing.scale.set(pulse, pulse, 1);
    }
  }

  return {update,setWaypoint};
}
