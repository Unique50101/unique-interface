"""Export JSON-in/JSON-out Python functions as standalone Pyodide pages."""

import base64
from html import escape
import json
from pathlib import Path


def export_lite(path, *, source, function, title="Python app", packages=()):
    """The worker runs trusted author-supplied Python in the visitor's browser."""
    if not function.isidentifier():
        raise ValueError("Supply a Python function name.")
    settings = base64.b64encode(
        json.dumps(dict(source=source, fn=function, packages=list(packages))).encode()
    ).decode()
    template = Path(__file__).with_name("lite.html").read_text(encoding="utf8")
    Path(path).write_text(
        template.replace("__TITLE__", escape(title)).replace("__SETTINGS__", settings),
        encoding="utf8",
    )
