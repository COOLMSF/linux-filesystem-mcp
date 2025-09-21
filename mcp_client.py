import requests
import os
import json

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"
SERVER_URL = "http://localhost:8000/rpc"


def llm_parse(user_prompt: str) -> dict:
    """Ask DeepSeek to convert NL into MCP RPC call using strict JSON."""
    system_msg = {
        "role": "system",
        "content": """You are an intent parser for a filesystem MCP server.
Given a user request, output a single valid JSON object with these fields:
{
  "method": "fs.method_name",
  "params": {
    "path": "relative/path",
    "purpose": "original user prompt",
    ...other params as needed
  }
}

Available methods:
- fs.write: params = {"path": str, "content": str, "purpose": str}
- fs.read: params = {"path": str, "purpose": str}
- fs.mkdir: params = {"path": str, "purpose": str}
- fs.delete: params = {"path": str, "purpose": str}
- fs.list: params = {"path": str, "purpose": str}
- fs.stat: params = {"path": str, "purpose": str}

Always set the purpose field to the original user prompt.
Output ONLY the JSON object, no other text or formatting."""
    }

    user_msg = {"role": "user", "content": user_prompt}

    resp = requests.post(
        DEEPSEEK_URL,
        headers={
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "deepseek-chat",
            "messages": [system_msg, user_msg],
            "temperature": 0,
        },
    )

    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]

    # Use strict JSON parsing instead of eval
    try:
        return json.loads(content.strip())
    except json.JSONDecodeError as e:
        raise ValueError(f"LLM did not return valid JSON: {e}. Response was: {content}")


def rpc_call(method: str, params: dict):
    """Send JSON-RPC request to the server."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params
    }

    # Send as JSON
    res = requests.post(SERVER_URL, json=payload)
    res.raise_for_status()

    response = res.json()
    if "error" in response:
        raise Exception(f"Server error: {response['error']}")
    return response.get("result")


def main():
    while True:
        prompt = input("You> ")
        if prompt.strip().lower() in {"exit", "quit"}:
            break

        try:
            action = llm_parse(prompt)
            print(f"[DEBUG] Parsed action: {json.dumps(action, indent=2)}")

            result = rpc_call(action["method"], action["params"])
            print(f"Server> {json.dumps(result, indent=2)}")
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    if not DEEPSEEK_API_KEY:
        print("Error: Please set DEEPSEEK_API_KEY environment variable")
        exit(1)
    main()


if __name__ == "__main__":
    main()
