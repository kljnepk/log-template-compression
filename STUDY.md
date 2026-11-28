# Template Coding of System Logs and JSON Event Streams

Piotr Wyszyński · Technical note

Can a log codec save space by writing the constant parts of repeated messages once? In three development files made from system log lines wrapped in JSON, the M11 template format produced smaller archives than direct XZ. On six previously unused prefixes of native GitHub event streams the same template format increased size every time. A second archived experiment, CVAC5K1, shows how the result changes when a system-log collection includes different types of files.

![Complete M11 template archive sizes relative to direct XZ and Zstandard on three additional log sources](figures/template-effects.png)

## One implementation across two kinds of input

M11 reads JSON string values while retaining their original byte representation and the surrounding document. The plain mode separates values from their surroundings. Template mode further separates repeated literal parts and parameters. Auto selects the smallest complete candidate, including its headers. All reported M11 modes use XZ preset 6. Direct XZ compresses the original bytes without a project wrapper.

| Input | Direct XZ | M11 template | What the result supports |
| --- | ---: | ---: | --- |
| Apache, 2,000 wrapped log lines | 7,392 B | 6,747 B | 8.73% smaller on development data |
| Linux, 2,000 wrapped log lines | 11,880 B | 10,523 B | 11.42% smaller on development data |
| ZooKeeper, 2,000 wrapped log lines | 17,580 B | 15,923 B | 9.43% smaller on development data |
| Native GH Archive, 3 held-out hours × 2 nested prefixes | 23,812–114,656 B per input | 25,931–115,959 B per input | Template was 1.14–9.32% larger than direct XZ on each input |

Both prefix lengths belong to the same hour. Three further, previously used development hours are recorded in the table of twelve cases. On the uninspected hours in the original study, auto fell back to raw coding on five prefixes and plain separation on one. On that prefix it used 114,299 B versus 114,656 B for direct XZ. Separating values alone explains those 357 B. The current replay re-encoded and decoded direct XZ, plain, template and auto on all twelve saved inputs and reproduced all reported sizes. Each recovered file matched the source bytes. The transfer concerns one family of events. Dataset representation, message content and schema change together. [All measured sizes and input hashes](data/jsonl.csv)

### Comparison with archive codecs used for log storage

