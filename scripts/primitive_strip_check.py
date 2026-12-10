#!/usr/bin/env python3
"""Try two strip passes on disposable copies of an installed Firefox-family browser."""

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import tempfile
import time
import zlib
from pathlib import Path

from primitive_engine_size import PackageEnergy, digest


def check_paint(browser, root, name, fixture):
    profile = root / f"profile-{name}"
    profile.mkdir()
    shot = root / f"{name}.png"
    subprocess.run([str(browser), "--headless", "--no-remote", "--profile", str(profile),
                    "--window-size", "120,80", "--screenshot", str(shot), fixture.as_uri()],
                   cwd=root, check=True, timeout=90)
    png = shot.read_bytes()
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("missing screenshot")
    width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", png[16:29])
    if (width, height, depth, interlace) != (120, 80, 8, 0) or color not in (2, 6):
        raise ValueError("unexpected screenshot format")
    pos, compressed = 8, bytearray()
    while pos < len(png):
        length = int.from_bytes(png[pos:pos + 4], "big")
        if png[pos + 4:pos + 8] == b"IDAT":
            compressed.extend(png[pos + 8:pos + 8 + length])
        pos += length + 12
    # At the first pixel on the first scanline, all PNG filter predictors are zero.
    first_row = zlib.decompress(compressed)
    if first_row[0] > 4 or first_row[1:4] != bytes((37, 121, 203)):
        raise ValueError("JavaScript-driven CSS paint did not appear")
    return hashlib.sha256(png).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser", type=Path, help="firefox or zen executable in a package")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_binary = args.browser.resolve(strict=True)
    source = source_binary.with_name("libxul.so")
    with source.open("rb") as stream:
        original_bytes, original_hash = digest(stream)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        installation = root / "app"
        shutil.copytree(source_binary.parent, installation, symlinks=True)
        browser = installation / source_binary.name
        target = installation / "libxul.so"
        if target.is_symlink():
            raise ValueError("expected a regular packaged libxul.so")
        fixture = root / "paint.html"
        fixture.write_text("<!doctype html><title>Paint</title><script>"
                           "document.documentElement.style.backgroundColor='rgb(37,121,203)'"
                           "</script>", encoding="utf-8")
        for mode in ("baseline", "strip-debug", "strip-unneeded"):
            counters, elapsed = [], None
            if mode != "baseline":
                meter = PackageEnergy()
                start = time.perf_counter_ns()
                subprocess.run(["strip", f"--{mode}", "-o", str(target), str(source)], check=True)
                elapsed = time.perf_counter_ns() - start
                counters = meter.receipt()
            with target.open("rb") as stream:
                size, sha = digest(stream)
            row = dict(mode=mode, input_bytes=original_bytes, installed_bytes=size,
                       delta_bytes=size - original_bytes, sha256=sha,
                       transform_elapsed_ns=elapsed, cpu_package_counters=counters)
            try:
                row["paint_png_sha256"] = check_paint(browser, root, mode, fixture)
                row["paint_pass"] = True
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                row.update(paint_pass=False, error=str(error))
            rows.append(row)
            print(json.dumps(row), flush=True)
    receipt = dict(input_sha256=original_hash, whole_system_joules=None,
                   strip_version=subprocess.check_output(["strip", "--version"], text=True).splitlines()[0],
                   fixture="120x80 headless document; inline JavaScript sets the root CSS background",
                   passes=rows)
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return int(any(not row["paint_pass"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
