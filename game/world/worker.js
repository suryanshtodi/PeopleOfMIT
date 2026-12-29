// Fetches and unpacks world meshes and textures away from the main thread.
async function mesh(url,solid){
  const res=await fetch(url);if(!res.ok)throw Error(res.status+' '+url);
  const buf=await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const v=new DataView(buf);if(v.getUint32(0,true)!==0x3154494d)throw Error('not a mesh: '+url);
  const n=v.getUint32(4,true),head=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,8,n))),at=8+n;
  // tight bounds per draw group, in normalised units
  for(const g of head.groups){const p=new Uint16Array(buf,at+g.off[0],g.nv*4),lo=[65535,65535,65535],hi=[0,0,0];
    for(let i=0;i<p.length;i+=4)for(let k=0;k<3;k++){const q=p[i+k];if(q<lo[k])lo[k]=q;if(q>hi[k])hi[k]=q;}
    g.box=[...lo,...hi].map(q=>q/65535);g.off=g.off.map(o=>o+at);}
  const cols=solid?columns(buf,head):null;
  return [{head,buf,cols},cols?[buf,cols.v.buffer,cols.start.buffer,cols.list.buffer]:[buf]];
}
async function gunzip(url){
  const res=await fetch(url);if(!res.ok)throw Error(res.status+' '+url);
  const buf=await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();return [buf,[buf]];
}
async function pixels(url){
  const res=await fetch(url);if(!res.ok)throw Error(res.status+' '+url);
  const bmp=await createImageBitmap(await res.blob(),{colorSpaceConversion:'none',premultiplyAlpha:'none'});
  const c=new OffscreenCanvas(bmp.width,bmp.height),x=c.getContext('2d',{willReadFrequently:true});x.drawImage(bmp,0,0);bmp.close();
  return x.getImageData(0,0,c.width,c.height);
}
/** Albedo as is, detail sheet unfolded to nx, ny, roughness, occlusion. Rows are flipped so v points up the wall. */
async function layer(base,px,half){
  const [c,n]=await Promise.all([pixels(base+'_c.webp'),pixels(base+'_n.webp')]);
  const a=new Uint8Array(px*px*4),b=new Uint8Array(half*half*4),w=half*2;
  if(c.width!==px||n.width!==w)throw Error('texture size '+base);
  const s=new Uint32Array(c.data.buffer),d=new Uint32Array(a.buffer);
  for(let y=0;y<px;y++)d.set(s.subarray((px-1-y)*px,(px-y)*px),y*px);
  for(let y=0;y<half;y++){const o=(half-1-y)*w,q=o+half*w;for(let x=0;x<half;x++){const i=(y*half+x)*4;
    b[i]=n.data[(o+x)*4];b[i+1]=n.data[(o+x+half)*4];b[i+2]=n.data[(q+x)*4];b[i+3]=n.data[(q+x+half)*4];}}
  return [{a,b},[a.buffer,b.buffer]];
}
/** Foliage card: colour from the left half, coverage from the right half, bottom row first. */
async function leaf(url,px){
  const m=await pixels(url),d=new Uint8Array(px*px*4),w=m.width;if(m.height!==px||w!==px*2)throw Error('card size '+url);
  for(let y=0;y<px;y++)for(let x=0,o=(px-1-y)*w*4,q=y*px*4;x<px;x++,o+=4,q+=4){d[q]=m.data[o];d[q+1]=m.data[o+1];d[q+2]=m.data[o+2];d[q+3]=m.data[o+px*4];}
  return [d,[d.buffer]];
}
/** Triangles of the near level in a coarse grid of vertical columns, for camera collision and dropping props. */
function columns(buf,head){
  const S=head.s,O=head.o,cell=2,tri={},nx=Math.max(1,Math.ceil(S/cell));let n=0;
  for(const g of head.groups)if(g.g!=='glow')n+=g.ni/3;
  const v=new Float32Array(n*9);let t=0;
  for(const g of head.groups){if(g.g==='glow')continue;
    const p=new Uint16Array(buf,g.off[0],g.nv*4),ix=new (g.wide?Uint32Array:Uint16Array)(buf,g.off[4],g.ni);
    for(let i=0;i<ix.length;i+=3){for(let k=0;k<3;k++){const q=ix[i+k]*4;v[t*9+k*3]=O[0]+p[q]/65535*S;v[t*9+k*3+1]=O[1]+p[q+1]/65535*S;v[t*9+k*3+2]=O[2]+p[q+2]/65535*S;}t++;}}
  const count=new Uint32Array(nx*nx+1),span=i=>{const a=i*9;return [Math.min(v[a],v[a+3],v[a+6]),Math.max(v[a],v[a+3],v[a+6]),Math.min(v[a+2],v[a+5],v[a+8]),Math.max(v[a+2],v[a+5],v[a+8])];};
  const cl=x=>Math.max(0,Math.min(nx-1,x|0));
  for(let pass=0;pass<2;pass++){
    if(pass){let sum=0;for(let i=0;i<=nx*nx;i++){const c=count[i];count[i]=sum;sum+=c;}tri.list=new Uint32Array(sum);tri.at=count.slice();}
    for(let i=0;i<t;i++){const [x0,x1,z0,z1]=span(i);
      for(let z=cl((z0-O[2])/cell);z<=cl((z1-O[2])/cell);z++)for(let x=cl((x0-O[0])/cell);x<=cl((x1-O[0])/cell);x++)if(pass)tri.list[tri.at[z*nx+x]++]=i;else count[z*nx+x]++;}}
  return {v,start:count,list:tri.list,nx,cell,x:O[0],z:O[2]};
}
onmessage=async e=>{
  const {id,op,args}=e.data;
  try{
    let out,move;
    if(op==='mesh')[out,move]=await mesh(...args);
    else if(op==='layer')[out,move]=await layer(...args);
    else if(op==='leaf')[out,move]=await leaf(...args);
    else if(op==='gunzip')[out,move]=await gunzip(args[0]);
    postMessage({id,out},move);
  }catch(err){postMessage({id,err:String(err.message||err)});}
};
