#!/usr/bin/env python3
"""Verify the packaged page observation in Apple's Safari against a loopback page."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import threading
import time
from urllib.request import Request, urlopen


class Example(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        if self.path == "/":
            self.wfile.write(b"<title>Safari fixture</title><h1>Handbook</h1><a href='/guide'>Guide</a><a hidden href='/hidden'>Hidden</a>")
        else:
            self.wfile.write(b"<title>Guide</title>")


def call(path, body=None, method=None):
    req = Request("http://127.0.0.1:4523" + path, data=None if body is None else json.dumps(body).encode(),
                  method=method, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=45) as r:
        result = json.load(r)
    return result.get("value")


def check(base):
    source = Path("extensions/primitive-page-map/observe.js").read_text()
    with subprocess.Popen(["safaridriver", "--port", "4523"]) as driver:
        session = None
        try:
            for _ in range(80):
                try:
                    call("/status")
                    break
                except OSError:
                    time.sleep(0.25)
            opened = call("/session", {"capabilities": {"alwaysMatch": {"browserName": "Safari"}}})
            session = "/session/" + opened["sessionId"]
            call(session + "/url", {"url": base})
            observed = call(session + "/execute/sync", {"script": "return " + source[source.index("(() =>"):], "args": []})
            assert observed["schema"] == "primitive.page-map/1"
            assert observed["headings"] == [[1, "Handbook"]]
            assert observed["links"] == [["Guide", base + "guide"]]
            assert not observed["partial"]
            element = call(session + "/element", {"using": "css selector", "value": "a[href='/guide']"})
            key = element["element-6066-11e4-a52e-4f735466cecf"]
            call(session + "/element/" + key + "/click", {})
            assert call(session + "/url") == observed["links"][0][1]
            report = {"browser": "Safari", "version": opened["capabilities"].get("browserVersion"),
                "scope": "Native Safari WebDriver, public observation in a local document and ordinary link activation. Toolbar add-on installation is a separate test.",
                "captured_headings": len(observed["headings"]), "retained_links": len(observed["links"]), "follow": True}
            Path("safari-test.json").write_text(json.dumps(report, indent=2) + "\n")
            print("SAFARI " + json.dumps(report))
        finally:
            try:
                if session:
                    call(session, method="DELETE")
            finally:
                driver.terminate()


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Example) as httpd:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            check(f"http://127.0.0.1:{httpd.server_port}/")
        finally:
            httpd.shutdown()
