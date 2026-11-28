// Parse text only. Project modules and configuration are never imported.
self.parseSource = (path, source) => {
  try {
    if (/\.(tsx?|jsx)$/i.test(path)) {
      if (!self.ts) importScripts("https://cdn.jsdelivr.net/npm/typescript@5.9.3/lib/typescript.js");
      const file=ts.createSourceFile(path,source,ts.ScriptTarget.Latest,true);
      const issue=file.parseDiagnostics[0];
      if(issue) return JSON.stringify({status:"fail",detail:"Syntax error.",line:file.getLineAndCharacterOfPosition(issue.start || 0).line+1});
    } else {
      if (!self.acorn) importScripts("https://cdn.jsdelivr.net/npm/acorn@8.15.0/dist/acorn.js");
      const parse=sourceType=>acorn.parse(source,{ecmaVersion:"latest",sourceType,allowHashBang:true,allowReturnOutsideFunction:sourceType==="script"});
      if (/\.mjs$/i.test(path)) parse("module");
      else if (/\.cjs$/i.test(path)) parse("script");
      else {try {parse("script");} catch {parse("module");}}
    }
    return JSON.stringify({status:"pass",detail:"Parsed syntax.",line:0});
  } catch(e) {
    const syntax=e instanceof SyntaxError;
    return JSON.stringify({status:syntax?"fail":"error",detail:syntax?"Syntax error.":"Parser unavailable. Retry with internet access.",line:e.loc?.line||0});
  }
};
// Each audit uses an isolated worker. Cancelling terminates the runtime.
self.onmessage = async ({data}) => {
  try {
    const base = new URL(".", self.location.href);
    const cdn = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
    importScripts(cdn + "pyodide.js");
    const py = await loadPyodide({indexURL:cdn});
    await py.loadPackage("sqlite3");
    async function get(name) {
      const response = await fetch(new URL(name,base));
      if (!response.ok) throw Error("Unable to load " + name);
      return response;
    }
    const archive = await (await get("Benchslip.pyz")).arrayBuffer();
    py.unpackArchive(new Uint8Array(archive),"zip",{extractDir:"/benchslip"});
    await py.runPythonAsync(await (await get("adapter.py")).text());
    py.globals.set("params",JSON.stringify(data.params));
    if (data.archive) py.FS.writeFile("/snapshot.zip",new Uint8Array(data.archive));
    if (data.params.folder) {
      py.FS.mkdirTree("/selected");
      for (const entry of data.files) {
        const path="/selected/"+entry.path;
        py.FS.mkdirTree(path.slice(0,path.lastIndexOf("/")));
        py.FS.writeFile(path,new Uint8Array(await entry.file.arrayBuffer()));
      }
    }
    const result = py.runPython(`
p=json.loads(params)
if 'xml' in p:
    r=attach_keploy(p['original'], p['xml'].encode(), p['original']['snapshot'], generic=p['kind']=='junit')
else:
    r=audit(None if p.get('folder') else Path('/snapshot.zip').read_bytes(),p['repo'],p['sha'],p['profile'],p['previous'],p.get('purpose','general'))
json.dumps(present(r,p['previous']))
`);
    self.postMessage({result:JSON.parse(result)});
  } catch(e) { self.postMessage({error:String(e.message || e).split("\n").filter(Boolean).pop()}); }
};
