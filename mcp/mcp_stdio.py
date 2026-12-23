"""Tiny MCP server over stdio (JSON-RPC 2.0, one JSON message per line).

Standard library only, so the server runs with any Python 3.10+ and needs no install.
Supports: initialize, ping, tools/list, tools/call.
"""
import json
import sys
import traceback

SUPPORTED = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]


class Server:
    def __init__(self, name, version, instructions=""):
        self.name = name
        self.version = version
        self.instructions = instructions
        self.tools = {}

    def tool(self, name, description, schema, title=None, read_only=True, open_world=False):
        def deco(fn):
            ann = {"readOnlyHint": read_only, "destructiveHint": False,
                   "idempotentHint": True, "openWorldHint": open_world}
            if title:
                ann["title"] = title
            spec = {"name": name, "description": description, "inputSchema": schema, "annotations": ann}
            if title:
                spec["title"] = title
            self.tools[name] = (spec, fn)
            return fn
        return deco

    def _send(self, msg):
        sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    def _result(self, mid, result):
        self._send({"jsonrpc": "2.0", "id": mid, "result": result})

    def _error(self, mid, code, message):
        self._send({"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}})

    def handle(self, msg):
        method = msg.get("method")
        mid = msg.get("id")
        is_request = "id" in msg
        params = msg.get("params") or {}
        if method == "initialize":
            asked = params.get("protocolVersion")
            ver = asked if asked in SUPPORTED else SUPPORTED[0]
            res = {"protocolVersion": ver,
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": self.name, "version": self.version}}
            if self.instructions:
                res["instructions"] = self.instructions
            return self._result(mid, res)
        if method == "ping":
            return self._result(mid, {})
        if method == "tools/list":
            return self._result(mid, {"tools": [s for s, _ in self.tools.values()]})
        if method == "tools/call":
            name = params.get("name")
            if name not in self.tools:
                return self._error(mid, -32602, "Unknown tool: %s" % name)
            try:
                text, is_error = self.tools[name][1](**(params.get("arguments") or {}))
            except TypeError as e:
                text, is_error = "Bad arguments: %s" % e, True
            except Exception as e:  # report, never crash the server
                text, is_error = "Tool failed: %s" % e, True
                traceback.print_exc(file=sys.stderr)
            return self._result(mid, {"content": [{"type": "text", "text": text}], "isError": bool(is_error)})
        # Answer the optional list calls with empty lists instead of "method not found",
        # so MCP inspectors that ask for them (Glama lists resources and prompts) get a clean reply.
        if method == "resources/list":
            return self._result(mid, {"resources": []})
        if method == "resources/templates/list":
            return self._result(mid, {"resourceTemplates": []})
        if method == "prompts/list":
            return self._result(mid, {"prompts": []})
        if not is_request:
            return None  # notifications such as notifications/initialized
        return self._error(mid, -32601, "Method not found: %s" % method)

    def run(self):
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                self._error(None, -32700, "Parse error")
                continue
            batch = msg if isinstance(msg, list) else [msg]
            for m in batch:
                if isinstance(m, dict):
                    self.handle(m)
