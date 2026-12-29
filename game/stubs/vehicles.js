// Stand-in vehicles: a box per buggy, a small box under everybody who cycles.
import * as T from 'three';
import {BUGGY_COUNT, sampleBuggy} from '../../shared/buggy.mjs';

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
  return {update() {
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
