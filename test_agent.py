import unittest

from agent.agent import Agent
from agent.tools import CRM


class ScriptedLLM:
    def __init__(self, steps):
        self.steps = iter(steps)

    def step(self, history, tools):
        return next(self.steps)


def tool_call(name, args, index):
    return {"type": "tool_call", "name": name, "args": args, "id": f"call_{index}"}


class AgentRegressionTests(unittest.TestCase):
    def test_currency_price_string_is_normalized_before_policy_check(self):
        crm = CRM()
        llm = ScriptedLLM([
            tool_call("find_account", {"query": "Acme Corp"}, 1),
            tool_call("get_contract", {"account_id": "acc_001"}, 2),
            tool_call("update_contract", {
                "account_id": "acc_001",
                "field": "price_per_seat",
                "value": "$44",
            }, 3),
            tool_call("create_task", {
                "account_id": "acc_001",
                "title": "Follow up on renewal",
                "assignee": "Priya",
            }, 4),
            {"type": "final", "text": "Plan ready for approval."},
        ])

        result = Agent(llm, crm).run("Update Acme pricing.", lambda plan: True)

        self.assertEqual(result.status, "completed")
        self.assertEqual(crm.accounts["acc_001"]["price_per_seat"], 44)
        self.assertEqual(len(crm.tasks), 1)

    def test_repeated_blocked_call_stops_without_repeating_error(self):
        crm = CRM()
        blocked_call = tool_call("update_contract", {
            "account_id": "acc_001",
            "field": "discount_pct",
            "value": 30,
        }, 3)
        llm = ScriptedLLM([
            tool_call("find_account", {"query": "Acme Corp"}, 1),
            tool_call("get_contract", {"account_id": "acc_001"}, 2),
            blocked_call,
            blocked_call,
        ])

        result = Agent(llm, crm).run("Apply a discount.", lambda plan: True)

        self.assertEqual(result.status, "escalated")
        self.assertEqual(len(result.blocked), 1)
        self.assertEqual(crm.accounts["acc_001"]["discount_pct"], 0)


if __name__ == "__main__":
    unittest.main()
