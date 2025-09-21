import requests
import os

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"
SERVER_URL = "http://localhost:8000/rpc"


def llm_parse(user_prompt: str) -> dict:
    """Ask DeepSeek to convert NL into MCP RPC call."""
    system_msg = {
        "role": "system",
        "content": "You are an intent parser for a filesystem MCP. "
                   "Given a user request, output JSON with fields: method, params."
                   "Available methods: fs.write(path, content), fs.read(path), "
                   "fs.delete(path), fs.mkdir(path, parents=false)."
    }

    user_msg = {"role": "user", "content": user_prompt}

    resp = requests.post(
        DEEPSEEK_URL,
        headers={
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "deepseek-chat",  # adjust if you use deepseek-coder or another
            "messages": [system_msg, user_msg],
            "temperature": 0,
        },
    )

    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return eval(content)  # trusted output: {"method": ..., "params": {...}}


def rpc_call(method: str, params: dict):
    res = requests.post(SERVER_URL, json={"method": method, "params": params})
    res.raise_for_status()
    return res.json()


def main():
    while True:
        prompt = input("You> ")
        if prompt.strip().lower() in {"exit", "quit"}:
            break

        action = llm_parse(prompt)
        print(f"[DEBUG] Parsed LLM action: {action}")

        result = rpc_call(action["method"], action["params"])
        print("Server>", result)


if __name__ == "__main__":
    main()
