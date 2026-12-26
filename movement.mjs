import {campusHeight} from './campus-surface.mjs';
import {hitCustomBuildingWorld} from './campus-data.mjs';

const columns=[121,301].flatMap(start=>Array.from({length:5},(_,i)=>{
  const a=(start+i*16)*Math.PI/180;return [26.7*Math.cos(a),26.7*Math.sin(a)];
}));
const kiosks=[148,76,332].map(d=>[Math.cos(d*Math.PI/180),Math.sin(d*Math.PI/180)]);
const pots=[4,50,122,184,256,304].map(d=>[19.2*Math.cos(d*Math.PI/180),19.2*Math.sin(d*Math.PI/180)]);
const posts=[8,258].flatMap(start=>[0,10,20,30,40].map(d=>{const a=(start+d)*Math.PI/180;return [20.75*Math.cos(a),20.75*Math.sin(a)];}));

export function height(x,z,last=.6){
  const r=Math.hypot(x,z), a=(Math.atan2(z,x)*180/Math.PI+360)%360;
  if(r>=28.6){
    if(r<=32)return 0;
    if(hitCustomBuildingWorld(x,z,0.45))return null;
    return campusHeight(x,z);
  }
  // The three entrance steps meet the apron at the two colonnades.
  if(r>=24.8){
    const gate=(a>119&&a<187)||(a>299||a<7);
    if(r>26&&columns.some(([cx,cz])=>(cx-x)**2+(cz-z)**2<1.04**2))return null;
    if(gate)return r<25?.6:r<25.49?.45:r<25.98?.3:r<26.47?.15:.02;
    if(r>28.45)return .02;
    // Keep players on the outside of the curved seating wall, clear of the shops.
    if(r>26.55&&((a>=9&&a<=47)||(a>=259&&a<=297)))return .02;
  }
  if(r>16 && r<19 && kiosks.some(([c,s])=>Math.abs(c*x+s*z-17.4)<.80 && Math.abs(s*x-c*z)<1.43))return null;
  if(r>18 && r<21 && pots.some(([px,pz])=>Math.hypot(x-px,z-pz)<.78))return null;
  // Solid stall body and counter; retain a clear standing point in front for ordering.
  if(r>=24.72&&r<=27.55&&a>=219&&a<=227)return null;
  const seating=a>=8&&a<=48||a>=258&&a<=298;
  const shops=a>=48&&a<=118||a>=188&&a<=258;
  if(posts.some(([px,pz])=>Math.hypot(x-px,z-pz)<.39))return null;
  if(r>(seating?24.47:shops?27.45:24.8))return null;
  if(shops){
    const t=a-(a>=188?188:48);
    const bay=a>=188?t:t-60;
    // Smooth 12-step staircase starting from the very left edge (bay 0.4..4.7 up, back landing >=26.6, bay 5.3..9.6 return to 2nd floor).
    if(r>=23.4&&bay>=0.4&&bay<=9.6){
      if(r>=26.6)return 3.045;
      const stepIdx=Math.min(11,Math.max(0,Math.floor((r-23.4)/(3.2/12))));
      if(bay<=4.75)return 1.24+(stepIdx+1)*.1504;
      if(bay>=5.25)return 4.85-stepIdx*.1504;
      // Thin center divider rail only; mid-landing above r>=26.6 stays completely open.
      return null;
    }
    if(r>=22){
      if(last>=4.25&&last<5.8&&r<22.58)return null;
      if(t<1.25||t>68.75)return null;
      const passage=last<3.69&&t>=22.8&&t<=27.2;
      if(r>24.72&&(t<32.8||t>37.2)&&!(bay>=0.4&&bay<=9.6)&&!passage)return null;
      if(r<22.7&&Math.abs(t-Math.round(t/10)*10)<1.25)return null;
      return last>4.25?4.85:1.24;
    }
  }
  if(seating&&r>=22.05)return .6+.34*(1+Math.floor((r-22.05)/.65));
  if(shops&&r>=20.4)return .6+.16*Math.min(4,1+Math.floor((r-20.4)/.38));
  return .6;
}

// Map monotonic input times onto server time. Bound total movement by elapsed
// server time plus a small, non-accumulating allowance for packet jitter.
export function inputTime(player,stamp,now){
  if(!Number.isFinite(stamp)||stamp<0)return now;
  if(player.inputOrigin==null||stamp<player.lastStamp){
    player.inputOrigin=now-stamp;
  }
  player.lastStamp=stamp;
  const mapped=stamp+player.inputOrigin;
  const time=Math.max(now-110,Math.min(now+110,mapped));
  if(time!==mapped)player.inputOrigin=time-stamp;
  return time;
}
