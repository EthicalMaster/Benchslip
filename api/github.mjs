import {randomBytes,createHash} from "node:crypto";
import {env,session,writeCookie,clearCookie,read} from "../server/github.mjs";
export default async function handler(req,res){
  res.setHeader("Cache-Control","private, no-store");
  res.setHeader("Referrer-Policy","no-referrer");
  const op=req.query.op, auth=session(req);
  const configured=Boolean(env.GITHUB_APP_CLIENT_ID && env.GITHUB_APP_CLIENT_SECRET && env.GITHUB_APP_SLUG && env.BENCHSLIP_SESSION_KEY && env.BENCHSLIP_ORIGIN);
  try{
    if(op==="logout" && req.method==="POST"){
      if(req.headers.origin!==env.BENCHSLIP_ORIGIN)return res.status(403).end();
      res.setHeader("Set-Cookie",clearCookie("session"));return res.json({ok:true});
    }
    if(req.method!=="GET")return res.status(405).end();
    if(op==="status")return res.json({configured,user:auth?{id:auth.id,login:auth.login}:null,install:configured?"https://github.com/apps/"+encodeURIComponent(env.GITHUB_APP_SLUG)+"/installations/new":null});
    if(!configured && op!=="checks")return res.status(503).json({error:"The owner must register Benchslip with GitHub to enable sign-in."});
    const callback=env.BENCHSLIP_ORIGIN+"/api/github?op=callback";
    if(op==="login"){
      const state=randomBytes(24).toString("hex"), verifier=randomBytes(48).toString("base64url");
      res.setHeader("Set-Cookie",writeCookie("login",{state,verifier},600));
      const params=new URLSearchParams({client_id:env.GITHUB_APP_CLIENT_ID,redirect_uri:callback,state,code_challenge_method:"S256",code_challenge:createHash("sha256").update(verifier).digest("base64url")});
      return res.redirect(302,"https://github.com/login/oauth/authorize?"+params);
    }
    if(op==="callback"){
      const flow=session(req,"login");
      res.setHeader("Set-Cookie",clearCookie("login"));
      if(!flow||flow.state!==req.query.state||typeof req.query.code!=="string")return res.status(400).send("GitHub sign-in was cancelled or expired. Return to Benchslip and reconnect.");
      const response=await fetch("https://github.com/login/oauth/access_token",{method:"POST",headers:{Accept:"application/json"},body:new URLSearchParams({client_id:env.GITHUB_APP_CLIENT_ID,client_secret:env.GITHUB_APP_CLIENT_SECRET,code:req.query.code,code_verifier:flow.verifier,redirect_uri:callback})});
      const token=await response.json();
      if(!response.ok || !token.access_token)return res.status(401).send("GitHub sign-in expired. Return to Benchslip and reconnect.");
      const user=await read("/user",token.access_token);
      res.setHeader("Set-Cookie",[clearCookie("login"),writeCookie("session",{id:user.id,login:user.login,token:token.access_token},Math.min(token.expires_in||28800,28800))]);
      return res.redirect(302,"/");
    }
    if(!auth && op!=="checks")return res.status(401).json({error:"Sign in with GitHub to continue."});
    const page=Number(req.query.page||1);
    if(!Number.isSafeInteger(page)||page<1)return res.status(400).end();
    if(op==="installations"){
      const data=await read("/user/installations?per_page=100&page="+page,auth.token);
      return res.json({items:data.installations.map(x=>({id:x.id,name:x.account.login})),more:page*100<data.total_count});
    }
    if(op==="repos" && /^\d+$/.test(req.query.installation)){
      const data=await read("/user/installations/"+req.query.installation+"/repositories?per_page=100&page="+page,auth.token);
      return res.json({items:data.repositories.map(x=>({name:x.full_name})),more:page*100<data.total_count});
    }
    if(op==="checks" && /^[\w-]+\/[\w.-]+$/.test(req.query.repo) && /^[a-f0-9]{40}$/.test(req.query.sha)){
      const data=await read("/repos/"+req.query.repo+"/commits/"+req.query.sha+"/check-runs?per_page=100&page="+page,auth?.token);
      return res.json({items:data.check_runs.map(x=>({id:x.id,name:x.name,status:x.conclusion||x.status,app:x.app?.name})),more:page*100<data.total_count});
    }
    return res.status(400).json({error:"Unknown connection operation."});
  }catch(e){return res.status(e.status>=400&&e.status<600?e.status:502).json({error:"GitHub could not complete the request. Check your connection and repository access."});}
}
