#!/usr/bin/env python3
"""Exercise the installed Zen preview in new GeckoDriver profiles on a local fixture."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<title>Primitive preview fixture</title><h1>Local navigation</h1>")


def until(read, timeout=45):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        last = read()
        if last:
            return last
        time.sleep(0.2)
    raise AssertionError("timed out waiting for preview state")


def exercise(binary, url, mesa_x11=False):
    port = 4487
    prefix = f"http://127.0.0.1:{port}"
    def call(path, body=None, method=None):
        req = Request(prefix + path, data=None if body is None else json.dumps(body).encode(),
                      method=method, headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=75) as response:
                return json.load(response)["value"]
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"WebDriver {req.get_method()} {path} returned {error.code}: {detail}") from error

    with subprocess.Popen(["geckodriver", "--host", "127.0.0.1", "--port", str(port), "--allow-system-access"]) as driver:
        session = None
        try:
            def ready():
                try:
                    return call("/status")["ready"]
                except OSError:
                    return False
            until(ready)
            prefs = {"browser.shell.checkDefaultBrowser": False, "zen.welcome-screen.seen": True}
            if mesa_x11:
                prefs.update({"gfx.webrender.all": True, "gfx.webrender.software": False,
                              "gfx.webrender.reject-software-driver": False})
            options = {"binary": str(binary.resolve()), "args": [] if mesa_x11 else ["-headless"],
                       "prefs": prefs}
            state = call("/session", {"capabilities": {"alwaysMatch": {
                "browserName": "firefox", "moz:firefoxOptions": options}}})
            session = "/session/" + state["sessionId"]
            def chrome(script, *args):
                return call(session + "/execute/sync", {"script": script, "args": list(args)})
            call(session + "/moz/context", {"context": "chrome"})
            until(lambda: chrome("return !!(window.gPrimitiveShell && window.gPrimitiveNavigation && document.querySelector('#primitive-toolbar-button'));"))
            chrome("window.gPrimitiveShell.closePanel(); document.getElementById('primitive-toolbar-button').doCommand();")
            until(lambda: chrome("return !window.gPrimitiveShell.panel.hidden;"))
            for mode in ["home", "ask", "notes", "deploy", "flows", "canvas", "terminal"]:
                assert chrome("""const mode = arguments[0];
                    document.querySelector('.primitive-nav-button[data-mode="' + mode + '"]').click();
                    return window.gPrimitiveShell.store.mode === mode && !!window.gPrimitiveShell.panelBody.firstElementChild;""", mode)
            chrome("""document.querySelector('.primitive-nav-button[data-mode="notes"]').click();
                document.querySelector('#primitive-note-input').value = 'normal preview note';
                [...window.gPrimitiveShell.panelBody.querySelectorAll('button')].find(b => b.textContent === 'Add note').click();""")
            assert chrome("return window.gPrimitiveShell.store.read('notes',[])[0].text;") == "normal preview note"
            chrome("""document.querySelector('.primitive-nav-button[data-mode="ask"]').click();
                document.querySelector('#primitive-ask-input').value = 'preview question';
                [...window.gPrimitiveShell.panelBody.querySelectorAll('button')].find(b => b.textContent === 'Stage prompt').click();""")
            assert chrome("return window.gPrimitiveShell.store.read('prompts',[])[0].status;") == "awaiting-runtime"
            print("Toolbar activation, seven panels, adding a note and staging a question passed", flush=True)
            assert chrome("return [...document.styleSheets].some(s => s.href && s.href.endsWith('/primitive/styles/primitive-shell.css'));")
            original = chrome("return gBrowser.tabs.length;")
            chrome("window.gPrimitiveShell.openUrl('about:preferences');")
            assert chrome("return gBrowser.tabs.length;") == original
            chrome("window.gPrimitiveShell.openUrl(arguments[0]);", url)
            until(lambda: chrome("return gBrowser.selectedBrowser.currentURI.spec;") == url)
            assert chrome("return !gBrowser.selectedBrowser.contentPrincipal.isSystemPrincipal;")
            print("Native Notes, toolbar, stylesheet and isolated web navigation passed", flush=True)
            def open_private():
                chrome("window.__primitiveTestWindow = OpenBrowserWindow({ private: true });")
                until(lambda: chrome("return !!window.__primitiveTestWindow?.gPrimitiveShell;"))
            def close_private():
                chrome("window.__primitiveTestWindow.close();")
                until(lambda: chrome("return window.__primitiveTestWindow.closed;"))
                chrome("delete window.__primitiveTestWindow;")
            original_notes = chrome("return Services.prefs.getStringPref('primitive.browser.shell.notes','');")
            open_private()
            assert chrome("return window.__primitiveTestWindow.gPrimitiveShell.store.temporary;")
            assert chrome("const s = window.__primitiveTestWindow.gPrimitiveShell.store; s.write('notes', [{text:'private preview note'}]); return s.read('notes',[])[0].text;") == "private preview note"
            assert chrome("return Services.prefs.getStringPref('primitive.browser.shell.notes','');") == original_notes
            close_private()
            open_private()
            assert chrome("return window.__primitiveTestWindow.gPrimitiveShell.store.read('notes',[]).length;") == 0
            close_private()
            print("Two real private windows passed note isolation", flush=True)
        finally:
            failed = sys.exc_info()[0] is not None
            try:
                if session:
                    call(session, method="DELETE")
            except (OSError, RuntimeError):
                if not failed:
                    raise
            finally:
                driver.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--mesa-x11", action="store_true", help="Run a windowed X11 browser using the OpenGL renderer.")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            exercise(args.binary, f"http://127.0.0.1:{server.server_port}/guide", args.mesa_x11)
        finally:
            server.shutdown()
