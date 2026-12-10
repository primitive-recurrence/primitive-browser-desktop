/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy was not distributed with this file, see
 * https://mozilla.org/MPL/2.0/. */

import { targetForLink } from "./selection.mjs";

const api = globalThis.browser ?? globalThis.chrome;
const byId = id => document.getElementById(id);
const status = byId("status");
let sourceTab;
let pageMap;

async function readPage() {
  const [tab] = await api.tabs.query({ active: true, currentWindow: true });
  if (!Number.isInteger(tab?.id)) {
    throw new Error("Select a web page first.");
  }
  const [frame] = await api.scripting.executeScript({
    target: { tabId: tab.id }, files: ["observe.js"],
  });
  if (frame?.result?.schema !== "primitive.page-map/1") {
    throw new Error("This page could not be read.");
  }
  sourceTab = tab.id;
  pageMap = frame.result;
  byId("title").textContent = pageMap.title || new URL(pageMap.url).hostname;
  byId("map").value = JSON.stringify(pageMap);
  for (const [i, [label, url]] of pageMap.links.entries()) {
    byId("links").add(new Option(`${i + 1}. ${label || url}`, String(i)));
  }
  byId("open").disabled = byId("links").disabled = !pageMap.links.length;
  status.textContent = `${pageMap.links.length} links · ${pageMap.headings.length} headings` +
    (pageMap.partial ? " · partial map" : "");
  byId("result").hidden = false;
  (pageMap.links.length ? byId("links") : byId("copy")).focus();
}

byId("open").addEventListener("click", async () => {
  try {
    const [active] = await api.tabs.query({ active: true, currentWindow: true });
    if (active?.id !== sourceTab || active.url !== pageMap.url) {
      status.textContent = "The page changed. Reopen its map.";
      return;
    }
    const url = new URL(targetForLink(pageMap, byId("links").selectedIndex + 1));
    if (["https:", "http:"].includes(url.protocol) && !url.username && !url.password) {
      await api.tabs.update(sourceTab, { url: url.href });
      window.close();
    }
  } catch {
    status.textContent = "The selected link could not be opened.";
  }
});

byId("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(byId("map").value);
    status.textContent = "Page map copied.";
  } catch {
    byId("map").select();
    status.textContent = "Page map selected. Use your copy shortcut.";
  }
});

readPage().catch(() => {
  status.textContent = "Open the extension on an HTTP or HTTPS page you want to read.";
});
