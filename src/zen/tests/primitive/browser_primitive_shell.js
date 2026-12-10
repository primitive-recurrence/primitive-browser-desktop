/* Any copyright is dedicated to the Public Domain.
   https://creativecommons.org/publicdomain/zero/1.0/ */

"use strict";

add_task(async function testPanelAndWebNavigation() {
  await SpecialPowers.pushPrefEnv({ set: [
    ["primitive.browser.shell.mode", "home"],
    ["primitive.browser.shell.panelOpen", false],
    ["primitive.browser.shell.tabSets", "[]"],
  ] });
  await TestUtils.waitForCondition(() => window.gPrimitiveShell && window.gPrimitiveNavigation);
  const shell = window.gPrimitiveShell;
  shell.openSurface("notes");
  ok(!shell.panel.hidden, "Notes opened in the native workspace panel");
  ok(shell.panel.querySelector("#primitive-note-input"), "Notes rendered its input");
  shell.closePanel();

  const count = gBrowser.tabs.length;
  shell.openUrl("about:preferences");
  is(gBrowser.tabs.length, count, "Saved resources cannot open browser settings");
  const web = getRootDirectory(gTestPath).replace("chrome://mochitests/content", "https://example.com") + "page.html";
  const tab = shell.addWebTab(web, 0);
  ok(tab, "Ordinary web addresses open");
  try {
    await BrowserTestUtils.browserLoaded(tab.linkedBrowser, false, web);
    is(tab.linkedBrowser.currentURI.spec, web, "Web navigation completed");
    ok(!tab.linkedBrowser.contentPrincipal.isSystemPrincipal, "Loaded page is unprivileged");
  } finally {
    BrowserTestUtils.removeTab(tab);
  }

  const store = shell.store;
  const previous = store.read("tabSets", []);
  const originalTab = gBrowser.selectedTab;
  try {
    store.write("tabSets", [{ title: "Mixed", tabs: [
      { url: "about:preferences" }, { url: web, selected: true, userContextId: 0 },
    ] }]);
    window.gPrimitiveNavigation.restoreLatestTabSet();
    is(gBrowser.tabs.length, count + 1, "Only the valid saved tab opened");
    ok(gBrowser.selectedTab !== originalTab, "Restored the selected tab");
  } finally {
    if (gBrowser.selectedTab !== originalTab) {
      BrowserTestUtils.removeTab(gBrowser.selectedTab);
    }
    store.write("tabSets", previous);
  }
});

add_task(async function testPrivateWindowStorage() {
  const key = "primitive.browser.shell.notes";
  const original = Services.prefs.getStringPref(key, "");
  const openPrivate = () => BrowserTestUtils.openNewBrowserWindow({ private: true });
  const first = await openPrivate();
  try {
    await TestUtils.waitForCondition(() => first.gPrimitiveShell);
    const store = first.gPrimitiveShell.store;
    ok(store.temporary, "Private window uses temporary storage");
    store.write("notes", [{ text: "private-window-only" }]);
    is(store.read("notes", [])[0].text, "private-window-only", "Private note readable in its own window");
    is(Services.prefs.getStringPref(key, ""), original, "Profile value stayed intact");
  } finally {
    await BrowserTestUtils.closeWindow(first);
  }
  const second = await openPrivate();
  try {
    await TestUtils.waitForCondition(() => second.gPrimitiveShell);
    is(second.gPrimitiveShell.store.read("notes", []).length, 0, "Reopened window starts empty");
  } finally {
    await BrowserTestUtils.closeWindow(second);
  }
});
