#!/usr/bin/env python3
"""Compare transfer encodings of one Linux x86-64 libxul.so, byte for byte."""

import argparse
import gzip
import hashlib
import json
import lzma
import platform
import shutil
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

BLOCK = 1024 * 1024


def digest(stream):
    result = hashlib.sha256()
    size = 0
    while chunk := stream.read(BLOCK):
        result.update(chunk)
        size += len(chunk)
    return size, result.hexdigest()


def unpack_library(archive, destination):
    payload = 0
    member_name = None
    with tarfile.open(archive, "r|*") as package:
        for member in package:
            if not member.isfile():
                continue
            payload += member.size
            if Path(member.name).name != "libxul.so":
                continue
            if member_name is not None:
                raise ValueError("multiple libxul.so members")
            member_name = member.name
            with package.extractfile(member) as src, destination.open("wb") as dst:
                shutil.copyfileobj(src, dst, BLOCK)
    if member_name is None:
        raise ValueError("no regular libxul.so member")
    with destination.open("rb") as src:
        header = src.read(20)
    if header[:6] != b"\x7fELF\x02\x01" or header[18:20] != b"\x3e\x00":
        raise ValueError("expected a 64-bit little-endian x86 ELF library")
    return member_name, payload


class PackageEnergy:
    """Keep separate raw Linux RAPL package counters. Other energy is unknown."""

    def __init__(self):
        self.counters = {}
        for zone in sorted(Path("/sys/class/powercap").glob("*-rapl:*")):
            if zone.name.count(":") != 1:
                continue
            try:
                name = (zone / "name").read_text().strip()
                if not name.startswith("package-"):
                    continue
                start = int((zone / "energy_uj").read_text())
                limit = int((zone / "max_energy_range_uj").read_text())
            except (OSError, ValueError):
                continue
            self.counters[zone] = dict(name=name, start_uj=start, last_uj=start,
                                       range_uj=limit, wraps=0, measured=True)

    def sample(self):
        for zone, counter in self.counters.items():
            if not counter["measured"]:
                continue
            try:
                value = int((zone / "energy_uj").read_text())
            except (OSError, ValueError):
                counter["measured"] = False
                continue
            if value < counter["last_uj"]:
                counter["wraps"] += 1
            counter["last_uj"] = value

    def receipt(self):
        self.sample()
        result = []
        for zone, counter in self.counters.items():
            delta = counter["last_uj"] - counter["start_uj"]
            delta += counter["wraps"] * counter["range_uj"]
            result.append(dict(zone=zone.name, joules=delta / 1e6 if counter["measured"] else None,
                               **counter))
        return result


def measure(source, expected, target, label, compress, decompress):
    energy = PackageEnergy()
    start = time.perf_counter_ns()
    with source.open("rb") as src, target.open("wb") as dst:
        with compress(dst) as encoded:
            while chunk := src.read(BLOCK):
                encoded.write(chunk)
                energy.sample()
    elapsed = time.perf_counter_ns() - start
    counters = energy.receipt()
    with target.open("rb") as compressed, decompress(compressed) as decoded:
        restored = digest(decoded)
    if restored != expected:
        raise ValueError(f"{label} did not restore the original library")
    encoded_size = target.stat().st_size
    return dict(codec=label, completed_input_bytes=expected[0], encoded_bytes=encoded_size,
                encoding_elapsed_ns=elapsed, cpu_package_counters=counters,
                roundtrip_sha256=restored[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", help="immutable package URL or fork revision")
    args = parser.parse_args()
    with args.archive.open("rb") as src:
        archive_size, archive_hash = digest(src)
    with tempfile.TemporaryDirectory() as tmp:
        library = Path(tmp, "libxul.so")
        name, payload = unpack_library(args.archive, library)
        with library.open("rb") as src:
            baseline = digest(src)
        xz_filter = [{"id": lzma.FILTER_X86}, {"id": lzma.FILTER_LZMA2, "preset": 6}]
        codecs = [
            ("gzip-6", lambda dst: gzip.GzipFile(filename="", mode="wb", fileobj=dst,
                                                 compresslevel=6, mtime=0), gzip.open),
            ("xz-6", lambda dst: lzma.LZMAFile(dst, "w", preset=6), lzma.open),
            ("xz-x86-6", lambda dst: lzma.LZMAFile(dst, "w", filters=xz_filter), lzma.open),
        ]
        rows = []
        for label, compress, decompress in codecs:
            row = measure(library, baseline, Path(tmp, "encoded"), label, compress, decompress)
            rows.append(row)
            print(json.dumps(row), flush=True)
    result = dict(schema_version=1, recorded_utc=datetime.now(timezone.utc).isoformat(),
                  source=args.source, archive_sha256=archive_hash, archive_bytes=archive_size,
                  package_regular_file_bytes=payload, member=name,
                  installed_member_bytes=baseline[0], member_sha256=baseline[1],
                  system=platform.platform(), python=platform.python_version(),
                  measurement_scope="single-threaded library encoding; verification excluded",
                  whole_system_joules=None, passes=rows)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
