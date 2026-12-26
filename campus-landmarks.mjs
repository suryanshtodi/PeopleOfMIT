// Detailed MIT Manipal campus landmarks overlaid on the georeferenced OSM campus:
// - FC2 (The Indian Kitchen) upgrade, FC1 accents, Adithya Mess, Apoorva Mess, Annapoorna, Sindhi Mess
// - Om Xerox & adjacent AB3 shop strip
// - Student's Sports Park (football turf, basketball court, volleyball court, bleachers, pavilion, floodlights)
// - 4 MIT Buggy Stop shelters & distance-culled landmark signs for all Blocks 1–22 & AB1–AB5
import * as T from 'three';
import {campusHeight, campusRotation} from './campus-surface.mjs';
import {campusToWorld, CAMPUS_LANDMARKS, SPORTS_PARK_BOUNDS} from './campus-data.mjs';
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
  const scale = cat === 'hub' || cat === 'academic' || cat === 'sports' ? 11.5 : cat === 'mess' || cat === 'shop' ? 9.5 : 8.0;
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

  const cameraSolids = [];
  const badges = [];

  const gndY = (east, north) => {
    const w = campusToWorld(east, north);
    return Math.hypot(w.x, w.z) <= 32 ? 0 : (campusHeight(w.x, w.z) ?? 0);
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

  // === 1. APOORVA MESS (Right east of Block 13: x=113, y=162) ===
  {
    const g = placeGroup(113, 162);
    const wall = mat(0xf3ead8, 0.88);
    const trim = mat(0x9b4531, 0.78);
    const roof = mat(0x7c3e2f, 0.85);
    const glass = mat(0x284554, 0.25, { metalness: 0.2 });
    const glow = new T.MeshBasicMaterial({ color: 0xffdf99 });

    // Foundation plinth (buried deep so hillside slopes never expose air)
    box(g, 22.4, 3.6, 17.4, 0, -1.5, 0, mat(0x88796b, 0.9));
    // Main two-bay dining hall
    box(g, 21, 5.2, 16, 0, 2.9, 0, wall, true);
    // Terracotta pitched overhang cornice
    box(g, 22.6, 0.45, 17.6, 0, 5.55, 0, roof);
    box(g, 19.6, 0.65, 14.6, 0, 6.0, 0, mat(0xb56244, 0.82));
    // Front veranda awning facing west toward Block 13
    box(g, 3.2, 0.22, 15.2, -11.4, 3.25, 0, trim);
    for (const tz of [-6.8, -2.2, 2.2, 6.8]) {
      box(g, 0.22, 3.2, 0.22, -12.6, 1.65, tz, mat(0x463a33));
    }
    // Glazed serving & seating facade + glowing match-night TV screen
    box(g, 0.14, 2.2, 11.4, -10.52, 1.9, 0, glass);
    box(g, 0.18, 1.3, 2.3, -10.58, 2.2, -4.4, mat(0x1f628e, 0.3, { emissive: 0x103854, emissiveIntensity: 0.8 }));
    // Serving counter ledge + warm ceiling lights
    box(g, 1.1, 0.95, 6.0, -10.9, 0.78, 2.6, mat(0x5b3b29));
    box(g, 1.25, 0.08, 6.1, -10.9, 1.28, 2.6, mat(0xf4ead8));
    for (const lz of [-5, -1.5, 2, 5.5]) {
      box(g, 0.25, 0.12, 0.25, -11.6, 3.08, lz, glow);
    }
    // Signboard
    const sign = new T.Mesh(
      new T.PlaneGeometry(10.5, 1.65),
      new T.MeshBasicMaterial({ map: makeBoardTex('APOORVA MESS', 'Rolls · Shakes · Block 13 Hangout', '#5a1e18', '#fff5dc', '#f5b942') })
    );
    sign.position.set(-13.06, 4.35, 0);
    sign.rotation.y = -Math.PI / 2;
    g.add(sign);
    // Outdoor tables out front
    for (const tz of [-4.5, -1.0, 2.5, 6.0]) {
      box(g, 1.6, 0.08, 1.0, -14.2, 0.82, tz, mat(0x9a643b));
      box(g, 0.12, 0.75, 0.12, -14.2, 0.42, tz, mat(0x3a3e40));
    }
  }

  // === 2. OM XEROX & ADJACENT SHOPS (West of AB3 / AB4: x=-101, y=451) ===
  {
    const g = placeGroup(-101, 451);
    const shops = [
      { z: -12, title: 'OM XEROX', sub: 'Notes · PYQs · Binding · Akka', bg: '#133a7a', accent: '#ffcb36', awning: 0x1e56a0 },
      { z: -4,  title: 'STATIONERY & ART', sub: 'Records · Drafters · Print', bg: '#1e4a35', accent: '#d8f3c6', awning: 0x2c6e49 },
      { z: 4,   title: 'JUICE & MAGGI', sub: 'Fresh Lime · Masala Maggi', bg: '#692d14', accent: '#ffbe4f', awning: 0xd96c2b },
      { z: 12,  title: 'AMUL PARLOUR', sub: 'Milkshakes · Ice Cream', bg: '#1d4d88', accent: '#e63946', awning: 0xd62828 }
    ];
    // Plinth & main shell (facing east +X toward AB3/AB4)
    box(g, 11.2, 3.8, 33.4, 0, -1.65, 0, mat(0x7c746b, 0.9));
    box(g, 9.5, 4.3, 32.0, 0, 2.4, 0, mat(0xf3ead8, 0.85), true);
    box(g, 10.6, 0.35, 33.0, 0, 4.65, 0, mat(0x8e867c, 0.85));
    // Continuous covered veranda roof + pillars
    box(g, 3.2, 0.18, 32.0, 6.2, 3.0, 0, mat(0x4f4742, 0.85));
    for (const pz of [-15.2, -8, 0, 8, 15.2]) {
      box(g, 0.22, 2.95, 0.22, 7.55, 1.5, pz, mat(0x3a3d40));
    }
    for (const s of shops) {
      // Coloured storefront awning
      const aw = box(g, 2.4, 0.14, 7.4, 6.0, 2.86, s.z, mat(s.awning, 0.72));
      aw.rotation.z = -0.18;
      // Glazed shutter front + interior counter glow
      box(g, 0.14, 2.35, 6.2, 4.78, 1.45, s.z, mat(0x203542, 0.28, { metalness: 0.25 }));
      box(g, 0.75, 0.92, 5.2, 5.15, 0.74, s.z, mat(0xe6dcc8, 0.75));
      if (s.title === 'OM XEROX') {
        // Twin white photocopiers & tall stacks of exam notes visible inside
        box(g, 0.65, 0.85, 0.95, 5.05, 1.55, s.z - 1.5, mat(0xf2f4f5));
        box(g, 0.65, 0.85, 0.95, 5.05, 1.55, s.z + 0.2, mat(0xe8ebed));
        box(g, 0.55, 0.7, 0.7, 5.05, 1.48, s.z + 1.8, mat(0xfff5c2));
      }
      // Fascia signboard facing AB3
      const board = new T.Mesh(
        new T.PlaneGeometry(7.2, 1.05),
        new T.MeshBasicMaterial({ map: makeBoardTex(s.title, s.sub, s.bg, '#fffaf0', s.accent) })
      );
      board.position.set(7.65, 3.65, s.z);
      board.rotation.y = Math.PI / 2;
      g.add(board);
      // Warm porch bulb
      box(g, 0.22, 0.1, 0.22, 6.2, 2.82, s.z, new T.MeshBasicMaterial({ color: 0xffeba8 }));
    }
  }

  // === 3. STUDENT'S SPORTS PARK (West of Block 2 & 3: x=-103, y=165) ===
  {
    const baseH = gndY(SPORTS_PARK_BOUNDS.x, SPORTS_PARK_BOUNDS.y);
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

  // === 4. FOOD COURT 2 (The Indian Kitchen) REAL-LIFE UPGRADE ===
  {
    const g = placeGroup(338.8, -194.0, -22.5);
    const glassMat = mat(0x1f3d52, 0.22, { metalness: 0.35 });
    const canopyMat = mat(0xf4ead8, 0.72);
    const accentMat = mat(0xd98a2b, 0.7);
    // Broad cantilevered canopy & glass curtain frontage facing the buggy road
    box(g, 42.0, 0.65, 5.5, 0, 4.5, -29.0, canopyMat);
    box(g, 38.0, 4.6, 0.25, 0, 6.8, -26.8, glassMat);
    box(g, 42.0, 0.45, 0.55, 0, 9.2, -27.2, accentMat);
    // East frontage canopy facing Block 17 buggy stop
    box(g, 4.8, 0.55, 38.0, 26.2, 4.6, -2.0, canopyMat);
    const fc2Sign = new T.Mesh(
      new T.PlaneGeometry(16.0, 2.2),
      new T.MeshBasicMaterial({ map: makeBoardTex('FOOD COURT 2 (FC2)', 'The Indian Kitchen · Hostel Mess', '#102432', '#fff7e8', '#f5b942') })
    );
    fc2Sign.position.set(28.7, 6.2, -2.0);
    fc2Sign.rotation.y = Math.PI / 2;
    g.add(fc2Sign);
    const fc2SignN = fc2Sign.clone();
    fc2SignN.position.set(0, 6.2, -31.8);
    fc2SignN.rotation.y = Math.PI;
    g.add(fc2SignN);
    // Outdoor patio awning lamps
    const lampMat = new T.MeshBasicMaterial({ color: 0xffdf8c });
    for (const lz of [-15, -6, 3, 12]) box(g, 0.45, 0.2, 0.45, 27.6, 4.25, lz, lampMat);
  }

  // === 5. ADITHYA MESS (Blocks 5 & 6: x=58.1, y=-80.9) ===
  {
    const g = placeGroup(58.1, -80.9);
    // Striped terracotta & teal overhang facing the Block 6 road (+X)
    box(g, 3.6, 0.18, 12.6, 12.0, 3.15, 0, mat(0x287670, 0.78));
    box(g, 3.6, 0.14, 12.6, 12.0, 3.30, 0, mat(0xe39432, 0.75));
    const sign = new T.Mesh(
      new T.PlaneGeometry(8.8, 1.35),
      new T.MeshBasicMaterial({ map: makeBoardTex('ADITHYA MESS', 'Blocks 5 & 6 Dining Hall', '#173836', '#fff8e8', '#f4b844') })
    );
    sign.position.set(13.9, 4.05, 0);
    sign.rotation.y = Math.PI / 2;
    g.add(sign);
  }

  // === 6. FC1, ANNAPOORNA & SINDHI MESS SIGNAGE ===
  {
    const fc1 = placeGroup(79.7, 25.4);
    const s1 = new T.Mesh(
      new T.PlaneGeometry(14.5, 2.0),
      new T.MeshBasicMaterial({ map: makeBoardTex('FOOD COURT 1 (FC1)', 'AC Dining Hall · Shops', '#142a3b', '#fff8ea', '#f5b942') })
    );
    s1.position.set(-28.0, 11.2, 0);
    s1.rotation.y = -Math.PI / 2;
    fc1.add(s1);

    const anna = placeGroup(209.6, -425.5);
    const s2 = new T.Mesh(
      new T.PlaneGeometry(9.0, 1.4),
      new T.MeshBasicMaterial({ map: makeBoardTex('ANNAPOORNA MESS', '9th & 10th Block Dining', '#3c2519', '#fff6e2', '#f4b844') })
    );
    s2.position.set(0, 9.0, -14.5);
    s2.rotation.y = Math.PI;
    anna.add(s2);

    const sindhi = placeGroup(140.1, -19.7);
    const s3 = new T.Mesh(
      new T.PlaneGeometry(6.8, 1.15),
      new T.MeshBasicMaterial({ map: makeBoardTex('SINDHI MESS', 'Near Block 5 & FC1', '#2c3024', '#fff7e8', '#f5b942') })
    );
    s3.position.set(-6.0, 4.6, 0);
    s3.rotation.y = -Math.PI / 2;
    sindhi.add(s3);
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
    const base = Math.hypot(w.x, w.z) <= 32 ? 0.6 : (campusHeight(w.x, w.z) ?? 0);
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
    const y = Math.hypot(w.x, w.z) <= 32 ? 0.6 : (campusHeight(w.x, w.z) ?? 0);
    waypointGroup.position.set(w.x, y, w.z);
    waypointGroup.visible = true;
  }

  function update(px, pz, time, low) {
    const maxDistSq = (low ? 190 : 320) ** 2;
    for (const b of badges) {
      const dx = b.x - px, dz = b.z - pz;
      const dSq = dx * dx + dz * dz;
      const show = b.cat === 'hub' || b.cat === 'sports' || b.cat === 'academic'
        ? dSq < (low ? 360 : 620) ** 2 && dSq > 26 ** 2
        : dSq < maxDistSq && dSq > 18 ** 2;
      b.sprite.visible = show;
    }
    if (waypointGroup.visible) {
      const pulse = 1 + 0.14 * Math.sin(time * 0.005);
      wpRing.scale.set(pulse, pulse, 1);
    }
  }

  return { cameraSolids, update, setWaypoint };
}
