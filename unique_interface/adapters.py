"""Compose apps, expose MCP tools and turn registered OpenAPI operations into forms."""

from urllib.parse import quote
from .forms import Interface, TabbedInterface, Component


def mcp_server(demo):
    from mcp.server.fastmcp import FastMCP

    server = FastMCP(demo.title)

    def for_event(name):
        def call(inputs: list) -> list:
            return demo.call(name, inputs)

        return call

    for name, spec in demo.schema()["events"].items():
        server.add_tool(
            for_event(name),
            name=name,
            description="Inputs in order: "
            + ", ".join(demo.schema()["fields"][i]["label"] for i in spec["inputs"]),
        )
    return server


async def call_mcp(command, args, tool, arguments):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async with stdio_client(
        StdioServerParameters(command=command, args=list(args))
    ) as (r, w):
        async with ClientSession(r, w) as client:
            await client.initialize()
            return await client.call_tool(tool, arguments)


def from_openapi(document, handlers):
    """Create forms for JSON-object operations explicitly bound to local callables."""
    forms, names = [], []
    for path, methods in document["paths"].items():
        for method, op in methods.items():
            if not isinstance(op, dict) or op.get("operationId") not in handlers:
                continue
            name = op["operationId"]
            if op.get("parameters") or methods.get("parameters"):
                raise ValueError(
                    f"Path, header and query parameters are unsupported: {name}"
                )
            schema = (
                op.get("requestBody", {})
                .get("content", {})
                .get("application/json", {})
                .get("schema", {})
            )
            if "$ref" in schema or schema.get("type", "object") != "object":
                raise ValueError(f"Provide an inline JSON object schema for {name}.")
            fields = []
            for key, spec in schema.get("properties", {}).items():
                kind = {
                    "number": "number",
                    "integer": "number",
                    "boolean": "checkbox",
                    "string": "text",
                }.get(spec.get("type"), "json")
                fields.append(Component(kind, key))

            def bind(fn, keys):
                return lambda *values: fn(**dict(zip(keys, values)))

            forms.append(
                Interface(
                    bind(handlers[name], [f.label for f in fields]),
                    fields,
                    "json",
                    api_name=name,
                )
            )
            names.append(name)
    if not forms:
        raise ValueError("No matching operationId.")
    return TabbedInterface(
        forms, names, title=document.get("info", {}).get("title", "API")
    )


def multipage(pages, **options):
    from html import escape
    from contextlib import asynccontextmanager
    from starlette.applications import Starlette
    from starlette.responses import HTMLResponse
    from starlette.routing import Route, Mount
    from .server import create_app
    import re

    if not pages or any(not re.fullmatch(r"[a-zA-Z0-9_-]+", k) for k in pages):
        raise ValueError("Use a nonempty mapping of URL slugs to apps.")
    children = {slug: create_app(demo, **options) for slug, demo in pages.items()}
    links = " ".join(
        f'<a href="./{slug}/">{escape(demo.title)}</a>' for slug, demo in pages.items()
    )

    async def home(req):
        return HTMLResponse(
            '<title>Apps</title><nav aria-label="Apps">' + links + "</nav>"
        )

    @asynccontextmanager
    async def lifespan(app):
        yield
        for child in children.values():
            await child.state.close()

    return Starlette(
        routes=[Route("/", home)]
        + [Mount("/" + k, app=v) for k, v in children.items()],
        lifespan=lifespan,
    )
