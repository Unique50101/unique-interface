"""ASGI integration for function apps, mounted UIs and background callbacks."""

import base64
import json
import secrets
from contextlib import asynccontextmanager
from importlib.resources import files
from pathlib import Path
from time import perf_counter, time
from .jobs import Jobs


def create_app(
    demo,
    *,
    auth=None,
    oidc=None,
    backend_only=False,
    workers=1,
    capacity=16,
    feedback_file=None,
    dataset_file=None,
    analytics=False,
    css="",
    javascript="",
    translations=None,
    theme=None,
    on_frame=None,
    rtc_configuration=None,
):
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse, Response, RedirectResponse
    from starlette.routing import Route
    from starlette.middleware import Middleware
    from starlette.middleware.sessions import SessionMiddleware
    from starlette.concurrency import run_in_threadpool
    import asyncio

    if auth and oidc:
        raise ValueError("Choose one authentication method.")
    if auth is not None and (
        not isinstance(auth, tuple)
        or len(auth) != 2
        or not all(isinstance(x, str) and x for x in auth)
    ):
        raise ValueError("Supply a nonempty username and password.")
    if theme is not None:
        css = theme.css() + "\n" + css
    queue = None
    peers = set()
    counts = {}

    from threading import Lock

    log_lock = Lock()

    def log_example(event, inputs, outputs):
        if dataset_file is None:
            return
        record = json.dumps(
            dict(time=time(), event=event, inputs=inputs, outputs=outputs),
            allow_nan=False,
        )
        with log_lock, Path(dataset_file).open("a", encoding="utf8") as stream:
            stream.write(record + "\n")

    def jobs():
        nonlocal queue
        if queue is None:
            queue = Jobs(
                demo,
                workers=workers,
                capacity=capacity,
                on_complete=log_example if dataset_file else None,
            )
        return queue

    async def close():
        if queue is not None:
            queue.close()
        await asyncio.gather(*(p.close() for p in list(peers)))

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await close()

    routes, middleware = [], []
    if oidc is not None:
        from authlib.integrations.starlette_client import OAuth

        if len(oidc["session_secret"]) < 32 or not all(
            oidc[k].startswith("https://") for k in ("metadata_url", "redirect_uri")
        ):
            raise ValueError("Configure HTTPS and a strong OIDC session secret.")
        remote = OAuth().register(
            "provider",
            server_metadata_url=oidc["metadata_url"],
            client_id=oidc["client_id"],
            client_secret=oidc["client_secret"],
            client_kwargs={"scope": "openid profile", "code_challenge_method": "S256"},
        )
        middleware.append(
            Middleware(
                SessionMiddleware,
                secret_key=oidc["session_secret"],
                session_cookie="unique_oidc",
                https_only=True,
                same_site="lax",
            )
        )

        async def login(req):
            return await remote.authorize_redirect(req, oidc["redirect_uri"])

        async def callback(req):
            user = (await remote.authorize_access_token(req))["userinfo"]
            if not user.get("sub") or (oidc.get("allow") and not oidc["allow"](user)):
                return Response(status_code=403)
            req.session.clear()
            req.session["user"] = user["sub"]
            return RedirectResponse("./", status_code=303)

        routes.extend([Route("/login", login), Route("/callback", callback)])

    async def read(req):
        if req.headers.get("content-type", "").split(";")[0] != "application/json":
            raise ValueError("Expected JSON.")
        data = bytearray()
        async for part in req.stream():
            if len(data) + len(part) > 16 * 1024 * 1024:
                raise ValueError("Request too large.")
            data.extend(part)
        return json.loads(data)

    async def handle(req):
        path = req.path_params.get("rest", "")
        if auth:
            expected = "Basic " + base64.b64encode(":".join(auth).encode()).decode()
            if not secrets.compare_digest(
                req.headers.get("authorization", "").encode(), expected.encode()
            ):
                return Response(
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="Unique Interface"'},
                )
        if oidc and not req.session.get("user"):
            return (
                RedirectResponse("./login") if not path else Response(status_code=401)
            )
        origin = req.headers.get("origin")
        if (
            req.method != "GET"
            and origin
            and origin != f"{req.url.scheme}://{req.url.netloc}"
        ):
            return Response(status_code=403)
        try:
            if req.method == "GET":
                assets = {
                    "": "form.html",
                    "docs": "api.html",
                    "widgets.mjs": "widgets.mjs",
                    "client.mjs": "client.mjs",
                    "jobs.mjs": "jobs.mjs",
                }
                if path in assets and not backend_only:
                    asset = assets[path]
                    return Response(
                        files("unique_interface").joinpath(asset).read_bytes(),
                        media_type="text/html"
                        if asset.endswith(".html")
                        else "text/javascript",
                    )
                if path in ("app.css", "app.js") and not backend_only:
                    return Response(
                        css if path == "app.css" else javascript,
                        media_type="text/css"
                        if path == "app.css"
                        else "text/javascript",
                    )
                if path == "api/schema":
                    return JSONResponse(
                        dict(
                            demo.schema(),
                            jobs=True,
                            rtc=on_frame is not None,
                            feedback=feedback_file is not None,
                            translations=translations or {},
                        )
                    )
                if path.startswith("jobs/"):
                    return JSONResponse(jobs().poll(path[5:]))
                if path == "health":
                    return Response("unique-interface-ready")
                if path == "stats" and analytics:
                    return JSONResponse(counts)
            if req.method == "DELETE" and path.startswith("jobs/"):
                jobs().cancel(path[5:])
                return Response(status_code=204)
            if req.method == "POST":
                data = await read(req)
                if path == "jobs":
                    key = jobs().submit(data["event"], data["inputs"])
                    if analytics:
                        counts[data["event"]] = counts.get(data["event"], 0) + 1
                    return JSONResponse({"id": key}, status_code=202)
                if path == "rtc" and on_frame is not None:
                    from .realtime import answer

                    return JSONResponse(
                        await answer(data, on_frame, peers, rtc_configuration, capacity)
                    )
                if path == "feedback" and feedback_file:
                    record = {
                        "time": time(),
                        "event": str(data["event"])[:200],
                        "note": str(data.get("note", ""))[:2000],
                        "outputs": data.get("outputs"),
                    }
                    with Path(feedback_file).open("a", encoding="utf8") as stream:
                        stream.write(json.dumps(record, allow_nan=False) + "\n")
                    return Response(status_code=204)
                if path.startswith(("batch/", "api/")):
                    event = path.split("/", 1)[1]
                    if event not in demo.events:
                        return Response(status_code=404)
                    start = perf_counter()
                    if path.startswith("batch/"):
                        rows = data["batch"]
                        if not isinstance(rows, list) or len(rows) > 64:
                            raise ValueError
                        out = await run_in_threadpool(
                            lambda: [demo.call(event, row) for row in rows]
                        )
                    else:
                        out = await run_in_threadpool(demo.call, event, data["inputs"])
                    if dataset_file:
                        if path.startswith("batch/"):
                            for row, result in zip(rows, out):
                                log_example(event, row, result)
                        else:
                            log_example(event, data["inputs"], out)
                    if analytics:
                        counts[event] = counts.get(event, 0) + 1
                    return JSONResponse(
                        dict(
                            outputs=out,
                            duration_ms=round((perf_counter() - start) * 1000, 1),
                        )
                    )
        except OverflowError:
            return JSONResponse({"error": "Capacity reached"}, status_code=429)
        except KeyError:
            return JSONResponse(
                {"error": "Unknown resource or missing field"}, status_code=404
            )
        except (TypeError, ValueError):
            return JSONResponse({"error": "Invalid request"}, status_code=400)
        return Response(status_code=404)

    routes += [
        Route("/", handle),
        Route("/{rest:path}", handle, methods=["GET", "POST", "DELETE"]),
    ]
    app = Starlette(routes=routes, middleware=middleware, lifespan=lifespan)
    app.state.close = close
    return app


def mount_fastapi(app, demo, path="/ui", **options):
    child = create_app(demo, **options)
    app.mount(path, child)
    return child
