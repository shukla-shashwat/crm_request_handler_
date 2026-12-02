"""The loop: model proposes tool calls -> guardrails check -> reads run, writes are queued
-> a human approves the whole plan -> only then do writes execute. Everything is audited."""
import json
from dataclasses import dataclass, field, asdict
from . import policy
from .tools import KINDS, TOOL_SPECS


@dataclass
class RunResult:
    status: str = "completed"      # completed | rejected | escalated | needs_clarification | max_steps
    message: str = ""
    plan: list = field(default_factory=list)
    executed: list = field(default_factory=list)
    blocked: list = field(default_factory=list)
    audit: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


class Agent:
    def __init__(self, llm, crm, max_steps=8):
        self.llm, self.crm, self.max_steps = llm, crm, max_steps

    def run(self, request, approver=lambda plan: True):
        res, seen, blocked_calls = RunResult(), set(), set()
        history = [{"role": "user", "text": request}]
        finished = False
        for _ in range(self.max_steps):
            step = self.llm.step(history, TOOL_SPECS)
            if step["type"] == "final":
                res.message, finished = step["text"], True
                break
            name, args, cid = step["name"], step["args"], step["id"]
            history.append({"role": "assistant", "id": cid, "name": name, "args": args})
            res.audit.append({"event": "model_call", "tool": name, "args": args})

            if name not in KINDS:
                result = {"error": f"unknown tool {name}"}
            elif name in ("escalate_to_human", "ask_clarification"):
                res.status = "escalated" if name == "escalate_to_human" else "needs_clarification"
                res.message = args.get("reason") or args.get("question", "")
                res.audit.append({"event": "stopped", "status": res.status})
                finished = True
                break
            else:
                signature = (name, json.dumps(args, sort_keys=True))
                if signature in blocked_calls:
                    res.status = "escalated"
                    res.message = f"Stopped after the model repeated a blocked {name} call."
                    res.audit.append({"event": "stopped", "status": res.status, "reason": res.message})
                    finished = True
                    break
                ok, why = policy.check(name, args, self.crm, seen)
                if not ok:
                    res.blocked.append({"tool": name, "args": args, "reason": why})
                    res.audit.append({"event": "blocked", "tool": name, "reason": why})
                    blocked_calls.add(signature)
                    result = {"error": f"blocked by policy: {why}"}
                elif KINDS[name] == "write":
                    res.plan.append({"tool": name, "args": args})
                    result = {"queued": "pending human approval"}
                else:
                    try:
                        result = getattr(self.crm, name)(**args)
                    except TypeError as e:
                        result = {"error": f"bad arguments: {e}"}
                    if name == "get_contract" and "error" not in result:
                        seen.add(args["account_id"])
            history.append({"role": "tool", "id": cid, "name": name, "result": result})

        if res.status == "completed" and not finished:
            res.status = "max_steps"
        if res.status != "completed":
            res.plan = []              # never execute a half-finished or escalated plan
            return res
        if res.plan:
            if approver(res.plan):
                for item in res.plan:
                    out = getattr(self.crm, item["tool"])(**item["args"])
                    res.executed.append({"tool": item["tool"], "args": item["args"], "result": out})
                    res.audit.append({"event": "executed", "tool": item["tool"]})
            else:
                res.status = "rejected"
                res.audit.append({"event": "rejected_by_human"})
        return res
