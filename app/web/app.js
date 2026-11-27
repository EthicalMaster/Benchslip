"use strict";
const $ = id => document.getElementById(id);
const node = (tag, value, cls) => {
  const el = document.createElement(tag);
  if (value !== undefined) el.textContent = value;
  if (cls) el.className = cls;
  return el;
};
const token = location.hash.slice(1) || sessionStorage.getItem("session") || "";
sessionStorage.setItem("session", token);
history.replaceState(null, "", location.pathname);
const engines = ["node", "ruff", "bandit", "vulture"];
for (const id of engines) {
  const label = node("label", id + " executable");
  const input = node("input");
  input.id = id;
  label.append(input);
  $("engines").append(label);
}
async function api(path, data) {
  const opts = {headers: {"X-Benchslip": token}};
  if (data) Object.assign(opts, {method:"POST", body:JSON.stringify(data), headers:{...opts.headers, "Content-Type":"application/json"}});
  let response;
  try { response = await fetch("/api/" + path, opts); }
  catch { throw Error("Local connection lost. Reopen the launcher, then reload the dashboard."); }
  const payload = await response.json();
  if (!response.ok) throw Error(payload.error || "Request failed.");
  return payload;
}
function error(err) {
  $("stage").textContent = err.message;
  $("activity").className = "error";
  $("watch").checked = false;
  const box = $("report");
  box.replaceChildren(node("h2", "Audit unavailable"), node("p", err.message), action("Open troubleshooter", () => view("help")));
}
function action(text, callback) {
  const b = node("button", text);
  b.type = "button";
  b.onclick = () => Promise.resolve().then(callback).catch(error);
  return b;
}
function view(id) {
  for (const name of ["desk","history","help"]) $(name).hidden = name !== id;
  for (const b of document.querySelectorAll("nav button")) {
    if (b.dataset.view === id) b.setAttribute("aria-current","page");
    else b.removeAttribute("aria-current");
  }
  if (id === "history") loadHistory().catch(e => $("runs").replaceChildren(node("p", e.message)));
}
for (const b of document.querySelectorAll("nav button")) b.onclick = () => view(b.dataset.view);
async function loadHistory() {
  $("runs").textContent = "Reading saved runs…";
  const rows = await api("history");
  $("runs").replaceChildren(...rows.map(r => {
    const b = action(new Date(r.started).toLocaleString() + " · " + r.profile + " · " + r.decision + " · " + r.project, async () => {
      view("desk"); await show(r.id);
    });
    b.className = "run"; return b;
  }));
  if (!rows.length) $("runs").textContent = "No saved audits.";
}
function download(name, text, mime) {
  const url = URL.createObjectURL(new Blob([text], {type:mime}));
  const a = node("a"); a.href=url; a.download=name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function details(title, body) {
  const el = node("details"); el.append(node("summary", title), node("pre", body)); return el;
}
async function show(id) {
  const data = await api("report/" + id);
  const r = data.report, box = $("report"), statuses = new Map();
  for (const row of r.checks) statuses.set(row.status, (statuses.get(row.status) || 0) + 1);
  box.replaceChildren(node("h2", r.profile + " audit · " + r.decision, r.decision), node("p", new Date(r.started).toLocaleString() + " · " + r.seconds + " s · " + (r.inventory ?? 0) + " files in audit inventory" + (r.revision ? " · Git " + r.revision.slice(0,12) : "")));
  const badges = node("div", undefined, "badges"), bar = node("div", undefined, "bar");
  bar.setAttribute("aria-hidden","true");
  for (const [status,count] of statuses) {
    badges.append(node("span", count + " " + status, status));
    const segment = node("span", undefined, status);
    // Use CSS grid spans so the distribution corresponds to actual check counts.
    segment.style.flexGrow = count; bar.append(segment);
  }
  box.append(badges, bar);
  const cases = r.checks.filter(row => row.check === "Executed test");
  const candidates = Object.entries(r.test_files || {}).filter(([,files]) => files.length);
  const testHeading = node("h3", "Test execution");
  box.append(testHeading);
  if (cases.length) {
    box.append(node("p", ["pass","fail","skip"].map(status =>
      cases.filter(row => row.status === status).length + " " + status).join(" · ")));
    for (const name of data.diff?.tests_now_passing || []) box.append(node("p", "Now passing · " + name, "pass"));
  } else {
    box.append(node("p", "No individual test executions recorded for this audit."));
  }
  const imported = r.checks.filter(row => row.check === "Imported test");
  if (imported.length) box.append(node("p","Imported JUnit · " + ["pass","fail","skip"].map(status =>
    imported.filter(row => row.status === status).length + " " + status).join(" · ")));
  if (r.checks.some(row => row.check === "Node syntax" && row.status === "skip")) {
    box.append(action("Configure Node",() => {
      $("node").closest("details").open = true;
      $("node").focus();
    }));
  }
  if (candidates.length) {
    const files = candidates.flatMap(([kind,paths]) => paths.map(path => kind + " · " + path));
    box.append(details(files.length + " candidate test files", files.join("\n")));
    box.append(node("p", r.revision ? "Attach a JUnit export from Git " + r.revision.slice(0,12) + " below." :
      "In Engine settings, choose a local Docker image ID and runner. Python runs unittest discover -s tests -v. Node runs node --test --test-reporter=junit."));
  }
  const changes = r.changes || {};
  box.append(details(r.previous ? "Changes since previous audit" : "Baseline inventory", Object.entries(changes).map(([k,v]) => k + " (" + v.length + ")\n" + v.join("\n")).join("\n\n") || "Unavailable for this run."));
  if (data.diff) box.append(details("Finding changes", JSON.stringify(data.diff,null,2)));
  const label = node("label","Show checks"), select = node("select");
  for (const opt of ["all", ...statuses.keys()]) select.append(node("option", opt));
  label.append(select); box.append(label);
  const wrap=node("div", undefined,"tablebox"), table=node("table"), head=node("thead"), tr=node("tr"), body=node("tbody");
  for (const name of ["Status","Check","Location","Evidence"]) tr.append(node("th",name));
  head.append(tr); table.append(head,body); wrap.append(table); box.append(wrap);
  function filter() {
    body.replaceChildren();
    for (const row of r.checks.filter(v => select.value === "all" || v.status === select.value)) {
      const tr = node("tr");
      tr.append(node("td",row.status,row.status),node("td",row.check),node("td",(row.path || "Project") + (row.line ? ":" + row.line : "")),node("td",[row.rule,row.detail].filter(Boolean).join(" · ")));
      body.append(tr);
    }
  }
  select.onchange=filter; filter();
  const actions=node("div",undefined,"actions");
  actions.append(action("Copy correction prompt", async () => {
    await navigator.clipboard.writeText(data.brief); $("stage").textContent="Correction prompt copied";
  }));
  for (const [ext,body,mime] of [["txt",data.brief,"text/plain"],["html",data.html,"text/html"],["json",JSON.stringify(r,null,2),"application/json"],["sarif",JSON.stringify(data.sarif,null,2),"application/json"]]) {
    actions.append(action("Save " + ext.toUpperCase(),() => download("benchslip-"+id+"."+ext,body,mime)));
  }
  box.append(actions,details("Read correction prompt",data.brief),details("Ponytail-style simplicity review",data.simplicity));
  const replay=node("details");
  replay.append(node("summary","Attach test evidence (JUnit or Keploy)"),node("p","Select a JUnit XML export from the same tested snapshot. Only counts and an evidence hash are saved."));
  const kind=node("select");
  kind.setAttribute("aria-label","Evidence source");
  for (const [value,title] of [["keploy","Keploy replay"],["junit","Project test suite (JUnit)"]]) {
    const opt=node("option",title); opt.value=value; kind.append(opt);
  }
  replay.append(kind);
  const file=node("input"); file.type="file"; file.accept=".xml"; file.setAttribute("aria-label","Keploy JUnit XML");
  const confirmationLabel=node("label"); const confirmed=node("input"); confirmed.type="checkbox";
  confirmationLabel.append(confirmed,document.createTextNode("I verified the replay covers this source snapshot."));
  replay.append(file,confirmationLabel,action("Import replay",async()=>{
    if (!file.files.length || file.files[0].size > 2*1024*1024 || !confirmed.checked) {
      $("stage").textContent="Choose a JUnit XML under 2 MiB and confirm its source."; return;
    }
    const imported=await api("replay",{id:r.id,snapshot:r.snapshot,kind:kind.value,xml:await file.files[0].text(),confirmed:true});
    await show(imported.id); $("stage").textContent="Replay evidence saved";
  }));
  box.append(replay);
}
let busy=false, seen=null, polling=false;
function working(value) {
  busy=value;
  for (const el of document.querySelectorAll("#setup input,#setup select,#setup button,#engines input,#suiteImage,#suiteKind")) el.disabled=value;
  $("cancel").hidden=!value;
}
async function poll() {
  if (polling) return;
  polling=true;
  try {
    const state=await api("state");
    working(state.state==="running");
    if (JSON.stringify(state)===seen) return;
    seen=JSON.stringify(state);
    $("activity").className=busy ? (/GitHub|Downloading/.test(state.stage) ? "busy fetching" : "busy") : "";
    $("stage").textContent=state.stage || "Ready";
    if (state.state==="error") error(Error(state.stage));
    if (state.state==="done" && state.id) await show(state.id);
  } catch (e) { working(false); error(e); }
  finally { polling=false; }
}
async function start(changedOnly) {
  if (busy) return;
  working(true); seen=null;
  const data={source:$("source").value,profile:$("profile").value,changedOnly,suiteImage:$("suiteImage").value,suiteKind:$("suiteKind").value};
  for (const k of engines) data[k]=$(k).value;
  try {
    await api("run",data);

    await poll();
  } catch(e) { working(false); error(e); }
}
async function restoreSettings() {
  const saved=await api("settings");
  for(const k of ["source","profile","suiteImage","suiteKind",...engines]) if(saved[k]) $(k).value=saved[k];
}
async function detectEngines() {
  const found = await api("engines");
  for (const k of engines) {
    if (!found[k]) continue;
    const button = action("Use this " + (k === "node" ? "Node" : k), () => {
      $(k).value = found[k];
      $("stage").textContent = k + " selected for the next audit";
    });
    const parent = $(k).parentElement;
    parent.after(node("small",found[k]),button);
  }
}
restoreSettings().catch(error);
detectEngines().catch(error);
$("setup").onsubmit=e=>{e.preventDefault();start(false);};
$("cancel").onclick=()=>api("cancel",{}).catch(error);
setInterval(()=>{if(busy) poll();},400);
setInterval(()=>{if($("watch").checked && $("source").value.trim()) start(true);},60000);
poll();
