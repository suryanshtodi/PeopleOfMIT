// Plant shapes: branching trunks, leaf cards and fronds, two levels of detail each. Built once at load, in the game frame.
export const CARDS=['broad','round','glossy','pinnate','gulmohar','ashoka','needle','bamboo','coconut','areca','shrub','ixora','hibiscus','bougain','hedge','bark','palm'];
const id=Object.fromEntries(CARDS.map((c,i)=>[c,i]));

/** card, card size, number of cards, crown base (share of height), lobes, how flat the crown is, leaf tone */
export const SPEC={
  rain_tree:{card:'pinnate',size:1.7,n:1000,base:.42,fork:.22,lobes:13,flat:.62,tone:[1,1,.92]},
  broadleaf_a:{card:'broad',size:1.12,n:850,base:.26,fork:.24,lobes:9,flat:.9,tone:[1,1,1]},
  broadleaf_b:{card:'round',size:1.02,n:800,base:.24,fork:.26,lobes:8,flat:.95,tone:[.98,1,.9]},
  jackfruit:{card:'glossy',size:1.0,n:860,base:.18,fork:.2,lobes:10,flat:1,tone:[1.25,1.22,1.05]},
  gulmohar:{card:'gulmohar',size:1.45,n:560,base:.5,fork:.2,lobes:10,flat:.5,tone:[1,1,1]},
  banyan:{card:'round',size:1.55,n:1300,base:.24,fork:.14,lobes:16,flat:.85,tone:[.82,.86,.82],roots:16},
  ashoka:{shape:'column',card:'ashoka',size:.78,n:760,tone:[1.15,1.1,1]},
  casuarina:{shape:'cone',card:'needle',size:1.7,n:460,tone:[1.05,1,1]},
  coconut:{shape:'palm'},areca:{shape:'areca'},bamboo:{shape:'bamboo',card:'bamboo'},
  shrub:{shape:'bush',card:'shrub',size:.56,n:100},ixora:{shape:'bush',card:'ixora',size:.44,n:84},hibiscus:{shape:'bush',card:'hibiscus',size:.58,n:96},
  bougainvillea:{shape:'bush',card:'bougain',size:.72,n:120,arch:1},fern:{shape:'fern'},hedge:{shape:'hedge'}
};
const hash=s=>{let h=2166136261;for(const c of s)h=Math.imul(h^c.charCodeAt(0),16777619);return h>>>0;};
const rng=s=>()=>((s=Math.imul(s^s>>>15,s|1),s^=s+Math.imul(s^s>>>7,s|61),(s^s>>>14)>>>0)/4294967296);
const add=(a,b,k=1)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k],mul=(a,k)=>[a[0]*k,a[1]*k,a[2]*k],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],len=a=>Math.hypot(...a),norm=a=>mul(a,1/(len(a)||1)),mix=(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t];
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));

