#!/usr/bin/env python3
"""Measure Windows file storage across two reversible preview compression modes."""

import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def storage_size(path):
    high = wintypes.DWORD()
    get_size = ctypes.WinDLL("kernel32", use_last_error=True).GetCompressedFileSizeW
    get_size.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    get_size.restype = wintypes.DWORD
    ctypes.set_last_error(0)
    low = get_size(str(path), ctypes.byref(high))
    if low == 0xFFFFFFFF and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    return high.value << 32 | low


def file_system(directory):
    name = ctypes.create_unicode_buffer(32)
    read = ctypes.WinDLL("kernel32", use_last_error=True).GetVolumeInformationW
    if not read(str(directory.anchor), None, 0, None, None, None, name, len(name)):
        raise ctypes.WinError(ctypes.get_last_error())
    return name.value


def inventory(root):
    files = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        with path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        files[name] = {"logical_bytes": path.stat().st_size, "storage_bytes": storage_size(path), "sha256": checksum}
    return files


def content_id(items):
    digest = hashlib.sha256()
    for name, value in items.items():
        digest.update(name.encode() + b"\0" + bytes.fromhex(value["sha256"]))
    return digest.hexdigest()


def apply(script, mode):
    start = time.perf_counter_ns()
    proc = subprocess.run(["pwsh", "-NoProfile", "-File", str(script), "-Mode", mode], capture_output=True)
    if proc.returncode:
        sys.stderr.write(proc.stdout.decode(errors="replace") + "\n" + proc.stderr.decode(errors="replace"))
        proc.check_returncode()
    elapsed = time.perf_counter_ns() - start
    return elapsed, proc.stdout.decode(errors="replace").splitlines()[-8:]


def measure(preview, out):
    roots = [Path(os.environ["LOCALAPPDATA"]) / "Temp", Path(tempfile.gettempdir()), Path(os.environ["RUNNER_TEMP"])]
    available = {str(root.resolve()): file_system(root.resolve()) for root in roots if root.is_dir()}
    print("Test scratch volume formats:", available, flush=True)
    temp = next((Path(root) for root, fs in available.items() if fs == "NTFS"), None)
    if temp is None:
        raise RuntimeError("No writable NTFS scratch volume is available on this runner.")
    scratch = Path(tempfile.mkdtemp(prefix="primitive-wof-", dir=temp)).resolve()
    if not scratch.is_relative_to(temp):
        raise ValueError("expected a disposable hosted-runner directory")
    out.mkdir(parents=True, exist_ok=True)
    baseline = inventory(preview)
    baseline_hash = content_id(baseline)
    total = lambda rows: sum(v["storage_bytes"] for v in rows.values())
    passes = []
    for mode in ["XPRESS8K", "LZX"]:
        directory = scratch / mode
        directory.mkdir()
        app = directory / "zen"
        shutil.copytree(preview, app)
        script = directory / "Compact-Primitive.ps1"
        shutil.copyfile(ROOT / "scripts/windows/Compact-Primitive.ps1", script)
        before = inventory(app)
        if not passes:
            (out / "baseline-files.json").write_text(json.dumps(before, indent=2) + "\n")
        if content_id(before) != baseline_hash:
            raise AssertionError("copy changed preview contents")
        elapsed, native_summary = apply(script, mode)
        after = inventory(app)
        if content_id(after) != baseline_hash or not 0 < total(after) < total(before):
            raise AssertionError(f"{mode} failed content or storage check: {total(before)}, {total(after)}")
        launch_start = time.perf_counter_ns()
        subprocess.run([sys.executable, str(ROOT / "scripts/tests/primitive_zen_preview.py"), str(app / "zen.exe")], check=True)
        acceptance_ns = time.perf_counter_ns() - launch_start
        row = {"method": mode, "completed_logical_bytes": sum(v["logical_bytes"] for v in after.values()),
               "before_storage_bytes": total(before), "after_storage_bytes": total(after),
               "xul_before_bytes": before["xul.dll"]["storage_bytes"], "xul_after_bytes": after["xul.dll"]["storage_bytes"],
               "transform_ns": elapsed, "native_acceptance_ns": acceptance_ns, "content_manifest_sha256": baseline_hash,
               "compact_output_tail": native_summary, "whole_system_joules": None}
        (out / (mode + "-files.json")).write_text(json.dumps(after, indent=2) + "\n")
        expand_ns, _ = apply(script, "Expand")
        expanded = inventory(app)
        if content_id(expanded) != baseline_hash or total(expanded) != total(before):
            raise AssertionError(f"{mode} did not expand to its original storage and contents: {total(expanded)}, {total(before)}")
        row["expand_ns"] = expand_ns
        row["expanded_storage_bytes"] = total(expanded)
        passes.append(row)
    report = {"schema": "primitive.windows-installed-size/1", "system": platform.platform(),
              "scope": "Sum of GetCompressedFileSizeW over regular files, excluding volume metadata, profiles and memory.",
              "files": len(baseline), "logical_bytes": sum(v["logical_bytes"] for v in baseline.values()),
              "baseline_storage_bytes": passes[0]["before_storage_bytes"], "scratch_file_system": file_system(temp), "energy_meter": None, "passes": passes}
    (out / "windows-installed-size.json").write_text(json.dumps(report, indent=2) + "\n")
    print("WINDOWS_SIZE " + json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preview", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    measure(args.preview, args.output)
