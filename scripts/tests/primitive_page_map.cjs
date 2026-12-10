const assert = require("node:assert/strict");
const { execFileSync, spawn } = require("node:child_process");
const fs = require("node:fs/promises");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium, firefox, webkit } = require("playwright");

const extension = process.env.PRIMITIVE_PAGE_MAP_DIR
  ? path.resolve(process.env.PRIMITIVE_PAGE_MAP_DIR)
  : path.resolve(__dirname, "../../extensions/primitive-page-map");
const fixture = `<!doctype html><meta charset="utf-8"><title>Engine guide</title>
<h1>Engine guide</h1><h2>Documentation</h2>
<a href="/layout">Layout reference</a><a href="/layout">Duplicate</a>
<a href="?engine=gecko#extensions">Extensions</a>
<a hidden href="/hidden">Hidden link</a><a href="about:blank">Local page</a>
<input value="form-value-excluded"><a href="mailto:desk@example.test">Email</a>`;

async function waitFor(read, check) {
  let last;
  for (let i = 0; i < 60; i++) {
    try {
      last = await read();
      if (check(last)) {
        return last;
      }
    } catch (error) {
      last = error.message;
    }
    await delay(250);
  }
  throw new Error("Condition timed out: " + JSON.stringify(last));
}

async function testObservation(type, url, source) {
  const browser = await type.launch();
  try {
    const page = await browser.newPage();
    await page.goto(url);
    const map = await page.evaluate(source);
    assert.equal(map.url, url);
    assert.deepEqual(map.headings, [[1, "Engine guide"], [2, "Documentation"]]);
    assert.deepEqual(map.links, [
      ["Layout reference", new URL("/layout", url).href],
      ["Extensions", new URL("?engine=gecko#extensions", url).href],
    ]);
    assert.equal(map.partial, false);
    assert.ok(!JSON.stringify(map).includes("form-value-excluded"));
    await page.evaluate(() => {
      for (let i = 0; i < 150; i++) {
        const link = document.createElement("a");
        link.textContent = "More";
        link.href = "/extra/" + i;
        document.body.append(link);
      }
    });
    const large = await page.evaluate(source);
    assert.equal(large.links.length, 128);
    assert.equal(large.partial, true);
    console.log(type.name(), browser.version(), "observation and bounds passed");
  } finally {
    await browser.close();
  }
}

function keys(...inputs) {
  execFileSync("xdotool", ["key", "--clearmodifiers", "--delay", "90", ...inputs]);
}

async function useToolbar(url, currentUrl, open = () => keys("alt+shift+y")) {
  // The native shortcut grants activeTab. Read the popup's readonly JSON field.
  await open();
  await delay(1500);
  keys("Tab", "Tab", "ctrl+a", "ctrl+c");
  const map = await waitFor(() => {
    const text = execFileSync("xclip", ["-selection", "clipboard", "-o"], {
      encoding: "utf8", timeout: 1000, stdio: ["ignore", "pipe", "ignore"],
    });
    return JSON.parse(text);
  }, item => item.schema === "primitive.page-map/1" && item.url === url);
  assert.equal(map.links[0][0], "Layout reference");
  keys("shift+Tab", "Return");
  await waitFor(currentUrl, value => value === new URL("/layout", url).href);
}

async function chromiumAddon(root, url) {
  const context = await chromium.launchPersistentContext(path.join(root, "chromium"), {
    headless: false, channel: "chromium",
    args: ["--disable-extensions-except=" + extension, "--load-extension=" + extension],
  });
  try {
    const page = context.pages()[0];
    await page.goto(url);
    await page.bringToFront();
    await useToolbar(url, () => page.url());
    console.log("Chromium installed add-on: native toolbar, capture and follow passed");
  } finally {
    await context.close();
  }
}

