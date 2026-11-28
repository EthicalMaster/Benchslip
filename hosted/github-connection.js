"use strict";
window.benchslipAccount=(async()=>{
  const box=document.querySelector("#github-connection");
  const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
  function link(text,href){const a=el("a",text);a.href=href;return a;}
  function select(label){const wrap=el("label",label),s=document.createElement("select");wrap.append(s);box.append(wrap);return s;}
  function option(s,label,value){s.add(new Option(label,value));}
  async function api(op,params={}){
    const r=await fetch("/api/github?"+new URLSearchParams({op,...params}),{cache:"no-store"});
    const data=await r.json();
    if(!r.ok)throw Error(data.error||"GitHub unavailable.");
    return data;
  }
  async function pages(op,params){
    const items=[];
    for(let page=1;;page++){
      const data=await api(op,{...params,page});
      items.push(...data.items);
      if(!data.more)return items;
    }
  }
  const status=await api("status");
  const notice=el("p","");notice.setAttribute("role","status");box.append(notice);
  if(status.user){
    notice.textContent="Signed in as "+status.user.login;
    box.append(link("Grant repository access",status.install));
    const out=el("button","Sign out");out.type="button";out.onclick=async()=>{
      if((await fetch("/api/github?op=logout",{method:"POST"})).ok)location.replace("/");
    };box.append(out);
    const repos=select("Connected repository");
    option(repos,"Choose a repository","");
    repos.onchange=()=>{
      if(!repos.value)return;
      document.querySelector("#useRepo").click();
      document.querySelector("#source").value="https://github.com/"+repos.value;
      document.querySelector("#github-results").replaceChildren();
    };
    (async()=>{
      const installations=await pages("installations",{});
      for(const install of installations)for(const repo of await pages("repos",{installation:install.id}))option(repos,repo.name,repo.name);
      if(repos.length===1)notice.textContent+=" · Grant repository access, then reload.";
    })().catch(e=>notice.textContent=e.message);
  }else if(status.configured){box.append(link("Sign in with GitHub","/api/github?op=login"));}
  else notice.textContent="GitHub sign-in awaits owner setup. Public repository checks are available below.";
  const load=el("button","List checks for this repository");load.type="button";box.append(load);
  const results=el("div","");results.id="github-results";box.append(results);
  document.querySelector("#source").addEventListener("input",()=>results.replaceChildren());
  load.onclick=async()=>{
    results.replaceChildren();load.disabled=true;
    try{
      const source=document.querySelector("#source").value.trim();
      const match=/^https:\/\/github\.com\/([\w-]+\/[\w.-]+?)\/?$/.exec(source);
      if(!match)throw Error("Choose a connected repository or enter a public GitHub URL.");
      const repo=match[1].replace(/\.git$/,"");
      const head=await fetch("/api/source?"+new URLSearchParams({owner:repo.split("/")[0],repo:repo.split("/")[1],ref:"head"}),{cache:"no-store"});
      if(!head.ok)throw Error("Repository unavailable. Check the URL and access.");
      const {sha}=await head.json();
      const checks=await pages("checks",{repo,sha});
      results.append(el("p",repo+" · "+sha.slice(0,8)));
      if(!checks.length){results.append(el("p","GitHub has no check runs for this revision."));return;}
      const wrap=el("label","Available GitHub checks"),choices=el("select","");
      wrap.append(choices);results.append(wrap);
      const detail=el("p","");results.append(detail);
      checks.forEach((check,index)=>option(choices,check.name+" · "+check.app,String(index)));
      choices.onchange=()=>{const check=checks[Number(choices.value)];detail.replaceChildren(el("strong",check.status+" "),link("View check on GitHub","https://github.com/"+repo+"/runs/"+check.id));};
      choices.onchange();
    }catch(e){results.replaceChildren(el("p",e.message));}finally{load.disabled=false;}
  };
  return status.user?.id||null;
})();
