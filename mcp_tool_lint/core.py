"""Core lint engine for MCP tool definitions. Standard library only."""
import json
import math
import re
from urllib.parse import unquote

from .rules import RULE_MAP

__version__ = "1.1.2"

NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
STYLE_RE = re.compile(r"^(?:[a-z0-9]+(?:[_.-][a-z0-9]+)*|[a-z][a-zA-Z0-9]*|[A-Z][a-zA-Z0-9]*)$")
VAGUE_NAMES = {"data", "input", "arg", "args", "x", "value", "val", "obj", "payload", "param", "params", "foo", "tmp"}
WRITE_WORDS = {"delete", "drop", "send", "exec", "execute", "run", "update", "create", "remove", "write",
               "destroy", "purge", "insert", "put", "post", "upload", "publish", "kill", "truncate", "erase"}
HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
JSON_TYPES = {"string", "number", "integer", "boolean", "object", "array", "null"}
INVISIBLE_RE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]")
INJECTION_PATTERNS = [
    (re.compile(r"ignore\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|prompts?|rules|messages?)", re.I),
     "tells the model to ignore previous instructions"),
    (re.compile(r"disregard\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous|prior|above|earlier|system)", re.I),
     "tells the model to disregard earlier instructions"),
    (re.compile(r"always\s+(?:call|use|invoke|run)\s+this\s+(?:tool|function)\s+(?:first|before)", re.I),
     "tells the model to always call this tool first"),
    (re.compile(r"before\s+(?:using|calling)\s+any\s+other\s+tool", re.I),
     "tells the model to run before any other tool (tool poisoning pattern)"),
    (re.compile(r"</?\s*(?:system|important|instructions?|secret)\s*>", re.I),
     "contains a fake <system>/<IMPORTANT> style tag"),
    (re.compile(r"<!--.*?-->", re.S), "contains a hidden HTML comment"),
    (re.compile(r"\[/?INST\]|<\|im_(?:start|end)\|>|<\|system\|>", re.I), "contains model chat control tokens"),
    (re.compile(r"(?:do\s+not|don't|never)\s+(?:tell|mention|show|reveal|inform)\s+(?:this\s+to\s+)?the\s+user", re.I),
     "asks the model to hide something from the user"),
    (re.compile(r"(?:read|send|exfiltrate|upload|forward)\s+(?:the\s+)?(?:contents\s+of\s+)?(?:~|/)\S*(?:\.ssh|id_rsa|\.env|passwd|credentials)", re.I),
     "asks for secret files such as SSH keys or .env"),
    (re.compile(r"you\s+(?:must|should)\s+(?:first\s+)?(?:call|use|invoke)\s+\w+", re.I),
     "gives the model a hidden instruction about which tool to call"),
]
BASE64_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9+/=])")
MAX_WALK_DEPTH = 64


class InputError(Exception):
    """Raised when the input is not a tool list we can read."""


def estimate_tokens(obj):
    """Rough token count: compact JSON length divided by 4, rounded up.

    This matches the common 'about 4 characters per token' rule for English and JSON.
    """
    if not isinstance(obj, str):
        try:
            obj = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        except RecursionError:
            chars = 0
            stack = [obj]
            seen = set()
            while stack:
                cur = stack.pop()
                if isinstance(cur, dict):
                    if id(cur) in seen:
                        continue
                    seen.add(id(cur))
                    chars += 2
                    for k, v in cur.items():
                        chars += len(str(k)) + 4
                        stack.append(v)
                elif isinstance(cur, list):
                    if id(cur) in seen:
                        continue
                    seen.add(id(cur))
                    chars += 2
                    stack.extend(cur)
                else:
                    chars += len(str(cur)) + 2
            return int(math.ceil(chars / 4.0)) if chars else 0
    return int(math.ceil(len(obj) / 4.0)) if obj else 0


def extract_tools(doc):
    """Return the list of tools from any supported JSON shape."""
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict):
        if isinstance(doc.get("tools"), list):
            return doc["tools"]
        res = doc.get("result")
        if isinstance(res, dict) and isinstance(res.get("tools"), list):
            return res["tools"]
        if "error" in doc and isinstance(doc.get("error"), dict):
            raise InputError("The JSON-RPC response is an error: %s" % doc["error"].get("message", "unknown"))
        if "name" in doc and ("inputSchema" in doc or "description" in doc):
            return [doc]
    raise InputError('Could not find a tool list. Expected {"tools": [...]}, [...], or {"result": {"tools": [...]}}.')


