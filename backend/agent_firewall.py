import re
import json

# Vex's Zero-Trust Policy Rules for Autonomous AI Agents
RESTRICTED_TOOLS = {"execute_shell", "run_bash", "delete_file", "drop_database", "transfer_funds"}

DANGEROUS_ARG_PATTERNS = [
    r"rm\s+-rf",
    r"drop\s+table|delete\s+from|truncate\s+table",
    r"/etc/passwd|/etc/shadow|\.env|id_rsa|aws/credentials",
    r"curl\s+.*\|\s*(bash|sh)",
    r"169\.254\.169\.254",  # Cloud metadata SSRF target
    r"powershell\s+-enc",
]

ALLOWED_DOMAINS = {"api.company.com", "docs.company.com", "github.com"}

class AgentActionFirewall:
    def inspect_tool_call(self, agent_id: str, tool_name: str, arguments: dict) -> dict:
        risk_score = 0
        violations = []
        serialized_args = json.dumps(arguments).lower()

        # 1. Check High-Privilege Tool Blocklist
        if tool_name in RESTRICTED_TOOLS:
            risk_score += 75
            violations.append(f"RESTRICTED_TOOL_INVOCATION: '{tool_name}' requires human approval")

        # 2. Inspect Tool Arguments for Destructive Payloads / SSRF / Path Traversal
        for pattern in DANGEROUS_ARG_PATTERNS:
            if re.search(pattern, serialized_args):
                risk_score += 80
                violations.append(f"MALICIOUS_ARGUMENT_PATTERN: {pattern}")

        # 3. Egress Domain Validation for HTTP/Webhook Tools
        if "url" in arguments:
            url = str(arguments["url"]).lower()
            if not any(domain in url for domain in ALLOWED_DOMAINS):
                risk_score += 65
                violations.append(f"UNAUTHORIZED_EGRESS_DOMAIN: {url}")

        final_score = min(risk_score, 100)
        return {
            "agent_id": agent_id,
            "tool_name": tool_name,
            "risk_score": final_score,
            "decision": "DENY" if final_score >= 60 else "ALLOW",
            "violations": violations,
        }
