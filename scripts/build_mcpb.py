"""Build the .mcpb bundle (one file for Claude Desktop and other MCP apps).

Usage:  python3 scripts/build_mcpb.py [output_folder]
Needs Node.js (it runs the official @anthropic-ai/mcpb packer). Prints the file path and its SHA-256.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["mcp/server.py", "mcp/mcp_stdio.py", "mcp_tool_lint/__init__.py", "mcp_tool_lint/__main__.py", "mcp_tool_lint/cli.py", "mcp_tool_lint/core.py", "mcp_tool_lint/probe.py", "mcp_tool_lint/report.py", "mcp_tool_lint/rules.py", "manifest.json", "icon.png", "LICENSE", "README.md"]
PACKER = "@anthropic-ai/mcpb@2.1.2"


def stage(dest):
    for rel in FILES:
        src = os.path.join(ROOT, rel)
        out = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copyfile(src, out)


def main():
    out_dir = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "dist-mcpb")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(ROOT, "manifest.json"), encoding="utf-8") as f:
        m = json.load(f)
    target = os.path.join(out_dir, "%s-%s.mcpb" % (m["name"], m["version"]))
    with tempfile.TemporaryDirectory() as tmp:
        stage(tmp)
        subprocess.run(["npx", "-y", PACKER, "pack", tmp, target], check=True)
    with open(target, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    print(target)
    print("sha256", sha)


if __name__ == "__main__":
    main()
