import {useEffect, useRef, useState} from "react";
import {createPortal} from "react-dom";
import {Layers, SlidersHorizontal, Sun, Moon, Home, History, CircleHelp, X} from "lucide-react";
import {gsap} from "gsap";
import {useGSAP} from "@gsap/react";

gsap.registerPlugin(useGSAP);
const presets = {
  Clear: {blur:8,opacity:0.12,saturation:1.1,edge:0.8},
  Frosted: {blur:22,opacity:0.30,saturation:1.2,edge:0.6},
  Solid: {blur:32,opacity:0.86,saturation:1,edge:0.35},
};
const defaults={...presets.Frosted,tint:"#eadbc7",dark:false};
const ranges=[
  ["blur","Blur",0,40,1],["opacity","Opacity",0.08,0.9,0.01],
  ["saturation","Saturation",0.5,2,0.05],["edge","Edge light",0,1,0.05],
] as const;
function restore(){
  const result={...defaults};
  try {
    const saved=JSON.parse(localStorage.getItem("benchslip.glass")||"{}");
    for(const [key,,min,max] of ranges) if(Number.isFinite(saved[key]))result[key]=Math.min(max,Math.max(min,saved[key]));
    if(/^#[a-f0-9]{6}$/i.test(saved.tint))result.tint=saved.tint;
    result.dark=saved.dark===true;
  }catch{}
  return result;
}
export default function AdjustableGlassDashboard(){
  const [material,setMaterial]=useState(restore);
  const dialog=useRef<HTMLDialogElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  useEffect(()=>{
    const root=document.documentElement;
    root.dataset.theme=material.dark?"dark":"light";
    for(const [key] of ranges)root.style.setProperty("--"+key,String(material[key])+(key==="blur"?"px":""));
    root.style.setProperty("--tint",material.tint);
    try{localStorage.setItem("benchslip.glass",JSON.stringify(material));}catch{}
  },[material]);
  useGSAP(()=>{
    const motion=gsap.matchMedia();
    motion.add("(prefers-reduced-motion: no-preference)",()=>{gsap.from(".topbar,.dock,.surface",{y:7,duration:.38,stagger:.05,clearProps:"transform"});});
    return ()=>motion.revert();
  },[]);
  return <>
    {createPortal(<Layers size={22}/>,document.getElementById("brand-mark")!)}
    {[Home,History,CircleHelp].map((Icon,i)=>createPortal(<Icon size={18} aria-hidden="true"/>,document.querySelectorAll("nav button")[i],String(i)))}
    <button ref={trigger} onClick={()=>dialog.current?.showModal()}><SlidersHorizontal size={16}/>Adjust glass</button>
    <button aria-label={material.dark?"Use light theme":"Use dark theme"} onClick={()=>setMaterial({...material,dark:!material.dark})}>{material.dark?<Sun size={17}/>:<Moon size={17}/>}</button>
    <dialog ref={dialog} aria-labelledby="appearance-title" onClose={()=>trigger.current?.focus()} onClick={e=>{if(e.target===dialog.current)dialog.current?.close();}}>
      <div className="material-controls">
        <div className="material-title"><h2 id="appearance-title">Glass appearance</h2><button aria-label="Close settings" onClick={()=>dialog.current?.close()}><X size={17}/></button></div>
        <div className="material-sample glass"><Layers/>Live material preview</div>
        <div className="preset-row">{Object.entries(presets).map(([name,value])=><button key={name} onClick={()=>setMaterial({...material,...value})}>{name}</button>)}</div>
        {ranges.map(([key,label,min,max,step])=><label key={key}>{label}<output>{key==="blur"?material.blur+" px":Math.round(material[key]*100)+"%"}</output><input type="range" min={min} max={max} step={step} value={material[key]} onChange={e=>setMaterial({...material,[key]:Number(e.target.value)})}/></label>)}
        <label>Glass tint<input type="color" value={material.tint} onChange={e=>setMaterial({...material,tint:e.target.value})}/></label>
        <button onClick={()=>setMaterial({...defaults,dark:material.dark})}>Reset appearance</button>
      </div>
    </dialog>
  </>;
}
