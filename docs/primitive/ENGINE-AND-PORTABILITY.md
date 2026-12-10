# Engine choices for Primitive Browser

Primitive Browser uses Zen's Gecko desktop and a native workspace for notes, saved links and questions about the current page. Saved HTTP and HTTPS URLs open as ordinary web content. Each private window keeps its own workspace in memory.

## Run the developer preview

The Windows x86-64 preview combines the fork's workspace with the released Zen 1.22b engine (Firefox 155.0.1). Extract the ZIP and run `Start-Primitive.cmd`. The launcher uses a dedicated preview profile under `%LOCALAPPDATA%\Primitive\ZenPreview`. Windows CI activated the toolbar, switched through seven panels, saved a note, staged a question, navigated to a web page and checked isolation across private windows. [Windows preview ZIP](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48479594883/artifacts/16369157759)

The Linux x86-64 desktop was compiled from this fork's C++ and Rust source. Unzip the download, unpack `primitive-source-desktop-linux-x86_64.tar.xz`, enter `primitive-desktop` and run `./Start-Primitive`. For unattended use, `./Start-Primitive --virtual-display` starts Xvfb and requires the `xvfb-run` command on the host. Both forms accept a URL and use the same dedicated profile under `${XDG_CONFIG_HOME:-$HOME/.config}/primitive-zen-preview/Profile`. The desktop uses X11 and Mesa. The shipped launcher followed a link and verified its full destination and computed CSS. [Source-built Linux download](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48494931461/artifacts/16376801343) · [Launcher and package checks](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48494931461)

## Compiled Linux engine and desktop

The size-oriented build uses the release browser configuration with size optimization, installed stripping and disabled debug symbols. Its `zen/libxul.so` occupies 165,243,736 bytes and the complete underlying package has 319,157,834 regular-file bytes. The Zen 1.22b Linux release used for the separate reference build has a 194,953,872-byte library. The fork's library is 15.24% smaller in this comparison. Toolchain, build configuration and distribution inputs differ between these builds. [Source build and native tests](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48490939033) · [Source library measurements](measurements/primitive-source-linux-x86_64-final.json)

The table uses the same 319,211,520-byte tar containing the compiled browser, launcher, desktop defaults and build receipts. Each compressed file decoded to the original tar SHA-256. Decode time includes hashing. The selected archive saved 3,833,140 bytes (4.05%) against two-thread XZ6. [Package measurements](measurements/primitive-source-desktop-linux-x86_64.json)

| Complete desktop encoding | Transfer bytes | Encode seconds | Decode and hash seconds |
| --- | ---: | ---: | ---: |
| Two-thread XZ6 | 94,698,952 | 61.824 | 2.571 |
| Single-stream XZ6 | 94,247,252 | 119.464 | 2.493 |
| x86-filtered single-stream XZ9 | 90,865,812 | 148.063 | 2.732 |

Mozilla's browser-chrome test passed all 12 assertions with zero unexpected results. The Mesa desktop also passed the toolbar, seven panels, HTTP navigation and note isolation across two private windows. Bare GeckoDriver headless startup failed in the separate hosted Linux replay. Use the launcher's virtual display for unattended navigation. Headless screenshot mode rendered the JavaScript-driven CSS fixture. The earlier renderer experiments and six settings trials remain in the measurements directory. The shipped source uses the upstream software renderer. [Independent renderer checks](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48494931455) · [Six settings trials](measurements/linux-headless-render-settings.json)

## Installed Windows footprint

The 62 regular files in the extracted Windows x86-64 `zen` directory total 434,322,114 logical bytes. On NTFS, with the browser closed, run `./Compact-Primitive.ps1 -Mode LZX` in PowerShell from the preview directory. `-Mode Expand` restores the original storage. The launcher and browser profile are outside the compressed directory.

| NTFS mode | Stored file bytes | Stored xul.dll bytes | Apply seconds | Expand seconds |
| --- | ---: | ---: | ---: | ---: |
| Original | 434,322,114 | 173,718,384 | | |
| XPRESS8K | 218,671,263 | 95,670,272 | 3.494 | 4.339 |
| LZX | 165,846,763 | 72,347,648 | 22.010 | 4.227 |

Both modes ran the native toolbar, ordinary navigation and two-private-window test while compressed. All files had their original SHA-256 and size after expansion. The measurement sums the Windows compressed-file-size API for these regular files. Volume metadata, profile storage, working memory and energy were outside the measurement. [Measurement](measurements/zen-1.22b-windows-ntfs.json) · [Per-file observations](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48479594883/artifacts/16370295458)

## What's in the Firefox source tree

Mozilla's verified Firefox 155.0.1 source archive is 811,591,200 bytes. Extracted regular entries total 3,561,332,710 bytes across 473,120 files. The top-level `testing/` directory contributes 778,676,191 bytes. The `third_party/` directory contributes 907,601,619 bytes. Together they account for 47.35% of the unpacked source distribution.

Counting physical lines in the listed C/C++, Rust, JavaScript and WebIDL suffixes gives 38,941,887 lines. That count includes comments, blank lines, generated code, tests and dependencies. The compiled browser's reachable code and behavior need their own measurements. [Full directory inventory, suffixes and hash](measurements/firefox-155.0.1-source-tree.json)

## Measured Firefox bytes

