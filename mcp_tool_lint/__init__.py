"""mcp-tool-lint: lint MCP tool definitions. Zero dependencies."""
from .core import InputError, estimate_tokens, extract_tools, lint_document, lint_tools

__version__ = "1.1.1"
__all__ = ["InputError", "estimate_tokens", "extract_tools", "lint_document", "lint_tools", "__version__"]
