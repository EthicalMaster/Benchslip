import {build} from "esbuild";
import {execFileSync} from "node:child_process";
import {readFileSync,writeFileSync} from "node:fs";
const config={bundle:true,minify:true,write:false,legalComments:"inline"};
const js=await build({...config,entryPoints:["entry.tsx"],jsx:"automatic",define:{"process.env.NODE_ENV":'"production"'}});
writeFileSync("../app/web/app.js",readFileSync("audit.js","utf8")+"\n"+js.outputFiles[0].text);
execFileSync("node",["node_modules/@tailwindcss/cli/dist/index.mjs","-i","glass.css","-o",".glass.css","--minify"]);
const css=await build({...config,entryPoints:[".glass.css"],loader:{".webp":"dataurl"}});
writeFileSync("../app/web/style.css",readFileSync("audit.css","utf8")+"\n"+css.outputFiles[0].text);