A second check encoded the same twelve JSONL inputs directly using gzip level 6 and Zstandard levels 3 and 19. All streams were decoded and compared with their input bytes. On the three wrapped log files, M11 template was smaller than direct Zstandard-19 in all three cases, by 4.35–8.58%. On the six held-out native event prefixes, it beat Zstandard-19 twice and direct XZ zero times. The automatic XZ-based representation beat Zstandard-19 on all six, but direct XZ on its own was already smaller than Zstandard-19 on all six. The automatic selector improved on direct XZ only once, by 357 B. These comparisons measure total bytes, without matching encoding CPU, memory or restore time. Datadog documents Zstandard and gzip as archive options. Its production settings and workloads are outside this study. [Measured controls](data/archive_controls.csv) · [Datadog archive settings](https://docs.datadoghq.com/logs/log_configuration/archives/)

### Three additional system-log families

All 2,000 lines from each of the OpenSSH, HDFS and OpenStack Loghub sample files were wrapped in JSONL with the same single `msg` field. These files were added after the original evaluation. The M11 settings, XZ preset and the wrapper were unchanged. Both the archive codec controls and every M11 mode recovered the exact wrapped input. This comparison concerns stored messages with a uniform envelope.

| Wrapped 2,000-line input | Direct XZ | M11 plain | M11 template | M11 auto (mode) | Direct Zstandard-19 |
| --- | ---: | ---: | ---: | ---: | ---: |
| OpenSSH | 11,968 B | 12,791 B | 8,983 B | 8,983 B (template) | 11,237 B |
| HDFS | 42,908 B | 44,867 B | 44,879 B | 42,963 B (raw) | 42,991 B |
| OpenStack | 43,532 B | 42,847 B | 50,167 B | 42,847 B (plain) | 40,788 B |

The template reduced OpenSSH storage by 24.94% against direct XZ and by 20.06% against direct Zstandard-19. It increased the HDFS and OpenStack archives by 4.59% and 15.24% against direct XZ. For OpenStack the auto selector preferred plain separation. Direct Zstandard-19 was still smaller. This supports a workload-specific evaluation of repetitive messages. Production ingestion and search performance remain unmeasured. [Exact inputs, modes and all controls](data/additional_loghub.csv) · [Loghub collection](https://github.com/logpai/loghub)

## Historical comparison on raw system logs

CVAC5K1 is an earlier, different format. It encodes groups of raw log files and their record structures. On a 740,925-byte package-log fixture it used **47,210 B**, compared with **51,440 B** for direct Brotli-11. On another input containing terminal logs it used **100,642 B**, compared with **84,727 B**. The nine selected archive variants correspond to eight distinct input byte sequences. The 5L and 5Q checkpoints used different bytes for similarly named fixtures. In this audit all nine retained archives were decoded, the recovered input hashes were checked and the nine direct Brotli sizes were reproduced. The originals of these system-log fixtures are private. The reproducible experiment in the previous section uses the M11 reference implementation and external sources.

The comparisons count archive bytes. For scale, the archived estimate for the CVAC5K1 encoder source alone was 7,134 B compressed with Brotli-11, compared with a 4,230 B data saving on the selected package-log fixture. Deployment costs depend on how often a program is reused. The study establishes no general advantage for telemetry, a new public format or a deployment-grade compressor. CLP provides a related example of extracting variable components from logs. These tables compare against the named compression backends. [All system-log comparisons](data/system_logs.csv) · [CLP, OSDI 2021](https://www.usenix.org/conference/osdi21/presentation/rodrigues)

## Reproduction

Python 3.10 or newer with the standard library suffices. The first command checks the tables and performs byte-exact round-trips on a supplied fixture. The second compares the direct XZ, plain, template and auto paths on your own JSONL input, up to 4 MiB.

```sh
python3 verify.py
python3 reproduction/replay.py examples/events.jsonl
```

For each wrapped development input, obtain the matching Apache, Linux or ZooKeeper 2k log at the revision and path in the [source manifest](data/loghub_inputs.json). Check the raw SHA-256 there before wrapping it. For example, turn the original Apache lines into the exact experiment input and measure it.

```sh
python3 reproduction/prepare_input.py wrap-log Apache_2k.log Apache_2k_DERIVED.jsonl
python3 reproduction/replay.py Apache_2k_DERIVED.jsonl
```

For a native input, download the official hourly GH Archive gzip, for example `2016-06-15-9.json.gz`. The two other originally held-out hours are 09:00 UTC on June 15, 2020 and June 15, 2025. Keep the longest prefix of complete original lines within 262144 or 1048576 bytes. The two commands below reproduce the first prefix. Match the digest in the table before comparing sizes. The three wrapped inputs and six held-out event prefixes were reconstructed from source in the current audit. [Loghub](https://github.com/logpai/loghub) · [Raw input digests](data/loghub_inputs.json) · [GH Archive](https://www.gharchive.org/)

```sh
python3 reproduction/prepare_input.py event-prefix 2016-06-15-9.json.gz events_256k.jsonl --cap 262144
python3 reproduction/replay.py events_256k.jsonl
```

For the OpenSSH result in the README, download the [pinned OpenSSH input](https://github.com/logpai/loghub/blob/dd61d0952749ee7963bde24220d1be5ede023033/OpenSSH/OpenSSH_2k.log) using GitHub's **Download raw file** button. Use the Python 3.12 virtual environment from the [README](README.md#try-it) for the archive controls. HDFS and OpenStack use the same commands with their own filenames and hashes. [Source paths, SHA-256 and expected byte counts](data/additional_loghub.csv)

```sh
python3 reproduction/prepare_input.py wrap-log OpenSSH_2k.log OpenSSH.jsonl
python3 reproduction/replay.py OpenSSH.jsonl
.venv/bin/python reproduction/compare_archives.py OpenSSH.jsonl
```

The archive controls also accept the small example supplied with this repository. The original measurements used libzstd 1.5.7, a single frame with content size, no checksum, and gzip with an empty filename and zero timestamp.

```sh
.venv/bin/python reproduction/compare_archives.py examples/events.jsonl
```

[Measurement provenance, credits and limits](PROVENANCE.md)
