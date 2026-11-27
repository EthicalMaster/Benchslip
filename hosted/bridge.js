"use strict";
(() => {
  const db = new Promise((resolve,reject) => {
    const req = indexedDB.open("benchslip-hosted",1);
    req.onupgradeneeded = () => req.result.createObjectStore("reports",{keyPath:"report.id"});
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(Error("Enable browser storage to save audit reports."));
  });
  async function store(method,arg) {
    const tx=(await db).transaction("reports",method==="put"?"readwrite":"readonly");
    const req=tx.objectStore("reports")[method](...(arg===undefined?[]:[arg]));
    return new Promise((resolve,reject)=>{
      tx.oncomplete=()=>resolve(req.result);
      tx.onabort=tx.onerror=()=>reject(Error("Browser storage is unavailable or full."));
    });
  }
  const ordered=async()=>(await store("getAll")).map(v=>v.report).sort((a,b)=>b.started.localeCompare(a.started));
  let state={state:"idle",stage:"Ready"}, active, worker;
  async function request(url,signal) {
    const r=await fetch(url,{signal,cache:"no-store"});
    if(!r.ok) throw Error((await r.text()).slice(0,250) || "Request failed");
    return r;
  }
  async function compute(params,archive,signal) {
    const w=new Worker("./runner.js");
    worker=w;
    return new Promise((resolve,reject)=>{
      const done=(value,failed)=>{
        clearTimeout(timeout); signal?.removeEventListener("abort",cancel); w.terminate();
        if(worker===w) worker=null;
        failed?reject(Error(value)):resolve(value);
      };
      const cancel=()=>done("Audit cancelled.",true);
      const timeout=setTimeout(()=>done("Browser audit exceeded three minutes. Try a smaller repository.",true),180000);
      signal?.addEventListener("abort",cancel,{once:true});
      w.onerror=e=>done(e.message,true);
      w.onmessage=({data})=>done(data.error||data.result,!!data.error);
      w.postMessage({params,archive},archive?[archive]:[]);
    });
  }
  async function run(data,signal) {
    const match=/^https:\/\/github\.com\/([\w-]+)\/([\w.-]+?)\/?$/.exec(data.source.trim());
    if(!match) throw Error("Enter a public GitHub repository URL.");
    const repo=(match[1]+"/"+match[2].replace(/\.git$/,"")).toLowerCase();
    const previous=(await ordered()).find(r=>r.project===repo && r.profile===data.profile && !r.parent)||{};
    const {sha}=await (await request("/source/"+repo+"/head",signal)).json();
    if(!/^[a-f0-9]{40}$/.test(sha)) throw Error("Invalid GitHub revision.");
    if(data.changedOnly && previous.revision===sha) return {state:"done",stage:"Repository is current",id:previous.id};
    state.stage="Downloading pinned source";
    const archive=await (await request("/source/"+repo+"/"+sha,signal)).arrayBuffer();
    state.stage="Checking source in browser";
    const result=await compute({repo,sha,previous,profile:data.profile},archive,signal);
    await store("put",result);
    return {state:"done",stage:"Report saved",id:result.report.id};
  }
  window.benchslipHosted=async(path,data)=>{
    if(path==="settings") return JSON.parse(localStorage.getItem("benchslip.settings")||"{}");
    if(path==="engines") return {};
    if(path==="history") return ordered();
    if(path.startsWith("report/")) return store("get",path.slice(7));
    if(path==="state") return state;
    if(path==="cancel"){active?.abort();return {};}
    if(path==="run"){
      if(active) throw Error("An audit is already running.");
      localStorage.setItem("benchslip.settings",JSON.stringify({source:data.source,profile:data.profile}));
      active=new AbortController();state={state:"running",stage:"Checking GitHub revision"};
      run(data,active.signal).then(s=>state=s).catch(e=>state={state:"error",stage:e.message}).finally(()=>active=null);
      return {};
    }
    if(path==="replay"){
      const original=(await store("get",data.id)).report;
      const previous=original.previous?(await store("get",original.previous))?.report||{}:{};
      const result=await compute({original,previous,kind:data.kind,xml:data.xml});
      await store("put",result);return {id:result.report.id};
    }
    throw Error("Unknown operation.");
  };
  const watch=document.querySelector("#watch");
  watch.checked=localStorage.getItem("benchslip.watch")==="yes";
  watch.onchange=()=>localStorage.setItem("benchslip.watch",watch.checked?"yes":"no");
  const release=document.querySelector("#release");
  release.textContent="Web edition · "+location.pathname.split("/")[2].slice(0,8)+" · History saved in this browser";
  async function update(){
    if(active||worker||document.hidden)return;
    try{
      const {sha}=await (await request("/version")).json();
      if(sha!==location.pathname.split("/")[2] && !document.querySelector("input:focus, select:focus")) location.replace("/v/"+sha+"/");
    }catch{/* Keep the current release available when GitHub is unavailable. */}
  }
  setInterval(update,120000);
})();
