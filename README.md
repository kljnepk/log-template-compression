# Template Coding of System Logs and JSON Event Streams

[![Verify research results on main](https://github.com/kljnepk/log-template-compression/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/kljnepk/log-template-compression/actions/workflows/verify.yml)

**M11 reduced 2,000 OpenSSH log messages wrapped in JSONL to 8,983 B**, compared with 11,968 B for direct XZ-6 (**24.94% smaller**) and 11,237 B for direct Zstandard-19 (**20.06% smaller**). On two other samples of 2,000 messages each, from HDFS and OpenStack, forcing templates increased size relative to XZ. Each comparison decoded the exact input bytes. [Full technical note](STUDY.md)

![M11 template size relative to direct XZ and Zstandard on 2,000 messages each from OpenSSH, HDFS and OpenStack.](figures/template-effects.png)

| 2,000 wrapped messages per input | Direct XZ-6 | M11 template | M11 auto | Direct Zstandard-19 |
| --- | ---: | ---: | ---: | ---: |
| OpenSSH | 11,968 B | 8,983 B | 8,983 B · template | 11,237 B |
| HDFS | 42,908 B | 44,879 B | 42,963 B · raw | 42,991 B |
| OpenStack | 43,532 B | 50,167 B | 42,847 B · plain | 40,788 B |

Summing the three separate archives above gives **94,793 B for M11 auto and 95,016 B for Zstandard-19**, a difference of 223 B. The automatic mode tries several representations. These totals compare archive sizes only.

M11 preserves JSON bytes, separates string values and can split repeated messages into literal and variable parts. It can also select the smallest complete representation. On six native GitHub event prefixes drawn from three separate hours, forcing templates increased size by **1.14–9.32%** relative to direct XZ. Auto improved on direct XZ only once, by 357 B, using plain separation. [Additional Loghub inputs and controls](data/additional_loghub.csv) · [All original JSONL cases](data/jsonl.csv) · [gzip and Zstandard controls](data/archive_controls.csv)

The technical note separately reports **CVAC5K1**, an earlier codec for raw system-log collections. Its retained archives were checked against eight distinct private inputs. The executable public reproduction here concerns M11 and the externally obtainable Loghub and GH Archive inputs. [Raw-log evidence and limits](STUDY.md#historical-comparison-on-raw-system-logs)

## Try it

From the repository root, use Python 3.12. The first two commands use the standard library. The second prints direct XZ, plain, template and automatic archive sizes and verifies all decoded bytes. The full test suite adds direct Zstandard.

```sh
python3 verify.py
python3 reproduction/replay.py examples/events.jsonl
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

For the table above, download the three original Loghub files at the recorded commit. Wrap each line unchanged in the `msg` field with the supplied preparation script, then run the codec and archive controls. [Input preparation and reproduction](STUDY.md#reproduction) · [Measurement provenance](PROVENANCE.md)

## License and citation

**This checkout.** The M11 codec and its pinned M10 helper (`reproduction/reference/`) are free for noncommercial use under the [codec license](LICENSE). The codec license grants no patent rights. The surrounding original Python scripts and tests are covered by [MIT](LICENSES/MIT.txt). Using a script that invokes M11 also requires permission to use M11. Original prose, figures and the presentation of the measurement tables are covered by [CC BY 4.0](LICENSES/CC-BY-4.0.txt). External datasets and dependencies retain their own terms. [Citation](CITATION.cff) · [Reporting a replication](CONTRIBUTING.md)

Commercial use of the covered codecs requires a separate paid agreement negotiated and signed with Piotr Wyszyński in advance.

**Archived release.** In [v0.1.0](https://github.com/kljnepk/log-template-compression/releases/tag/v0.1.0), M11 and M10 retain [PolyForm Noncommercial 1.0.0](https://github.com/kljnepk/log-template-compression/blob/v0.1.0/LICENSE), including its patent license provision. The supporting scripts and tests remain under MIT.

For licensing inquiries, email [kolejnaepoka@proton.me](mailto:kolejnaepoka@proton.me) with the version and intended use. Please leave log samples and confidential information out of your first message.