class Mesh{
  constructor(){this.p=[];this.n=[];this.t=[];this.c=[];this.d=[];this.ix=[];}
  // tone: colour multiplier 0..2, ao 0..1; data: layer, phase, leaf, flex
  v(p,n,u,v,tone,ao,layer,phase,leaf,flex){this.p.push(...p);this.n.push(n[0]*127,n[1]*127,n[2]*127,0);this.t.push(u,v);
    this.c.push(clamp(tone[0]*127,0,255),clamp(tone[1]*127,0,255),clamp(tone[2]*127,0,255),clamp(ao)*255);this.d.push(layer,phase*255,leaf*255,clamp(flex)*255);return this.p.length/3-1;}
  quad(a,b,c,d){this.ix.push(a,b,c,a,c,d);}
  /** Round stem along points [x, y, z, radius]. */
  tube(path,sides,layer,tone,o={}){
    let side=null,prev=null,along=o.v0||0;const rep=o.rep||1;
    path.forEach((q,i)=>{
      const a=path[Math.max(0,i-1)],b=path[Math.min(path.length-1,i+1)],dir=norm([b[0]-a[0],b[1]-a[1],b[2]-a[2]]);
      if(!side)side=norm(cross(dir,Math.abs(dir[1])>.9?[0,0,1]:[0,1,0]));else side=norm(add(side,dir,-dot(side,dir)));
      const up=cross(dir,side),first=this.p.length/3;if(i)along+=len([q[0]-path[i-1][0],q[1]-path[i-1][1],q[2]-path[i-1][2]]);
      for(let k=0;k<=sides;k++){const t=k/sides*2*Math.PI,n=add(mul(side,Math.cos(t)),up,Math.sin(t)),r=q[3]*(o.flute?1+o.flute*Math.max(0,1-q[1]/2)*Math.sin(t*3+1):1);
        this.v(add(q,n,r),n,k/sides*rep,along*(o.vs||.6),tone,o.ao?o.ao(q,i/(path.length-1)):.85,layer,o.phase||0,0,(o.flex||0)*i/(path.length-1));}
      if(prev!==null)for(let k=0;k<sides;k++)this.quad(prev+k,prev+k+1,first+k+1,first+k);prev=first;
    });}
  /** Leaf card facing `face`, with the picture's top towards `up`, shaded with normal `n`. */
  card(c,face,up,w,h,layer,n,tone,ao,phase,flex,anchor=.5,dome=0){
    const f=norm(face),x=norm(cross(up,f)),y=cross(f,x),o=[];
    for(const [a,b] of [[-.5,-anchor],[.5,-anchor],[.5,1-anchor],[-.5,1-anchor]]){const p=add(add(c,x,a*w),y,b*h);o.push(this.v(p,norm(add(n,add(mul(x,a),y,b),.35)),a+.5,b+anchor,tone,ao*(dome?.86:1),layer,phase,1,flex));}
    if(!dome)return this.quad(...o);
    const m=this.v(add(add(c,y,(.5-anchor)*h),f,dome*w),n,.5,.5,tone,ao*1.1,layer,phase,1,flex);for(let i=0;i<4;i++)this.ix.push(o[i],o[(i+1)%4],m);} // a raised middle: the spray has depth when you walk past
  /** Drooping palm leaf: a strip folded along the rachis. */
  frond(base,az,el,length,width,droop,segs,layer,tone,ao,phase,fold=.16){
    const s=[Math.sin(az),0,-Math.cos(az)],cols=fold?3:2;let p=base.slice(),prev=null;
    for(let i=0;i<=segs;i++){const t=i/segs,e=el-droop*t*t,dir=[Math.cos(az)*Math.cos(e),Math.sin(e),Math.sin(az)*Math.cos(e)],nn=norm(cross(s,dir)),n=nn[1]<0&&e>-1.4&&e<1.6?mul(nn,-1):nn,first=this.p.length/3;
      for(let k=0;k<cols;k++){const a=k/(cols-1)-.5,q=add(add(p,s,a*width),n,-Math.abs(a)*2*fold*width);this.v(q,norm(add(add(n,s,a*1.1),[0,.35,0])),k/(cols-1),t,tone,ao*(.7+.3*t),layer,phase,1,t*.9);}
      if(prev!==null)for(let k=0;k<cols-1;k++)this.quad(prev+k,prev+k+1,first+k+1,first+k);prev=first;p=add(p,dir,length/segs);}}
}

