// Serve only verified main-branch builds. All application assets are pinned together.
const project="EthicalMaster/Benchslip";
const assets={"barlow.woff":"app/web/barlow.woff","barlow-semibold.woff":"app/web/barlow-semibold.woff","Barlow-LICENSE.txt":"app/web/Barlow-LICENSE.txt","workbench.css":"app/web/workbench.css","team.js":"hosted/team.js","index.html":"hosted/index.html","bridge.js":"hosted/bridge.js","runner.js":"hosted/runner.js","adapter.py":"hosted/adapter.py","app.js":"app/web/app.js","style.css":"app/web/style.css","Benchslip.pyz":"Benchslip.pyz"};
const types={woff:"font/woff",txt:"text/plain",html:"text/html; charset=utf-8",js:"application/javascript",css:"text/css",py:"text/plain",pyz:"application/octet-stream"};
const headers={"User-Agent":"Benchslip-Web","Accept":"application/vnd.github+json"};
let version,checked=0;
async function latest(fallback){
  if(Date.now()-checked<60000 && version)return version;
  try{
    const r=await fetch("https://api.github.com/repos/"+project+"/actions/workflows/verify.yml/runs?branch=main&event=push&status=success&per_page=1",{headers});
    if(!r.ok)throw Error();
    const sha=(await r.json()).workflow_runs[0]?.head_sha;
    if(!/^[a-f0-9]{40}$/.test(sha))throw Error();
    const probe=await fetch("https://raw.githubusercontent.com/"+project+"/"+sha+"/hosted/index.html",{method:"HEAD"});
    if(probe.ok)version=sha;
  }catch{/* Use the last verified release. */}
  checked=Date.now(); return version||fallback;
}
export function gateway(fallback){
  return {async fetch(request){
    try{
      const path=new URL(request.url).pathname;
      if(request.method!=="GET")return new Response("Method unavailable",{status:405});
      if(path==="/"||path==="/version"){
        const sha=await latest(fallback);
        return path==="/"?new Response(null,{status:302,headers:{location:"/v/"+sha+"/","cache-control":"no-store"}}):Response.json({sha},{headers:{"cache-control":"no-store"}});
      }
      const asset=/^\/v\/([a-f0-9]{40})\/([\w.-]*)$/.exec(path);
      if(asset){
        if(asset[1]!==fallback && asset[1]!==version){
          const endpoint="https://api.github.com/repos/"+project+"/actions/workflows/verify.yml/runs?branch=main&event=push&status=success&per_page=1&head_sha="+asset[1];
          const verified=await fetch(endpoint,{headers});
          if(!verified.ok || !(await verified.json()).workflow_runs?.some(run=>run.head_sha===asset[1]))return new Response("Open the latest verified release.",{status:403});
        }
        const file=asset[2]||"index.html";
        if(!Object.hasOwn(assets,file))return new Response("Unknown file",{status:404});
        const r=await fetch("https://raw.githubusercontent.com/"+project+"/"+asset[1]+"/"+assets[file]);
        if(!r.ok)return new Response("Release unavailable. Reopen the dashboard.",{status:503});
        return new Response(r.body,{headers:{"content-type":types[file.split(".").pop()],"x-content-type-options":"nosniff","cache-control":"private, max-age=3600","referrer-policy":"no-referrer"}});
      }
      const source=/^\/source\/([a-z\d-]+)\/([\w.-]+)\/(head|[a-f0-9]{40})$/i.exec(path);
      if(!source||[".",".."].includes(source[2]))return new Response("Page unavailable",{status:404});
      const repo=source[1]+"/"+source[2],head=source[3]==="head";
      const url=head?"https://api.github.com/repos/"+repo+"/commits/HEAD":"https://codeload.github.com/"+repo+"/zip/"+source[3];
      const r=await fetch(url,{headers,redirect:"manual"});
      if(!r.ok)return new Response("GitHub returned HTTP "+r.status+". Check repository access or retry after the rate limit resets.",{status: r.status===404?404:502});
      if(head)return Response.json({sha:(await r.json()).sha},{headers:{"cache-control":"no-store"}});
      const reader=r.body.getReader(),chunks=[];let size=0;
      while(true){const {value,done}=await reader.read();if(done)break;size+=value.length;if(size>16*1024*1024){await reader.cancel();return new Response("Archive exceeds 16 MiB. Use the desktop runner.",{status:413});}chunks.push(value);}
      return new Response(new Blob(chunks),{headers:{"content-type":"application/zip"}});
    }catch{return new Response("Unable to reach GitHub. Retry shortly.",{status:503});}
  }};
}
