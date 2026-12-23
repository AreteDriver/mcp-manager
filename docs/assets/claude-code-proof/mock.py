import json, os, socket, signal, subprocess, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

d, claude = map(Path, sys.argv[1:])
seen = set()
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_POST(self):
        p = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.split("?")[0] == "/v1/messages/count_tokens":
            data = b'{"input_tokens":64}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path.split("?")[0] != "/v1/messages":
            self.send_error(404)
            return
        name = "mcp__demo__demo_status"
        pass
        tool = any(x.get("name") == name for x in p.get("tools", []))
        blocks = [b for m in p.get("messages", []) if isinstance(m.get("content"), list) for b in m["content"]]
        result = next((b for b in blocks if b.get("type") == "tool_result" and b.get("tool_use_id") == "toolu_localdemo"), None)
        if result:
            content = result.get("content")
            try:
                structured = json.loads(content) if isinstance(content, str) else None
            except json.JSONDecodeError:
                structured = None
            exact = structured == {"result": "MCP demo OK"} or content == "MCP demo OK" or any(isinstance(b, dict) and b.get("type") == "text" and b.get("text") == "MCP demo OK" for b in (content if isinstance(content, list) else []))
            if exact and not result.get("is_error"):
                seen.add("invoked")
            body = {"type":"text","text":"Local verification complete."}
        elif tool:
            seen.add("discovered")
            body = {"type":"tool_use","id":"toolu_localdemo","name":name,"input":{}}
        else:
            body = {"type":"text","text":"Local test fixture."}
        stop = "tool_use" if body["type"] == "tool_use" else "end_turn"
        msg = {"id":"msg_localdemo","type":"message","role":"assistant","model":p.get("model","fixture"),"content":[],"stop_reason":None,"stop_sequence":None,"usage":{"input_tokens":64,"output_tokens":0}}
        if not p.get("stream"):
            data = json.dumps(dict(msg,content=[body],stop_reason=stop)).encode()
            ct = "application/json"
        else:
            ct = "text/event-stream"
            start = dict(body)
            if stop != "tool_use":
                start["text"] = ""
            delta = {"type":"input_json_delta","partial_json":"{}"} if stop == "tool_use" else {"type":"text_delta","text":body["text"]}
            frames = [
                ("message_start", {"message":msg}),
                ("content_block_start", {"index":0,"content_block":start}),
                ("content_block_delta", {"index":0,"delta":delta}),
                ("content_block_stop", {"index":0}),
                ("message_delta", {"delta":{"stop_reason":stop,"stop_sequence":None},"usage":{"output_tokens":8}}),
                ("message_stop", {}),
            ]
            data = "".join("event: "+k+"\ndata: "+json.dumps(dict(v,type=k))+"\n\n" for k,v in frames).encode()
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
assert {name for _,name in socket.if_nameindex()} == {"lo"}
s = ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=s.serve_forever,daemon=True).start()
e = dict(os.environ, ANTHROPIC_BASE_URL=f"http://127.0.0.1:{s.server_port}", ANTHROPIC_API_KEY="fixture-not-a-credential", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", ENABLE_TOOL_SEARCH="false")
with (d/"client.log").open("w") as out:
    c = subprocess.run([str(claude),"-p","Call demo_status exactly once.","--output-format","json","--tools","","--permission-mode","dontAsk","--allowedTools","mcp__demo__demo_status","--max-turns","3"],cwd=d/"project",env=e,stdout=out,stderr=subprocess.STDOUT,timeout=38)
print("CLAUDE_EXIT",c.returncode,"DISCOVERED",int("discovered" in seen),"INVOKED_EXACT",int("invoked" in seen),flush=True)
sys.exit(0 if c.returncode == 0 and seen == {"discovered","invoked"} else 1)
