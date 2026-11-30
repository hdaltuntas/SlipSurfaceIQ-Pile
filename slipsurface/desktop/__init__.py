"""The desktop window (PySide6).

``main`` is imported on first use, so importing ``slipsurface.desktop`` does
not load Qt.
"""
__all__ = ["main"]


def __getattr__(name):
    if name == "main":
        from slipsurface.desktop.app import main

        return main
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
