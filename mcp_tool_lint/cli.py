"""Command line for mcp-tool-lint."""
import argparse
import json
import sys

from . import __version__
from .core import InputError, extract_tools, lint_tools
from .report import format_json, format_rules, format_sarif, format_text


def build_parser():
    p = argparse.ArgumentParser(
        prog="mcp-tool-lint",
        description="Lint MCP tool definitions (tools/list) for broken schemas, wasted tokens, "
                    "missing safety annotations and prompt-injection text.")
    p.add_argument("file", nargs="?", help="JSON file with tools, or - to read stdin")
    p.add_argument("--cmd", help='Start a local stdio MCP server and lint its tools, e.g. --cmd "python my_server.py"')
    p.add_argument("--timeout", type=float, default=15.0, help="Seconds to wait for --cmd server replies (default 15)")
    p.add_argument("--format", choices=("text", "json", "sarif"), default="text", help="Output format (default text)")
    p.add_argument("--strict", action="store_true", help="Exit 1 on warnings too, not only errors")
    p.add_argument("--token-budget", type=int, default=4000, help="Token budget for all tools together (default 4000)")
    p.add_argument("--tool-token-budget", type=int, default=600, help="Token budget for one tool (default 600)")
    p.add_argument("--fail-under", type=int, default=None, metavar="SCORE", help="Exit 1 if the score is below SCORE")
    p.add_argument("--list-rules", action="store_true", help="Print every rule and exit")
    p.add_argument("--version", action="version", version="mcp-tool-lint " + __version__)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.list_rules:
        sys.stdout.write(format_rules())
        return 0
    if bool(args.file) == bool(args.cmd):
        sys.stderr.write("Give exactly one input: a JSON file, - for stdin, or --cmd \"...\".\n")
        return 2
    source = None
    try:
        if args.cmd:
            from .probe import probe_stdio
            tools = probe_stdio(args.cmd, timeout=args.timeout)
            source = "cmd: " + args.cmd
        else:
            if args.file == "-":
                raw = sys.stdin.read()
                source = "stdin"
            else:
                source = args.file
                with open(args.file, "r", encoding="utf-8-sig") as f:
                    raw = f.read()
            try:
                doc = json.loads(raw)
            except ValueError as e:
                raise InputError("Not valid JSON: %s" % e)
            tools = extract_tools(doc)
        rep = lint_tools(tools, token_budget=args.token_budget, tool_token_budget=args.tool_token_budget)
    except InputError as e:
        sys.stderr.write("mcp-tool-lint: %s\n" % e)
        return 2
    except OSError as e:
        sys.stderr.write("mcp-tool-lint: cannot read input: %s\n" % e)
        return 2
    if args.format == "json":
        sys.stdout.write(format_json(rep))
    elif args.format == "sarif":
        sys.stdout.write(format_sarif(rep, source))
    else:
        sys.stdout.write(format_text(rep, source))
    if rep["errors"] or (args.strict and rep["warnings"]):
        return 1
    if args.fail_under is not None and rep["score"] < args.fail_under:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
