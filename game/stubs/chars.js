// Stand-in characters: a capsule per player with a nose that shows the heading.
import * as T from 'three';
const SHIRTS = {charcoal: 0x3a3f46, lilac: 0xa99bd0, terracotta: 0xc0694a, sage: 0x7d9a78, navy: 0x2f4468, mustard: 0xd0a030};

export async function create(ctx) {
  const bodies = new Map(), shape = new T.CapsuleGeometry(.27, 1.1, 6, 14).translate(0, .85, 0), nose = new T.BoxGeometry(.12, .08, .16).translate(0, 1.45, .28);
  function body(p) {
    const group = new T.Group(), skin = new T.MeshStandardMaterial({color: SHIRTS[p.info.shirt] ?? 0x3f8f8a, roughness: .8});
    group.add(new T.Mesh(shape, skin), new T.Mesh(nose, skin));
    group.children.forEach(m => { m.castShadow = true; });
    ctx.scene.add(group);
    bodies.set(p.id, group);
    return group;
  }
  function drop(id) {
    const group = bodies.get(id);
    if (!group) return;
    group.removeFromParent();
    group.children[0].material.dispose();
    bodies.delete(id);
  }
  ctx.bus.on('player:leave', ({player}) => drop(player.id));
  return {update() {
    for (const id of bodies.keys()) if (!ctx.net.players.has(id)) drop(id);
    for (const p of ctx.net.players.values()) {
      const g = bodies.get(p.id) ?? body(p), low = p.mode === 'sit' || p.mode === 'ride';
      g.position.copy(p.pos);
      if (low) g.position.y -= .45;
      g.scale.y = low ? .82 : 1;
      g.rotation.y = p.yaw;
      g.visible = !p.self || ctx.cam.showsSelf;
    }
  }};
}
