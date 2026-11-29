"""Developer-facing composition helpers."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from .forms import Blocks, Button, Code, Component, Textbox, TYPES

TYPES.add("dynamic")


def Dynamic(label="View"):
    """Render callback-produced JSON trees of headings, text, lists and groups."""
    return Component("dynamic", label)


@dataclass(frozen=True)
class Theme:
    background: str = "#ffffff"
    foreground: str = "#171717"
    accent: str = "#242424"

    def css(self):
        for value in (self.background, self.foreground, self.accent):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise ValueError("Theme colors must be six-digit hex values.")
        return (
            f"body,main{{background:{self.background};color:{self.foreground}}}"
            f"button.run{{background:{self.accent};color:{self.background}}}"
        )


def editor(assist):
    """Build a source editor. The author supplies their model callback; suggestions stay editable."""
    with Blocks(title="App source editor") as app:
        source = Code("Python source")
        instruction = Textbox("Requested change")
        Button("Suggest an edit").click(
            assist, [source, instruction], source, api_name="suggest"
        )
    return app


def scaffold_widget(directory, name):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError("Use a lowercase Python module name.")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Choose an empty directory.")
    (root / name).mkdir()
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires=["setuptools>=68"]\nbuild-backend="setuptools.build_meta"\n'
        f'[project]\nname="{name.replace("_", "-")}"\nversion="0.1.0"\ndependencies=["unique-interface"]\n'
        f'[tool.setuptools]\npackages=["{name}"]\n'
    )
    html = """<label>Value <input></label><script>
const input=document.querySelector('input');
input.oninput=()=>parent.postMessage({type:'unique:value',value:input.value},'*');
addEventListener('message',e=>{if(e.source===parent&&e.data?.type==='unique:set')input.value=e.data.value});
</script>"""
    (root / name / "__init__.py").write_text(
        "from unique_interface import Widget\n\nInput = Widget(" + repr(html) + ")\n"
    )
    return root


def theme_builder():
    """A browser form that generates CSS from three colors with a live sample."""
    from html import escape
    from .forms import Interface, ColorPicker
    from .advanced import HTML

    def preview(background, foreground, accent):
        css = Theme(background, foreground, accent).css()
        sample = f"<style>{css}</style><main><h2>Theme preview</h2><button class='run'>Run</button></main>"
        return sample, css

    return Interface(
        preview,
        [ColorPicker("Background"), ColorPicker("Text"), ColorPicker("Accent")],
        [HTML("Preview"), Code("CSS")],
        title="Theme builder",
        examples=[["#ffffff", "#171717", "#545454"]],
    )


def multimodal_chat(reply, *, title="Chat"):
    """Compose an editable transcript, text input and attachments in one Blocks app.

    reply(message, history) receives the current text and Upload objects. It returns
    a string or an assistant dict with content, optional media and tool metadata.
    """
    from .advanced import MultimodalTextbox, Chatbot, binary
    from .forms import Blocks, Button

    def answer(message, history):
        if not message["text"].strip() and not message["files"]:
            raise ValueError("Enter text or attach a file.")
        transcript = list(history or [])
        response = reply(message, transcript)
        user = {
            "role": "user",
            "content": message["text"],
            "attachments": [binary(f) for f in message["files"]],
        }
        assistant = (
            dict(response) if isinstance(response, dict) else {"content": str(response)}
        )
        assistant["role"] = "assistant"
        return transcript + [user, assistant]

    with Blocks(title) as app:
        history = Chatbot("Messages")
        prompt = MultimodalTextbox("Message")
        Button("Send").click(answer, [prompt, history], history)
    return app
