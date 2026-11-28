"""Reconstruct a study input from a downloaded Loghub file or an hourly GH Archive gzip."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def wrap_log(path):
    with path.open('rb') as source:
        return b''.join((json.dumps({'msg': line.decode('utf-8')}, ensure_ascii=False,
                                    separators=(',', ':')) + '\n').encode('utf-8') for line in source)


def event_prefix(path, limit):
    result = bytearray()
    with gzip.open(path, 'rb') as source:
        for record in source:
            if len(result) + len(record) > limit:
                break
            if not record.endswith(b'\n'):
                break
            result.extend(record)
    return bytes(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('wrap-log','event-prefix'))
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cap', type=int, choices=(262144,1048576), default=1048576)
    args = parser.parse_args()
    data = wrap_log(args.input) if args.kind == 'wrap-log' else event_prefix(args.input,args.cap)
    with args.output.open('xb') as output:
        output.write(data)
    print(f'{len(data)} bytes, SHA-256 {hashlib.sha256(data).hexdigest()}')
