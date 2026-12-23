"""mcp-tool-lint: lint MCP tool definitions. Zero dependencies."""
from .core import InputError, estimate_tokens, extract_tools, lint_document, lint_tools

__version__ = "1.0.0"
__all__ = ["InputError", "estimate_tokens", "extract_tools", "lint_document", "lint_tools", "__version__"]
