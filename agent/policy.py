"""Guardrails. Checked BEFORE any tool runs, regardless of what the model asks for."""
import re

ALLOWED_FIELDS = {"discount_pct", "price_per_seat", "renewal_date"}
MAX_DISCOUNT = 20          # percent; above this a person must decide
MAX_PRICE_CHANGE = 0.30    # +/-30% of current price per seat


def check(name, args, crm, seen):
    """Return (ok, reason). `seen` = account ids this run has actually looked up."""
    if name in ("update_contract", "create_task", "draft_email"):
        acc_id = args.get("account_id")
        if acc_id not in crm.accounts:
            return False, f"unknown account_id {acc_id}"
        if acc_id not in seen:
            return False, "write attempted on an account that was not looked up in this run"

    if name == "update_contract":
        field, value = args.get("field"), args.get("value")
        if field not in ALLOWED_FIELDS:
            return False, f"field '{field}' is not editable by the agent"
        if field == "discount_pct":
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= MAX_DISCOUNT:
                return False, f"discount must be 0-{MAX_DISCOUNT}%; larger discounts need a person"
        elif field == "price_per_seat":
            if isinstance(value, str):
                candidate = value.strip()
                if candidate.startswith("$"):
                    candidate = candidate[1:].strip()
                if re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", candidate):
                    candidate = candidate.replace(",", "")
                    value = float(candidate) if "." in candidate else int(candidate)
                    args["value"] = value
            cur = crm.accounts[args["account_id"]]["price_per_seat"]
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
                return False, "price must be a positive number"
            if abs(value - cur) / cur > MAX_PRICE_CHANGE:
                return False, f"price change beyond +/-{int(MAX_PRICE_CHANGE*100)}% needs a person"
        elif field == "renewal_date":
            if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
                return False, "renewal_date must be YYYY-MM-DD"

    if name == "create_task" and not str(args.get("title", "")).strip():
        return False, "task title is empty"
    return True, ""
