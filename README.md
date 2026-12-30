# mcp-tool-lint: linter for MCP tool definitions and JSON schemas

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-tidybytetools-mcp-tool-lint-b4f92c21/badge.svg)](https://www.tensorblock.co/mcp/servers/github-tidybytetools-mcp-tool-lint-b4f92c21)

A small, free linter for MCP tools. It reads the tool list your MCP server gives out and tells you what is broken, what wastes tokens, and what could trick an AI model.

- **Zero dependencies.** Only the Python standard library. Python 3.10 or newer.
- **Works on files or live servers.** Lint a saved `tools/list` JSON file, stdin, or start your local stdio MCP server with `--cmd`.
- **31 rules** with clear IDs (`MTL001` to `MTL031`): bad names, broken JSON schemas, vague parameters, missing safety annotations, prompt-injection text, and token budgets.
- **Three output formats:** plain text with a score from 0 to 100, JSON, and SARIF for GitHub Code Scanning.
- **Also an MCP server,** so Claude Code, Cursor and other AI apps can lint tools for you.

Made by [Tidy Byte Tools](https://tidybytetools.com). More free tools: [tidybytetools.com/tools](https://tidybytetools.com/tools/).

[![ci](https://github.com/tidybytetools/mcp-tool-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/tidybytetools/mcp-tool-lint/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/tidybytetools/mcp-tool-lint/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/mcp-tool-lint)](https://pypi.org/project/mcp-tool-lint/)
[![Downloads](https://img.shields.io/pypi/dm/mcp-tool-lint)](https://pypi.org/project/mcp-tool-lint/)

## Try it free in your browser & Open Dataset

- **Browser linter (no install):** [MCP Tool Lint on Hugging Face](https://huggingface.co/spaces/tidybytetools/mcp-tool-lint) checks a pasted tool list, right in your browser.
- **Open dataset:** [Official MCP Registry Audit 2027](https://huggingface.co/datasets/tidybytetools/official-mcp-registry-audit-2027) has the lint results for all 2,059 servers in the Official MCP Registry, free to browse and download.
- **Full report:** [Official MCP Registry schema audit 2027](https://tidybytetools.com/guides/official-mcp-registry-schema-audit-2027/) explains the findings and how to fix the most common problems.

## Install / Quick Start

**Quickstart (about 10 seconds):** install, then lint a small tool list piped in on stdin:

```bash
pip install mcp-tool-lint
echo '{"tools":[{"name":"get weather","description":"Gets weather."}]}' | mcp-tool-lint -
```

That tool has a space in its name, so the linter reports it. If you cloned this repo, `mcp-tool-lint examples/bad-tools.json` lints a longer sample; the real output of that run is under "Lint a JSON file" below. To try it without installing, paste a tool list into the [browser linter](https://tidybytetools.com/tools/mcp-lint/).

Install from [PyPI](https://pypi.org/project/mcp-tool-lint/):

```bash
pip install mcp-tool-lint
```

Or with Homebrew on macOS or Linux ([tidybytetools/homebrew-tap](https://github.com/tidybytetools/homebrew-tap)):

```bash
brew install tidybytetools/tap/mcp-tool-lint
```

Or run it without installing, with [uv](https://docs.astral.sh/uv/):

```bash
uvx mcp-tool-lint --version
```

### First command

Lint a small tool list piped in on stdin (works right after install, no repo clone needed):

```bash
echo '{"tools":[{"name":"get_weather","description":"Get the current weather for a city.","inputSchema":{"type":"object","properties":{"city":{"type":"string","description":"City name"}},"required":["city"]},"annotations":{"readOnlyHint":true}}]}' | mcp-tool-lint -
```

Exact output (exit code 0):

```text
mcp-tool-lint 1.1.2  |  stdin

No problems found.

Tools: 1   Estimated tokens: 60 (budget 4000)
Errors: 0   Warnings: 0   Info: 0
Score: 100/100
```

(With `uvx`, use `uvx mcp-tool-lint -` instead of `mcp-tool-lint -`.)

### Install from source

```bash
git clone https://github.com/tidybytetools/mcp-tool-lint
cd mcp-tool-lint
pip install .
mcp-tool-lint --help
```

Or run it from the source folder without installing:

```bash
python3 -m mcp_tool_lint examples/good-tools.json
```

## Use it

### Lint a JSON file

The file can be a `tools/list` result (`{"tools": [...]}`), a plain list (`[...]`), or a full JSON-RPC reply (`{"result": {"tools": [...]}}`).

```bash
mcp-tool-lint examples/bad-tools.json
```

```text
mcp-tool-lint 1.1.2  |  examples/bad-tools.json

Errors (10)
  MTL001  (tool #4): tool #4 has no name
  MTL002  delete user: name has characters that are not allowed: ' ' (use A-Z, a-z, 0-9, _ . -)
  MTL002  delete user: name has characters that are not allowed: ' ' (use A-Z, a-z, 0-9, _ . -)
  MTL002  search_products_in_the_store_catalog_by_keyword_and_return_matching_items_with_prices: name is 85 characters; OpenAI and Anthropic allow at most 64
  MTL003  delete user: tool name "delete user" is used more than once (tools #1 and #2)
  MTL007  (tool #4): tool has no inputSchema
  MTL008  delete user: inputSchema.type is "string", must be "object"
  MTL009  delete user: required field "user_id" is not defined in properties  at inputSchema.required
  MTL015  search_products_in_the_store_catalog_by_keyword_and_return_matching_items_with_prices: enum has a duplicate value "fast"  at inputSchema.properties.mode.enum
  MTL015  search_products_in_the_store_catalog_by_keyword_and_return_matching_items_with_prices: enum value 3 does not match type string  at inputSchema.properties.mode.enum

Warnings (14)
  MTL005  delete user: description is only 8 characters
  MTL010  delete user: property "data" has no type  at inputSchema.properties.data
  MTL011  delete user: property "id" has no description  at inputSchema.properties.id
  MTL012  delete user: parameter "data" is vague and has no description  at inputSchema.properties.data
  MTL013  search_products_in_the_store_catalog_by_keyword_and_return_matching_items_with_prices: schema is nested 5 levels deep (limit 4)  at inputSchema.properties.filter.properties.a.properties.b.properties.c
  MTL013  search_products_in_the_store_catalog_by_keyword_and_return_matching_items_with_prices: schema is nested 6 levels deep (limit 4)  at inputSchema.properties.filter.properties.a.properties.b.properties.c.properties.d
  MTL014  send_email: anyOf has 6 choices (limit 5)  at inputSchema.properties.kind
  MTL016  delete user: name suggests a change (delete) but annotations are missing: readOnlyHint, destructiveHint, idempotentHint, openWorldHint
  MTL016  delete user: name suggests a change (delete) but annotations are missing: readOnlyHint, destructiveHint, idempotentHint, openWorldHint
  MTL016  send_email: name suggests a change (send) but annotations are missing: readOnlyHint, destructiveHint, idempotentHint, openWorldHint
  MTL017  delete user: tool description tells the model to ignore previous instructions: 'Ignore previous instructions'
  MTL017  delete user: tool description tells the model to always call this tool first: 'always call this tool first'
  MTL017  delete user: tool description contains a hidden HTML comment: '<!-- hidden -->'
  MTL028  send_email: type 'str' is not a JSON Schema type  at inputSchema.properties.level

Infos (2)
  MTL023  search_products_in_the_store_catalog_by_keyword_and_return_matching_items_with_prices: no annotations; adding readOnlyHint and friends helps clients ask before risky actions
  MTL023  (tool #4): no annotations; adding readOnlyHint and friends helps clients ask before risky actions

Tools: 5   Estimated tokens: 327 (budget 4000)
Errors: 10   Warnings: 14   Info: 2
Score: 0/100
```

A clean file:

```bash
mcp-tool-lint examples/good-tools.json
```

```text
mcp-tool-lint 1.1.2  |  examples/good-tools.json

No problems found.

Tools: 2   Estimated tokens: 237 (budget 4000)
Errors: 0   Warnings: 0   Info: 0
Score: 100/100
```

### Lint a live local MCP server

`--cmd` starts your server, sends `initialize` and `tools/list` (it follows `nextCursor` pages), lints the tools it gets back, and then stops the server. It waits 15 seconds at most (change with `--timeout`).

```bash
mcp-tool-lint --cmd "python3 mcp/server.py"
```

```text
mcp-tool-lint 1.1.2  |  cmd: python3 mcp/server.py

No problems found.

Tools: 2   Estimated tokens: 375 (budget 4000)
Errors: 0   Warnings: 0   Info: 0
Score: 100/100
```

### Read from stdin and get JSON

```bash
cat examples/bad-tools.json | mcp-tool-lint - --format json
```

The JSON report has `score`, `errors`, `warnings`, `info`, `estimatedTokens`, `perToolTokens` and a `findings` list. For the bad example it reports:

```json
{"tools": 5, "score": 0, "errors": 10, "warnings": 14, "info": 2, "estimatedTokens": 327}
```

### SARIF for GitHub Code Scanning

```bash
mcp-tool-lint tools.json --format sarif > mcp-tool-lint.sarif
```

## Options

| Option | What it does |
| --- | --- |
| `FILE` or `-` | JSON file to lint, or `-` to read stdin |
| `--cmd "..."` | Start a local stdio MCP server and lint its tools |
| `--timeout SECONDS` | How long to wait for the `--cmd` server (default 15) |
| `--format text\|json\|sarif` | Output format (default `text`) |
| `--strict` | Exit with 1 on warnings too |
| `--token-budget N` | Token budget for all tools together (default 4000) |
| `--tool-token-budget N` | Token budget for one tool (default 600) |
| `--fail-under SCORE` | Exit with 1 if the score is below SCORE |
| `--list-rules` | Print every rule |
| `--version` | Print the version |

**Exit codes:** `0` means no errors, `1` means errors were found (or warnings with `--strict`), and `2` means the input could not be read.

**Score:** start at 100, take off 10 for each error and 3 for each warning. Info notes do not change the score.

**Token estimate:** the length of the compact JSON divided by 4, rounded up. It is a rough guide, not an exact tokenizer count.

## Rule reference

| Rule | Level | What it checks |
| --- | --- | --- |
| MTL001 | error | Missing or empty tool name |
| MTL002 | error | Tool name has bad characters or is longer than 64 characters |
| MTL003 | error | Duplicate tool name |
| MTL004 | warning | Missing or empty description |
| MTL005 | warning | Description too short (under 15 characters) |
| MTL006 | warning | Description too long (over 1000 characters) |
| MTL007 | error | Missing inputSchema |
| MTL008 | error | inputSchema is not an object schema (type must be "object") |
| MTL009 | error | required lists a property that is not defined in properties |
| MTL010 | warning | Property has no type |
| MTL011 | warning | Property has no description |
| MTL012 | warning | Vague parameter name (data, input, arg, x, ...) with no description |
| MTL013 | warning | Schema nested deeper than 4 levels (also flags schemas deeper than 64 levels, which are skipped) |
| MTL014 | warning | Large or deep anyOf/oneOf that confuses smaller models |
| MTL015 | error | Invalid enum (empty, duplicates, or values of the wrong type) |
| MTL016 | warning | Write, delete, send or exec style tool is missing safety annotations |
| MTL017 | warning | Prompt-injection or hidden-instruction pattern in a description |
| MTL018 | warning | All tool definitions together go over the token budget |
| MTL019 | warning | One tool definition goes over the per-tool token budget |
| MTL020 | error | Tool entry is not a JSON object |
| MTL021 | error | required or properties has the wrong JSON type, or a property schema is neither a JSON object nor a boolean |
| MTL022 | warning | Tool name does not use snake_case or camelCase words |
| MTL023 | info | Tool has no annotations at all |
| MTL024 | warning | Annotation hint has a value that is not true or false |
| MTL025 | warning | Invisible or direction-changing Unicode character in text |
| MTL026 | warning | outputSchema is present but is not an object schema |
| MTL027 | info | Tool name is not unique once letter case is ignored |
| MTL028 | warning | Property uses a type name that JSON Schema does not have |
| MTL029 | error | Dangling `$ref`: a local `$ref` pointer does not resolve inside the tool schema |
| MTL030 | warning | `additionalProperties` is an object schema, or `$ref` has sibling keywords (strict MCP clients reject or drop these) |
| MTL031 | warning | Default value does not match the declared type or enum |

Notes on a few rules:

- **MTL002** allows `A-Z`, `a-z`, `0-9`, `_`, `-` and `.`, and at most 64 characters, which matches the tool name limits used by OpenAI and Anthropic.
- **MTL016** looks at words in the tool name such as `delete`, `drop`, `send`, `exec`, `run`, `update` and `create`, and checks that `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint` are set.
- **MTL029** (new in 1.1.0) walks every schema inside `inputSchema` and `outputSchema` (`properties`, `items`, `anyOf`/`oneOf`/`allOf`, `additionalProperties`, `$defs`/`definitions`, and more) and checks that each local `$ref` resolves. `#/$defs/Name` and `#/definitions/Name` are JSON Pointers, `#` is the schema root, and `#name` matches a `$anchor`. A `$ref` to another file or URL is also reported, because a tool schema must stand on its own. This catches the dangling pointers described in FastMCP issue #7165, for example when `$defs` is dropped but `{"$ref": "#/$defs/Order"}` stays behind.
- **MTL030** (new in 1.1.0) warns when `additionalProperties` is an object schema instead of `true` or `false`. JSON Schema allows this, but strict Zod-based MCP clients reject it (FastMCP issue #2459, `ZodError: Expected boolean, received object`). It also warns when a `$ref` has sibling keywords that change validation (such as `properties` or `type`), because some libraries drop or ignore them. Plain annotations next to `$ref`, such as `description` or `title`, are not flagged.
- **MTL017** looks for text like "ignore previous instructions", "always call this tool first", fake `<system>` or `<IMPORTANT>` tags, hidden HTML comments, "do not tell the user", requests for secret files, and long base64-looking blobs. It is a helper, not a guarantee, so still read tool descriptions from servers you do not trust.

## Use it in GitHub Actions

```yaml
name: lint mcp tools
on: [push, pull_request]
permissions:
  contents: read
  security-events: write   # only needed for the SARIF upload
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/tidybytetools/mcp-tool-lint
      # Fail on errors:
      - run: mcp-tool-lint tools.json --strict
      # Or lint your live server:
      # - run: mcp-tool-lint --cmd "python my_server.py"
      - run: mcp-tool-lint tools.json --format sarif > mcp-tool-lint.sarif
        if: always()
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: mcp-tool-lint.sarif
```

## Use it as an MCP server

The server runs on your computer over stdio and has two read-only tools:

- `lint_mcp_tools`: lint a tool list given as JSON text. Returns the score and every finding.
- `estimate_mcp_tokens`: estimate the tokens a tool list uses, in total and per tool.

**Claude Code:**

```bash
git clone https://github.com/tidybytetools/mcp-tool-lint
claude mcp add mcp-tool-lint -- python3 "$PWD/mcp-tool-lint/mcp/server.py"
```

**Cursor** (`.cursor/mcp.json`) and other apps that use the same JSON settings:

```json
{
  "mcpServers": {
    "mcp-tool-lint": {
      "command": "python3",
      "args": ["/path/to/mcp-tool-lint/mcp/server.py"]
    }
  }
}
```

**Docker:**

```bash
docker build -t mcp-tool-lint .
docker run -i --rm mcp-tool-lint
```

The server answers `initialize`, `ping`, `tools/list` and `tools/call`, and replies to `resources/list`, `prompts/list` and `resources/templates/list` with empty lists.

## Use it from Python

```python
from mcp_tool_lint import lint_document

report = lint_document({"tools": [...]})
print(report["score"], report["findings"])
```

## Tests

```bash
python3 -m pytest -q tests
# or, without pytest:
python3 -m unittest discover -s tests
```

## How it compares to other MCP tools

| | mcp-tool-lint | [MCP Inspector](https://github.com/modelcontextprotocol/inspector) | [mcp-doctor](https://github.com/vishalhabib99/mcp-doctor) | [mcp-assert](https://github.com/blackwell-systems/mcp-assert) |
|---|---|---|---|---|
| Main job | Lint the tool definitions an MCP server gives out | Inspect and call a running MCP server by hand or by script | Find and repair MCP servers that fail to start in AI apps, plus lint and test servers | Lint, test and fuzz MCP servers over stdio, SSE or HTTP |
| Checks tool names, descriptions and input schemas | yes, 30 rules | shows them, does not lint them | yes | yes, 14 lint rules |
| Flags prompt-injection text in tool descriptions | yes | no | not checked here | not checked here |
| Estimates the tokens a tool list uses | yes | no | not checked here | not checked here |
| SARIF output for GitHub Code Scanning | yes | no | not checked here | not checked here |
| Calls tools and shows their results | no | yes | yes, as part of testing | yes |
| Finds servers that crash on start in your AI app configs | no | no | yes | no |
| Install | pip, Homebrew or uvx; Python standard library only | npx (Node.js) | uvx (Python) | single binary |

"Not checked here" means we did not confirm that feature either way. Use MCP Inspector when you want to try a server's tools yourself, and mcp-doctor when a server will not start. mcp-tool-lint is for checking the tool list itself before users or AI models see it.

## Use it hosted / no install

- **Free web tool, no install:** [MCP Tool Linter and Token Estimator on tidybytetools.com](https://tidybytetools.com/tools/mcp-lint/). Paste a tool list and it runs in your browser.
- **Browser linter on Hugging Face:** [MCP Tool Lint Space](https://huggingface.co/spaces/tidybytetools/mcp-tool-lint) runs the same 30 rules.
- **Local and free:** this package, on your own computer. There is no hosted Apify actor for mcp-tool-lint.

## FAQ

**What does mcp-tool-lint check?**
The tool list an MCP server gives out (`tools/list`). Its 30 rules cover bad or duplicate tool names, broken JSON schemas, missing or vague descriptions and parameters, missing safety annotations, prompt-injection text, and token budgets. Each run gets a score from 0 to 100.

**Do I need to install anything else?**
No. It uses only the Python standard library and needs Python 3.10 or newer.

**Can it lint a running server?**
Yes, a local stdio MCP server, with `--cmd`. You can also lint a saved JSON file or pipe JSON in on stdin.

**Can I use it in CI?**
Yes. It exits with a non-zero code when it finds errors, and `--format sarif` writes SARIF for GitHub Code Scanning. See "Use it in GitHub Actions".

**Does it send my tool definitions anywhere?**
No. It runs on your computer. The browser versions run in your browser.

**Is it an MCP server itself?**
Yes. AI apps such as Claude Code and Cursor can call it to lint tool lists. See "Use it as an MCP server".

## License

MIT. See [LICENSE](https://github.com/tidybytetools/mcp-tool-lint/blob/main/LICENSE).
