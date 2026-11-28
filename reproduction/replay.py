"""Compare standard XZ and three M11 modes on one or more JSONL inputs."""
import argparse
import csv
import hashlib
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "reference"))
import m11_codec


def measure(data):
    raw = lzma.compress(data, preset=6)
    if lzma.decompress(raw) != data:
        raise ValueError("XZ round-trip mismatch")
    row = {"input_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "xz_bytes": len(raw)}
    for mode in ("plain", "template", "auto"):
        stream, info = m11_codec.encode_with_info(data, backend="xz", mode=mode)
        if m11_codec.decode(stream) != data:
            raise ValueError(f"{mode} round-trip mismatch")
        row[f"{mode}_bytes"] = len(stream)
        if mode == "auto":
            row["selected"] = info["selected_mode"]
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    paths = parser.parse_args().files
    writer = None
    for path in paths:
        if path.stat().st_size > 4 * 1024 * 1024:
            parser.error(f"The research codec accepts up to 4 MiB per file: {path}")
        row = {"file": path.name, **measure(path.read_bytes())}
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(row), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
