// Forward only pinned public GitHub archives and default-branch revision lookups.
import {gateway} from "../hosted/gateway.mjs";
import {session,github} from "../server/github.mjs";
const api=gateway("");
export default async function handler(req,res){
  const {owner,repo,ref}=req.query;
  if(req.method!=="GET" || ![owner,repo,ref].every(v=>typeof v==="string")
      || !/^[a-z\d-]+$/i.test(owner) || !/^[\w.-]+$/.test(repo) || [".",".."].includes(repo)
      || !/^(head|[a-f0-9]{40})$/.test(ref)){
    res.status(400).send("Invalid repository request.");return;
  }
  const auth=session(req);
  if(auth){
    res.setHeader("Cache-Control","private, no-store");
    try{
      const path="/repos/"+owner+"/"+repo;
      const result=await github(path+(ref==="head"?"/commits/HEAD":"/zipball/"+ref),auth.token);
      if(ref==="head" && result.ok)return res.json({sha:(await result.json()).sha});
      if(ref!=="head" && result.status===302){
        const url=new URL(result.headers.get("location"));
        if(url.protocol!=="https:" || url.hostname!=="codeload.github.com")return res.status(502).end();
        const archive=await fetch(url,{redirect:"error"});
        if(!archive.ok)return res.status(502).end();
        const chunks=[];let size=0;
        for await(const chunk of archive.body){
          size+=chunk.length;
          if(size>4*1024*1024)return res.status(413).send("Archive exceeds 4 MiB. Choose a local folder.");
          chunks.push(chunk);
        }
        res.setHeader("Content-Type","application/zip");return res.send(Buffer.concat(chunks));
      }
      return res.status(result.status>=400?result.status:502).send("GitHub repository unavailable. Check access or reconnect.");
    }catch{return res.status(502).send("GitHub archive unavailable.");}
  }
  const response=await api.fetch(new Request("https://benchslip.invalid/source/"+owner+"/"+repo+"/"+ref));
  const bytes=Buffer.from(await response.arrayBuffer());
  if(bytes.length>4*1024*1024){res.status(413).send("This archive exceeds the 4 MiB Vercel limit. Use a local folder.");return;}
  res.setHeader("Content-Type",response.headers.get("Content-Type")||"text/plain");
  res.setHeader("Cache-Control","no-store");
  res.status(response.status).send(bytes);
}
