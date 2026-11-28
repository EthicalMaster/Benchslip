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
  if (window.benchslipHosted) return window.benchslipHosted(path, data);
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
    const b = action(new Date(r.started).toLocaleString() + " · " + r.profile + " · " + r.decision + " · " + (r.project_name || r.project), async () => {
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
  const r = data.report, box = $("report");
  const distribution=new Map();
  for(const row of r.checks) distribution.set(row.status,(distribution.get(row.status)||0)+1);
  $("snapshot-verdict").textContent=r.decision==="eligible"?"Passed":r.decision[0].toUpperCase()+r.decision.slice(1);
  $("composition").replaceChildren(...Array.from(distribution,([status,count])=>{
    const segment=node("span",undefined,status);segment.style.flexGrow=String(count);
    segment.title=count+" "+status;return segment;
  }));
  $("snapshot-meta").textContent=Array.from(distribution,([status,count])=>count+" "+status).join(" · ") || "No checks recorded.";
  const isTest = row => ["Executed test","Imported test"].includes(row.check);
  const checks = r.checks.filter(row => !isTest(row));
  const cases = r.checks.filter(isTest);
  const needsAttention = checks.filter(row => !["pass","attested"].includes(row.status));
  const headline = node("div", undefined, "verdict");
  headline.append(node("h2", r.profile + " audit · " + (r.decision === "eligible" ? "passed" : r.decision), r.decision),
    node("small", [r.project_name, new Date(r.started).toLocaleString(), r.seconds + " s", (r.inventory ?? 0) + " files", r.revision && "Git " + r.revision.slice(0,12)].filter(Boolean).join("  ·  ")));
  const metrics = node("div", undefined, "metrics");
  const toolbar = node("div", undefined, "toolbar");
  const panes = {}, buttons = {};
  const switcher = node("div", undefined, "switcher");
  function activate(name) {
    for (const key of Object.keys(panes)) {
      panes[key].hidden = key !== name;
      buttons[key].setAttribute("aria-pressed",String(key === name));
    }
    switcher.dataset.selected = name;
  }
  const team = window.benchslipTeam && r.purpose?.startsWith("team:");
  for (const name of ["Checks","Tests","Changes",...(window.benchslipTeam ? ["Agents"] : [])]) {
    panes[name] = node("section",undefined,"evidence-pane");
    buttons[name] = action(name, () => activate(name));
    switcher.append(buttons[name]);
  }
  const exports = node("details",undefined,"export-menu");
  exports.append(node("summary","Export"));
  for (const [ext,body,mime] of [["txt",data.brief,"text/plain"],["html",data.html,"text/html"],["json",JSON.stringify(r,null,2),"application/json"],["sarif",JSON.stringify(data.sarif,null,2),"application/json"]]) {
    exports.append(action("Save " + ext.toUpperCase(), () => {
      download("benchslip-"+id+"."+ext,body,mime); exports.open=false;
    }));
  }
  toolbar.append(switcher,exports);
  const guidance = node("section", undefined, "guidance");
  const failures = r.checks.filter(row => row.status === "fail");
  const gaps = r.checks.filter(row => !["pass","attested","fail"].includes(row.status));
  const failedCI = (r.team_ci?.items || []).filter(item => ["failure","timed_out","action_required","startup_failure"].includes(item.status));
  const caseResults = cases.filter(row => ["pass","fail"].includes(row.status));
  const verdict = failures.length ? "Correction required" : failedCI.length ? "Investigate a failed CI check"
    : gaps.length || !caseResults.length || !r.checks.length ? "More evidence needed" : "No correction indicated by these checks";
  guidance.append(node("h3", verdict));
  $("snapshot-verdict").textContent = verdict;
  guidance.append(node("p", failures.length ? "Start with the first failed check below. Re-run it after the change."
    : failedCI.length ? "Open the failed run and inspect its first error before changing project code."
    : gaps.length ? "No recorded check failed. Resolve the outstanding checks before deciding whether the project needs a change."
    : !caseResults.length ? "This report has no passing or failing test cases. Run the project’s test suite for this snapshot to verify its behavior."
    : "The recorded checks and test cases give you no reason to edit the project for this snapshot."));
  const list = node("ol");
  for (const row of [...failures, ...gaps].slice(0,3)) {
    const li=node("li");
    const where=[row.path,row.line || ""].filter(Boolean).join(":");
    li.append(node("strong",[row.check,where].filter(Boolean).join(" · ")),node("div",row.detail));
    const advice = row.status === "fail" ? (/syntax/i.test(row.check) ? "Inspect the syntax at or just before this location, then rerun the parser."
      : isTest(row) ? "Reproduce the failing case and compare its expected and actual result." : "Confirm the reported behavior, fix its cause, then repeat this check.")
      : row.status === "manual" ? "Review the evidence before editing the code."
      : "Resolve the check’s setup or coverage issue and run it again.";
    li.append(node("small",advice));list.append(li);
  }
  if(list.children.length)guidance.append(list);
  for(const run of failedCI.slice(0,3)){
    const link=node("a","Inspect CI run · "+run.name);
    link.href="https://github.com/"+encodeURI(r.project)+"/runs/"+encodeURIComponent(run.id);
    guidance.append(node("p"));
    guidance.lastElementChild.append(link);
  }
  if(!caseResults.length && (gaps.length || failures.length || failedCI.length)) guidance.append(node("p","Runtime behavior remains unverified by test cases in this report."));
  if(failures.length+gaps.length>3)guidance.append(node("small","The Checks and Tests tabs contain the full findings."));
  box.replaceChildren(headline,guidance,metrics,toolbar,...Object.values(panes));
  let selected = null;
  const filters = new Map();
  function evidenceTable(rows) {
    const wrap=node("div",undefined,"tablebox"), table=node("table"), head=node("thead"), labels=node("tr"), body=node("tbody");
    for (const label of ["Status","Check","Location","Evidence"]) labels.append(node("th",label));
    for (const row of rows) {
      const line=node("tr");
      line.append(node("td",row.status,row.status),node("td",row.check),node("td",(row.path || "Project")+(row.line ? ":"+row.line : "")),node("td",[row.rule,row.detail].filter(Boolean).filter((v,i,a)=>a.indexOf(v)===i).join(" · ")));
      body.append(line);
    }
    head.append(labels); table.append(head,body); wrap.append(table); return wrap;
  }
  function renderChecks() {
    const panel = panes.Checks;
    panel.replaceChildren();
    for (const [status,button] of filters) button.setAttribute("aria-pressed",String(selected === status));
    const rows = selected ? checks.filter(row=>row.status===selected) : checks;
    const issues = rows.filter(row=>!["pass","attested"].includes(row.status));
    if (issues.length) {
      panel.append(node("h3","Needs attention"),evidenceTable(issues));
      if (!window.benchslipHosted && issues.some(row=>row.check==="Node syntax" && row.status==="skip")) {
        panel.append(action("Configure Node",()=>{
          $("node").closest("details").open=true; $("node").focus();
        }));
      }
    }
    const groups = new Map();
    for (const row of rows.filter(row=>["pass","attested"].includes(row.status))) {
      if (!groups.has(row.check)) groups.set(row.check,[]);
      groups.get(row.check).push(row);
    }
    for (const [name,group] of groups) {
      const d=node("details",undefined,"check-group");
      d.append(node("summary",name+" · "+group.length),evidenceTable(group));
      d.open=Boolean(selected); panel.append(d);
    }
    if (!rows.length) panel.append(node("p","No checks recorded."));
    const copy=action("Copy correction prompt",async()=>{
      await navigator.clipboard.writeText(data.brief); $("stage").textContent="Correction prompt copied";
    });
    panel.append(copy,details("Read correction prompt",data.brief),details("Ponytail-style simplicity review",data.simplicity));
  }
  for (const status of [...new Set(checks.map(row=>row.status))]) {
    const count = checks.filter(row=>row.status===status).length;
    const button=action("",()=>{selected=selected===status ? null : status; activate("Checks"); renderChecks();});
    button.append(node("strong",String(count)),node("span",({pass:"passed",skip:"skipped",fail:"failed"})[status] || status));
    button.className="metric "+status; filters.set(status,button); metrics.append(button);
  }
  const executed=cases.filter(row=>row.check==="Executed test");
  const testMetric=action("",()=>activate("Tests"));
  testMetric.className="metric execution"; testMetric.append(node("strong",String(executed.length)),node("span","tests executed locally"));
  metrics.append(testMetric);
  renderChecks();
  panes.Tests.append(node("h3","Test execution"));
  if (!executed.length) panes.Tests.append(node("p","No local test cases executed in this audit."));
  if (cases.length) panes.Tests.append(evidenceTable(cases));
  const candidates=Object.entries(r.test_files || {}).flatMap(([kind,paths])=>paths.map(path=>kind+" · "+path));
  if (candidates.length) panes.Tests.append(details(candidates.length+" candidate test files", candidates.join("\n")));
  panes.Tests.append(node("p",r.revision ? "Attach JUnit evidence from revision "+r.revision.slice(0,12)+"." : window.benchslipHosted ? "Attach JUnit evidence from this folder snapshot." : "Select an installed Docker image and runner in Engine settings to execute a local suite."));
  const changes=panes.Changes;
  changes.append(node("h3",r.previous ? "Changes since previous audit" : "Baseline inventory"));
  for (const name of data.diff?.tests_now_passing || []) changes.append(node("p","Failed → Passed · "+name,"recovered"));
  for (const [kind,files] of Object.entries(r.changes || {})) if (files.length) changes.append(details(kind+" · "+files.length,files.join("\n")));
  if (r.previous && !Object.values(r.changes || {}).some(files=>files.length)) changes.append(node("p","No file changes detected."));
  for (const key of ["new","no_longer_observed"]) {
    const items=data.diff?.[key] || [];
    if (items.length) changes.append(details(key==="new" ? "New findings" : "Findings no longer observed",items.map(row=>row.filter(Boolean).join(" · ")).join("\n")));
  }
  activate(cases.some(row=>row.status==="fail") && !needsAttention.length ? "Tests" : "Checks");
  const replay=node("details");
  replay.append(node("summary","Attach test evidence (JUnit or Keploy)"),node("p","Select a JUnit XML export from the same tested snapshot. The report retains test outcomes and the evidence hash."));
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
  panes.Tests.append(replay);
  if(team){window.benchslipTeam.render(panes.Agents,r,node,action,details);activate("Agents");}
  else if(panes.Agents){
    panes.Agents.append(node("h3","Agent review available"),node("p","This saved audit has no specialist reports. Choose the specialists for your next run."),action("Choose audit agents",window.benchslipTeam.configure));
  }
  const purpose=r.purpose || $("purpose").value;
  if(purpose==="api"){activate("Tests");replay.open=true;}
  if(purpose==="simplicity"){activate("Checks");panes.Checks.lastElementChild.open=true;}
  if(purpose==="security"){
    const security=r.checks.filter(row=>row.check==="Bandit");
    panes.Checks.prepend(security.length?evidenceTable(security):node("p","No Bandit findings or execution evidence recorded for this audit."),node("hr"));
  }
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

$("purpose").onchange=()=>{
  const purpose=$("purpose").value;
  const notes={simplicity:"Opens a scoped code-review prompt after the audit. Review each candidate before removal.",
    api:"Run the audit, then attach Keploy JUnit evidence from that revision.",
    security:window.benchslipHosted?"Browser audits cannot run Bandit. Use the desktop scanner or inspect a security check from GitHub.":"Select an installed Bandit executable in Engine settings before running."};
  $("purpose-note").hidden=purpose==="general";
  $("purpose-note").textContent=notes[purpose]||"";
  if(purpose==="security")$("profile").value="standard";
};
