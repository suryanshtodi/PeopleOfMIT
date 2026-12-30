// Stand-in vehicles: a box per buggy, a small box under everybody who cycles.
import * as T from 'three';
import {BUGGY_COUNT, passenger, sampleBuggy} from '../../shared/buggy.mjs';

export async function create(ctx) {
  const paint = new T.MeshStandardMaterial({color: 0xe9e6da, roughness: .5}), frame = new T.BoxGeometry(1.4, .5, 3.6).translate(0, .5, 0), roof = new T.BoxGeometry(1.4, .08, 3.2).translate(0, 2, 0);
  const buggies = Array.from({length: BUGGY_COUNT}, () => {
    const g = new T.Group();
    g.add(new T.Mesh(frame, paint), new T.Mesh(roof, paint));
    g.rotation.order = 'YXZ';
    ctx.scene.add(g);
    return g;
  });
  const bar = new T.BoxGeometry(.08, .7, 1.6).translate(0, .45, 0), cycles = new Map();
  // One vehicle for a mission: {group, set({speed, steer, brake, lights, riders}), seat(i, out), remove()}.
  function create(kind) {
    const group = new T.Group(), skin = new T.MeshStandardMaterial({color: 0xf0eee6, roughness: .45}), wheel = new T.CylinderGeometry(.27, .27, .16, 14).rotateZ(Math.PI / 2), dark = new T.MeshStandardMaterial({color: 0x222222, roughness: .9}), state = {speed: 0, steer: 0};
    group.rotation.order = 'YXZ';
    if (kind === 'cycle') group.add(new T.Mesh(bar, skin)); else {
      group.add(new T.Mesh(frame, skin), new T.Mesh(roof, dark));
      for (const x of [-.6, .6]) for (const z of [-1.2, 1.2]) { const w = new T.Mesh(wheel, dark); w.position.set(x, .27, z); w.userData.front = z > 0; group.add(w); }
    }
    group.traverse(m => { m.castShadow = true; });
    ctx.scene.add(group);
    return {group, set(values) { Object.assign(state, values); for (const w of group.children) if (w.userData.front) w.rotation.y = -state.steer; },
      seat(i, out = {}) { const s = passenger({x: group.position.x, y: group.position.y, z: group.position.z, yaw: group.rotation.y, pitch: -group.rotation.x}, i); return Object.assign(out, s); },
      remove() { group.removeFromParent(); skin.dispose(); dark.dispose(); wheel.dispose(); }};
  }
  return {create, update() {
    buggies.forEach((g, i) => {
      const b = sampleBuggy(i, ctx.clock.now() / 1000);
      g.position.set(b.x, b.y, b.z);
      g.rotation.set(-b.pitch, b.yaw, 0);
    });
    for (const p of ctx.net.players.values()) {
      let c = cycles.get(p.id);
      if (p.mode === 'cycle' && !c) { c = new T.Mesh(bar, paint); cycles.set(p.id, c); ctx.scene.add(c); }
      if (c) { c.visible = p.mode === 'cycle'; c.position.copy(p.pos); c.rotation.y = p.yaw; }
    }
    for (const [id, c] of cycles) if (!ctx.net.players.has(id)) { c.removeFromParent(); cycles.delete(id); }
  }};
}
