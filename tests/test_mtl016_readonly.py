"""Tests for MTL016 when a write-style tool is marked readOnlyHint: true."""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mcp_tool_lint import lint_tools  # noqa: E402
from mcp_tool_lint.cli import main  # noqa: E402

ANN = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


def tool(name, annotations=None):
    return {
        "name": name,
        "description": "Get the current weather for a city by name.",
        "inputSchema": {"type": "object", "properties": {"city": {"type": "string", "description": "City name."}}},
        "annotations": dict(ANN if annotations is None else annotations),
    }


def rules_of(rep, level=None):
    return [f["rule"] for f in rep["findings"] if level is None or f["level"] == level]


class ReadOnlyWriteTools(unittest.TestCase):
    def test_write_style_tool_with_read_only_hint_warns(self):
        for name in ("delete_user", "deleteUser", "drop_table", "send_email", "exec_sql", "update_row"):
            with self.subTest(name=name):
                rep = lint_tools([tool(name)])
                self.assertIn("MTL016", rules_of(rep, "warning"))
        rep = lint_tools([tool("delete_user")])
        msg = [f["message"] for f in rep["findings"] if f["rule"] == "MTL016"][0]
        self.assertIn("delete", msg)
        self.assertIn("readOnlyHint is true", msg)

    def test_write_style_tool_with_read_only_hint_false_is_not_flagged(self):
        rep = lint_tools([tool("delete_user", dict(ANN, readOnlyHint=False))])
        self.assertNotIn("MTL016", rules_of(rep))

    def test_read_style_tool_with_read_only_hint_is_not_flagged(self):
        for name in ("get_user", "list_tables", "read_file", "search_docs"):
            with self.subTest(name=name):
                self.assertNotIn("MTL016", rules_of(lint_tools([tool(name)])))

    def test_list_rules_describes_read_only_conflict(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["--list-rules"])
        self.assertEqual(code, 0)
        line = [line for line in out.getvalue().splitlines() if line.startswith("MTL016")][0]
        self.assertIn("readOnlyHint: true", line)


if __name__ == "__main__":
    unittest.main()
