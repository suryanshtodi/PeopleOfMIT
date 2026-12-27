// Files served by both the local pilot and the Cloudflare site.
export const assets=new Map([['/movement.mjs',['movement.mjs','text/javascript']],['/',['play.html','text/html']],['/home',['landing.html','text/html']],['/landing-scene.js',['landing-scene.js','text/javascript']],['/pilot-ui.js',['pilot-ui.js','text/javascript']],['/play.js',['play.js','text/javascript']],['/weather.js',['weather.js','text/javascript']],['/profanity-filter.js',['scripts/profanity-filter.mjs','text/javascript']],['/plaza.glb',['public/models/mit-student-plaza.glb','model/gltf-binary']]]);
for(const file of ['campus-view.mjs','campus-surface.mjs','campus-data.mjs','campus-landmarks.mjs','campus-ui.mjs','drive.mjs','buggy.mjs','buggy-view.mjs','public/models/campus/ground.mjs','public/models/campus/streets.mjs'])
  assets.set('/'+file,[file,'text/javascript']);
for(const font of ['bricolage-grotesque','plus-jakarta-sans'])
  assets.set('/fonts/'+font+'.woff2',[`node_modules/@fontsource-variable/${font}/files/${font}-latin-wght-normal.woff2`,'font/woff2']);