The verified official Linux x86-64 en-US archive is 87,372,544 bytes. Its regular files total 330,543,808 bytes. One runtime library, `libxul.so`, accounts for 185,928,352 bytes. Each transfer experiment below decoded to the original library SHA-256.

| Whole-library transfer encoding | Bytes | Encode seconds |
| --- | ---: | ---: |
| gzip level 6 | 78,132,496 | 7.625 |
| XZ level 6 | 56,162,792 | 84.915 |
| x86 filter and XZ level 6 | 55,890,920 | 82.697 |

The x86 filter saved 271,872 bytes over regular XZ. GNU `--strip-debug` and `--strip-unneeded` each saved zero installed bytes. Both rewritten libraries launched Firefox, executed JavaScript and painted the same fixture. The hosted workers exposed no energy meter. [Transfer receipt](measurements/firefox-155.0.1-linux-x86_64.json) · [Strip receipt](measurements/firefox-155.0.1-linux-x86_64-strip.json)

## Linux reference package with Zen's release binary

The release-binary reference contains 412,087,560 regular-file bytes, including a 194,953,872-byte Zen engine library. The complete tar was encoded three ways and hashed after each decode. Each earlier preview also has its own input tar. The receipts retain every matched pass.

| Linux reference package | Transfer bytes |
| --- | ---: |
| Original packaged XZ | 112,758,224 |
| Single-stream XZ6 | 112,221,648 |
| x86-filtered single-stream XZ9 | 108,922,412 |

The compact reference archive saved 3,835,812 bytes against its packaged baseline. Across the four matched package builds the savings ranged from 3.83 to 4.39 MB. The installed files and native functionality are identical within each matched build. [Reference package download](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48474210759/artifacts/16368235702) · [All receipts with hashes and timings](measurements/zen-1.22b-linux-preview.json)

## What the navigator can see

The Page Map toolbar action captures the active top-level web page after a user gesture. It returns headings and numbered link destinations with query strings and fragments intact. The limits are 4,096 visited elements, 32 headings and 128 links. A partial flag reports truncation. A device API name means the browser exposes that interface. Selecting an actual device follows the host browser's permission flow.

The same observation tests passed in Chromium 159, Firefox 159 and WebKit 27.2. Installed add-ons captured a page and followed its numbered link in Chromium 159 and Firefox 161. Native Safari 27.2 also reproduced the expected headings and link, then followed it. Xcode built the public extension’s unsigned macOS app and embedded extension. Enabling its toolbar in Safari, attached hardware, subframes and forms have separate coverage requirements. [Safari developer app, project and native test](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48475008588/artifacts/16366979514) The Ask surface currently stages a question with its page context. [Extension source](../../extensions/primitive-page-map) · [Installed add-on tests and ZIP](https://github.com/primitive-recurrence/primitive-browser-desktop/actions/runs/48470880850)

## Engine and protocol choices

| Project | Design choice for Primitive |
| --- | --- |
| LibreWolf | Start feature removal with an inventory of defaults and a workload that exercises each feature. Disabling WebGL, for example, changes what pages can render. [Feature list](https://librewolf.net/docs/features/) |
| Floorp and Waterfox | Compare what each maintains above Firefox. Floorp provides a desktop customization reference and Waterfox provides another Gecko integration target. [Floorp](https://github.com/Floorp-Projects/Floorp) · [Waterfox](https://github.com/BrowserWorks/Waterfox) |
| Mullvad Browser and Tor Browser | Mullvad’s Tor Project collaboration keeps a uniform privacy configuration. In a privacy-oriented host the observer must allow the device list to be empty. [Mullvad Browser](https://mullvad.net/en/browser) |
| Pale Moon | Goanna and Pale Moon’s XUL extension model demonstrate a concrete packaging boundary. The modern WebExtension toolbar in this project needs its own implementation for this host. [Technical details](https://www.palemoon.org/technical.shtml) · [Extension model](https://developer.palemoon.org/addons/) |
| GeckoView | Mozilla provides Gecko as a self-contained Android library for application embedding. A mobile Primitive host could expose the same observation format while using the Android host’s extension and permission APIs. [Mozilla GeckoView](https://mozilla.github.io/geckoview/) |
| Chromium and Comet | Blink supplies a second rendering target. Comet's assistant illustrates how a user can ask about the current page without manually re-entering context. The Primitive adapter takes an explicit page snapshot. [Blink](https://developer.chrome.com/docs/web-platform/blink) · [Comet introduction](https://www.perplexity.ai/enterprise/comet) |
| Safari and WebKit | A shared WebExtensions codebase still needs Safari packaging and testing against supported APIs. [Apple's packager](https://developer.apple.com/documentation/safariservices/packaging-a-web-extension-for-safari) · [API differences](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Chrome_incompatibilities) |
| Ladybird and Servo | Independent implementations make useful standards and embedding references. A portable navigation interface can be tested on each engine as its capabilities allow. [Ladybird](https://ladybird.org/) · [Servo](https://servo.org/) |

WebDriver BiDi provides a cross-browser protocol for navigation and events. WebExtensions addresses extension APIs and manifests. Hardware access has its own requirements, such as secure contexts, API availability and the device chooser for WebHID. A portable Primitive interface should represent which operations the current backend supports and preserve its permission prompts. [WebDriver BiDi](https://www.w3.org/TR/webdriver-bidi/) · [WebHID](https://developer.mozilla.org/en-US/docs/Web/API/WebHID_API)
