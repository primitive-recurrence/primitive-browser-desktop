"""Count files and physical source lines in the verified Mozilla release tar."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import time

SUFFIXES = {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".rs", ".js", ".mjs", ".webidl"}


def bucket():
    return {"regular_files": 0, "regular_bytes": 0, "selected_source_files": 0,
            "selected_source_bytes": 0, "selected_source_lines": 0}


def source_lines(stream):
    lines = 0
    last = b""
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        lines += chunk.count(b"\n")
        last = chunk[-1:]
    return lines + int(bool(last) and last != b"\n")


def measure(archive_path, source_url):
    with archive_path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    started = time.perf_counter_ns()
    roots = defaultdict(bucket)
    with tarfile.open(archive_path, "r|xz") as archive:
        for item in archive:
            if not item.isreg():
                continue
            path = PurePosixPath(item.name)
            parts = path.parts
            if len(parts) < 2:
                raise ValueError(f"Expected a release root directory for {item.name}")
            group = parts[1] if len(parts) > 2 else "(root files)"
            out = roots[group]
            out["regular_files"] += 1
            out["regular_bytes"] += item.size
            if path.suffix.lower() in SUFFIXES:
                out["selected_source_files"] += 1
                out["selected_source_bytes"] += item.size
                with archive.extractfile(item) as stream:
                    out["selected_source_lines"] += source_lines(stream)
    total = {key: sum(row[key] for row in roots.values()) for key in bucket()}
    return {"schema": "primitive.firefox-source-inventory/1", "source": source_url,
            "archive_bytes": archive_path.stat().st_size, "archive_sha256": sha,
            "selected_suffixes": sorted(SUFFIXES),
            "scope": "Original Mozilla source tar, regular entries only. Physical lines include comments, generated sources, vendored code and test sources. Directories are literal release roots, not runtime reachability.",
            "elapsed_ns": time.perf_counter_ns() - started, "whole_system_joules": None,
            "total": total, "roots": dict(sorted(roots.items()))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = measure(args.archive, args.source)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print("SOURCE_INVENTORY " + json.dumps(result), flush=True)
