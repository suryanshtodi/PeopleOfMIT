// Start the seating regression next to the steps. Normal accounts now spawn at SP centre.
export const fixture=`
import {registerHooks} from 'node:module';
registerHooks({load(url,context,next){
  const mod=next(url,context);
  if(url.endsWith('/scripts/play.mjs'))mod.source=String(mod.source).replace(/const spawn=occupants.*;/,
    'const bearing=((occupants<8?11:261)+2.4*(occupants%8))*Math.PI/180;const spawn={x:21.97*Math.cos(bearing),z:21.97*Math.sin(bearing)};');
  return mod;
}});
await import('./scripts/play.mjs');`;
