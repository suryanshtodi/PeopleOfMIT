import {lstat} from 'node:fs/promises';
// Files served by both the local pilot and the Cloudflare site.
export const assets=new Map([['/movement.mjs',['movement.mjs','text/javascript']],['/',['play.html','text/html']],['/home',['landing.html','text/html']],['/landing-scene.js',['landing-scene.js','text/javascript']],['/pilot-ui.js',['pilot-ui.js','text/javascript']],['/play.js',['play.js','text/javascript']],['/weather.js',['weather.js','text/javascript']],['/profanity-filter.js',['scripts/profanity-filter.mjs','text/javascript']],['/plaza.glb',['public/models/mit-student-plaza.glb','model/gltf-binary']]]);
for(const file of ['campus-view.mjs','campus-surface.mjs','campus-data.mjs','campus-landmarks.mjs','campus-ui.mjs','drive.mjs','buggy.mjs','buggy-view.mjs','public/models/campus/ground.mjs','public/models/campus/streets.mjs'])
  assets.set('/'+file,[file,'text/javascript']);
for(const font of ['bricolage-grotesque','plus-jakarta-sans'])
  assets.set('/fonts/'+font+'.woff2',[`node_modules/@fontsource-variable/${font}/files/${font}-latin-wght-normal.woff2`,'font/woff2']);

// The new game. Whole folders are public, so the rules are strict: plain names only, known file types only, no links.
/** Which game the hosted site opens at /play: 'classic' or 'new'. PLAZA_GAME overrides it for one build. */
export const HOSTED_GAME=(process.env.PLAZA_GAME||'classic')==='new'?'new':'classic';
const root=new URL('../',import.meta.url);
export const TYPES={js:'text/javascript',mjs:'text/javascript',json:'application/json',css:'text/css',html:'text/html',txt:'text/plain',svg:'image/svg+xml',
  png:'image/png',jpg:'image/jpeg',webp:'image/webp',avif:'image/avif',ktx2:'image/ktx2',mesh:'application/octet-stream',bin:'application/octet-stream',
  glb:'model/gltf-binary',ogg:'audio/ogg',mp3:'audio/mpeg',m4a:'audio/mp4',wav:'audio/wav',woff2:'font/woff2'};
export const FOLDERS=['game','shared','public/world','public/models','public/audio','public/ui'];
/** What the landing page may use; published with either game. */
export const LANDING=['game/landing','public/ui'];
export const typeOf=name=>TYPES[/\.([a-z0-9]+)$/.exec(name)?.[1]];
/** A path below one of the public folders, made of plain names, with a known type. */
export function isPublicFile(name){
  return name.length<200&&FOLDERS.some(folder=>name.startsWith(folder+'/'))&&!!typeOf(name)&&
    name.split('/').every(part=>/^[A-Za-z0-9_][A-Za-z0-9_.-]*$/.test(part)&&!part.includes('..'));
}
/** Request path to [file, type], or null. Links are refused wherever they point. */
export async function findAsset(pathname){
  if(pathname==='/'||pathname==='/play')return ['game.html','text/html'];
  if(pathname==='/classic')return assets.get('/');
  if(assets.has(pathname))return assets.get(pathname);
  if(/^\/three\/(build|examples\/jsm)\/[\w/.-]+\.js$/.test(pathname)&&!pathname.includes('..'))return ['node_modules'+pathname,'text/javascript'];
  const name=pathname.slice(1);
  if(!isPublicFile(name))return null;
  const parts=name.split('/');
  for(let i=1;i<=parts.length;i++){
    const info=await lstat(new URL(parts.slice(0,i).join('/'),root)).catch(()=>null);
    if(!info||info.isSymbolicLink()||(i<parts.length?!info.isDirectory():!info.isFile()))return null;
  }
  return [name,typeOf(name)];
}
