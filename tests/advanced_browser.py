import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn
from unique_interface import (Blocks,State,Textbox,Button,Alert,create_app,export_lite,progress)


def build():
    with Blocks("Counter") as app:
        value=State(0)
        result=Alert("Result")
        def increment(n):
            progress(.5)
            return n+1
        Button("Count").click(increment,value,value).success(lambda n:f"Count {n}",value,result)
    return app


def main():
    import socket
    s=socket.socket()
    s.bind(("127.0.0.1",0))
    port=s.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(create_app(build()),log_level="error"))
    thread=threading.Thread(target=server.run,kwargs={"sockets":[s]},daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            pages=[browser.new_page(),browser.new_page()]
            for page in pages:
                page.goto(f"http://127.0.0.1:{port}/")
                page.get_by_role("button",name="Count",exact=True).click()
                expect(page.get_by_role("alert")).to_have_text("Count 1")
            page=pages[0];page.get_by_role("button",name="Count",exact=True).click()
            expect(page.get_by_role("alert")).to_have_text("Count 2")
            with tempfile.TemporaryDirectory() as folder:
                out=Path(folder)/"lite.html"
                export_lite(out,source="def add(a,b): return a+b",function="add")
                page.goto(out.as_uri())
                page.get_by_role("textbox").fill("[20,22]")
                page.get_by_role("button",name="Run Python").click()
                expect(page.get_by_role("status")).to_have_text("42",timeout=120000)
            browser.close()
    finally:
        server.should_exit=True;thread.join(5)


if __name__=="__main__": main()
