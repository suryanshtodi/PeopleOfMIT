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
  // Local people and animals of the missions: capsules in different shirts, a low one for a dog.
  const actors = new Set(), TINTS = Object.values(SHIRTS), low = new T.CapsuleGeometry(.16, .5, 5, 10).rotateX(Math.PI / 2).translate(0, .32, 0), box = new T.BoxGeometry(.42, .16, .34), arm = new T.CapsuleGeometry(.05, .5, 4, 8).translate(.3, 1.65, 0);
  function actor({kind = 'person', x, y, z, yaw = 0, anim = 'idle'}) {
    const group = new T.Group(), skin = new T.MeshStandardMaterial({color: kind === 'person' ? TINTS[actors.size % TINTS.length] : 0xb98a56, roughness: .8}), wave = new T.Mesh(arm, skin), items = new T.Group();
    group.add(...kind === 'person' ? [new T.Mesh(shape, skin), new T.Mesh(nose, skin), wave] : [new T.Mesh(low, skin)], items);
    group.traverse(m => { m.castShadow = true; });
    ctx.scene.add(group);
    const a = {pos: new T.Vector3(x, y, z), yaw, speed: 0, anim, group, wave, play(name) { a.anim = name; }, carry(item) {
      items.clear();
      const [name, n = 1] = String(item ?? '').split(':');
      if (name) for (let i = 0; i < n; i++) { const b = new T.Mesh(box, new T.MeshStandardMaterial({color: 0xd9b98a, roughness: .9})); b.position.set(0, 1.1 + i * .17, .42); items.add(b); }
    }, remove() { group.removeFromParent(); skin.dispose(); actors.delete(a); }};
    actors.add(a);
    return a;
  }
  return {actor, head: (id, out) => { const p = ctx.net.players.get(id); return p && out.set(p.pos.x, p.pos.y + 1.85, p.pos.z); }, update() {
    for (const a of actors) {
      a.group.position.copy(a.pos);
      a.group.rotation.set(a.anim === 'stumble' ? .5 : 0, a.yaw, a.anim === 'sleep' ? 1.2 : 0);
      if (a.anim === 'sit') a.group.position.y -= .45;
      a.wave.visible = a.anim === 'wave' || a.anim === 'cheer';
      a.wave.rotation.z = Math.sin(performance.now() / 120) * .35;
    }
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
