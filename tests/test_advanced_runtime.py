import asyncio
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unique_interface import (
    Alert,
    Blocks,
    Button,
    Client,
    Component,
    Dynamic,
    Interface,
    Jobs,
    State,
    TabbedInterface,
    Textbox,
    Theme,
    create_app,
    editor,
    export_lite,
    from_openapi,
    mount_fastapi,
    multipage,
    progress,
    scaffold_widget,
    update,
)


class EventTests(unittest.TestCase):
    def test_chain_and_tab_remapping(self):
        with Blocks() as demo:
            count = State(0)
            text = Textbox()
            ev = Button("Count").click(lambda n: n + 1, count, count)
            ev.success(str, count, text).then(lambda: update(visible=True), None, text)
            demo.every(1, lambda: 0, None, count)
            demo.load(lambda: "Ready", None, text)
        tabs = TabbedInterface([demo, demo], ["A", "B"])
        schema = tabs.schema()
        self.assertEqual(schema["lifecycle"][0]["parent"], "tab0_predict")
        self.assertEqual(tabs.call("tab1_predict", [2]), [3])
        self.assertEqual(
            tabs.call("tab0_chain_2", [])
            if "tab0_chain_2" in tabs.events
            else tabs.call(schema["lifecycle"][1]["event"], []),
            [{"__unique_update__": {"visible": True}}],
        )

    def test_generated_helpers(self):
        form = Interface(str.upper, "textbox", api_name="uppercase")
        self.assertEqual(form.call("uppercase", ["hi"]), ["HI"])
        spec = {
            "paths": {
                "/echo": {
                    "post": {
                        "operationId": "echo",
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "properties": {"msg": {"type": "string"}}
                                    }
                                }
                            }
                        },
                    }
                }
            }
        }
        self.assertEqual(
            from_openapi(spec, {"echo": lambda msg: msg}).call("tab0_echo", ["ok"]),
            ["ok"],
        )
        self.assertIn("#ffffff", Theme().css())
        self.assertEqual(
            editor(lambda src, edit: src + edit).call("suggest", ["a", "b"]), ["ab"]
        )
        with tempfile.TemporaryDirectory() as temp:
            generated = scaffold_widget(Path(temp) / "widget", "my_widget")
            self.assertTrue((generated / "my_widget/__init__.py").exists())
            export_lite(
                Path(temp) / "index.html",
                source="def add(a,b): return a+b",
                function="add",
            )
            self.assertNotIn("__SETTINGS__", (Path(temp) / "index.html").read_text())

    def test_job_queue_and_cancel(self):
        entered, release = threading.Event(), threading.Event()

        def stream(x):
            entered.set()
            progress(0.2, "Starting")
            release.wait(4)
            yield x
            progress(0.9)

        jobs = Jobs(Interface(stream), capacity=2)
        self.addCleanup(jobs.close)
        self.addCleanup(release.set)
        first = jobs.submit("predict", ["a"])
        self.assertTrue(entered.wait(2))
        second = jobs.submit("predict", ["b"])
        self.assertEqual(jobs.poll(second)["position"], 1)
        with self.assertRaises(OverflowError):
            jobs.submit("predict", ["c"])
        jobs.cancel(second)
        self.assertEqual(jobs.poll(second)["status"], "cancelled")
        jobs.cancel(first)
        release.set()
        for _ in range(100):
            if jobs.poll(first)["status"] == "cancelled":
                break
            time.sleep(0.01)
        self.assertEqual(jobs.poll(first)["status"], "cancelled")


class IntegrationTests(unittest.TestCase):
    def test_asgi(self):
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        demo = Interface(str.upper)
        with tempfile.TemporaryDirectory() as folder:
            parent = FastAPI()
            child = mount_fastapi(
                parent,
                demo,
                auth=("user", "pass"),
                feedback_file=Path(folder) / "feedback",
                analytics=True,
            )
            with TestClient(parent) as c:
                self.assertEqual(c.get("/ui/").status_code, 401)
                c.auth = ("user", "pass")
                self.assertEqual(c.get("/ui/widgets.mjs").status_code, 200)
                self.assertEqual(
                    c.post("/ui/batch/predict", json={"batch": [["a"], ["b"]]}).json()[
                        "outputs"
                    ],
                    [["A"], ["B"]],
                )
                self.assertEqual(c.get("/ui/stats").json(), {"predict": 1})
                self.assertEqual(
                    c.post(
                        "/ui/api/predict",
                        headers={"Origin": "https://elsewhere.invalid"},
                        json={"inputs": ["x"]},
                    ).status_code,
                    403,
                )
                c.post("/ui/feedback", json={"event": "predict", "outputs": ["A"]})
                self.assertEqual(
                    json.loads((Path(folder) / "feedback").read_text())["outputs"],
                    ["A"],
                )
                j = c.post(
                    "/ui/jobs", json={"event": "predict", "inputs": ["x"]}
                ).json()["id"]
                for _ in range(100):
                    result = c.get("/ui/jobs/" + j).json()
                    if result["status"] == "done":
                        break
                    time.sleep(0.01)
                self.assertEqual(result["outputs"], ["X"])
            asyncio.run(child.state.close())
        with TestClient(create_app(demo, backend_only=True)) as c:
            self.assertEqual(c.get("/").status_code, 404)
            self.assertEqual(c.get("/api/schema").status_code, 200)
        with TestClient(multipage({"first": demo, "second": demo})) as c:
            self.assertIn('href="./second/"', c.get("/").text)
            self.assertEqual(c.get("/first/api/schema").status_code, 200)

    def test_mcp_roundtrip(self):
        from unique_interface import call_mcp

        code = "from unique_interface import Interface,mcp_server;mcp_server(Interface(str.upper)).run()"
        result = asyncio.run(
            call_mcp(sys.executable, ["-c", code], "predict", {"inputs": ["hello"]})
        )
        self.assertFalse(result.isError)
        self.assertIn("HELLO", str(result.content))


if __name__ == "__main__":
    unittest.main()
