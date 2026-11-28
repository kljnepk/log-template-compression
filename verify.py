"""Verify the evidence tables and an end-to-end M11 example."""
import csv
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root / 'reproduction'), str(root / 'reproduction/reference')]
import m11_codec
from replay import measure


def check(condition, message):
    if not condition:
        raise ValueError(message)


with (root / 'data/jsonl.csv').open(newline='') as source:
    results = list(csv.DictReader(source))
wrapped = [row for row in results if row['phase'] == 'development_wrapped']
external = [row for row in results if row['phase'] == 'external_native']
check(len(wrapped) == 3 and len(external) == 6 and len(results) == 12, 'Corpus membership')
check(all(int(row['template_bytes']) < int(row['xz_bytes']) for row in wrapped), 'Wrapped ranking')
check(all(int(row['template_bytes']) > int(row['plain_bytes']) and
          int(row['plain_bytes']) != int(row['xz_bytes']) for row in external), 'Component ranking')
check(all(int(row['template_bytes']) > int(row['xz_bytes']) for row in external), 'Native ranking')
check([row['selected'] for row in external].count('raw') == 5 and
      [row['selected'] for row in external].count('plain') == 1, 'Auto modes')
with (root / 'data/system_logs.csv').open(newline='') as source:
    system = list(csv.DictReader(source))
check(len(system) == 9 and len({row['input_sha256'] for row in system}) == 8, 'Historical input reuse')
check(any(int(r['cvac_bytes']) == 47_210 and int(r['brotli11_bytes']) == 51_440 for r in system),
      'Package-log totals')
example = (root / 'examples/events.jsonl').read_bytes()
measure(example)
with (root / 'data/archive_controls.csv').open(newline='') as source:
    controls = {r['sha256']: r for r in csv.DictReader(source)}
check(set(controls) == {r['sha256'] for r in results}, 'Control input set')
check(all(r['xz_bytes'] == controls[r['sha256']]['xz6_bytes'] and
          r['template_bytes'] == controls[r['sha256']]['m11_template_bytes'] for r in results),
      'Matched source and control sizes')
with (root / 'data/additional_loghub.csv').open(newline='') as source:
    additions = {r['source']: r for r in csv.DictReader(source)}
check(set(additions) == {'OpenSSH', 'HDFS', 'OpenStack'}, 'Transfer test families')
check(all(int(r['lines']) == 2000 for r in additions.values()), 'Transfer file lengths')
raw_framing_bytes = m11_codec.HEADER.size + m11_codec.SECTION.size
for row in [*results, *additions.values()]:
    candidates = {'raw': int(row['xz_bytes']) + raw_framing_bytes,
                  'plain': int(row['plain_bytes']), 'template': int(row['template_bytes'])}
    check(int(row['auto_bytes']) == candidates[row['selected']] == min(candidates.values()),
          f"Auto size or selected mode disagrees with the candidates for {row['sha256']}")
check([additions[n]['selected'] for n in ('OpenSSH', 'HDFS', 'OpenStack')] ==
      ['template', 'raw', 'plain'], 'Extra transfer mode decisions')
print('Verified 12 original JSONL cases and controls, 3 transfer cases, 9 historical archives and the example.')
