# Changelog

All notable changes to mcp-tool-lint are listed here.

## 1.1.1 - 2026-12-23

Fixed:

- **Deep nesting no longer crashes the linter.** Very deeply nested schemas could raise `RecursionError` on Python 3.10 to 3.12. The schema walk now stops at `MAX_WALK_DEPTH = 64` and reports MTL013 ("schema exceeds max inspection depth") instead of crashing.
- **`$anchor` lookup is iterative.** `_has_anchor` now walks the schema with a stack instead of recursion, so anchor checks in MTL029 work on deeply nested schemas.
- **Token estimates survive deep input.** When `json.dumps` hits `RecursionError` on deeply nested input, `estimate_tokens` falls back to an iterative character count instead of failing.

Changed:

- **MTL021** now also reports a property schema that is neither a JSON object nor a boolean (for example `"properties": {"city": "string"}`).

Docs:

- README: new "Try it free in your browser & Open Dataset" section linking the Hugging Face browser linter, the 2,059-server audit dataset and the full 2027 audit report. TensorBlock MCP Index badge added (#1).

## 1.1.0 - 2026-12-23

- Added **MTL029** (error): dangling local `$ref`.
- Added **MTL030** (warning): object-valued `additionalProperties`, or `$ref` with sibling validation keywords.
- 30 rules in total.

## 1.0.0 - 2026-12-23

- First release: CLI and stdio MCP server, 28 rules, text, JSON and SARIF output, `.mcpb` bundle.
