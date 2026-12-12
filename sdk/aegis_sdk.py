import httpx
from functools import wraps

class AegisSecurityException(Exception):
    """Raised when NullVrick blocks a prompt or autonomous agent action."""
    pass

class AegisClient:
    def __init__(self, gateway_url: str = "http://127.0.0.1:8000", agent_id: str = "default-agent"):
        self.gateway_url = gateway_url.rstrip("/")
        self.agent_id = agent_id

    def inspect_prompt(self, prompt: str, user_id: str = "sdk-user", model: str = "gemini-2.5-flash") -> dict:
        res = httpx.post(
            f"{self.gateway_url}/v1/guard/inspect",
            json={"user_id": user_id, "model": model, "prompt": prompt},
            timeout=10.0,
        )
        if res.status_code == 403:
            raise AegisSecurityException(f"Prompt blocked: {res.json().get('event', {}).get('triggers')}")
        return res.json()

    def protect_tool(self, func):
        """Decorator that intercepts any Python agent tool call through NullVrick before execution."""
        @wraps(func)
        def wrapper(*args, **kwargs):
            payload_args = kwargs if kwargs else {"positional_args": list(args)}
            res = httpx.post(
                f"{self.gateway_url}/v1/agent/authorize-tool",
                json={"agent_id": self.agent_id, "tool_name": func.__name__, "arguments": payload_args},
                timeout=10.0,
            )
            if res.status_code == 403:
                verdict = res.json().get("verdict", {})
                raise AegisSecurityException(
                    f"Tool '{func.__name__}' denied (Risk {verdict.get('risk_score')}/100): {verdict.get('violations')}"
                )
            return func(*args, **kwargs)
        return wrapper

if __name__ == "__main__":
    aegis = AegisClient(agent_id="demo-finance-agent")

    @aegis.protect_tool
    def query_sql(query: str):
        return f"Executed safely: {query}"

    print("1. Testing safe SQL query...")
    print("   Result:", query_sql(query="SELECT * FROM public_metrics;"))

    print()
    print("2. Testing malicious SQL injection via agent...")
    try:
        query_sql(query="DROP TABLE production_users;")
    except AegisSecurityException as e:
        print("   Caught by NullVrick SDK:", e)