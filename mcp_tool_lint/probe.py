"""Ask a local stdio MCP server for its tools/list. Standard library only."""
import json
import os
import queue
import shlex
import subprocess
import threading
import time

from .core import InputError

CLIENT_INFO = {"name": "mcp-tool-lint", "version": "1.1.1"}


def _reader(stream, q):
    for line in iter(stream.readline, b""):
        q.put(line)
    q.put(None)


def probe_stdio(command, timeout=15.0, protocol="2025-06-18"):
    """Start command, send initialize + tools/list, return the tools list.

    command may be a string (split like a shell, but never run through a shell) or a list.
    Raises InputError on timeout, crash, or a reply without tools.
    """
    argv = shlex.split(command) if isinstance(command, str) else list(command)
    if not argv:
        raise InputError("--cmd is empty")
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, start_new_session=(os.name == "posix"))
    except OSError as e:
        raise InputError("Could not start %r: %s" % (argv[0], e))
    q = queue.Queue()
    t = threading.Thread(target=_reader, args=(proc.stdout, q), daemon=True)
    t.start()
    deadline = time.monotonic() + timeout

    def send(msg):
        try:
            proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
            proc.stdin.flush()
        except (OSError, ValueError):
            raise InputError("The server closed its input before answering")

    def wait_for(mid):
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise InputError("Timed out after %g seconds waiting for the server" % timeout)
            try:
                line = q.get(timeout=left)
            except queue.Empty:
                raise InputError("Timed out after %g seconds waiting for the server" % timeout)
            if line is None:
                raise InputError("The server stopped before answering (exit code %s)" % proc.poll())
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue  # skip log lines that are not JSON
            if isinstance(msg, dict) and msg.get("id") == mid and ("result" in msg or "error" in msg):
                if "error" in msg:
                    raise InputError("The server returned an error: %s" % json.dumps(msg["error"])[:200])
                return msg["result"]

    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": protocol, "capabilities": {}, "clientInfo": CLIENT_INFO}})
        wait_for(1)
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = []
        cursor = None
        mid = 2
        while True:
            params = {"cursor": cursor} if cursor else {}
            send({"jsonrpc": "2.0", "id": mid, "method": "tools/list", "params": params})
            res = wait_for(mid)
            if not isinstance(res, dict) or not isinstance(res.get("tools"), list):
                raise InputError("tools/list reply did not contain a tools list")
            tools += res["tools"]
            cursor = res.get("nextCursor")
            mid += 1
            if not cursor or mid > 100:
                return tools
    finally:
        _stop(proc)


def _stop(proc):
    try:
        proc.stdin.close()
    except OSError:
        pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                import signal
                os.killpg(proc.pid, signal.SIGTERM)
            else:
                proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    try:
        proc.stdout.close()
    except OSError:
        pass
