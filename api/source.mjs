// Forward only pinned public GitHub archives and default-branch revision lookups.
import {gateway} from "../hosted/gateway.mjs";
const api=gateway("");
export default async function handler(req,res){
  const {owner,repo,ref}=req.query;
  if(req.method!=="GET" || ![owner,repo,ref].every(v=>typeof v==="string")
      || !/^[a-z\d-]+$/i.test(owner) || !/^[\w.-]+$/.test(repo) || [".",".."].includes(repo)
      || !/^(head|[a-f0-9]{40})$/.test(ref)){
    res.status(400).send("Invalid repository request.");return;
  }
  const response=await api.fetch(new Request("https://benchslip.invalid/source/"+owner+"/"+repo+"/"+ref));
  const bytes=Buffer.from(await response.arrayBuffer());
  if(bytes.length>4*1024*1024){res.status(413).send("This archive exceeds the 4 MiB Vercel limit. Use a local folder.");return;}
  res.setHeader("Content-Type",response.headers.get("Content-Type")||"text/plain");
  res.setHeader("Cache-Control","no-store");
  res.status(response.status).send(bytes);
}