function broad(m,s,h,w,trunk,R,lod){
  const low=lod>0,rx=w/2,cb=h*s.base,C=[0,cb+(h-cb)*.42,0],ry=h-C[1],rd=C[1]-cb,fork=h*s.fork,lobes=[],bark=[1.05,1,.95],leaf=id[s.card];
  const lean=[(R()-.5)*h*.07,0,(R()-.5)*h*.07],outer=.36+.16*(1-s.flat);
  for(let i=0;i<s.lobes;i++){const f=(i+.5)/s.lobes,y=1-1.38*f,a=i*2.39996+R()*.5,q=Math.sqrt(Math.max(0,1-y*y*.92)),L=rx*outer*(.76+.56*R());
    lobes.push({c:[C[0]+Math.cos(a)*q*(rx-L*.95),C[1]+(y>0?y*(ry-L*.72):y*(rd-L*.35)),C[2]+Math.sin(a)*q*(rx-L*.95)],r:L,a});}
  // trunk, then one limb per lobe and twigs inside it
  const top=[lean[0],fork+(C[1]-fork)*.8,lean[2]],tr=[];const rings=low?5:10;
  for(let i=0;i<=rings;i++){const t=Math.pow(i/rings,1.9),y=-.35+t*(top[1]+.35),flare=1+.42*Math.exp(-Math.max(0,y)/(.16+trunk*.45));tr.push([lean[0]*t*t+Math.sin(t*5+2)*trunk*.35*t,y,lean[2]*t*t+Math.cos(t*4)*trunk*.3*t,trunk*flare*(1-.55*t)]);}
  m.tube(tr,low?6:12,id.bark,bark,{rep:Math.max(1,Math.round(trunk*5)),flute:trunk>.3?.12:.05,ao:q=>.45+.45*clamp(1-q[1]/h)});
  const at=y=>{const t=Math.pow(clamp((y+.35)/(top[1]+.35)),1/1.9)*rings,i=Math.min(rings-1,t|0);return tr[i].map((v,k)=>v+(tr[i+1][k]-v)*(t-i));};
  for(const L of lobes){const y=fork+(Math.min(top[1],L.c[1])-fork)*(.15+.75*R()),b=at(y),d=len([L.c[0]-b[0],0,L.c[2]-b[2]]),segs=low?2:5,path=[],r0=Math.min(b[3]*.62,trunk*(.34+.25*d/rx)),bow=.12+.14*R();
    for(let i=0;i<=segs;i++){const t=i/segs,q=mix(b,L.c,t);q[1]+=Math.sin(Math.PI*t)*d*-bow+(1-t)*0;q[0]+=low?0:Math.sin(t*7+L.a)*.05*d*t*(1-t)*4;path.push([...q.slice(0,3),r0*(1-.8*t)+.01]);}
    m.tube(path,low?3:6,id.bark,bark,{rep:1,ao:(q,t)=>.62-.25*t,flex:.15,phase:R()});
    if(!low)for(let k=0;k<5;k++){const v=norm([R()-.5,R()*.9-.2,R()-.5]),e=add(L.c,v,L.r*.8),a=path[segs-1-(k%2)],g=mix(a,e,.5);g[1]+=L.r*.12;m.tube([[...a.slice(0,3),r0*.24+.008],[...g,r0*.13+.006],[...e,.008]],3,id.bark,bark,{ao:()=>.45,flex:.3,phase:R()});}}
  if(s.roots)for(let i=0;i<(low?6:s.roots);i++){const L=lobes[i%lobes.length],a=R()*6.28,x=L.c[0]*.75+Math.cos(a)*L.r*.4,z=L.c[2]*.75+Math.sin(a)*L.r*.4,r=.03+R()*.1;m.tube([[x+(R()-.5)*.6,L.c[1],z,r*.6],[x+(R()-.5)*.3,L.c[1]*.5,z,r*.7],[x,-.2,z,r*1.5]],low?3:5,id.bark,bark,{ao:()=>.5});}
  // Leaves sit in tufts at the ends of twigs, with air between the tufts and a thin dark filling behind them.
  const n=low?Math.round(s.n*.15):s.n,k=low?2.15:1,per=low?3:9,tufts=[];m.cut=m.ix.length;
  for(let i=0;i<n/per;i++){
    const L=lobes[i%lobes.length],from=norm(add(L.c,C,-1));let d;for(let t=0;t<6;t++){d=norm([R()*2-1,R()*2-1,R()*2-1]);if(dot(d,from)>-.25+R()*.3-.35*(R()<.25))break;}
    const p=add(L.c,[d[0],d[1]*.8,d[2]],L.r*(low?.82:.72+.34*Math.sqrt(R()))),rel=[(p[0]-C[0])/rx,(p[1]-C[1])/(p[1]>C[1]?ry:rd*1.3),(p[2]-C[2])/rx];
    tufts.push({p,d,L,out:norm([rel[0],rel[1]+.25,rel[2]]),far:clamp(len(rel)),r:s.size*(low?.62:.50+.30*R()),b:.86+.28*R(),y:.90+.26*R()});}
  for(let i=0;i<n;i++){
    const T=tufts[i%tufts.length],fill=!low&&i%8===0,e=norm([R()*2-1,R()*2-1,R()*2-1]),q0=T.r*Math.sqrt(R()),p=fill?add(T.L.c,e,T.L.r*(.25+.4*R())):add(T.p,[e[0],e[1]*.62,e[2]],q0),up=fill?-1:e[1]*q0/T.r;
    const N=norm(add(add(add(mul(T.d,.5),T.out,.45),e,fill?0:.35),[0,.22,0])),deep=.34+.72*Math.pow(T.far,1.6);
    const ao=clamp(deep*(.74+.26*clamp((p[1]-cb)/(h-cb)*1.4))*(fill?.55:.84+.30*up)),face=norm(add(add(T.d,[R()-.5,R()-.5,R()-.5],1.9),[0,.25,0]));
    const tip=fill?0:clamp(.45+.5*dot(e,T.out)+.25*up)*T.far,b=T.b*(.88+.20*R())*(.90+.24*tip),y=T.y*(.96+.12*tip),tone=[s.tone[0]*b*y,s.tone[1]*b,s.tone[2]*b*(1.04-.16*tip)],q=s.size*(.78+.44*R())*k;
    m.card(p,face,norm([R()-.5,R()-.5,R()-.5]),q,q,leaf,N,tone,ao,R(),.35+.5*T.far,.5,low?0:.20+.10*R());}
}
function spire(m,s,h,w,trunk,R,lod){ // mast trees and casuarinas
  const low=lod>0,cone=s.shape==='cone',rx=w/2,path=[],bark=[.95,.92,.9],leaf=id[s.card],cb=h*(cone?.16:.07);
  for(let i=0;i<=(low?3:9);i++){const t=i/(low?3:9);path.push([Math.sin(t*4)*.12*t,-.3+t*(h*.97+.3),Math.cos(t*3)*.10*t,trunk*(1.25*Math.exp(-t*14)*.6+1-.9*t)]);}
  m.tube(path,low?4:9,id.bark,bark,{rep:2,ao:()=>.6});
  const wide=t=>cone?rx*Math.pow(1-t,.72)*(.62+.38*Math.min(1,t*5)):rx*Math.min(1,Math.pow((1-t)*2.6,.62))*(.86+.14*Math.sin(t*23));
  const n=low?Math.round(s.n*.15):s.n,k=low?2.3:1;
  for(let i=0;i<n;i++){const t=Math.pow((i+R())/n,cone?.92:1),y=cb+(h-cb)*t,a=i*2.39996+R(),q=wide(t),r=q*(cone?.35+.62*Math.sqrt(R()):.55+.4*R()),o=[Math.cos(a),0,Math.sin(a)],p=[o[0]*r,y,o[2]*r];
    const ao=clamp(.30+.75*Math.pow(r/Math.max(q,.1),1.6))*(.75+.25*t),b=.82+.34*R(),z=s.size*(.75+.45*R())*k*(cone?.55+.45*(1-t):.8+.2*(1-t)),tone=[s.tone[0]*b,s.tone[1]*b,s.tone[2]*b];
    if(!low&&cone&&i%4===0)m.tube([[0,y-.35*r,0,.035*(1-t)+.01],[p[0]*.9,y,p[2]*.9,.008]],3,id.bark,bark,{ao:()=>.4,flex:.3});
    const face=norm([o[0]+(R()-.5)*1.3,cone?.25:.45+(R()-.5)*.5,o[2]+(R()-.5)*1.3]);
    m.card(p,face,cone?[(R()-.5)*.5,1,(R()-.5)*.5]:[R()-.5,-1,R()-.5],z,z,leaf,norm([o[0],.35,o[2]]),tone,ao,R(),.6);}
  const c=s.size*(low?1:.8);for(let i=0;i<3;i++)m.card([0,h-c*.42,0],[Math.cos(i*2.1),.2,Math.sin(i*2.1)],[0,1,0],c,c,leaf,[0,1,0],s.tone,1,R(),.8);
}
function palm(m,s,h,w,trunk,R,lod){
  const low=lod>0,L=w*.56,top=h-L*.42,rings=low?4:10,path=[],bend=.55+R()*.4;
  for(let i=0;i<=rings;i++){const t=i/rings;path.push([bend*Math.pow(t,1.7),-.3+t*(top+.3),bend*.35*Math.sin(t*2.6),trunk*(1+.85*Math.exp(-t*13))*(1-.30*t)]);}
  m.tube(path,low?5:10,id.palm,[1.1,1.06,1],{rep:1,vs:.55,ao:(q,t)=>.9-.35*Math.max(0,t-.8)*5,flex:0});
  const c=path.at(-1).slice(0,3),n=low?13:26;c[1]+=.05;
  for(let i=0;i<n;i++){const f=i/(n-1),el=1.28-1.72*f+(R()-.5)*.18,old=f>.86,b=.85+.3*R();
    m.frond(add(c,[Math.cos(i*2.4),0,Math.sin(i*2.4)],.08),i*2.39996+R()*.3,el,L*(.86+.2*R())*(f<.12?.8:1),L*.40,.85+.75*R()+.35*f,low?3:6,id.coconut,old?[1.35*b,1.0*b,.62*b]:[b,b,.95*b],clamp(1-.45*f),R(),low?0:.17);}
  if(!low)for(let i=0;i<9;i++){const a=i*2.4,r=.24+.08*R(),p=[c[0]+Math.cos(a)*r,c[1]-.28-.16*R(),c[2]+Math.sin(a)*r];m.tube([[p[0],p[1]+.15,p[2],.03],[p[0],p[1]+.08,p[2],.115],[p[0],p[1]-.05,p[2],.125],[p[0],p[1]-.15,p[2],.03]],6,id.palm,i%3?[.62,.92,.38]:[1.1,.85,.45],{ao:()=>.55});}
}
function areca(m,s,h,w,trunk,R,lod){
  const low=lod>0,stems=low?4:7;
  for(let k=0;k<stems;k++){const a=k*2.4,r=k?.18+.16*R():.05,H=(h-1.25)*(k?.55+.42*R():.96),b=[Math.cos(a)*r,0,Math.sin(a)*r],out=.10+.12*R(),t=[b[0]+Math.cos(a)*out*H*.7,H,b[2]+Math.sin(a)*out*H*.7],g=mix(b,t,.5);g[1]=H*.55;
    m.tube([[...add(b,[0,-.2,0]),.055],[...g,.045],[...t,.05]],low?3:7,id.palm,[.8,1.05,.55],{vs:1.6,ao:(q,t)=>.5+.35*t});
    const n=low?5:8;for(let i=0;i<n;i++){const f=i/(n-1),b2=.85+.3*R();m.frond(t,a+i*2.39996,1.35-1.0*f,w*(.42+.12*R()),w*.25,1.0+.7*R(),low?2:5,id.areca,[b2,b2,.9*b2],.95-.35*f,R(),low?0:.13);}}
}
function bamboo(m,s,h,w,trunk,R,lod){
  const low=lod>0,n=low?9:30,cul=[.95,1.35,.55];
  for(let k=0;k<n;k++){const a=k*2.39996,r=trunk*(.2+1.1*Math.sqrt(k/n)),H=h*(.72+.3*R()),reach=w*(.16+.30*Math.sqrt(k/n))*(.7+.6*R()),segs=low?3:6,path=[];
    for(let i=0;i<=segs;i++){const t=i/segs,o=r+reach*Math.pow(t,2.4);path.push([Math.cos(a)*o,-.2+H*(t-.16*Math.pow(t,4)),Math.sin(a)*o,.045*(1-.8*t)*(low?1.7:1)]);}
    const b=.8+.45*R();m.tube(path,low?3:5,id.palm,[cul[0]*b,cul[1]*b,cul[2]*b],{vs:.9,ao:(q,t)=>.35+.5*t,flex:.3,phase:R()});
    const c=low?5:9;for(let i=0;i<c;i++){const t=.34+.66*(i+R())/c,j=Math.min(segs-1,t*segs|0),p=mix(path[j],path[j+1],t*segs-j),o=norm([p[0]+(R()-.5)*1.5,.6+R()*.5,p[2]+(R()-.5)*1.5]),q=(low?1.9:1.15)*(.8+.5*R()),g=.85+.32*R();
      m.card(add(p,[R()-.5,R()*.4-.3,R()-.5],.55),norm(add(o,[R()-.5,R()-.5,R()-.5],1)),[R()-.5,-.8,R()-.5],q,q,id.bamboo,o,[g,g,.95*g],.45+.55*t,R(),.8);}}
}
function bush(m,s,h,w,R,lod){
  const low=lod>0,n=low?Math.round(s.n*.22):s.n,k=low?1.85:1,leaf=id[s.card],rx=w/2-s.size*.28,ry=h-s.size*.30;
  if(!low)for(let i=0;i<6;i++){const a=i*1.05+R()*.5;m.tube([[0,-.1,0,.022],[Math.cos(a)*rx*.35,h*.35,Math.sin(a)*rx*.35,.014],[Math.cos(a)*rx*.75,h*.72,Math.sin(a)*rx*.75,.006]],3,id.bark,[.9,.85,.8],{ao:()=>.4,flex:.2});}
  for(let i=0;i<n;i++){const y=(i+.5)/n,a=i*2.39996+R()*.6,q=Math.sqrt(1-y*y),r=.62+.40*Math.sqrt(R()),bump=1+.16*Math.sin(a*3+y*5),d=[Math.cos(a)*q,y,Math.sin(a)*q],p=[d[0]*rx*r*bump,Math.max(s.size*.18,(.10+.90*d[1]*r)*ry),d[2]*rx*r*bump];
    if(s.arch){p[1]=Math.max(.2,p[1]*(1-.18*q));p[0]*=1.08;p[2]*=1.08;}
    const N=norm([d[0],d[1]+.35,d[2]]),b=.84+.34*R(),z=s.size*(.75+.45*R())*k;
    m.card(p,norm(add(N,[R()-.5,R()-.5,R()-.5],1.1)),norm([R()-.5,R()-.2,R()-.5]),z,z,leaf,N,[b*1.10,b,b*.96],clamp(.28+.5*r*r+.35*y),R(),.35+.3*y,.5,low?0:.20);}
}
function fern(m,s,h,w,R,lod){const n=lod?7:15;for(let i=0;i<n;i++){const b=.75+.4*R(),f=i/n;m.frond([0,.02,0],i*2.39996+R()*.4,1.25-.55*f,w*(.52+.16*R()),w*.22*(lod?1.5:1),1.1+.7*R(),lod?2:5,id.areca,[.82*b,1.0*b,.75*b],.6+.4*(1-f),R(),lod?0:.10);}}
function hedge(m,s,h,w,R,lod,L=1.5){
  const y=h*.5,box=(a,b,c,tone,ao)=>{const x=a/2,z=c/2;for(const [n,u,v,p] of [[[0,0,1],[1,0,0],[0,1,0],z],[[0,0,-1],[-1,0,0],[0,1,0],z],[[1,0,0],[0,0,-1],[0,1,0],x],[[-1,0,0],[0,0,1],[0,1,0],x],[[0,1,0],[1,0,0],[0,0,-1],b/2]]){
      const hw=Math.abs(dot(u,[x,0,z])),hh=v[1]?b/2:z,o=[];for(const [i,j] of [[-1,-1],[1,-1],[1,1],[-1,1]]){const q=add(add(add([0,y,0],n,p),u,i*hw),v,j*hh);o.push(m.v(q,norm(add(n,[0,.4,0])),(i*hw+x)/.55,(j*hh+hh)/.55,tone,ao*(q[1]<y?.5:1),id.hedge,0,0,0));}m.quad(...o);}};
  if(lod){box(L,h,w,[.86,.9,.8],.8);return;}
  box(L*.97,h*.9,w*.86,[.42,.46,.38],.45);
  for(let i=0;i<120;i++){const f=R(),top=f<.36,end=f>.9,sgn=R()<.5?-1:1,p=top?[(R()-.5)*L,h-.05,(R()-.5)*(w-.1)]:end?[sgn*(L/2-.03),.08+R()*(h-.14),(R()-.5)*(w-.1)]:[(R()-.5)*L,.08+R()*(h-.14),sgn*(w/2-.05)],n=top?[0,1,0]:end?[sgn,.2,0]:[0,.2,sgn],b=.85+.32*R();
    m.card(p,norm(add(n,[R()-.5,R()-.5,R()-.5],.75)),norm([R()-.5,R()-.5,R()-.5]),.36,.36,id.hedge,norm(add(n,[0,.35,0])),[b,b,b*.95],top?1:.45+.5*p[1]/h,R(),.12);}
}
/** Arrays for one species and level: positions, normals, uv, tone (colour, occlusion), data (layer, phase, leaf, flex), indices. */
export function plant(name,info,lod){
  const s=SPEC[name]||{...SPEC.shrub},m=new Mesh(),R=rng(hash(name)+7),{h,w}=info,t=info.trunk||.1;
  const f={column:spire,cone:spire,palm,areca,bamboo}[s.shape];
  if(s.shape==='bush'||!s.shape&&h<3)bush(m,{...SPEC.shrub,...s},h,w,R,lod);else if(s.shape==='fern')fern(m,s,h,w,R,lod);else if(s.shape==='hedge')hedge(m,s,h,w,R,lod,info.len);
  else(f||broad)(m,s,h,w,t,R,lod);
  return {p:new Float32Array(m.p),n:new Int8Array(m.n),t:new Float32Array(m.t),c:new Uint8Array(m.c),d:new Uint8Array(m.d),cut:m.cut||0,ix:new (m.p.length/3>65535?Uint32Array:Uint16Array)(m.ix)};
}
