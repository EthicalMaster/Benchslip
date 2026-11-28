"use strict";
(() => {
  const account=Promise.resolve(window.benchslipAccount).then(id=>id?":"+id:"");
  const db = account.then(suffix=>new Promise((resolve,reject) => {
    const req = indexedDB.open("benchslip-hosted"+suffix,2);
    req.onupgradeneeded = () => {
      if (!req.result.objectStoreNames.contains("reports")) req.result.createObjectStore("reports",{keyPath:"report.id"});
      req.result.createObjectStore("directories",{keyPath:"id"});
    };
    req.onblocked = () => reject(Error("Close other Benchslip tabs and reload to update folder history."));
    req.onsuccess = () => {req.result.onversionchange=()=>req.result.close();resolve(req.result);};
    req.onerror = () => reject(Error("Enable browser storage to save audit reports."));
  }));
  async function store(method,arg,table="reports") {
    const tx=(await db).transaction(table,method==="put"?"readwrite":"readonly");
    const req=tx.objectStore(table)[method](...(arg===undefined?[]:[arg]));
    return new Promise((resolve,reject)=>{
      tx.oncomplete=()=>resolve(req.result);
      tx.onabort=tx.onerror=()=>reject(Error("Browser storage is unavailable or full."));
    });
  }
  const ordered=async()=>(await store("getAll")).map(v=>v.report).sort((a,b)=>b.started.localeCompare(a.started));
  let state={state:"idle",stage:"Ready"}, active, worker;
  let selection=null, picking=false;
  const folderFiles=document.querySelector("#folderFiles"), source=document.querySelector("#source");
  const useRepo=document.querySelector("#useRepo");
  async function directoryId(handle) {
    const identify=async()=>{
      const rows=await store("getAll",undefined,"directories");
      for(const row of rows){
        if(await handle.isSameEntry(row.handle))return row.id;
      }
      const id=crypto.randomUUID();
      await store("put",{id,handle},"directories");
      return id;
    };
    return navigator.locks ? navigator.locks.request("benchslip.directory",identify) : identify();
  }
  async function selectFolder(name,handle,files) {
    let id=crypto.randomUUID(), remembered=false;
    if(handle){
      try{id=await directoryId(handle);remembered=true;}catch{/* Snapshot stays usable without persistent handles. */}
    }
    selection={name,handle,files,id};
    source.value=name;
    document.querySelector("#sourceLabel").textContent="Selected local folder";
    source.readOnly=true;
    useRepo.hidden=false;
    document.querySelector("#watch").disabled=!handle;
    if(!handle){document.querySelector("#watch").checked=false;document.querySelector("#watch").disabled=true;}
    document.querySelector("#stage").textContent=remembered?"Folder linked to its audit history in this browser.":"Folder selected for this session.";
  }
  document.querySelector("#chooseFolder").onclick=async()=>{
    if(active)return;
    if (!window.showDirectoryPicker) {folderFiles.click();return;}
    if(picking)return;
    picking=true;
    try {const handle=await showDirectoryPicker({mode:"read"});await selectFolder(handle.name,handle,null);}
    catch(e){if(e.name!=="AbortError")folderFiles.click();}
    finally{picking=false;}
  };
  folderFiles.onchange=()=>{
    const files=Array.from(folderFiles.files);
    if(files.length) selectFolder(files[0].webkitRelativePath.split("/")[0],null,files);
  };
  useRepo.onclick=()=>{
    if(active)return;
    selection=null;document.querySelector("#sourceLabel").textContent="Public GitHub repository";document.querySelector("#watch").disabled=false;source.value="";source.readOnly=false;folderFiles.value="";useRepo.hidden=true;source.focus();
  };
  async function readFolder(selected,signal) {
    const entries=[];let bytes=0,visited=0;
    const ignored=new Set(["node_modules","venv","__pycache__","dist","build","coverage","backups","data","logs","reports"]);
    const skipDir=n=>ignored.has(n.toLowerCase()) || n.startsWith(".") && n!==".github";
    function count(){signal.throwIfAborted();if(++visited>30000)throw Error("Folder exceeds 30,000 entries.");}
    function add(path,file){
      if(path.split("/").some(p=>!p || p===".." || p==="." || p.includes("\\")))throw Error("Unsupported file path.");
      const name=file.name.toLowerCase();
      if(name.startsWith(".env")||/\.(key|pem|p12|pfx)$/.test(name))return;
      bytes+=file.size;
      if(file.size>8*1024*1024 || bytes>32*1024*1024 || entries.length>=3000)throw Error("Select a smaller source folder (3,000 files, 8 MiB per file, 32 MiB total).");
      entries.push({path,file});
    }
    async function visit(dir,prefix){
      for await (const [name,entry] of dir.entries()){
        count();
        if(entry.kind==="directory"){if(!skipDir(name))await visit(entry,prefix+name+"/");}
        else add(prefix+name,await entry.getFile());
      }
    }
    if(selected.handle)await visit(selected.handle,"");
    else for(const file of selected.files){
      count();const parts=file.webkitRelativePath.split("/").slice(1);
      if(!parts.slice(0,-1).some(skipDir))add(parts.join("/"),file);
    }
    return entries;
  }
  async function request(url,signal) {
    const r=await fetch(url,{signal,cache:"no-store"});
    if(!r.ok) throw Error((await r.text()).slice(0,250) || "Request failed");
    return r;
  }
  async function compute(params,archive,signal,files) {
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
      w.postMessage({params,archive,files},archive?[archive]:[]);
    });
  }
  async function run(data,signal) {
    const purpose=window.benchslipTeam.purpose();
    if(selection){
      const selected=selection;
      const repo="folder:"+selected.id;
      const previous=(await ordered()).find(r=>r.project===repo && r.profile===data.profile && (r.purpose||"general")===purpose && !r.parent)||{};
      state.stage="Reading selected folder";
      const files=await readFolder(selected,signal);
      const result=await compute({folder:true,repo,sha:null,profile:data.profile,previous,purpose},null,signal,files);
      result.report.project_name=selected.name;
      if(data.changedOnly && previous.snapshot===result.report.snapshot)return {state:"done",stage:"Folder is current",id:previous.id};
      await store("put",result);
      return {state:"done",stage:"Report saved",id:result.report.id};
    }
    const match=/^https:\/\/github\.com\/([\w-]+)\/([\w.-]+?)\/?$/.exec(data.source.trim());
    if(!match) throw Error("Enter a public GitHub repository URL.");
    const repo=(match[1]+"/"+match[2].replace(/\.git$/,"")).toLowerCase();
    const previous=(await ordered()).find(r=>r.project===repo && r.profile===data.profile && (r.purpose||"general")===purpose && !r.parent)||{};
    const {sha}=await (await request("/source/"+repo+"/head",signal)).json();
    if(!/^[a-f0-9]{40}$/.test(sha)) throw Error("Invalid GitHub revision.");
    if(data.changedOnly && !purpose.startsWith("team:") && previous.revision===sha) return {state:"done",stage:"Repository is current",id:previous.id};
    let pinnedCI;
    if(data.changedOnly && previous.revision===sha && purpose.startsWith("team:")){
      pinnedCI=await window.benchslipTeam.checks(repo,sha,signal);
      if(JSON.stringify(pinnedCI)===JSON.stringify(previous.team_ci))return {state:"done",stage:"Source and CI are current",id:previous.id};
    }
    state.stage="Downloading pinned source";
    const archive=await (await request("/source/"+repo+"/"+sha,signal)).arrayBuffer();
    state.stage="Checking source in browser";
    const [result, ci]=await Promise.all([
      compute({repo,sha,previous,profile:data.profile,purpose},archive,signal),
      pinnedCI || (purpose.startsWith("team:") ? window.benchslipTeam.checks(repo,sha,signal) : null)
    ]);
    if(ci) result.report.team_ci=ci;
    await store("put",result);
    return {state:"done",stage:"Report saved",id:result.report.id};
  }
  window.benchslipHosted=async(path,data)=>{
    if(path==="settings") return JSON.parse(localStorage.getItem("benchslip.settings"+await account)||"{}");
    if(path==="engines") return {};
    if(path==="history") return ordered();
    if(path.startsWith("report/")) return store("get",path.slice(7));
    if(path==="state") {
      if(state.state==="idle"){
        const latest=(await ordered())[0];
        if(latest && state.state==="idle") state={state:"done",stage:"Last saved report",id:latest.id};
      }
      return state;
    }
    if(path==="cancel"){active?.abort();return {};}
    if(path==="run"){
      if(active) throw Error("An audit is already running.");
      if(picking)throw Error("Wait for folder selection to finish.");
      if(!selection)localStorage.setItem("benchslip.settings"+await account,JSON.stringify({source:data.source,profile:data.profile}));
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
  document.querySelector("#workflow").onclick=()=>{
    const sha=location.pathname.split("/")[2];
    if(!/^[a-f0-9]{40}$/.test(sha))return;
    const yaml=[
      "name: Benchslip audit","on: [push, pull_request, workflow_dispatch]",
      "permissions:","  contents: read","jobs:","  audit:",
      "    uses: EthicalMaster/Benchslip/.github/workflows/repository-audit.yml@"+sha,
      ""
    ].join("\n");
    const url=URL.createObjectURL(new Blob([yaml],{type:"text/yaml"}));
    const link=document.createElement("a");link.href=url;link.download="benchslip.yml";link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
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
      if(!selection && !active && !worker && sha!==location.pathname.split("/")[2] && !document.querySelector("input:focus, select:focus")) location.replace("/v/"+sha+"/");
    }catch{/* Keep the current release available when GitHub is unavailable. */}
  }
  setInterval(update,120000);
})();
