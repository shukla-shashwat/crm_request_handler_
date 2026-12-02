"""Local browser UI for the approval-gated agent demo."""
import argparse
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from agent.agent import Agent
from agent.llm import make_llm
from agent.tools import CRM


LOADING_VIDEO = Path(__file__).with_name("2vZI92N3a51Mbye5xH.mp4")


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Between Tools Agent</title>
<style>
:root{color-scheme:dark;font:16px/1.5 system-ui,sans-serif;background:#10131a;color:#edf0f7}
*{box-sizing:border-box}body{margin:0;padding:32px 18px}.app{max-width:1180px;margin:auto}
h1{font-size:clamp(28px,5vw,40px);margin:0 0 8px}h2{font-size:19px;margin:0}
.sub,.muted{color:#aab2c2}.sub{margin:0 0 22px}
textarea{width:100%;min-height:130px;resize:vertical;background:#191e29;color:#fff;border:1px solid #343c4d;border-radius:12px;padding:14px;font:inherit}
button{border:0;border-radius:9px;padding:11px 17px;font:600 15px system-ui;cursor:pointer}
.primary,.approve{background:#7c6cff;color:white}.reject{background:#343b49;color:white}
.actions{display:flex;gap:10px;margin:12px 0 4px}.card{background:#191e29;border:1px solid #303747;border-radius:12px;padding:18px;margin:14px 0}
.hidden{display:none}.status{font-weight:700}.item,.task{padding:10px 0;border-top:1px solid #303747}
pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0;color:#d9def0}.error{color:#ff9b9b}
.thinking{position:fixed;inset:0;z-index:10;display:grid;place-content:center;gap:14px;text-align:center;background:rgba(16,19,26,.96)}
.thinking.hidden{display:none}
.thinking video{display:block;width:min(360px,75vw);max-height:45vh;margin:auto;border-radius:14px;object-fit:contain}
.header,.section-head,.workflow{display:flex;align-items:center;justify-content:space-between;gap:14px}
.header{margin-bottom:20px}.eyebrow,.connector{color:#aab2c2;font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase}
.badge,.tag{border:1px solid #534a9d;border-radius:999px;color:#c4bdff;padding:5px 10px;font-size:11px;font-weight:700;white-space:nowrap}
.workflow{justify-content:flex-start;flex-wrap:wrap;margin:0 0 18px;color:#aab2c2;font-size:13px}
.workflow span{background:#191e29;border:1px solid #303747;border-radius:999px;padding:6px 10px}
.layout{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,.95fr);gap:18px;align-items:start}
.section-head{margin-bottom:10px}.table-scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap}
th,td{text-align:left;padding:9px 7px;border-bottom:1px solid #303747}
th{color:#aab2c2;font-weight:600}.task-title{font-weight:650}.task-meta{font-size:13px;color:#aab2c2}
.empty{color:#aab2c2;padding:12px 0}.field{display:grid;gap:6px;margin:12px 0}
.field label{font-size:13px;color:#aab2c2}.field input,.field textarea{width:100%;background:#10131a;color:#edf0f7;border:1px solid #303747;border-radius:8px;padding:10px;font:inherit}
.field input[readonly],.field textarea[readonly]{opacity:.9}.field textarea{min-height:110px}
@media(max-width:800px){.layout{grid-template-columns:1fr}.header{align-items:flex-start;flex-direction:column}}
</style>
</head>
<body><main class="app">
<header class="header">
<div><div class="eyebrow">Work between tools</div><h1>AI Teammate Demo</h1>
<p class="sub">Turn a customer message into reviewed CRM updates and follow-up work.</p></div>
<span class="badge">SIMULATED INTEGRATIONS · NO LIVE DATA</span>
</header>
<div class="workflow"><span>Slack message</span>→<span>Google Sheets CRM</span>→<span>Human approval</span>→<span>Notion task</span></div>
<div class="layout">
<section>
<div class="card">
<div class="section-head"><div class="connector">Slack · Demo workspace</div><span class="tag">SIMULATED</span></div>
<textarea id="request">Hey, Acme Corp wants a 10% discount on renewal. Please review and follow up.</textarea>
<div class="actions"><button class="primary" id="run">Run request</button></div>
</div>
<div id="thinking" class="thinking hidden" role="status" aria-live="polite">
<video id="thinkingVideo" autoplay muted loop playsinline>
<source src="/loading.mp4" type="video/mp4">
</video>
<p>AI is thinking...</p>
</div>
<section id="result" class="card hidden" aria-live="polite">
<div class="status" id="status">Ready</div><p id="message" class="muted"></p>
<div id="plan"></div><div id="decision" class="actions hidden">
<button id="approve" class="approve">Approve changes</button>
<button id="reject" class="reject">Reject</button></div>
<div id="details"></div>
</section>
</section>
<section>
<div class="card">
<div class="section-head"><h2>Google Sheets · CRM</h2><span class="tag">SIMULATED</span></div>
<p class="muted">Local demo accounts; approved changes appear here.</p>
<div class="table-scroll"><table><thead><tr><th>Account</th><th>Price / seat</th><th>Discount</th><th>Renewal</th><th>Owner</th></tr></thead>
<tbody id="accounts"><tr><td colspan="5" class="empty">Loading demo sheet…</td></tr></tbody></table></div>
</div>
<div class="card">
<div class="section-head"><h2>Notion · Follow-up tasks</h2><span class="tag">SIMULATED</span></div>
<p class="muted">AI-generated task details appear here for review.</p>
<div class="field"><label for="taskTitle">Task title</label><input id="taskTitle" readonly placeholder="No task yet"></div>
<div class="field"><label for="taskAssignee">Assignee</label><input id="taskAssignee" readonly placeholder="Not assigned"></div>
<div class="field"><label for="taskAccount">Account</label><input id="taskAccount" readonly placeholder="No account"></div>
<p id="taskStatus" class="task-meta">No task created yet.</p>
</div>
<div class="card">
<div class="section-head"><h2>Email drafts</h2><span class="tag">NEVER SENT</span></div>
<p class="muted">AI-generated email content appears here. It is never sent.</p>
<div class="field"><label for="draftSubject">Subject</label><input id="draftSubject" readonly placeholder="No draft yet"></div>
<div class="field"><label for="draftBody">Message</label><textarea id="draftBody" rows="5" readonly placeholder="Draft message will appear here"></textarea></div>
<p id="draftStatus" class="task-meta">No draft created yet.</p>
</div>
</section>
</div>
</main>
<script>
const $=id=>document.getElementById(id);
let activeId=null, polling=false, approvalDashboardRun=null;
function setThinking(visible){$("thinking").classList.toggle("hidden",!visible)}
function showError(message){setThinking(false);$("result").classList.remove("hidden");$("status").textContent="Error";$("status").className="status error";$("message").textContent=message;$("decision").classList.add("hidden")}
function showTask(task,status){
  $("taskTitle").value=task?.title||"";
  $("taskAssignee").value=task?.assignee||"";
  $("taskAccount").value=task?.account||"";
  $("taskStatus").textContent=status;
}
function showDraft(draft,status){
  $("draftSubject").value=draft?.subject||"";
  $("draftBody").value=draft?.body||"";
  $("draftStatus").textContent=status;
}
async function refreshDashboard(){
  const response=await fetch("/api/dashboard");
  const dashboard=await response.json();
  if(!response.ok)throw Error(dashboard.error||"Could not load demo data");
  $("accounts").replaceChildren();
  dashboard.accounts.forEach(account=>{
    const row=document.createElement("tr");
    [account.name,"$"+account.price_per_seat+" / seat",account.discount_pct+"%",account.renewal_date,account.owner].forEach(value=>{
      const cell=document.createElement("td");cell.textContent=value;row.append(cell);
    });
    $("accounts").append(row);
  });
  const task=dashboard.tasks[dashboard.tasks.length-1];
  const account=task&&dashboard.accounts.find(row=>row.id===task.account_id);
  showTask(task?{...task,account:account?.name}:null,
    task?"Saved in simulated Notion.":"No task created yet.");
  const draft=dashboard.drafts[dashboard.drafts.length-1];
  showDraft(draft,draft?"Saved as an unsent draft.":"No draft created yet.");
}
function display(run){
  setThinking(run.status==="running");
  $("result").classList.remove("hidden");
  $("status").textContent=run.status.replaceAll("_"," ");
  $("status").className="status"+(run.status==="error"?" error":"");
  $("message").textContent=run.result?.message||run.error||"";
  $("plan").replaceChildren();
  if(run.plan?.length){
    const heading=document.createElement("h3");heading.textContent="Proposed changes";$("plan").append(heading);
    run.plan.forEach(item=>{const div=document.createElement("div");div.className="item";const title=document.createElement("strong");title.textContent=item.tool;const pre=document.createElement("pre");pre.textContent=JSON.stringify(item.args,null,2);div.append(title,pre);$("plan").append(div)});
  }
  $("decision").classList.toggle("hidden",run.status!=="awaiting_approval");
  if(run.status==="awaiting_approval"){
    const task=run.plan?.find(item=>item.tool==="create_task");
    if(task)showTask(task.args,"Proposed · waiting for your approval");
  }
  const details=[];
  if(run.result?.executed?.length)details.push("Executed: "+run.result.executed.map(x=>x.tool).join(", "));
  if(run.result?.blocked?.length)details.push("Blocked: "+run.result.blocked.map(x=>x.tool+": "+x.reason).join("; "));
  $("details").textContent=details.join("\\n");
}
async function poll(){
  if(!activeId||polling)return;polling=true;
  try{
    const response=await fetch("/api/run?id="+encodeURIComponent(activeId));
    const run=await response.json();if(!response.ok)throw Error(run.error||"Could not load run");
    display(run);
    if(run.status==="awaiting_approval"&&approvalDashboardRun!==activeId){
      await refreshDashboard();
      approvalDashboardRun=activeId;
      display(run);
    }
    if(["completed","rejected","escalated","needs_clarification","max_steps","error"].includes(run.status)){
      activeId=null;approvalDashboardRun=null;await refreshDashboard();return
    }
  }catch(error){activeId=null;showError(error.message)}
  finally{polling=false}
  if(activeId)setTimeout(poll,700);
}
async function decide(approved){
  if(!activeId)return;
  $("decision").classList.add("hidden");
  try{
    const response=await fetch("/api/decision?id="+encodeURIComponent(activeId),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({approved})});
    const data=await response.json();if(!response.ok)throw Error(data.error||"Decision failed");
    poll();
  }catch(error){showError(error.message)}
}
$("run").addEventListener("click",async()=>{
  $("run").disabled=true;
  approvalDashboardRun=null;
  setThinking(true);
  try{
    const response=await fetch("/api/run",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({request:$("request").value})});
    const data=await response.json();if(!response.ok)throw Error(data.error||"Could not start run");
    activeId=data.id;poll();
  }catch(error){showError(error.message)}
  finally{$("run").disabled=false}
});
$("approve").addEventListener("click",()=>decide(true));
$("reject").addEventListener("click",()=>decide(false));
refreshDashboard().catch(error=>showError(error.message));
</script></body></html>"""


def create_server(host="127.0.0.1", port=8000, llm_kind="cloudflare"):
    crm = CRM()
    llm = make_llm(llm_kind)
    lock = threading.Lock()
    runs = {}
    state = {"active_id": None}

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload, content_type="application/json"):
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
            self.send_response(status)
            charset = "; charset=utf-8" if content_type in ("application/json", "text/html") else ""
            self.send_header("Content-Type", content_type + charset)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                return json.loads(self.rfile.read(length))
            except (ValueError, json.JSONDecodeError):
                return None

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html")
                return
            if parsed.path == "/loading.mp4":
                if not LOADING_VIDEO.is_file():
                    self._send(404, {"error": "Loading video not found."})
                    return
                self._send(200, LOADING_VIDEO.read_bytes(), "video/mp4")
                return
            if parsed.path == "/api/dashboard":
                self._send(200, {
                    "accounts": list(crm.accounts.values()),
                    "tasks": crm.tasks,
                    "drafts": crm.drafts,
                })
                return
            if parsed.path == "/api/run":
                run_id = parse_qs(parsed.query).get("id", [""])[0]
                with lock:
                    run = runs.get(run_id)
                    if run is None:
                        self._send(404, {"error": "Run not found."})
                    else:
                        self._send(200, {k: v for k, v in run.items() if k != "decision"})
                return
            self._send(404, {"error": "Not found."})

        def do_POST(self):
            parsed = urlparse(self.path)
            data = self._body()
            if data is None:
                self._send(400, {"error": "Request body must be valid JSON."})
                return
            if parsed.path == "/api/run":
                request_text = data.get("request")
                if not isinstance(request_text, str) or not request_text.strip():
                    self._send(400, {"error": "Enter a request before running the agent."})
                    return
                with lock:
                    if state["active_id"] is not None:
                        self._send(409, {"error": "Wait for the current run to finish."})
                        return
                    run_id = uuid.uuid4().hex
                    runs[run_id] = {
                        "id": run_id, "status": "running", "plan": [],
                        "result": None, "error": None, "decision": threading.Event(),
                        "approved": False,
                    }
                    state["active_id"] = run_id
                threading.Thread(
                    target=self._run_agent,
                    args=(run_id, request_text),
                    daemon=True,
                ).start()
                self._send(202, {"id": run_id})
                return
            if parsed.path == "/api/decision":
                run_id = parse_qs(parsed.query).get("id", [""])[0]
                approved = data.get("approved")
                with lock:
                    run = runs.get(run_id)
                    if run is None or run["status"] != "awaiting_approval":
                        self._send(409, {"error": "This run is not waiting for approval."})
                        return
                    if not isinstance(approved, bool):
                        self._send(400, {"error": "Decision must be true or false."})
                        return
                    run["approved"] = approved
                    run["decision"].set()
                self._send(200, {"ok": True})
                return
            self._send(404, {"error": "Not found."})

        def _run_agent(self, run_id, request_text):
            def approver(plan):
                with lock:
                    run = runs[run_id]
                    run["plan"] = plan
                    run["status"] = "awaiting_approval"
                decided = runs[run_id]["decision"].wait(timeout=300)
                return decided and runs[run_id]["approved"]

            try:
                result = Agent(llm, crm).run(request_text, approver)
                with lock:
                    runs[run_id]["result"] = result.to_dict()
                    runs[run_id]["status"] = result.status
            except Exception as error:
                with lock:
                    runs[run_id]["error"] = str(error)
                    runs[run_id]["status"] = "error"
            finally:
                with lock:
                    if state["active_id"] == run_id:
                        state["active_id"] = None

        def log_message(self, format, *args):
            pass

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the local approval UI.")
    parser.add_argument("--llm", choices=["mock", "cloudflare"], default="cloudflare")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = create_server(port=args.port, llm_kind=args.llm)
    print(f"Open http://127.0.0.1:{args.port} in your browser.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping UI.")
    finally:
        server.server_close()
