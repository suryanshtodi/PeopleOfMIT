// 3D MIT Manipal electric campus shuttle buggies (Block 17 <-> Block 16/FC2 <-> SP <-> AB3).
import * as T from 'three';
import {BUGGY_COUNT} from './campus-data.mjs';
import {sampleBuggy} from './buggy.mjs';

function makeRouteSign() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 96;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#0d2b2e'; ctx.fillRect(0, 0, 512, 96);
  ctx.strokeStyle = '#f4b844'; ctx.lineWidth = 6; ctx.strokeRect(4, 4, 504, 88);
  ctx.fillStyle = '#ffe59d'; ctx.font = '800 32px system-ui,sans-serif';
  ctx.textAlign = 'center'; ctx.fillText('MIT BUGGY EXPRESS', 256, 40);
  ctx.fillStyle = '#ffffff'; ctx.font = '600 22px system-ui,sans-serif';
  ctx.fillText('17  ⇄  16/FC2  ⇄  SP  ⇄  AB3', 256, 74);
  const tex = new T.CanvasTexture(c);
  tex.generateMipmaps = false; tex.minFilter = T.LinearFilter;
  tex.colorSpace = T.SRGBColorSpace;
  return new T.MeshBasicMaterial({ map: tex });
}

export function createBuggyFleet(scene,bakeRigid) {
  const fleet = [];
  const routeMat = makeRouteSign();
  const bodyMat = new T.MeshLambertMaterial({ color: 0xf6efe2 });
  const tealMat = new T.MeshLambertMaterial({ color: 0x1e7470 });
  const roofMat = new T.MeshLambertMaterial({ color: 0x226864 });
  const trimMat = new T.MeshLambertMaterial({ color: 0xf4b844 });
  const seatMat = new T.MeshLambertMaterial({ color: 0x3a2b22 });
  const tireMat = new T.MeshLambertMaterial({ color: 0x1c2024 });
  const hubMat = new T.MeshLambertMaterial({ color: 0xc8d0d4 });
  const glassMat = new T.MeshLambertMaterial({ color: 0x8cc9d6, transparent: true, opacity: 0.48 });
  const headMat = new T.MeshBasicMaterial({ color: 0xfff8cf });
  const tailMat = new T.MeshBasicMaterial({ color: 0xff4938 });
  const wheelGeo = new T.CylinderGeometry(0.42, 0.42, 0.28, 12);
  wheelGeo.rotateZ(Math.PI / 2);
  const hubGeo = new T.CylinderGeometry(0.20, 0.20, 0.30, 8);
  hubGeo.rotateZ(Math.PI / 2);

  for (let i = 0; i < BUGGY_COUNT; i++) {
    const group = new T.Group();
    group.name = `MIT Buggy ${i + 1}`;
    scene.add(group);

    // Lower chassis & coastal-teal bumper trim
    const chassis = new T.Mesh(new T.BoxGeometry(2.1, 0.46, 4.9), tealMat);
    chassis.position.set(0, 0.62, 0);
    group.add(chassis);

    const floor = new T.Mesh(new T.BoxGeometry(1.98, 0.14, 4.5), bodyMat);
    floor.position.set(0, 0.88, 0);
    group.add(floor);

    // Front hood & amber accent stripe
    const hood = new T.Mesh(new T.BoxGeometry(2.04, 0.56, 1.05), bodyMat);
    hood.position.set(0, 1.06, 1.95);
    group.add(hood);
    const stripe = new T.Mesh(new T.BoxGeometry(2.12, 0.10, 4.94), trimMat);
    stripe.position.set(0, 0.78, 0);
    group.add(stripe);

    // Slanted windshield & roof support pillars
    const windshield = new T.Mesh(new T.BoxGeometry(1.86, 0.96, 0.08), glassMat);
    windshield.position.set(0, 1.78, 1.56);
    windshield.rotation.x = -0.22;
    group.add(windshield);

    const pillarGeo = new T.BoxGeometry(0.10, 1.48, 0.10);
    for (const [px, pz] of [[-0.94, 1.42], [0.94, 1.42], [-0.94, -0.2], [0.94, -0.2], [-0.94, -2.0], [0.94, -2.0]]) {
      const p = new T.Mesh(pillarGeo, tealMat);
      p.position.set(px, 1.66, pz);
      group.add(p);
    }

    // 3 cushioned bench rows (driver front + 2 passenger rows)
    const benchGeo = new T.BoxGeometry(1.76, 0.22, 0.58);
    const backGeo = new T.BoxGeometry(1.76, 0.44, 0.14);
    for (const bz of [0.85, -0.35, -1.55]) {
      const seat = new T.Mesh(benchGeo, seatMat);
      seat.position.set(0, 1.07, bz);
      group.add(seat);
      const back = new T.Mesh(backGeo, seatMat);
      back.position.set(0, 1.35, bz - 0.29);
      group.add(back);
    }

    // Curved flat canopy roof & solar strip
    const roof = new T.Mesh(new T.BoxGeometry(2.22, 0.16, 4.18), roofMat);
    roof.position.set(0, 2.42, -0.25);
    group.add(roof);
    const solar = new T.Mesh(new T.BoxGeometry(1.85, 0.05, 3.2), new T.MeshLambertMaterial({ color: 0x162b3d }));
    solar.position.set(0, 2.52, -0.25);
    group.add(solar);

    // Front destination board & LED headlights + rear tail lights
    const sign = new T.Mesh(new T.PlaneGeometry(1.85, 0.36), routeMat);
    sign.position.set(0, 2.42, 1.85);
    group.add(sign);
    const beacon = new T.Mesh(new T.BoxGeometry(0.32, 0.18, 0.24), trimMat);
    beacon.position.set(0, 2.62, 1.35);
    beacon.userData.animated=true;
    group.add(beacon);

    for (const lx of [-0.68, 0.68]) {
      const hl = new T.Mesh(new T.BoxGeometry(0.34, 0.16, 0.08), headMat);
      hl.position.set(lx, 0.96, 2.50);
      group.add(hl);
      const tl = new T.Mesh(new T.BoxGeometry(0.34, 0.16, 0.08), tailMat);
      tl.position.set(lx, 0.92, -2.47);
      group.add(tl);
    }

    // 4 rotating wheels
    const wheels = [];
    for (const [wx, wz] of [[-1.08, 1.52], [1.08, 1.52], [-1.08, -1.52], [1.08, -1.52]]) {
      const pivot = new T.Group();
      pivot.position.set(wx, 0.42, wz);
      pivot.add(new T.Mesh(wheelGeo, tireMat), new T.Mesh(hubGeo, hubMat));
      bakeRigid(pivot,'buggy-wheel');
      group.add(pivot);
      wheels.push(pivot);
    }

    bakeRigid(group,'buggy-chassis');
    fleet.push({ index: i, group, wheels, beacon, wheelSpin: 0, state: sampleBuggy(i, Date.now() / 1000) });
  }

  function update(dt, serverTimeSec, px, pz, low) {
    for (const b of fleet) {
      const s = sampleBuggy(b.index, serverTimeSec);
      b.state = s;
      b.group.visible=(s.x-px)**2+(s.z-pz)**2<(low?135:215)**2;
      if(!b.group.visible)continue;
      b.group.position.set(s.x, s.y, s.z);
      b.group.rotation.order = 'YXZ';
      b.group.rotation.y = s.yaw;
      b.group.rotation.x = -s.pitch;
      b.wheelSpin += (s.speedMps * dt) / 0.42;
      for (const w of b.wheels) w.rotation.x = b.wheelSpin;
      b.beacon.visible = s.stopped || Math.floor(serverTimeSec * 4 + b.index) % 2 === 0;
    }
  }

  return { fleet, update };
}
