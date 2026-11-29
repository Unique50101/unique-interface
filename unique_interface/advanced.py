"""Composable browser widgets. Files use the package's existing Upload type."""

from io import BytesIO
from dataclasses import dataclass
from .forms import Component, TYPES, Upload, encode

TYPES.update(
    {
        "state",
        "gallery",
        "sketch",
        "imageeditor",
        "webcam",
        "highlight",
        "figure",
        "html",
        "pdf",
        "annotation",
        "map",
        "mesh",
        "chatbot",
        "multimodal",
        "progress",
        "alert",
        "widget",
    }
)


def State(value=None):
    return Component("state", initial=value)


def Gallery(label="Gallery"):
    return Component("gallery", label)


def Sketchpad(label="Sketch"):
    return Component("sketch", label)


def ImageEditor(label="Image editor"):
    return Component("imageeditor", label)


def Webcam(label="Camera"):
    return Component("webcam", label)


def HighlightedText(label="Highlighted text"):
    return Component("highlight", label)


def Figure(label="Plot"):
    return Component("figure", label)


def HTML(label="HTML"):
    return Component("html", label)


def PDF(label="PDF"):
    return Component("pdf", label)


def AnnotatedImage(label="Annotated image"):
    return Component("annotation", label)


def Map(label="Coordinates"):
    return Component("map", label)


def Model3D(label="Mesh"):
    return Component("mesh", label)


def Chatbot(label="Conversation"):
    return Component("chatbot", label)


def MultimodalTextbox(label="Message and files"):
    return Component("multimodal", label)


def ProgressBar(label="Progress"):
    return Component("progress", label)


def Alert(label="Notice"):
    return Component("alert", label)


@dataclass(frozen=True)
class Widget:
    html: str

    def __call__(self, label="Widget"):
        return Component("widget", label, document=self.html)


def binary(value):
    return encode(Component("file"), value)


def plot(value):
    module = type(value).__module__.split(".")[0]
    if module == "matplotlib":
        image = BytesIO()
        value.savefig(image, format="png")
        return {"image": binary(Upload("plot.png", "image/png", image.getvalue()))}
    if module == "plotly":
        return {"html": value.to_html(include_plotlyjs=True)}
    if module == "bokeh":
        from bokeh.embed import file_html
        from bokeh.resources import INLINE

        return {"html": file_html(value, INLINE, "Figure")}
    raise ValueError("Expected a Matplotlib, Plotly or Bokeh figure.")
