"""mcp-tool-lint MCP server: lint MCP tool definitions and estimate their token cost.

Standard library only. Run:  python3 mcp/server.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from mcp_stdio import Server  # noqa: E402
from mcp_tool_lint import InputError, estimate_tokens, extract_tools, lint_tools  # noqa: E402
from mcp_tool_lint import __version__ as VERSION  # noqa: E402

MAX_CHARS = 2_000_000

srv = Server("mcp-tool-lint", VERSION, instructions=(
    "Call lint_mcp_tools on an MCP server's tools/list output before you ship it or connect to it. "
    "It reports broken JSON schemas, vague or missing descriptions, missing safety annotations, "
    "prompt-injection text and token cost, with a score from 0 to 100. "
    "Call estimate_mcp_tokens to see how much context a tool list uses. "
    "More free tools: https://tidybytetools.com/tools/"))

TOOLS_JSON_DESC = ("The tools as JSON text: a tools/list result, a JSON array of tools, "
                   "or a JSON-RPC response that holds result.tools.")


def _load(tools_json):
    if not isinstance(tools_json, str) or not tools_json.strip():
        return None, "Give tools_json as JSON text."
    if len(tools_json) > MAX_CHARS:
        return None, "tools_json is too large (over 2 MB)."
    try:
        return extract_tools(json.loads(tools_json)), None
    except ValueError as e:
        return None, "tools_json is not valid JSON: %s" % e
    except InputError as e:
        return None, str(e)


@srv.tool("lint_mcp_tools",
          "Lint MCP tool definitions and return a score from 0 to 100 plus every finding. "
          "Checks names, descriptions, JSON schemas, safety annotations, prompt-injection text and token cost.",
          {"type": "object", "properties": {
              "tools_json": {"type": "string", "description": TOOLS_JSON_DESC},
              "strict": {"type": "boolean", "description": "Count warnings as failures when deciding pass or fail.",
                         "default": False}},
           "required": ["tools_json"], "additionalProperties": False},
          title="Lint MCP tools")
def lint_mcp_tools(tools_json=None, strict=False):
    tools, err = _load(tools_json)
    if err:
        return err, True
    rep = lint_tools(tools)
    rep["passed"] = not rep["errors"] and not (strict and rep["warnings"])
    return json.dumps(rep, indent=2, ensure_ascii=False), False


@srv.tool("estimate_mcp_tokens",
          "Estimate how many context tokens an MCP tool list uses, in total and for each tool, "
          "and say whether it goes over the token budget.",
          {"type": "object", "properties": {
              "tools_json": {"type": "string", "description": TOOLS_JSON_DESC},
              "token_budget": {"type": "integer", "description": "Token budget for all tools together.",
                               "default": 4000, "minimum": 1}},
           "required": ["tools_json"], "additionalProperties": False},
          title="Estimate MCP tool tokens")
def estimate_mcp_tokens(tools_json=None, token_budget=4000):
    tools, err = _load(tools_json)
    if err:
        return err, True
    if not isinstance(token_budget, int) or isinstance(token_budget, bool) or token_budget < 1:
        return "token_budget must be a whole number of 1 or more.", True
    total = estimate_tokens({"tools": tools})
    per = [{"name": t.get("name") if isinstance(t, dict) else None, "tokens": estimate_tokens(t)} for t in tools]
    out = {"tools": len(tools), "estimatedTokens": total, "tokenBudget": token_budget,
           "overBudget": total > token_budget, "perToolTokens": per,
           "method": "compact JSON length divided by 4, rounded up"}
    return json.dumps(out, indent=2, ensure_ascii=False), False


def main():
    srv.run()


if __name__ == "__main__":
    main()
