// node --import ./tests/hooks.mjs ... replaces the generated campus data with the small campus of world.mjs,
// so that server tests do not depend on the current state of the real map.
import {registerHooks} from 'node:module';

const world = JSON.stringify(new URL('./world.mjs', import.meta.url).href);
const pack = 'const f=a=>Buffer.from(new Float32Array(a).buffer).toString("base64");';
const DATA = {
  'ground-data.mjs': `import {terrainMesh,SIZE} from ${world};${pack}const m=terrainMesh();export const vertices=f(m.vertices),triangles=Buffer.from(new Uint32Array(m.triangles).buffer).toString('base64'),bounds=[1-SIZE,1-SIZE,SIZE-1,SIZE-1];`,
  'solids-data.mjs': `import {floors,blocks} from ${world};${pack}export const solids=f([...floors.flatMap(p=>[0,p.length,...p.flatMap(([x,z,y])=>[x,-z,y])]),...blocks.flatMap(b=>[1,b.p.length,b.y0,b.y1,...b.p.flatMap(([x,z])=>[x,-z])])]);`,
  'trunks-data.mjs': `import {trunks as t} from ${world};${pack}export const trunks=f(t.flatMap(({x,z,y,r})=>[x,-z,y,r]));`,
  'spots-data.mjs': `export {spotList as spots} from ${world};`,
  'drive.mjs': `export {spine,spur,lanes,stopIndices,BUGGY_STOPS} from ${world};`
};
registerHooks({load(url, context, next) {
  const name = /\/shared\/([\w-]+\.mjs)$/.exec(url)?.[1];
  return name in DATA ? {format: 'module', source: DATA[name], shortCircuit: true} : next(url, context);
}, resolve(specifier, context, next) {
  const name = /^\.\/([\w-]+-data\.mjs)$/.exec(specifier)?.[1];
  // Also when a data file has not been generated yet.
  if (name in DATA && context.parentURL?.includes('/shared/')) return {url: new URL(specifier, context.parentURL).href, format: 'module', shortCircuit: true};
  return next(specifier, context);
}});
