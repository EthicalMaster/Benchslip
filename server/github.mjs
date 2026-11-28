import {createCipheriv,createDecipheriv,createHash,randomBytes} from "node:crypto";
export const env=process.env;
const cookieName=name=>"__Host-bs-"+name;
export function writeCookie(name,data,seconds){
  const key=createHash("sha256").update(env.BENCHSLIP_SESSION_KEY).digest();
  const iv=randomBytes(12),cipher=createCipheriv("aes-256-gcm",key,iv);
  cipher.setAAD(Buffer.from(name));
  const body=Buffer.concat([cipher.update(JSON.stringify({...data,expires:Date.now()+seconds*1000})),cipher.final()]);
  return cookieName(name)+"="+Buffer.concat([iv,cipher.getAuthTag(),body]).toString("base64url")+"; Max-Age="+seconds+"; HttpOnly; SameSite=Lax; Secure; Path=/";
}
export function clearCookie(name){return cookieName(name)+"=; Max-Age=0; HttpOnly; SameSite=Lax; Secure; Path=/";}
export function session(req,name="session"){
  try{
    const part=(req.headers.cookie||"").split(/;\s*/).find(p=>p.startsWith(cookieName(name)+"="));
    const bytes=Buffer.from(part.split("=")[1],"base64url");
    const key=createHash("sha256").update(env.BENCHSLIP_SESSION_KEY).digest();
    const dec=createDecipheriv("aes-256-gcm",key,bytes.subarray(0,12));
    dec.setAAD(Buffer.from(name));dec.setAuthTag(bytes.subarray(12,28));
    const data=JSON.parse(Buffer.concat([dec.update(bytes.subarray(28)),dec.final()]));
    return data.expires>Date.now()?data:null;
  }catch{return null;}
}
export function github(path,token){
  return fetch("https://api.github.com"+path,{redirect:"manual",headers:{...(token?{Authorization:"Bearer "+token}:{}),Accept:"application/vnd.github+json","User-Agent":"Benchslip"}});
}
export async function read(path,token){
  const r=await github(path,token);
  if(!r.ok)throw Object.assign(Error("GitHub denied the request or the resource is unavailable."),{status:r.status});
  return r.json();
}
