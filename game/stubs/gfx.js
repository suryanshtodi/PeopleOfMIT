// Stand-in world: the collision shapes themselves, with plain light. Also handy to see what is solid (?gfx=stub).
import * as T from 'three';
import {shapes, terrain} from '../../shared/physics.mjs';

function mesh(positions, colours) {
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(positions, 3));
  g.setAttribute('color', new T.Float32BufferAttribute(colours, 3));
  g.computeVertexNormals();
  return new T.Mesh(g, new T.MeshStandardMaterial({vertexColors: true, roughness: .95, side: T.DoubleSide}));
}
export async function create(ctx) {
  const {scene, renderer, clock} = ctx, data = shapes(), group = new T.Group(), p = [], c = [];
  const push = (x, y, z, k) => { p.push(x, y, z); c.push(...k); };
  const top = (poly, y, k) => {
    const flat = poly.map(q => new T.Vector2(q[0], q[1]));
    for (const f of T.ShapeUtils.triangulateShape(flat, [])) for (const i of f) push(poly[i][0], y ?? poly[i][2], poly[i][1], k);
  };
  for (const f of data.floors) top(f, null, [.62, .58, .5]);
  for (const b of data.blocks) {
    const h = (Math.abs(Math.sin(b.p[0][0] * 12.9 + b.p[0][1])) % 1) * .12, k = [.72 + h, .62 + h, .54 + h];
    top(b.p, b.y1, k);
    b.p.forEach(([x, z], i) => {
      const [u, v] = b.p[(i + 1) % b.p.length];
      push(x, b.y0, z, k); push(u, b.y0, v, k); push(u, b.y1, v, k); push(x, b.y0, z, k); push(u, b.y1, v, k); push(x, b.y1, z, k);
    });
  }
  group.add(mesh(p, c));
  if (data.vertices) {
    const q = [], k = [];
    for (const i of data.triangles) { q.push(data.vertices[i * 3], data.vertices[i * 3 + 2], -data.vertices[i * 3 + 1]); k.push(.33, .42, .24); }
    group.add(mesh(q, k));
  } else {
    const ground = new T.Mesh(new T.PlaneGeometry(1600, 2000).rotateX(-Math.PI / 2), new T.MeshStandardMaterial({color: 0x5a6b43, roughness: 1}));
    ground.position.y = (terrain(0, 0) ?? 0) - .02;
    group.add(ground);
  }
  group.children.forEach(m => { m.receiveShadow = m.castShadow = true; });
  const sun = new T.DirectionalLight(0xfff0d8, 3), fill = new T.HemisphereLight(0xbcd6ee, 0x6a6350, 1.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, {left: -45, right: 45, top: 45, bottom: -45, near: 1, far: 260});
  sun.shadow.bias = -.0006;
  renderer.shadowMap.enabled = true;
  scene.add(group, sun, sun.target, fill);
  scene.background = new T.Color();
  scene.fog = new T.Fog(0xffffff, 120, 900);
  const day = new T.Color(0xa9cbe4), dusk = new T.Color(0xd9a27a), night = new T.Color(0x131b2c), rain = new T.Color(0x8d979c);
  return {
    setQuality(tier) { ctx.bus.emit('quality', {tier}); }, groundKind: () => 'stone', collectColliders: (pos, radius, out = []) => out,
    update() {
      const h = clock.hour, up = Math.sin((h - 6) / 12 * Math.PI), light = Math.min(1, Math.max(0, up * 3)), at = ctx.camera.position;
      scene.background.copy(night).lerp(dusk, Math.min(1, Math.max(0, (up + .2) * 4))).lerp(day, light).lerp(rain, clock.weather.rain * light);
      scene.fog.color.copy(scene.background);
      sun.intensity = 3.2 * light * (1 - .8 * clock.weather.cloud * clock.weather.cloud);
      fill.intensity = .35 + 1.1 * light;
      const a = (h - 6) / 12 * Math.PI;
      sun.position.set(at.x + Math.cos(a) * 110, at.y + Math.max(.12, Math.sin(a)) * 110, at.z + 40);
      sun.target.position.copy(at);
    }
  };
}
