// Detailed MIT Manipal campus landmarks overlaid on the georeferenced OSM campus:
// - FC2 (The Indian Kitchen) upgrade, FC1 accents, Adithya Mess, Apoorva Mess, Annapoorna, Sindhi Mess
// - Om Xerox & adjacent AB3 shop strip
// - Student's Sports Park (football turf, basketball court, volleyball court, bleachers, pavilion, floodlights)
// - MIT Buggy Stop shelters & distance-culled landmark signs for all Blocks 1–22 & AB1–AB5
import * as T from 'three';
import {campusHeight, campusRotation} from './campus-surface.mjs';
import {palms,campusToWorld, CAMPUS_LANDMARKS, SPORTS_PARK_BOUNDS} from './campus-data.mjs';
import {BUGGY_STOP_WORLD, BUGGY_WORLD_POINTS} from './buggy.mjs';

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

function makeBadgeSprite(short, cat) {
  const palette = {
    hub: ['#a64833', '#fff4d6'],
    academic: ['#1b4d6e', '#ffe49e'],
    hostel: ['#243440', '#f6efe2'],
    mess: ['#b85e1e', '#fff3cc'],
    sports: ['#246e48', '#d9ffe6'],
    shop: ['#1b6b68', '#fff4cc']
  };
  const [bg, fg] = palette[cat] || palette.hostel;
  const c = document.createElement('canvas');
  c.width = 256; c.height = 68;
  const ctx = c.getContext('2d');
  ctx.fillStyle = bg;
  ctx.strokeStyle = 'rgba(255,250,240,0.85)';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.roundRect(6, 6, 244, 56, 28);
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = fg;
  ctx.font = '800 28px system-ui,sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(short, 128, 35);
  const tex = new T.CanvasTexture(c);
  tex.generateMipmaps = false;
  tex.minFilter = T.LinearFilter;
  tex.colorSpace = T.SRGBColorSpace;
  const s = new T.Sprite(new T.SpriteMaterial({ map: tex, transparent: true, depthTest: true }));
  const scale = cat === 'hub' || cat === 'academic' || cat === 'sports' ? 8 : cat === 'mess' || cat === 'shop' ? 6 : 5.5;
  s.scale.set(scale, scale * (68 / 256), 1);
  return s;
}