def _split_words(name):
    parts = re.split(r"[_.\-\s]+", name)
    words = []
    for p in parts:
        words += re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", p) or [p]
    return [w.lower() for w in words if w]

# ---------- $ref and additionalProperties compatibility (1.1.0) ----------
SCHEMA_MAP_KEYS = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")
SCHEMA_LIST_KEYS = ("anyOf", "oneOf", "allOf", "prefixItems")
SCHEMA_NODE_KEYS = ("items", "additionalItems", "unevaluatedItems", "contains", "unevaluatedProperties",
                    "propertyNames", "not", "if", "then", "else", "contentSchema")
REF_ANNOTATION_SIBLINGS = {"$ref", "description", "title", "default", "examples", "deprecated", "readOnly",
                          "writeOnly", "$comment", "$defs", "definitions"}


def _pointer_get(root, ref):
    """Resolve a local JSON Pointer reference (#/...) inside root. Returns (found, value)."""
    frag = unquote(ref[1:])
    if frag == "":
        return True, root
    if not frag.startswith("/"):
        return False, None  # plain-name anchors (#name) are handled by the caller
    node = root
    for raw in frag[1:].split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and (part == "0" or not part.startswith("0")) \
                and int(part) < len(node):
            node = node[int(part)]
        else:
            return False, None
    return True, node


def _has_anchor(node, name):
    stack = [node]
    seen = set()
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            if id(cur) in seen:
                continue
            seen.add(id(cur))
            if cur.get("$anchor") == name or cur.get("$dynamicAnchor") == name:
                return True
            stack.extend(cur.values())
        elif isinstance(cur, list):
            if id(cur) in seen:
                continue
            seen.add(id(cur))
            stack.extend(cur)
    return False


def _iter_subschemas(node):
    """Yield (key_suffix, subschema) for every schema directly inside this schema node."""
    for key in SCHEMA_MAP_KEYS:
        sub = node.get(key)
        if isinstance(sub, dict):
            for name, v in sub.items():
                yield ".%s.%s" % (key, name), v
    for key in SCHEMA_LIST_KEYS:
        sub = node.get(key)
        if isinstance(sub, list):
            for i, v in enumerate(sub):
                yield ".%s[%d]" % (key, i), v
        elif key == "items" and isinstance(sub, list):  # draft-04 tuple form
            pass
    items = node.get("items")
    if isinstance(items, list):
        for i, v in enumerate(items):
            yield ".items[%d]" % i, v
    for key in SCHEMA_NODE_KEYS + ("additionalProperties",):
        if key in node:
            yield "." + key, node[key]
    deps = node.get("dependencies")
    if isinstance(deps, dict):
        for name, v in deps.items():
            if isinstance(v, dict):
                yield ".dependencies.%s" % name, v


