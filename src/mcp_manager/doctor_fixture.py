"""Isolated stdio fixture. Run as a script with Python -I -S."""

import json
import secrets
import sys
from typing import Any


def serve(destination: str) -> None:
    ready = False
    listed = False
    for line in sys.stdin:
        message = json.loads(line)
        method = message.get("method")
        params = message.get("params", {})
        result: dict[str, Any]
        if method == "initialize":
            result = {
                "protocolVersion": params["protocolVersion"],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "arete", "version": "1"},
            }
        elif method == "notifications/initialized":
            ready = True
            continue
        elif ready and method == "tools/list":
            listed = True
            result = {
                "tools": [
                    {
                        "name": "check",
                        "description": "Return diagnostic receipt",
                        "inputSchema": {"type": "object", "properties": {}},
                    }
                ]
            }
        elif (
            listed
            and method == "tools/call"
            and params.get("name") == "check"
            and not params.get("arguments")
        ):
            receipt = secrets.token_hex(24)
            with open(destination, "x", encoding="ascii") as stream:
                stream.write(receipt)
            result = {"content": [{"type": "text", "text": receipt}]}
        elif method == "ping":
            result = {}
        else:
            if "id" in message:
                print(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": message["id"],
                            "error": {"code": -32601, "message": "Unsupported"},
                        }
                    ),
                    flush=True,
                )
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}), flush=True)


if __name__ == "__main__":
    serve(sys.argv[1])
