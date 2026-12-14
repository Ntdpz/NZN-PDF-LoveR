"""Shared filesystem and Windows focus setup for the native checks."""
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[2]


def artifact_path(relative):
    """Use per-run output under the runner, or the usual path when called directly."""
    target = Path(os.environ.get("PDF_LOVER_TEST_OUTPUT", ROOT)) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def focus_widget(root, widget):
    """Give Tk-generated events the same widget focus as keyboard input."""
    deadline = time.monotonic() + 10
    while root.focus_get() != widget and time.monotonic() < deadline:
        if root.state() == "iconic":
            root.deiconify()
        root.lift()
        root.focus_force()
        widget.focus_force()
        root.update()
        if root.focus_get() != widget:
            time.sleep(0.04)
    assert root.focus_get() == widget, ("Tk focus unavailable", str(root.focus_get()), str(widget))
