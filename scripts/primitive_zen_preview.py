#!/usr/bin/env python3
"""Apply the committed Primitive shell to an extracted, verified Zen 1.22b desktop preview."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

from primitive_omnijar import open_omnijar

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "chrome/browser/content/browser/"
PRIMITIVE = ROOT / "src/zen/primitive"
PRELOAD = "src/zen/common/ZenPreloadedScripts.js"
STYLES = "src/browser/base/content/zen-assets.inc.xhtml"


def overlay(zen):
    jar = zen / "browser/omni.ja"
    engine = zen / ("xul.dll" if (zen / "xul.dll").is_file() else "libxul.so")
    with engine.open("rb") as source:
        engine_sha = hashlib.file_digest(source, "sha256").hexdigest()
    manifest = (PRIMITIVE / "jar.inc.mn").read_text()
    relpaths = re.findall(r"^\s*content/browser/primitive/([^\s]+)\s+\(\.\./\.\./zen/primitive/\1\)\s*$", manifest, re.M)
    if not relpaths or len(relpaths) != manifest.count("content/browser/primitive/"):
        raise ValueError("could not identify all packaged Primitive files")
    imports = [l for l in (ROOT / PRELOAD).read_text().splitlines() if '"chrome://browser/content/primitive/' in l]
    styles = [l for l in (ROOT / STYLES).read_text().splitlines() if 'href="chrome://browser/content/primitive/' in l]
    if not imports or not styles:
        raise ValueError("Primitive startup wiring is missing")
    temp = jar.with_suffix(".preview")
    changed = set()
    with open_omnijar(jar.read_bytes()) as original, zipfile.ZipFile(temp, "w") as result:
        names = original.namelist()
        if len(names) != len(set(names)) or any(n.startswith(PREFIX + "primitive/") for n in names):
            raise ValueError("expected an unmodified upstream browser archive")
        for info in original.infolist():
            data = original.read(info)
            if info.filename == PREFIX + "ZenPreloadedScripts.js":
                source = data.decode()
                pattern = r"(\blet scripts\s*=\s*\[.*?)(\s*\];)"
                def add_imports(match):
                    head = match[1].rstrip()
                    return head + ("" if head.endswith(",") else ",") + "\n" + "\n".join(imports) + match[2]
                source, count = re.subn(pattern, add_imports, source, count=1, flags=re.S)
                if count != 1:
                    raise ValueError("could not locate the Zen startup import list")
                data = source.encode()
                changed.add("imports")
            elif info.filename == PREFIX + "browser.xhtml":
                source = data.decode()
                anchor = r'(<script\b[^>]*src="chrome://browser/content/ZenPreloadedScripts\.js"[^>]*>)'
                source, count = re.subn(anchor, lambda m: "\n".join(styles) + "\n" + m[1], source)
                if count != 1:
                    raise ValueError("could not locate the Zen browser stylesheet insertion point")
                data = source.encode()
                changed.add("styles")
            result.writestr(info, data)
        if changed != {"imports", "styles"}:
            raise ValueError(f"upstream browser chrome did not match: {changed}")
        for name in relpaths:
            result.writestr(PREFIX + "primitive/" + name, (PRIMITIVE / name).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    temp.replace(jar)
    print(json.dumps({"base": "Zen 1.22b", "engine_sha256": engine_sha, "primitive_files": relpaths}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zen", type=Path, help="directory that contains the verified upstream browser and its engine")
    overlay(parser.parse_args().zen)
