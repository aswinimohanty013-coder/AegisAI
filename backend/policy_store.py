import json
from pathlib import Path

POLICY_PATH = Path(__file__).parent / "custom_policies.json"

DEFAULT_POLICIES = {
    "blocked_keywords": ["project_apollo_secret", "confidential_roadmap_2027"],
    "restricted_tools": ["execute_shell", "run_bash", "delete_file", "drop_database", "transfer_funds"],
}

def load_policies() -> dict:
    if not POLICY_PATH.exists():
        save_policies(DEFAULT_POLICIES)
        return DEFAULT_POLICIES.copy()
    return json.loads(POLICY_PATH.read_text(encoding="utf-8"))

def save_policies(policies: dict):
    POLICY_PATH.write_text(json.dumps(policies, indent=2), encoding="utf-8")

def add_policy_rule(rule_type: str, value: str) -> dict:
    policies = load_policies()
    cleaned = value.strip().lower()
    if not cleaned:
        return policies
    if rule_type == "keyword" and cleaned not in policies["blocked_keywords"]:
        policies["blocked_keywords"].append(cleaned)
    elif rule_type == "tool" and cleaned not in policies["restricted_tools"]:
        policies["restricted_tools"].append(cleaned)
    save_policies(policies)
    return policies