function makeSportsTexture() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 768;
  const ctx = c.getContext('2d');
  // Outer apron
  ctx.fillStyle = '#53685a';
  ctx.fillRect(0, 0, 512, 768);
  // 1. Top half: Striped FIFA mini-turf Football Pitch
  for (let i = 0; i < 8; i++) {
    ctx.fillStyle = i % 2 ? '#2f7d47' : '#388d52';
    ctx.fillRect(36, 28 + i * 44, 440, 44);
  }
  ctx.strokeStyle = '#f8f5ec'; ctx.lineWidth = 4;
  ctx.strokeRect(36, 28, 440, 352);
  ctx.beginPath(); ctx.moveTo(36, 204); ctx.lineTo(476, 204); ctx.stroke();
  ctx.beginPath(); ctx.arc(256, 204, 46, 0, Math.PI * 2); ctx.stroke();
  ctx.strokeRect(146, 28, 220, 62);
  ctx.strokeRect(146, 318, 220, 62);

  // 2. Bottom-left: Acrylic Basketball Court
  ctx.fillStyle = '#24587e';
  ctx.fillRect(36, 412, 212, 326);
  ctx.fillStyle = '#b45338';
  ctx.fillRect(52, 428, 180, 294);
  ctx.strokeStyle = '#f8f5ec'; ctx.lineWidth = 3;
  ctx.strokeRect(52, 428, 180, 294);
  ctx.beginPath(); ctx.moveTo(52, 575); ctx.lineTo(232, 575); ctx.stroke();
  ctx.beginPath(); ctx.arc(142, 575, 24, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = '#24587e';
  ctx.fillRect(108, 428, 68, 52); ctx.strokeRect(108, 428, 68, 52);
  ctx.fillRect(108, 670, 68, 52); ctx.strokeRect(108, 670, 68, 52);

  // 3. Bottom-right: Volleyball Court
  ctx.fillStyle = '#c8a66e';
  ctx.fillRect(272, 434, 204, 282);
  ctx.strokeStyle = '#f8f5ec'; ctx.lineWidth = 3;
  ctx.strokeRect(290, 456, 168, 238);
  ctx.beginPath(); ctx.moveTo(290, 575); ctx.lineTo(458, 575); ctx.stroke();

  const tex = new T.CanvasTexture(c);
  tex.colorSpace = T.SRGBColorSpace;
  tex.anisotropy = 4;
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
  const cameraSolids = [];
  const badges = [];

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

  const mat = (color, roughness = 0.82, extra = {}) =>
    new T.MeshStandardMaterial({ color, roughness, ...extra });

  const box = (parent, w, h, d, x, y, z, material, solid = false) => {
    const m = new T.Mesh(new T.BoxGeometry(w, h, d), material);
    m.position.set(x, y, z);
    parent.add(m);
    if (solid) cameraSolids.push(m);
    return m;
  };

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
  frontage('FOOD COURT 2',361.7,-188.3,-15.65,10,101,'#1c3f56',0);

  // === 3. STUDENT'S SPORTS PARK (West of Block 2 & 3: x=-103, y=165) ===
  {
    const baseH = gndY(SPORTS_PARK_BOUNDS.x, SPORTS_PARK_BOUNDS.y)-.215;
    const g = placeGroup(SPORTS_PARK_BOUNDS.x, SPORTS_PARK_BOUNDS.y, baseH);
    const pad = box(g, 60, 2.8, 82, 0, -1.18, 0, mat(0x52645a, 0.92));
    pad.receiveShadow = true;
    const courtPlane = new T.Mesh(
      new T.PlaneGeometry(58, 80),
      new T.MeshStandardMaterial({ map: makeSportsTexture(), roughness: 0.88 })
    );
    courtPlane.rotation.x = -Math.PI / 2;
    courtPlane.position.y = 0.24;
    courtPlane.receiveShadow = true;
    g.add(courtPlane);

    // Football goalposts (north & south ends of top half pitch, z = -34..-4 in local coords where -Z is north!)
    const white = mat(0xf7f5f0, 0.5);
    const netMat = mat(0xe8eef0, 0.9, { transparent: true, opacity: 0.35, side: T.DoubleSide });
    for (const gz of [-35.5, -1.5]) {
      box(g, 0.18, 2.6, 0.18, -4.2, 1.54, gz, white);
      box(g, 0.18, 2.6, 0.18, 4.2, 1.54, gz, white);
      box(g, 8.6, 0.18, 0.18, 0, 2.8, gz, white);
      const net = new T.Mesh(new T.BoxGeometry(8.4, 2.5, 1.6), netMat);
      net.position.set(0, 1.5, gz + (gz < -15 ? -0.8 : 0.8));
      g.add(net);
    }

    // Basketball hoops (bottom-left court, x around -13.5, z = +5..+35)
    for (const [hz, dir] of [[6.2, 1], [34.2, -1]]) {
      box(g, 0.22, 3.6, 0.22, -13.2, 2.04, hz, mat(0x3a4248));
      box(g, 1.9, 1.2, 0.08, -13.2, 3.55, hz + dir * 0.75, mat(0xeaf5fa, 0.2, { transparent: true, opacity: 0.82 }));
      box(g, 0.65, 0.08, 0.65, -13.2, 3.12, hz + dir * 1.15, mat(0xe85a24));
    }

    // Volleyball net (bottom-right court, x around +14.5, z = +20)
    box(g, 0.14, 2.8, 0.14, 4.8, 1.64, 20.0, mat(0x2d3a42));
    box(g, 0.14, 2.8, 0.14, 24.2, 1.64, 20.0, mat(0x2d3a42));
    const vnet = new T.Mesh(new T.PlaneGeometry(19.4, 1.1), mat(0xffffff, 0.9, { transparent: true, opacity: 0.6, side: T.DoubleSide }));
    vnet.position.set(14.5, 2.35, 20.0);
    g.add(vnet);

    // 4 Stadium Floodlight Masts
    const bulbMat = new T.MeshBasicMaterial({ color: 0xfff8dc });
    for (const [fx, fz] of [[-28, -38], [28, -38], [-28, 38], [28, 38]]) {
      box(g, 0.45, 13.5, 0.45, fx, 6.95, fz, mat(0x475056));
      box(g, 2.6, 1.1, 0.5, fx, 13.9, fz, mat(0x2a3136));
      box(g, 2.2, 0.65, 0.15, fx, 13.9, fz + (fz < 0 ? 0.3 : -0.3), bulbMat);
    }

    // Spectator Bleachers (west edge, x=-135 campus => local x=-32)
    for (let step = 0; step < 3; step++) {
      box(g, 1.8, 0.8 + step * 0.8, 36, -33.8 + step * 1.8, 0.4 + step * 0.4, 0, mat(step % 2 ? 0xc8c0b4 : 0xa34834, 0.85), true);
    }

    // Shaded Pavilion & Entrance Arch (north edge, y=212 campus => local z=-47)
    box(g, 18, 0.6, 7.5, -2, 0.3, -47, mat(0x6e6a63), true);
    box(g, 18.8, 0.4, 8.2, -2, 4.1, -47, mat(0x236459));
    for (const px of [-9.5, -2, 5.5]) box(g, 0.35, 3.8, 0.35, px, 2.1, -44, mat(0x2d3a42));
    const spSign = new T.Mesh(
      new T.PlaneGeometry(11.5, 1.5),
      new T.MeshBasicMaterial({ map: makeBoardTex("STUDENT'S SPORTS PARK", 'MIT Manipal · Turf · Hoops · Volley', '#133a28', '#e9fff0', '#5fe094') })
    );
    spSign.position.set(-2, 4.95, -42.8);
    g.add(spSign);
  }

  // === 7. MIT BUGGY STOP SHELTERS ===
  const shelterRoofMat = mat(0x1f6e6a, 0.45);
  const shelterPostMat = mat(0x28363e, 0.6);
  const beaconMat = new T.MeshBasicMaterial({ color: 0xffc645 });
  for (const st of BUGGY_STOP_WORLD) {
    const g = new T.Group();
    g.position.set(st.wx, st.wy, st.wz);
    // Offset shelter slightly off road center so buggy glides cleanly past
    g.rotation.y=st.yaw;
    g.position.x += Math.cos(st.yaw)*5.5;
    g.position.z -= Math.sin(st.yaw)*5.5;
    const baseY = campusHeight(g.position.x, g.position.z);
    if (baseY !== null) g.position.y = baseY;
    root.add(g);

    box(g, 2.2, 0.16, 4.8, 0, 2.75, 0, shelterRoofMat);
    box(g, 0.16, 2.75, 0.16, -0.8, 1.37, -2.0, shelterPostMat);
    box(g, 0.16, 2.75, 0.16, -0.8, 1.37, 2.0, shelterPostMat);
    box(g, 0.08, 1.9, 4.0, -0.85, 1.4, 0, mat(0x9ec8cf, 0.25, { transparent: true, opacity: 0.42 }));
    box(g, 0.6, 0.12, 3.2, -0.35, 0.55, 0, mat(0x8e5d38));
    // Glowing beacon pillar visible from afar
    box(g, 0.22, 4.2, 0.22, 0.9, 2.1, -2.1, shelterPostMat);
    box(g, 0.45, 0.45, 0.45, 0.9, 4.35, -2.1, beaconMat);
    const board = new T.Mesh(
      new T.PlaneGeometry(3.4, 0.95),
      new T.MeshBasicMaterial({ map: makeBoardTex(`BUGGY: ${st.name.toUpperCase()}`, st.sub, '#0d2b2e', '#fff9ec', '#f4b844'), side: T.DoubleSide })
    );
    board.position.set(0.0, 3.35, 0);
    board.rotation.y = Math.PI / 2;
    g.add(board);
  }

  // Subtle glowing transit route chevron markers along the road loop (1 instanced draw call).
  const dotGeo = new T.CircleGeometry(0.42, 8);
  dotGeo.rotateX(-Math.PI / 2);
  const dotMat = new T.MeshBasicMaterial({ color: 0x38d1c2, transparent: true, opacity: 0.48, depthWrite: false });
  const markers=BUGGY_WORLD_POINTS.filter((_,i)=>i%13===6);
  const dots = new T.InstancedMesh(dotGeo, dotMat, markers.length);
  const dm = new T.Matrix4();
  markers.forEach((p, i) => {
    dm.makeTranslation(p.x, p.y + 0.14, p.z);
    dots.setMatrixAt(i, dm);
  });
  root.add(dots);

  // === 8. DISTANCE-CULLED CAMPUS SIGN BADGES (all requested blocks, ABs, messes, sports park, Om Xerox) ===
  for (const lm of CAMPUS_LANDMARKS) {
    if (lm.id === 'sp-canteen') continue;
    const w = campusToWorld(lm.x, lm.y);
    const base = Math.hypot(w.x, w.z) <= 32 ? 0.6 : (campusHeight(w.x, w.z, true) ?? 0);
    const lift = lm.cat === 'academic' ? 25 : lm.id.match(/^b(14|15|16|17)$/) ? 41 : lm.cat === 'hostel' ? 20 : lm.cat === 'sports' ? 12 : 12.5;
    const sprite = makeBadgeSprite(lm.short, lm.cat);
    sprite.position.set(w.x, base + lift, w.z);
    root.add(sprite);
    badges.push({ sprite, x: w.x, z: w.z, cat: lm.cat });
  }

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
    const maxDistSq = (low ? 105 : 165) ** 2;
    for (const g of staticGroups) {
      g.visible=(g.position.x-px)**2+(g.position.z-pz)**2<(low?125:185)**2;
    }
    for (const b of badges) {
      const dx = b.x - px, dz = b.z - pz;
      const dSq = dx * dx + dz * dz;
      const show = b.cat === 'hub' || b.cat === 'sports' || b.cat === 'academic'
        ? dSq < (low ? 140 : 210) ** 2 && dSq > 26 ** 2
        : dSq < maxDistSq && dSq > 18 ** 2;
      b.sprite.visible = show;
      if(show)b.sprite.material.opacity=Math.min(1,(Math.sqrt(dSq)-18)/20);
    }
    if (waypointGroup.visible) {
      const pulse = 1 + 0.14 * Math.sin(time * 0.005);
      wpRing.scale.set(pulse, pulse, 1);
    }
  }

  return { cameraSolids, update, setWaypoint };
}
