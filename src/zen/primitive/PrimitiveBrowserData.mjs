// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at http://mozilla.org/MPL/2.0/.

export function webURL(value, allowHost = false) {
  // Reject URL parser control-character folding in saved or typed addresses.
  // eslint-disable-next-line no-control-regex
  if (typeof value !== "string" || /[\u0000-\u001f\u007f\\]/u.test(value)) {
    return null;
  }
  let text = value.trim();
  if (!/^https?:\/\//i.test(text)) {
    if (!allowHost || !text || /^[/?#]/.test(text) || /\s/u.test(text)) {
      return null;
    }
    const hostWithPort = /^(?:localhost|[^/:?#]+\.[^/:?#]+):\d+(?:[/?#]|$)/i;
    if (/^[a-z][a-z0-9+.-]*:/i.test(text) && !hostWithPort.test(text)) {
      return null;
    }
    text = `https://${text}`;
  }
  try {
    const url = new URL(text);
    return url.hostname && !url.username && !url.password ? url.href : null;
  } catch {
    return null;
  }
}

export class PrimitiveStore {
  constructor(prefs = null) {
    this.prefs = prefs;
    this.memory = prefs ? null : new Map();
  }

  get temporary() {
    return this.memory !== null;
  }

  getSetting(key, fallback) {
    if (this.temporary) {
      return this.memory.get(key) ?? fallback;
    }
    if (typeof fallback === "boolean") {
      return this.prefs.getBoolPref(key, fallback);
    }
    if (typeof fallback === "number") {
      return this.prefs.getIntPref(key, fallback);
    }
    return this.prefs.getStringPref(key, fallback);
  }

  setSetting(key, value) {
    if (this.temporary) {
      this.memory.set(key, value);
    } else if (typeof value === "boolean") {
      this.prefs.setBoolPref(key, value);
    } else if (typeof value === "number") {
      this.prefs.setIntPref(key, value);
    } else {
      this.prefs.setStringPref(key, value);
    }
  }

  read(key, fallback) {
    try {
      const raw = this.getSetting(key, "");
      return raw ? JSON.parse(raw) : fallback;
    } catch (error) {
      console.warn(`[Primitive] Could not read ${key}`, error);
      return fallback;
    }
  }

  write(key, value) {
    try {
      this.setSetting(key, JSON.stringify(value));
      return true;
    } catch (error) {
      console.error(`[Primitive] Could not store ${key}`, error);
      return false;
    }
  }

  get panelOpen() {
    return this.getSetting("panelOpen", false);
  }

  set panelOpen(value) {
    this.setSetting("panelOpen", Boolean(value));
  }

  get mode() {
    return this.getSetting("mode", "home");
  }

  set mode(value) {
    this.setSetting("mode", value);
  }
}
