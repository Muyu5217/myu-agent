"""Tool package. Importing this module triggers registration of every built-in tool."""

from .registry import REGISTRY, ToolContext, register  # re-export

# Importing these modules is what populates REGISTRY. Order is cosmetic (affects
# the order tools appear in schema lists); terminal first keeps the common case obvious.
from . import terminal  # noqa: F401
from . import file_ops  # noqa: F401
from . import web  # noqa: F401
from . import python_exec  # noqa: F401
from . import memory_tool  # noqa: F401
from . import skill_tool  # noqa: F401

__all__ = ["REGISTRY", "ToolContext", "register"]
