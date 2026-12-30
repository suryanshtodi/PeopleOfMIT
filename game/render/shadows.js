// Sun or moon shadows in up to four cascades of one atlas, and a height map from above for sky visibility and rain.
// Three's own shadow renderer draws them, so skinned, instanced and alpha-tested casters all work.
import * as T from 'three';
import {G,Pass} from './shared.js';

export const STATIC=2;                       // layer of things that never move; only these enter the height map
const DEPTH=1500;                            // half range along the light, metres

export function createShadows(ctx,q){
  const {renderer:r,scene,camera}=ctx,n=q.cascades.length,rows=Math.max(1,Math.ceil(n/2)),res=q.shadowSize;
  const atlas=new T.WebGLRenderTarget(res*2,res*rows,{format:T.RedFormat,type:T.UnsignedByteType,minFilter:T.NearestFilter,magFilter:T.NearestFilter,generateMipmaps:false});
  const depth=atlas.depthTexture=new T.DepthTexture(res*2,res*rows,T.UnsignedIntType);depth.compareFunction=T.LessEqualCompare;depth.minFilter=depth.magFilter=T.LinearFilter;
  atlas.scissorTest=true;
  const right=new T.Vector3(),up=new T.Vector3(),dir=new T.Vector3(0,1,0),tmp=new T.Vector3(),fwd=new T.Vector3(),eye=new T.Vector3(),two=new T.Vector2(2,rows);
  const all=new T.Camera();all.layers.enableAll();
  const caster=(cam,map,size,cell,ext)=>{const f=new T.Frustum(),pm=new T.Matrix4(),v=new T.Vector4(cell&1,cell>>1,1,1);
    const shadow={mapSize:new T.Vector2(size,size),map,camera:cam,autoUpdate:true,needsUpdate:true,getFrameExtents:()=>ext,getViewportCount:()=>1,getViewport:()=>v,getFrustum:()=>f,updateMatrices(){f.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse));}};
    return {shadow,name:'cascade'};};
  const cams=q.cascades.map(R=>{const c=new T.OrthographicCamera(-R,R,R,-R,0,DEPTH*2);c.matrixAutoUpdate=false;return c;});
  const lights=cams.map((c,i)=>caster(c,atlas,res,i,two));
  G.mShadow.value=depth;G.mShP.value.set(n,res*2,q.defines.MIT_FAST?2.6:1.9,rows);     // offset along the normal in texels: at least the reach of the filter
  r.initRenderTarget(atlas);
  const basis=new T.Matrix4();
  function aim(d){dir.copy(d);right.set(0,0,1).cross(dir);if(right.lengthSq()<1e-4)right.set(1,0,0);right.normalize();up.crossVectors(dir,right).normalize();
    // x, y in metres across the light, z 0..1 from far upstream to far downstream
    const k=-.5/DEPTH;G.mShMat.value.set(right.x,right.y,right.z,0,up.x,up.y,up.z,0,dir.x*k,dir.y*k,dir.z*k,.5,0,0,0,1);
    basis.makeBasis(right,up,dir);}
  function place(i){
    const R=q.cascades[i],texel=2*R/res;
    tmp.copy(eye).addScaledVector(fwd,R*(i<2?.62:.45));if(i===0)tmp.y-=.6;
    const x=Math.round(tmp.dot(right)/texel)*texel,y=Math.round(tmp.dot(up)/texel)*texel,c=cams[i];
    c.matrixWorld.copy(basis);const p=tmp.set(0,0,0).addScaledVector(right,x).addScaledVector(up,y).addScaledVector(dir,DEPTH);c.matrixWorld.setPosition(p);c.matrixWorldInverse.copy(c.matrixWorld).invert();
    G.mShC.value[i].set(x,y,1/(2*R),texel);
  }
  // ---- heights from above -----
  const cs=q.coverSize,span=q.coverSpan,cRT=new T.WebGLRenderTarget(cs,cs,{format:T.RedFormat,type:T.UnsignedByteType,minFilter:T.NearestFilter,magFilter:T.NearestFilter});
  cRT.depthTexture=new T.DepthTexture(cs,cs,T.UnsignedIntType);
  const top=220,bottom=-80,cCam=new T.OrthographicCamera(-span/2,span/2,span/2,-span/2,0,top-bottom);cCam.matrixAutoUpdate=false;
  const heights=new T.WebGLRenderTarget(cs,cs,{type:T.HalfFloatType,format:T.RedFormat,depthBuffer:false,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,magFilter:T.LinearFilter});
  const cLight=caster(cCam,cRT,cs,0,new T.Vector2(1,1)),still=new T.Camera();still.layers.set(STATIC);
  const toHeight=new Pass('uniform highp sampler2D tD;void main(){float d=texture(tD,vec2(uv.x,1.-uv.y)).r;o=vec4(d>=1.?-60.:'+top.toFixed(1)+'-d*'+(top-bottom).toFixed(1)+',0.,0.,1.);}',{tD:{value:cRT.depthTexture}});
  let cx=1e9,cz=1e9,cv=-1,cAt=-1e9,pending=false,frame=0,want=0;
  r.initRenderTarget(cRT);r.initRenderTarget(heights);G.mCover.value=heights.texture;  // exist even if nothing casts a shadow yet
  const sm=r.shadowMap,draw=sm.render;sm.enabled=true;sm.type=T.PCFShadowMap;
  const S={passes:0,force:true,atlas,heights,enabled:true,coverVersion:0};
  sm.render=(list,sc,cam)=>{
    if(sc!==scene||!want||!S.enabled)return;
    for(let i=0;i<n;i++)if(want&1<<i){const x=(i&1)*res,y=(i>>1)*res;atlas.scissor.set(x,y,res,res);atlas.viewport.set(x,y,res,res);draw.call(sm,[lights[i]],scene,all);S.passes++;}
    if(want&256){draw.call(sm,[cLight],scene,still);pending=true;}
    want=0;
  };
  S.update=(sky,version,now)=>{
    camera.updateMatrixWorld();camera.getWorldPosition(eye);camera.getWorldDirection(fwd);fwd.y*=.25;const h=Math.hypot(fwd.x,fwd.z);if(h>.05)fwd.multiplyScalar(1/Math.hypot(h,fwd.y));
    if(pending){toHeight.render(r,heights);pending=false;G.mCoverP.value.set(cx,cz,1/span,1);S.coverVersion++;}
    frame++;
    const turned=dir.dot(sky.key)<.9999985||S.force;           // about 0.1 degree
    if(turned)aim(sky.key);
    if(sky.keyColor.g>1e-5||sky.keyColor.r>1e-5){
      for(let i=0;i<n;i++){const every=q.shadowEvery[i]||1;if(turned||every===1||(frame+i)%every===0||S.version!==version&&i<n){place(i);want|=1<<i;}}
      G.mShP.value.x=n;
    }else G.mShP.value.x=0;
    S.version=version;
    if((Math.hypot(eye.x-cx,eye.z-cz)>span*.09||cv!==version)&&(now-cAt>(cv<0?0:450)||S.force)){
      const t=span/cs*4;cx=Math.round(eye.x/t)*t;cz=Math.round(eye.z/t)*t;cv=version;cAt=now;
      cCam.matrixWorld.set(1,0,0,cx,0,0,1,top,0,-1,0,cz,0,0,0,1);cCam.matrixWorldInverse.copy(cCam.matrixWorld).invert();want|=256;
    }
    S.force=false;
  };
  S.flush=()=>{if(pending){toHeight.render(r,heights);pending=false;G.mCoverP.value.set(cx,cz,1/span,1);}};
  S.dispose=()=>{sm.render=draw;atlas.dispose();depth.dispose();cRT.dispose();cRT.depthTexture.dispose();heights.dispose();G.mCoverP.value.w=0;G.mShP.value.x=0;};
  return S;
}
