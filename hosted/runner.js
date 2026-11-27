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
    const result = py.runPython(`
p=json.loads(params)
if 'xml' in p:
    r=attach_keploy(p['original'], p['xml'].encode(), p['original']['snapshot'], generic=p['kind']=='junit')
else:
    r=audit(Path('/snapshot.zip').read_bytes(),p['repo'],p['sha'],p['profile'],p['previous'])
json.dumps(present(r,p['previous']))
`);
    self.postMessage({result:JSON.parse(result)});
  } catch(e) { self.postMessage({error:String(e.message || e).split("\n").filter(Boolean).pop()}); }
};
