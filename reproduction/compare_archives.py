"""Measure direct gzip and Zstandard on the original bytes of a log input."""
import argparse
import csv
import gzip
import hashlib
import sys
from pathlib import Path


def compare(data):
    import zstandard as zstd
    packed = gzip.compress(data, compresslevel=6, mtime=0)
    if gzip.decompress(packed) != data:
        raise ValueError("gzip round-trip mismatch")
    row = dict(input_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), gzip6_bytes=len(packed))
    for level in (3, 19):
        stream = zstd.ZstdCompressor(level=level, threads=0, write_content_size=True,
                                     write_checksum=False).compress(data)
        if zstd.ZstdDecompressor().decompress(stream) != data:
            raise ValueError("Zstandard round-trip mismatch")
        row[f"zstd{level}_bytes"] = len(stream)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    writer = None
    for path in parser.parse_args().files:
        row = dict(file=path.name, **compare(path.read_bytes()))
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
