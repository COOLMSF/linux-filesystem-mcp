import os
import json
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException

app = FastAPI(title="MCP Filesystem Server")

# Sandbox root (all operations restricted here)
SANDBOX_ROOT = Path("./sandbox").resolve()
SANDBOX_ROOT.mkdir(parents=True, exist_ok=True)


def resolve_path(rel_path: str) -> Path:
    """Ensure the path stays inside SANDBOX_ROOT."""
    abs_path = (SANDBOX_ROOT / rel_path).resolve()
    if not abs_path.is_relative_to(SANDBOX_ROOT):
        raise HTTPException(status_code=403, detail="Path escapes sandbox")
    return abs_path


@app.post("/rpc")
async def handle_rpc(req: Request):
    body = await req.json()
    method = body.get("method")
    params = body.get("params", {})

    try:
        if method == "fs.write":
            path = resolve_path(params["path"])
            os.makedirs(path.parent, exist_ok=True)
            with open(path, "wb") as f:
                f.write(params["content"].encode())
            return {"result": f"Wrote {path}"}

        elif method == "fs.read":
            path = resolve_path(params["path"])
            with open(path, "rb") as f:
                data = f.read().decode()
            return {"result": data}

        elif method == "fs.delete":
            path = resolve_path(params["path"])
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                os.rmdir(path)
            else:
                raise FileNotFoundError("Not found")
            return {"result": f"Deleted {path}"}

        elif method == "fs.mkdir":
            path = resolve_path(params["path"])
            path.mkdir(parents=params.get("parents", False), exist_ok=True)
            return {"result": f"Created dir {path}"}

        else:
            raise HTTPException(status_code=400, detail=f"Unknown method {method}")

    except Exception as e:
        return {"error": str(e)}
