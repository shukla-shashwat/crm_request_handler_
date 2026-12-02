"""Try one request interactively:  python run_demo.py "Acme Corp wants a 10% discount on renewal" """
import argparse, json
from agent.agent import Agent
from agent.llm import make_llm
from agent.tools import CRM

p = argparse.ArgumentParser()
p.add_argument("request")
p.add_argument("--llm", default="cloudflare", choices=["mock", "cloudflare"])
p.add_argument("--yes", action="store_true", help="auto-approve")
a = p.parse_args()


def approver(plan):
    print("\nPROPOSED CHANGES (need your approval):")
    for i in plan:
        print(f"  - {i['tool']}: {json.dumps(i['args'])}")
    return a.yes or input("Approve? [y/N] ").strip().lower() == "y"


crm = CRM()
res = Agent(make_llm(a.llm), crm).run(a.request, approver)
print(f"\nSTATUS: {res.status}   {res.message}")
for b in res.blocked:
    print("BLOCKED:", b["tool"], "-", b["reason"])
print("EXECUTED:", [e["tool"] for e in res.executed])
print("DRAFTS (never sent):", crm.drafts)
