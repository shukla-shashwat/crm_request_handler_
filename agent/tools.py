"""Mock CRM and the tools an agent can call. Swap CRM for a real API later."""
import copy

DEFAULT_ACCOUNTS = {
    "acc_001": {"id": "acc_001", "name": "Acme Corp", "seats": 120, "price_per_seat": 40,
                "discount_pct": 0, "renewal_date": "2026-12-31", "owner": "Priya"},
    "acc_002": {"id": "acc_002", "name": "Acme Logistics", "seats": 60, "price_per_seat": 35,
                "discount_pct": 5, "renewal_date": "2027-02-28", "owner": "Rahul"},
    "acc_003": {"id": "acc_003", "name": "Globex", "seats": 300, "price_per_seat": 30,
                "discount_pct": 10, "renewal_date": "2027-01-15", "owner": "Meera"},
    "acc_004": {"id": "acc_004", "name": "Initech", "seats": 80, "price_per_seat": 50,
                "discount_pct": 0, "renewal_date": "2027-03-31", "owner": "Arjun"},
}


class CRM:
    def __init__(self, accounts=None):
        self.accounts = copy.deepcopy(accounts or DEFAULT_ACCOUNTS)
        self.tasks, self.drafts = [], []

    # read tools
    def find_account(self, query):
        q = query.strip().lower()
        hits = [{"id": a["id"], "name": a["name"]}
                for a in self.accounts.values() if q and q in a["name"].lower()]
        return {"matches": hits}

    def get_contract(self, account_id):
        acc = self.accounts.get(account_id)
        return dict(acc) if acc else {"error": f"unknown account_id {account_id}"}

    # write tools (need human approval)
    def update_contract(self, account_id, field, value):
        acc = self.accounts[account_id]
        old = acc.get(field)
        acc[field] = value
        return {"account_id": account_id, "field": field, "old": old, "new": value}

    def create_task(self, account_id, title, assignee):
        task = {"account_id": account_id, "title": title, "assignee": assignee}
        self.tasks.append(task)
        return task

    # draft tool (stored, never sent)
    def draft_email(self, account_id, subject, body):
        d = {"account_id": account_id, "subject": subject, "body": body, "sent": False}
        self.drafts.append(d)
        return d


KINDS = {"find_account": "read", "get_contract": "read", "update_contract": "write",
         "create_task": "write", "draft_email": "draft",
         "escalate_to_human": "control", "ask_clarification": "control"}


def _spec(name, desc, props, required):
    return {"name": name, "description": desc,
            "input_schema": {"type": "object", "properties": props, "required": required}}


S = {"type": "string"}
TOOL_SPECS = [
    _spec("find_account", "Search the simulated Google Sheets CRM by company name.",
          {"query": S}, ["query"]),
    _spec("get_contract", "Read contract details from the simulated Google Sheets CRM.",
          {"account_id": S}, ["account_id"]),
    _spec("update_contract", "Change one field in the simulated Google Sheets CRM "
          "(discount_pct, price_per_seat, renewal_date). "
          "Use JSON numbers for discount_pct and price_per_seat, and YYYY-MM-DD text for renewal_date. "
          "Queued for human approval.",
          {"account_id": S, "field": S, "value": {
              "oneOf": [
                  {"type": "number", "description": "Numeric value for discount or price fields."},
                  {"type": "string", "description": "YYYY-MM-DD value for renewal_date only."},
              ]
          }}, ["account_id", "field", "value"]),
    _spec("create_task", "Create a follow-up task in the simulated Notion workspace. "
          "Queued for human approval.",
          {"account_id": S, "title": S, "assignee": S}, ["account_id", "title", "assignee"]),
    _spec("draft_email", "Save an email draft to the customer. Never sent.",
          {"account_id": S, "subject": S, "body": S}, ["account_id", "subject", "body"]),
    _spec("ask_clarification", "Ask the requester a question when the request is ambiguous.",
          {"question": S}, ["question"]),
    _spec("escalate_to_human", "Hand off to a person when you cannot or should not act.",
          {"reason": S}, ["reason"]),
]
