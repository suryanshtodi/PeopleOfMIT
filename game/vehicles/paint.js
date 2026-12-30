// One material for whole vehicles: the attribute aKind picks paint, rubber, vinyl, lamps and so on.
import * as T from 'three';

// colour, roughness, metalness; kinds as in tools/people/vehicles.py
const TABLE = [[0xffffff, .34, 0], [0x1a1b1d, .62, 0], [0x4a2f22, .55, 0], [0xb9bcc0, .28, .95], [0x17181a, .93, 0], [0xe9edf2, .12, 0], [0x7a1010, .22, 0], [0xe4e2da, .42, 0], [0x16171a, .5, 0], [0xc8641a, .25, 0], [0xffffff, .05, 0], [0x0e0f10, .85, 0], [0xd8dcd2, .5, 0]];
const lin = h => new T.Color(h), rows = TABLE.map(([h, r, m]) => { const c = lin(h); return `vec${4}(${c.r.toFixed(4)},${c.g.toFixed(4)},${c.b.toFixed(4)},${(m > .5 ? -r : r).toFixed(3)})`; });

export function paint(colour) {
  const m = new T.MeshStandardMaterial({roughness: .5}), own = {uPaint: {value: new T.Color(colour)}, uLamp: {value: new T.Vector3()}};
  m.mitKey = 'vehicle';
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, own);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float aKind;flat varying float vKind;varying vec3 vAt;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvKind=aKind;vAt=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nflat varying float vKind;varying vec3 vAt;uniform vec3 uPaint;uniform vec3 uLamp;const vec4 KINDS[${TABLE.length}]=vec4[](${rows.join(',')});vec4 kind;`)
      .replace('#include <map_fragment>', 'kind=KINDS[int(vKind+.5)];diffuseColor.rgb=vKind<.5?uPaint:kind.rgb;')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=abs(kind.a)-.18*uLamp.z*step(0.,kind.a)*step(.3,kind.a);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=kind.a<0.?.92:0.;')
      .replace('#include <emissivemap_fragment>', 'if(vKind>4.5&&vKind<5.5)totalEmissiveRadiance=vec3(1.,.93,.80)*uLamp.x*9.;else if(vKind>5.5&&vKind<6.5)totalEmissiveRadiance=vec3(1.,.03,.02)*uLamp.y*2.6;');
  };
  m.own = own;
  return m;
}
paint.glass = new T.MeshStandardMaterial({color: 0xcfe0dc, roughness: .04, transparent: true, opacity: .09, side: T.DoubleSide, depthWrite: false});
paint.glass.userData.glass = true;
/** The pool of light in front of the headlamps. */
paint.beam = () => {
  const n = 64, d = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const v = y / (n - 1), u = (x / (n - 1) - .5) * 2, w = .25 + .75 * v, q = Math.max(0, 1 - (Math.abs(u) / w) ** 2.4), f = Math.min(1, v * 5) * (1 - v) ** 1.6, k = Math.round(255 * q * f), o = (y * n + x) * 4; d[o] = d[o + 1] = d[o + 2] = 255; d[o + 3] = k; }
  const t = new T.DataTexture(d, n, n);
  t.magFilter = t.minFilter = T.LinearFilter; t.needsUpdate = true;
  return new T.MeshBasicMaterial({map: t, color: new T.Color(1.1, .98, .78).multiplyScalar(.16), transparent: true, blending: T.AdditiveBlending, depthWrite: false, toneMapped: false, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8});
};
