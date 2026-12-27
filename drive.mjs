// Centreline in metres. Offset both lanes from the same path, then join
// them around a short turning circle at each terminus.
export const spine = [
  [366,-176],[372,-202],[365,-242],[348,-289],[334,-296],[319,-296],
  [308,-286],[298,-230],[278,-177],[254,-166],[222,-171],[181,-172],
  [141,-157],[132,-136],[120,-138],[105,-133],[98,-81],[91,-40],[81,-13],
  [56,-13],[36,-8],[35,8],[25,26],[2,36],[-18,106],[-30,160],
  [-45,224],[-62,286],[-73,326],[-75,380],[-64,404]
];
export const spur=[[104,-136],[97,-149],[94,-181],[99,-210],[106,-251],[109,-264],[135,-333],[146,-372]];
function lane(points,i,side){
  const [x,y]=points[i],a=points[Math.max(0,i-1)],b=points[Math.min(i+1,points.length-1)];
  const dx=b[0]-a[0],dy=b[1]-a[1];
  const turn=i===points.length-1||i===0&&points===spine;
  const d=side*(turn?4.6:1.65)/Math.hypot(dx,dy);
  return [x+dy*d,y-dx*d];
}
const outbound=spine.map((_,i)=>lane(spine,i,-1));
const inbound=spine.map((_,i)=>lane(spine,i,1)).reverse();
const parkLoop=[...spur.map((_,i)=>lane(spur,i,-1)),[147,-377],...spur.map((_,i)=>lane(spur,i,1)).reverse()];
const road=[[366,-171],...outbound.slice(0,15),...parkLoop,...outbound.slice(15),[-62,408.5],...inbound];

export const lanes=[],stopIndices=[];
function add(e,n){lanes.push([e,n]);}
road.forEach(([x,y],i)=>{
  const a=road[(i+road.length-1)%road.length], b=road[(i+1)%road.length];
  const incoming=Math.hypot(a[0]-x,a[1]-y), outgoing=Math.hypot(b[0]-x,b[1]-y);
  const trim=Math.min(9,incoming*.48,outgoing*.48);
  const u=trim/incoming,v=trim/outgoing;
  for(let j=0;j<=12;j++){
    if(j===6)stopIndices[i]=lanes.length;
    const t=j/12,p=(1-t)**2*u,q=t*t*v;
    add(x+(a[0]-x)*p+(b[0]-x)*q,y+(a[1]-y)*p+(b[1]-y)*q);
  }
});


function stop(id,name,sub,wpIndex){
  const [x,y]=lanes[stopIndices[wpIndex]];
  return {id,name,sub,x,y,wpIndex};
}
const extra=parkLoop.length;
export const BUGGY_STOPS=[
  stop('block16','Block 16 / FC2','B16, B19 & Food Court 2',0),
  stop('block17','Block 17','B17 & B20',3),
  stop('sports','Sports Park','Running track, football and hockey',16+spur.length),
  stop('adithya','Adithya Mess','Blocks 5, 6, 7 & Apoorva',17+extra),
  stop('sp','Student Plaza','Gate 2 & Food Court 1',24+extra),
  stop('courts','Basketball Courts','Courts & Blocks 1–3',26+extra),
  stop('ab3','AB3 / Om Xerox','AB3, AB4 & NLH',spine.length+1+extra),
  stop('return','FC1 southbound','SP, Adithya & Block 16',2*spine.length+1-21+extra)
];
