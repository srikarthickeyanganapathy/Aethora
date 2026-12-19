"""MOM TV. Defer server imports until Windows access preferences have been loaded."""
from importlib import import_module

__version__ = "2.0.0-dev.5"

_EXPORTS = {
    "compare_token": "auth", "extract_token_from_headers": "auth",
    "get_loop": "loop_registry", "set_loop": "loop_registry",
    "setup_logging": "logging_config",
}


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    return getattr(import_module(f"core.{_EXPORTS[name]}"), name)
