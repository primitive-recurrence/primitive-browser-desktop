/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy was not distributed with this file, see
 * https://mozilla.org/MPL/2.0/. */

(() => {
  const linkLimit = 128;
  const headingLimit = 32;
  const scanLimit = 4096;
  const clip = (text, limit) => (text || "").trim().replace(/\s+/gu, " ").slice(0, limit);
  function webAddress(value, base) {
    try {
      const url = new URL(value, base);
      if (!["https:", "http:"].includes(url.protocol) || url.username || url.password || url.href.length > 4096) {
        return null;
      }
      return url.href;
    } catch {
      return null;
    }
  }

  const url = webAddress(location.href);
  if (!url || !document.body) {
    throw new Error("Open an HTTP or HTTPS web page first.");
  }
  const headings = [];
  const links = [];
  const seen = new Set();
  const nodes = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
  let partial = false;
  let visited = 0;
  for (let el = nodes.nextNode(); el; el = nodes.nextNode()) {
    if (++visited > scanLimit) {
      partial = true;
      break;
    }
    const tag = el.localName;
    const heading = /^h[1-6]$/.test(tag);
    if (!heading && !(tag === "a" && el.hasAttribute("href"))) {
      continue;
    }
    if (el.closest('[hidden], [inert], [aria-hidden="true"]') || !el.getClientRects().length ||
        getComputedStyle(el).visibility !== "visible") {
      continue;
    }
    const label = clip(el.getAttribute("aria-label") || el.innerText || el.getAttribute("title"), 120);
    if (heading) {
      if (headings.length < headingLimit) {
        headings.push([Number(tag[1]), label]);
      } else {
        partial = true;
      }
      continue;
    }
    const href = webAddress(el.getAttribute("href"), el.baseURI);
    if (!href || seen.has(href)) {
      continue;
    }
    if (links.length === linkLimit) {
      partial = true;
      continue;
    }
    seen.add(href);
    links.push([label, href]);
  }

  const deviceAPIs = ["hid", "usb", "serial", "bluetooth", "mediaDevices"]
    .filter(name => name in navigator);
  return { schema: "primitive.page-map/1", url, title: clip(document.title, 160),
    headings, links, partial, secureContext: isSecureContext, deviceAPIs };
})();
