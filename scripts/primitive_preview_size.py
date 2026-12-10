#!/usr/bin/env python3
"""Compare full, runnable Linux packages against the verified tar byte for byte."""

import argparse
import hashlib
import json
import lzma
from pathlib import Path
import shutil
import tarfile
import tempfile
import time

from primitive_engine_size import PackageEnergy


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def run(package, output):
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        scratch = Path(tmp)
        tar = scratch / "preview.tar"
        with lzma.open(package, "rb") as src, tar.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        with tar.open("rb") as src:
            checksum = digest(src)
        with tarfile.open(tar) as archive:
            members = [item for item in archive if item.isfile()]
            installed = sum(item.size for item in members)
            libxul = next(item for item in members if item.name.endswith("/libxul.so"))
        passes = []
        candidates = [("packaged-xz", None), ("single-xz6", [{"id": lzma.FILTER_LZMA2, "preset": 6}]),
                      ("x86-single-xz9", [{"id": lzma.FILTER_X86}, {"id": lzma.FILTER_LZMA2, "preset": 9}])]
        best = package
        best_name = candidates[0][0]
        for name, filters in candidates:
            elapsed = None
            counters = []
            path = package
            if filters:
                path = scratch / (name + ".xz")
                energy = PackageEnergy()
                start = time.perf_counter_ns()
                with tar.open("rb") as src, lzma.open(path, "wb", format=lzma.FORMAT_XZ, filters=filters) as dst:
                    while chunk := src.read(1024 * 1024):
                        dst.write(chunk)
                        energy.sample()
                elapsed = time.perf_counter_ns() - start
                counters = energy.receipt()
            start = time.perf_counter_ns()
            with lzma.open(path, "rb") as src:
                restored = digest(src)
            decode_ns = time.perf_counter_ns() - start
            if restored != checksum:
                raise ValueError(f"{name} did not restore the original tar")
            passes.append({"method": name, "encoded_bytes": path.stat().st_size,
                           "encode_ns": elapsed, "encode_cpu_package_counters": counters, "decode_and_hash_ns": decode_ns, "tar_sha256": restored})
            if path.stat().st_size < best.stat().st_size:
                best, best_name = path, name
        result = output / "primitive-zen-compact-linux-x86_64.tar.xz"
        shutil.copyfile(best, result)
        with result.open("rb") as src:
            package_sha = digest(src)
        report = {"schema": "primitive.zen-package-size/1", "source": package.name,
                  "measurement_scope": "Complete developer preview. All candidates restore the same tar.",
                  "regular_file_bytes": installed, "libxul_bytes": libxul.size, "tar_bytes": tar.stat().st_size,
                  "selected": best_name, "package_sha256": package_sha, "whole_system_joules": None,
                  "passes": passes}
        (output / "size.json").write_text(json.dumps(report, indent=2) + "\n")
        print("PACKAGE " + json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.package, args.output)
