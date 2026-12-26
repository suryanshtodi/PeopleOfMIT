const encoder=new TextEncoder();
const b64url=value=>btoa(String.fromCharCode(...new Uint8Array(value))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
export const unb64url=value=>Uint8Array.from(atob(value.replaceAll('-','+').replaceAll('_','/').padEnd(Math.ceil(value.length/4)*4,'=')),c=>c.charCodeAt(0));
export async function signed(claims,secret){
  const payload=b64url(encoder.encode(JSON.stringify(claims)));
  const key=await crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  return `${payload}.${b64url(await crypto.subtle.sign('HMAC',key,encoder.encode(payload)))}`;
}
export async function verify(token,secret,kind){
  if(typeof token!=='string'||token.length>4096)return null;
    const parts=token.split('.');if(parts.length!==2)return null;
    const [payload,signature]=parts;if(!payload||!signature)return null;
  try{
    const key=await crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['verify']);
    const okay=await crypto.subtle.verify('HMAC',key,unb64url(signature),encoder.encode(payload));if(!okay)return null;
    const claims=JSON.parse(new TextDecoder().decode(unb64url(payload)));
    return claims.kind===kind&&claims.exp>Date.now()&&claims.uid&&claims.room&&claims.epoch?claims:null;
  }catch{return null;}
}
