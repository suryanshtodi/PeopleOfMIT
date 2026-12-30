// Only these account operations cross the origin boundary. The game client
// cannot choose a backend path, send a query string or relay browser cookies.
const endpoints=new Set(['/status','/join','/leave','/account','/party','/intent','/confirm','/session-heartbeat','/realtime-token','/owner','/mission']);
const response=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store'}});
export function backend(env,url){
  if(!(env.PLAZA_ORIGIN_KEY?.length>=32&&env.PLAZA_REALTIME_SECRET?.length>=32))return null;
  try{
    const origin=new URL(env.API_ORIGIN);
    if(origin.origin===url.origin||origin.origin!==env.API_ORIGIN)return null;
    const local=origin.hostname==='127.0.0.1'&&url.hostname==='127.0.0.1';
    return origin.protocol==='https:'||local?origin:null;
  }catch{return null;}
}
export async function forward(request,env,url,allowed){
  if(!endpoints.has(url.pathname)||url.search||url.pathname==='/owner'&&!env.ACCOUNTS)return new Response('Not found',{status:404});
  const status=url.pathname==='/status';
  if(status?request.method!=='GET':request.method!=='POST'||!allowed||request.headers.get('x-plaza')!=='1'){
    return response({error:'Invalid request'},403);
  }
  const unavailable=()=>status?response({online:0,open:false}):response({error:'The multiplayer pilot is offline.'},503);
  if(env.ACCOUNTS){
    if(!env.PLAZA_PASSES||!(env.PLAZA_REALTIME_SECRET?.length>=32))return unavailable();
    if(!status&&Number(request.headers.get('content-length'))>4096)return response({},413);
    return env.ACCOUNTS.getByName('pilot').fetch(request);
  }
  const api=backend(env,url);
  if(!api)return unavailable();
  const headers=new Headers({'x-plaza':'1','x-plaza-origin-key':env.PLAZA_ORIGIN_KEY});
  for(const key of ['authorization','content-type','x-plaza-position']){
    if(request.headers.has(key))headers.set(key,request.headers.get(key));
  }
  try{
    const result=await fetch(new URL(url.pathname,api),{
      method:request.method,headers,body:request.body,redirect:'manual',signal:AbortSignal.timeout(4500)
    });
    if(result.status>=300&&result.status<400)return unavailable();
    if(!result.headers.get('content-type')?.includes('application/json'))return unavailable();
    return response(await result.json(),result.status);
  }catch{return unavailable();}
}
