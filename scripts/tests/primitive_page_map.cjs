const assert = require("node:assert/strict");
const { execFileSync, spawn } = require("node:child_process");
const fs = require("node:fs/promises");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium, firefox, webkit } = require("playwright");

const extension = path.resolve(__dirname, "../../extensions/primitive-page-map");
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
  execFileSync("zip", ["-q", zip, "manifest.json", "observe.js", "popup.js", "popup.html", "popup.css"], { cwd: extension });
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
    await useToolbar(url, () => request("GET", session + "/url"), async () => {
      // Use the actual Firefox toolbar button in this disposable test profile.
      await request("POST", session + "/moz/context", { context: "chrome" });
      try {
        const button = await waitFor(() => request("POST", session + "/element", {
          using: "css selector", value: "#page-map_primitive_invalid-browser-action",
        }), item => Boolean(item));
        const key = "element-6066-11e4-a52e-4f735466cecf";
        await request("POST", session + "/element/" + button[key] + "/click", {});
      } finally {
        await request("POST", session + "/moz/context", { context: "content" });
      }
    });
    console.log("Firefox", value.capabilities.browserVersion, "installed add-on: native toolbar, capture and follow passed");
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
