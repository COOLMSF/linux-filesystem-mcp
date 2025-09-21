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
    try:
        body = await req.json()
        
        # Validate JSON-RPC 2.0 format
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Request body must be a JSON object")
        
        # Extract JSON-RPC fields
        jsonrpc_version = body.get("jsonrpc")
        request_id = body.get("id")
        method = body.get("method")
        params = body.get("params", {})
        
        # Validate required fields
        if jsonrpc_version != "2.0":
            raise HTTPException(status_code=400, detail="Invalid JSON-RPC version. Expected '2.0'")
        
        if not method:
            raise HTTPException(status_code=400, detail="Missing 'method' field")
        
        if not isinstance(params, dict):
            raise HTTPException(status_code=400, detail="'params' field must be an object")
        
        # Process the method
        try:
            if method == "fs.write":
                path = resolve_path(params["path"])
                os.makedirs(path.parent, exist_ok=True)
                with open(path, "wb") as f:
                    f.write(params["content"].encode())
                result = f"Wrote {path}"

            elif method == "fs.read":
                path = resolve_path(params["path"])
                with open(path, "rb") as f:
                    data = f.read().decode()
                result = data

            elif method == "fs.delete":
                path = resolve_path(params["path"])
                if path.is_file():
                    path.unlink()
                    result = f"Deleted file {path}"
                elif path.is_dir():
                    if params.get("recursive", False):
                        import shutil
                        shutil.rmtree(path)
                        result = f"Recursively deleted directory {path}"
                    else:
                        os.rmdir(path)
                        result = f"Deleted empty directory {path}"
                else:
                    raise FileNotFoundError(f"Path not found: {path}")
            
            elif method == "fs.list":
                path = resolve_path(params.get("path", "."))
                if not path.is_dir():
                    raise NotADirectoryError(f"Not a directory: {path}")
                result = [{
                    "name": entry.name,
                    "type": "directory" if entry.is_dir() else "file",
                    "size": entry.stat().st_size,
                    "modified": entry.stat().st_mtime
                } for entry in path.iterdir()]

            elif method == "fs.mkdir":
                path = resolve_path(params["path"])
                path.mkdir(parents=True, exist_ok=True)
                result = f"Created directory {path}"

            else:
                raise HTTPException(status_code=400, detail=f"Unknown method: {method}")

        except Exception as e:
            # Return the error response directly instead of raising HTTPException
            return {
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,
                    "message": str(e)
                },
                "id": request_id
            }
        
        # Return JSON-RPC 2.0 success response
        return {
            "jsonrpc": "2.0",
            "result": result,
            "id": request_id
        }
        
    except json.JSONDecodeError:
        return {
            "jsonrpc": "2.0",
            "error": {
                "code": -32700,
                "message": "Invalid JSON format"
            },
            "id": None
        }
    except Exception as e:
        # Fallback error response
        return {
            "jsonrpc": "2.0",
            "error": {
                "code": -32603,
                "message": f"Internal error: {str(e)}"
            },
            "id": None
        }
