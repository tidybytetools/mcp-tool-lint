"""Output formats: text, json, sarif."""
import json

from .rules import RULES

LEVEL_LABEL = {"error": "ERROR", "warning": "WARN ", "info": "INFO "}


def format_text(rep, source=None):
    lines = []
    head = "mcp-tool-lint %s" % rep["version"]
    if source:
        head += "  |  " + source
    lines.append(head)
    lines.append("")
    for level in ("error", "warning", "info"):
        group = [f for f in rep["findings"] if f["level"] == level]
        if not group:
            continue
        lines.append("%ss (%d)" % (level.capitalize(), len(group)))
        for f in group:
            who = f["tool"] if f.get("tool") else "(all tools)"
            where = "  at " + f["path"] if f.get("path") else ""
            lines.append("  %s  %s: %s%s" % (f["rule"], who, f["message"], where))
        lines.append("")
    if not rep["findings"]:
        lines.append("No problems found.")
        lines.append("")
    lines.append("Tools: %d   Estimated tokens: %d (budget %d)" % (rep["tools"], rep["estimatedTokens"], rep["tokenBudget"]))
    lines.append("Errors: %d   Warnings: %d   Info: %d" % (rep["errors"], rep["warnings"], rep["info"]))
    lines.append("Score: %d/100" % rep["score"])
    return "\n".join(lines) + "\n"


def format_json(rep):
    return json.dumps(rep, indent=2, ensure_ascii=False) + "\n"


def format_sarif(rep, source=None):
    uri = source or "tools.json"
    rules = []
    for rid, level, title in RULES:
        rules.append({
            "id": rid,
            "name": "".join(w.capitalize() for w in title.replace(",", "").replace("(", "").replace(")", "").split()),
            "shortDescription": {"text": title},
            "defaultConfiguration": {"level": {"error": "error", "warning": "warning", "info": "note"}[level]},
            "helpUri": "https://github.com/tidybytetools/mcp-tool-lint#rule-reference",
        })
    results = []
    for f in rep["findings"]:
        msg = ("%s: " % f["tool"] if f.get("tool") else "") + f["message"]
        results.append({
            "ruleId": f["rule"],
            "level": {"error": "error", "warning": "warning", "info": "note"}[f["level"]],
            "message": {"text": msg},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": uri}}}],
            "properties": {"tool": f.get("tool"), "path": f.get("path")},
        })
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "mcp-tool-lint", "version": rep["version"],
                                "informationUri": "https://github.com/tidybytetools/mcp-tool-lint",
                                "rules": rules}},
            "invocations": [{"executionSuccessful": True}],
            "results": results,
            "properties": {"score": rep["score"], "estimatedTokens": rep["estimatedTokens"], "tools": rep["tools"]},
        }],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def format_rules():
    lines = ["%-7s %-8s %s" % ("RULE", "LEVEL", "WHAT IT CHECKS")]
    for rid, level, title in RULES:
        lines.append("%-7s %-8s %s" % (rid, level, title))
    return "\n".join(lines) + "\n"