async function firefoxAddon(root, url) {
  const zip = path.join(root, "page-map.xpi");
  execFileSync("zip", ["-q", "-r", zip, "."], { cwd: extension });
  const driver = spawn("geckodriver", ["--host", "127.0.0.1", "--port", "4444", "--allow-system-access"], { stdio: "inherit" });
  let session;
  async function request(method, endpoint, body) {
    const response = await fetch("http://127.0.0.1:4444" + endpoint, {
      method, headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const { value } = await response.json();
    if (!response.ok) {
      throw new Error(value.message || String(response.status));
    }
    return value;
  }
  try {
    await waitFor(() => request("GET", "/status"), value => value.ready);
    const value = await request("POST", "/session", {
      capabilities: { alwaysMatch: { browserName: "firefox" } },
    });
    session = "/session/" + value.sessionId;
    await request("POST", session + "/moz/addon/install", { path: zip, temporary: true });
    await request("POST", session + "/url", { url });
    const chromeScript = script => request("POST", session + "/execute/sync", { script, args: [] });
    await request("POST", session + "/moz/context", { context: "chrome" });
    const boxFor = selector => chromeScript(`
      const el = Array.from(document.querySelectorAll(${JSON.stringify(selector)})).find(item => {
        const r = item.getBoundingClientRect();
        return r.width && r.height;
      });
      if (!el) return null;
      const r = el.getBoundingClientRect();
      const panel = el.closest("panel");
      if (panel) {
        const bounds = panel.getOuterScreenRect();
        const local = panel.getBoundingClientRect();
        return { x: bounds.x + r.x - local.x, y: bounds.y + r.y - local.y, w: r.width, h: r.height };
      }
      return { x: window.mozInnerScreenX + r.x, y: window.mozInnerScreenY + r.y, w: r.width, h: r.height };
    `);
    const click = (box, x, y) => execFileSync("xdotool", [
      "mousemove", String(Math.round(box.x + x * box.w)), String(Math.round(box.y + y * box.h)), "click", "1",
    ]);
    const button = await waitFor(() => boxFor(
      'toolbarbutton.unified-extensions-item-action-button[data-extensionid="page-map@primitive.invalid"]'
    ), Boolean);
    click(button, 0.5, 0.5);
    const popup = await waitFor(() => boxFor("panel[panelopen] browser.webextension-popup-browser"),
      box => box && box.h > 180);
    // Firefox keeps the popup in a separate remote browser. Focus the visible
    // JSON input there before copying, exactly as a desktop user would.
    console.log("Firefox popup screen bounds", JSON.stringify(popup));
    click(popup, 0.4, 0.68);
    await delay(300);
    keys("ctrl+a", "ctrl+c");
    const map = await waitFor(() => JSON.parse(execFileSync("xclip",
      ["-selection", "clipboard", "-o"], { encoding: "utf8", timeout: 1000 }
    )), item => item.url === url && item.schema === "primitive.page-map/1");
    assert.equal(map.links[0][0], "Layout reference");
    keys("shift+Tab", "Return");
    await request("POST", session + "/moz/context", { context: "content" });
    await waitFor(() => request("GET", session + "/url"), value => value === new URL("/layout", url).href);
    console.log("Firefox", value.capabilities.browserVersion, "installed add-on: native toolbar, capture and follow passed");
  } catch (error) {
    try {
      const output = path.join(root, "firefox-display.png");
      execFileSync("scrot", ["-o", output]);
      const png = await fs.readFile(output);
      console.log("Firefox test display PNG", png.toString("base64"));
    } catch {
      // Screen capture is optional on developer machines.
    }
    throw error;
  } finally {
    if (session) {
      await request("DELETE", session).catch(() => {});
    }
    driver.kill();
  }
}

async function main() {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "primitive-page-map-"));
  const server = http.createServer((req, res) => {
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.end(req.url === "/layout" ? "<title>Layout</title>" : fixture);
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const base = "http://127.0.0.1:" + server.address().port;
  try {
    const source = await fs.readFile(path.join(extension, "observe.js"), "utf8");
    for (const type of [chromium, firefox, webkit]) {
      await testObservation(type, base + "/guide", source);
    }
    await chromiumAddon(root, base + "/chromium");
    await firefoxAddon(root, base + "/firefox");
  } finally {
    server.close();
    await fs.rm(root, { recursive: true, force: true });
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