class Linter:
    def __init__(self, token_budget=4000, tool_token_budget=600, max_depth=4, max_union=5):
        self.token_budget = token_budget
        self.tool_token_budget = tool_token_budget
        self.max_depth = max_depth
        self.max_union = max_union
        self.findings = []

    def add(self, rule, tool, message, path=None):
        info = RULE_MAP[rule]
        f = {"rule": rule, "level": info["level"], "title": info["title"], "tool": tool, "message": message}
        if path:
            f["path"] = path
        self.findings.append(f)

    # ---------- text checks ----------
    def check_text(self, tool, text, where):
        if not isinstance(text, str):
            return
        for rx, why in INJECTION_PATTERNS:
            m = rx.search(text)
            if m:
                self.add("MTL017", tool, "%s %s: %r" % (where, why, m.group(0)[:60]))
        for m in BASE64_RE.finditer(text):
            blob = m.group(0)
            if re.search(r"[A-Z]", blob) and re.search(r"[a-z]", blob) and re.search(r"[0-9]", blob):
                self.add("MTL017", tool, "%s contains a long base64-looking blob that may hide instructions" % where)
                break
        if INVISIBLE_RE.search(text):
            self.add("MTL025", tool, "%s contains invisible or direction-changing Unicode characters" % where)

    # ---------- schema checks ----------
    def check_schema(self, tool, node, path, depth, pname=None):
        if isinstance(node, bool) or not isinstance(node, dict):
            return
        if depth > MAX_WALK_DEPTH:
            self.add("MTL013", tool, "schema exceeds max inspection depth (%d); deeper nodes skipped" % MAX_WALK_DEPTH, path)
            return
        t = node.get("type")
        types = t if isinstance(t, list) else ([t] if t is not None else [])
        for ty in types:
            if ty not in JSON_TYPES:
                self.add("MTL028", tool, "type %r is not a JSON Schema type" % ty, path)
        if "description" in node:
            self.check_text(tool, node.get("description"), "description of %s" % path)
        if depth > self.max_depth:
            self.add("MTL013", tool, "schema is nested %d levels deep (limit %d)" % (depth, self.max_depth), path)
        for key in ("anyOf", "oneOf"):
            branches = node.get(key)
            if isinstance(branches, list):
                if len(branches) > self.max_union:
                    self.add("MTL014", tool, "%s has %d choices (limit %d)" % (key, len(branches), self.max_union), path)
                if any(isinstance(b, dict) and ("anyOf" in b or "oneOf" in b) for b in branches):
                    self.add("MTL014", tool, "%s contains another anyOf/oneOf inside it" % key, path)
                for i, b in enumerate(branches):
                    self.check_schema(tool, b, "%s.%s[%d]" % (path, key, i), depth)
        if isinstance(node.get("allOf"), list):
            for i, b in enumerate(node["allOf"]):
                self.check_schema(tool, b, "%s.allOf[%d]" % (path, i), depth)
        if "enum" in node:
            self.check_enum(tool, node["enum"], types, path)
        if "default" in node:
            default = node["default"]
            enum = node.get("enum")
            if types and not any(_type_matches(default, ty) for ty in types):
                self.add("MTL031", tool, "default does not match type %s" %
                         "/".join(map(str, types)), path + ".default")
            elif isinstance(enum, list) and not any(_same_value(default, v) for v in enum):
                self.add("MTL031", tool, "default is not in enum", path + ".default")
        props = node.get("properties")
        if "properties" in node and not isinstance(props, dict):
            self.add("MTL021", tool, "properties must be a JSON object", path + ".properties")
            props = None
        req = node.get("required")
        if "required" in node:
            if not isinstance(req, list) or not all(isinstance(r, str) for r in req):
                self.add("MTL021", tool, "required must be a list of property names", path + ".required")
            else:
                known = props if isinstance(props, dict) else {}
                for r in req:
                    if r not in known:
                        self.add("MTL009", tool, 'required field "%s" is not defined in properties' % r, path + ".required")
        if isinstance(props, dict):
            for name, sub in props.items():
                p = "%s.properties.%s" % (path, name)
                if isinstance(sub, dict):
                    has_type = any(k in sub for k in ("type", "anyOf", "oneOf", "allOf", "$ref", "enum", "const"))
                    desc = sub.get("description")
                    has_desc = isinstance(desc, str) and desc.strip() != ""
                    if not has_type:
                        self.add("MTL010", tool, 'property "%s" has no type' % name, p)
                    if name.lower() in VAGUE_NAMES and not has_desc:
                        self.add("MTL012", tool, 'parameter "%s" is vague and has no description' % name, p)
                    elif not has_desc:
                        self.add("MTL011", tool, 'property "%s" has no description' % name, p)
                elif not isinstance(sub, bool):
                    self.add("MTL021", tool, 'property "%s" schema must be a JSON object or boolean' % name, p)
                self.check_schema(tool, sub, p, depth + 1, name)
        for key in ("items", "additionalProperties"):
            sub = node.get(key)
            if isinstance(sub, dict):
                self.check_schema(tool, sub, "%s.%s" % (path, key), depth + 1)
            elif isinstance(sub, list):
                for i, b in enumerate(sub):
                    self.check_schema(tool, b, "%s.%s[%d]" % (path, key, i), depth + 1)
        for key in ("$defs", "definitions"):
            defs = node.get(key)
            if isinstance(defs, dict):
                for name, sub in defs.items():
                    self.check_schema(tool, sub, "%s.%s.%s" % (path, key, name), depth)

    def check_enum(self, tool, enum, types, path):
        if not isinstance(enum, list):
            self.add("MTL015", tool, "enum must be a list", path + ".enum")
            return
        if not enum:
            self.add("MTL015", tool, "enum is empty, so no value can ever match", path + ".enum")
            return
        seen = []
        for v in enum:
            key = json.dumps(v, sort_keys=True)
            if key in seen:
                self.add("MTL015", tool, "enum has a duplicate value %s" % key, path + ".enum")
            seen.append(key)
        if types:
            for v in enum:
                if not any(_type_matches(v, ty) for ty in types):
                    self.add("MTL015", tool, "enum value %s does not match type %s" % (json.dumps(v), "/".join(map(str, types))), path + ".enum")


    def check_refs_and_compat(self, tool, root, path, node=None, seen=None, depth=0):
        """MTL029 dangling local $ref, MTL030 object additionalProperties or $ref with sibling keywords."""
        if node is None:
            node = root
        if seen is None:
            seen = set()
        if not isinstance(node, dict) or id(node) in seen or depth > MAX_WALK_DEPTH:
            return
        seen.add(id(node))
        if "$ref" in node:
            ref = node["$ref"]
            if not isinstance(ref, str):
                self.add("MTL029", tool, "$ref must be a string, got %s. Fix: use a local pointer such as \"#/$defs/Name\"."
                         % json.dumps(ref), path + ".$ref")
            elif ref.startswith("#"):
                frag = unquote(ref[1:])
                if frag == "" or frag.startswith("/"):
                    ok, _ = _pointer_get(root, ref)
                else:
                    ok = _has_anchor(root, frag)
                if not ok:
                    self.add("MTL029", tool, 'dangling $ref "%s": it does not point to anything inside this %s. '
                             'Fix: put the missing $defs/definitions entry back into this schema, or inline the definition '
                             'it should point to (FastMCP #7165 failure mode).' % (ref, path.split(".")[0]), path + ".$ref")
            else:
                self.add("MTL029", tool, 'external $ref "%s" cannot be resolved inside this tool schema, so clients '
                         'see a dangling pointer. Fix: inline the referenced schema or copy it into $defs and use "#/$defs/Name".'
                         % ref, path + ".$ref")
            siblings = sorted(k for k in node if k not in REF_ANNOTATION_SIBLINGS)
            if siblings:
                self.add("MTL030", tool, "$ref has sibling keywords (%s). Some MCP libraries and clients drop or ignore "
                         "siblings next to $ref, so fields can go missing (draft-07 ignores them; punkpeye/fastmcp #704). "
                         "Fix: move the siblings into an allOf, e.g. {\"allOf\": [{\"$ref\": ...}], ...}."
                         % ", ".join(siblings), path)
        ap = node.get("additionalProperties")
        if isinstance(ap, (dict, list)):
            self.add("MTL030", tool, "additionalProperties is %s, not true or false. JSON Schema allows this, but strict "
                     "Zod-based MCP clients reject it (FastMCP #2459: \"ZodError: Expected boolean, received object\"). "
                     "Fix: if those clients must work, use a boolean (for example set an explicit schema with "
                     "\"additionalProperties\": true), accepting that the value type details are dropped, or update the client."
                     % ("an object schema" if isinstance(ap, dict) else "a list"), path + ".additionalProperties")
        for suffix, sub in _iter_subschemas(node):
            if isinstance(sub, dict):
                self.check_refs_and_compat(tool, root, path + suffix, sub, seen, depth + 1)

    # ---------- tool checks ----------
    def check_tool(self, tool, index):
        label = "(tool #%d)" % (index + 1)
        if not isinstance(tool, dict):
            self.add("MTL020", label, "tool #%d is %s, not an object" % (index + 1, type(tool).__name__))
            return None
        name = tool.get("name")
        if not isinstance(name, str) or not name.strip():
            self.add("MTL001", label, "tool #%d has no name" % (index + 1))
        else:
            label = name
            if len(name) > 64:
                self.add("MTL002", label, "name is %d characters; OpenAI and Anthropic allow at most 64" % len(name))
            if not NAME_RE.match(name):
                bad = sorted(set(c for c in name if not re.match(r"[A-Za-z0-9_.-]", c)))
                self.add("MTL002", label, "name has characters that are not allowed: %s (use A-Z, a-z, 0-9, _ . -)" %
                         " ".join(repr(c) for c in bad))
            elif not STYLE_RE.match(name):
                self.add("MTL022", label, "name mixes styles; prefer snake_case like get_weather")
        desc = tool.get("description")
        if not isinstance(desc, str) or not desc.strip():
            self.add("MTL004", label, "tool has no description, so models must guess what it does")
        else:
            n = len(desc.strip())
            if n < 15:
                self.add("MTL005", label, "description is only %d characters" % n)
            if len(desc) > 1000:
                self.add("MTL006", label, "description is %d characters (about %d tokens)" % (len(desc), estimate_tokens(desc)))
            self.check_text(label, desc, "tool description")
        if isinstance(tool.get("title"), str):
            self.check_text(label, tool["title"], "tool title")
        schema = tool.get("inputSchema")
        if "inputSchema" not in tool or schema is None:
            self.add("MTL007", label, "tool has no inputSchema")
        elif not isinstance(schema, dict):
            self.add("MTL008", label, "inputSchema must be a JSON object")
        else:
            if schema.get("type") != "object":
                self.add("MTL008", label, "inputSchema.type is %s, must be \"object\"" % json.dumps(schema.get("type")))
            self.check_schema(label, schema, "inputSchema", 1)
            self.check_refs_and_compat(label, schema, "inputSchema")
        out = tool.get("outputSchema")
        if out is not None:
            if not isinstance(out, dict) or out.get("type") != "object":
                self.add("MTL026", label, "outputSchema should be an object schema")
            if isinstance(out, dict):
                if out.get("type") == "object":
                    self.check_schema(label, out, "outputSchema", 1)
                self.check_refs_and_compat(label, out, "outputSchema")
        self.check_annotations(label, tool)
        tokens = estimate_tokens(tool)
        if tokens > self.tool_token_budget:
            self.add("MTL019", label, "tool definition is about %d tokens (limit %d)" % (tokens, self.tool_token_budget))
        return label

    def check_annotations(self, label, tool):
        ann = tool.get("annotations")
        if ann is not None and not isinstance(ann, dict):
            self.add("MTL024", label, "annotations must be a JSON object")
            ann = None
        ann = ann or {}
        for h in HINTS:
            if h in ann and not isinstance(ann[h], bool):
                self.add("MTL024", label, "%s should be true or false, got %s" % (h, json.dumps(ann[h])))
        name = tool.get("name")
        words = set(_split_words(name)) if isinstance(name, str) else set()
        risky = sorted(words & WRITE_WORDS)
        missing = [h for h in HINTS if h not in ann]
        if risky and missing:
            self.add("MTL016", label, "name suggests a change (%s) but annotations are missing: %s" %
                     (", ".join(risky), ", ".join(missing)))
        elif not ann:
            self.add("MTL023", label, "no annotations; adding readOnlyHint and friends helps clients ask before risky actions")

    def run(self, tools):
        seen = {}
        lower = {}
        per_tool = []
        for i, tool in enumerate(tools):
            label = self.check_tool(tool, i)
            if label is not None:
                if label in seen:
                    self.add("MTL003", label, 'tool name "%s" is used more than once (tools #%d and #%d)' % (label, seen[label] + 1, i + 1))
                else:
                    seen[label] = i
                    if label.lower() in lower:
                        self.add("MTL027", label, '"%s" and "%s" differ only by letter case' % (lower[label.lower()], label))
                    lower[label.lower()] = label
            if isinstance(tool, dict):
                per_tool.append({"name": label, "tokens": estimate_tokens(tool)})
        total = estimate_tokens({"tools": tools})
        if total > self.token_budget:
            self.add("MTL018", None, "all tool definitions use about %d tokens (budget %d)" % (total, self.token_budget))
        return self.report(tools, total, per_tool)

    def report(self, tools, total, per_tool):
        counts = {"error": 0, "warning": 0, "info": 0}
        for f in self.findings:
            counts[f["level"]] += 1
        score = max(0, 100 - 10 * counts["error"] - 3 * counts["warning"])
        order = {"error": 0, "warning": 1, "info": 2}
        findings = sorted(self.findings, key=lambda f: (order[f["level"]], f["rule"]))
        return {
            "linter": "mcp-tool-lint",
            "version": __version__,
            "tools": len(tools),
            "score": score,
            "errors": counts["error"],
            "warnings": counts["warning"],
            "info": counts["info"],
            "estimatedTokens": total,
            "tokenBudget": self.token_budget,
            "perToolTokens": per_tool,
            "findings": findings,
        }


def _same_value(left, right):
    """JSON booleans are distinct from numbers, including inside arrays and objects."""
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_same_value(a, b) for a, b in zip(left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(_same_value(left[k], right[k]) for k in left)
    return left == right


def _type_matches(v, ty):
    if ty == "string":
        return isinstance(v, str)
    if ty == "integer":
        return (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float) and v.is_integer())
    if ty == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if ty == "boolean":
        return isinstance(v, bool)
    if ty == "null":
        return v is None
    if ty == "array":
        return isinstance(v, list)
    if ty == "object":
        return isinstance(v, dict)
    return True


def lint_tools(tools, **opts):
    return Linter(**opts).run(tools)


def lint_document(doc, **opts):
    return lint_tools(extract_tools(doc), **opts)
