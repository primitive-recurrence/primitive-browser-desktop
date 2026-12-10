"""Confirm that the packaged Linux launcher navigates in its dedicated profile."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time

START = b"""<!doctype html><title>Primitive launch check</title><h1>Local start</h1>
<a href='/guide?lang=en#part'>Guide</a>
<script>addEventListener('load', () => document.querySelector('a').click());</script>"""
DEST = b"""<!doctype html><title>Primitive destination</title><style>body{color:rgb(37,121,203)}</style>
<script>addEventListener('load', () => fetch('/arrived', {method:'POST',body:JSON.stringify({
  href:location.href, title:document.title, color:getComputedStyle(document.body).color})}));</script>"""


def check(launcher):
    arrived = threading.Event()
    result = {}

    class Fixture(BaseHTTPRequestHandler):
        def do_GET(self):
            body = {"/start": START, "/guide?lang=en": DEST}.get(self.path)
            if body is None:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            if self.path != "/arrived" or not 0 < size < 2048:
                self.send_error(400)
                return
            result.update(json.loads(self.rfile.read(size)))
            self.send_response(204)
            self.end_headers()
            arrived.set()

    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        profile = Path(temp) / "primitive-zen-preview/Profile"
        origin = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        env = dict(os.environ, XDG_CONFIG_HOME=temp)
        command = [str(launcher.resolve()), "--virtual-display", origin + "/start"]
        with subprocess.Popen(command, env=env, start_new_session=True) as browser:
            try:
                deadline = time.monotonic() + 60
                while not arrived.wait(0.25):
                    if browser.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError(f"Launcher did not reach the destination. Exit={browser.poll()}")
                expected = {"href": origin + "/guide?lang=en#part", "title": "Primitive destination", "color": "rgb(37, 121, 203)"}
                assert result == expected, result
                assert (profile / "times.json").is_file(), "Browser used an unexpected profile"
                print("LAUNCHER_ACCEPTANCE " + json.dumps(result), flush=True)
            finally:
                if browser.poll() is None:
                    os.killpg(browser.pid, signal.SIGTERM)
                    try:
                        browser.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        os.killpg(browser.pid, signal.SIGKILL)
                server.shutdown()


if __name__ == "__main__":
    check(Path(sys.argv[1]))
