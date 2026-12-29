# Evidence and credits

The M11 source and its pinned M10 helper are copied byte-for-byte from the R005 results. The tables contain byte lengths, mode decisions and input hashes from the experiment, verified against subsequent re-encoding. XZ uses preset 6. The external evaluation held out three GH Archive hours from model development and used two nested prefixes per hour. The later replays use those same inputs. A repeated run of a known input measures reproducibility.

The developer comparison took the .log files from the Loghub Apache, Linux and ZooKeeper 2k collections and wrapped each complete line, including its line ending, in the JSON field `msg`. The preparation script reconstructed the three exact inputs from their raw files. GH Archive prefixes preserve complete event records without reserialization. External content and private log fixtures remain under their providers’ terms and are obtained separately.

The historical CVAC5K1 table contains all nine strong-backend comparisons in F009, which include two variants on the same underlying input. Four 5Q files duplicate the preceding 5P stage and are counted only once here. The nine archives and direct Brotli comparisons were checked again from the retained original streams. The code supplied for the JSONL experiment is the M11 reference. The two implementations have different representations and datasets.

| Experiment record (original archive hash) | SHA-256 |
| --- | --- |
| F009, strong-backend audit | `5c1d3086bebe66c49d0016eaadeacf6eda8d41fdc91e14d899e58840134d2fbe` |
| F008, selected CVAC archives | `416d5f254e419281156746fa68f144452a2ef28a1b53ec8132109146ba8c1717` |
| R005, M11 evaluation | `cc3317b137af8e8db317ff379ff2caaca25ed23f0db4d6467785f0e60a0540c1` |

[Loghub authors and data terms](https://github.com/logpai/loghub) · [GH Archive](https://www.gharchive.org/)

The gzip and Zstandard controls encode original input bytes with one complete gzip member or Zstandard frame per file. They were added after the original M11 evaluation. The M11 sizes use XZ preset 6 for their backend. Comparisons with direct XZ isolate the contribution of preprocessing more closely than cross-backend comparisons.

The follow-up Loghub comparison uses the complete 2k log files from OpenSSH, HDFS and OpenStack at commit `dd61d0952749ee7963bde24220d1be5ede023033`. Each 2,000-line file was kept in the supplied order. All three families were selected before inspecting their new compression measurements. They form an exploratory transfer set. The source directory and the exact raw and wrapped digests are listed in the additional-input table.

The compression research is credited to Piotr Wyszyński. The English note and scripts for checking the results accompany the archived codecs. The M10 header refers to `protocol.md` and `FORMAT.md` from the original experiment. Those files are outside this distribution. For this release, see the [M11 reproduction procedure](STUDY.md#reproduction) and obtain the datasets from the listed providers.

The README figure is generated from the versioned CSV files. To regenerate it with Matplotlib installed, run `python3 figures/plot.py` from the repository root. [Figure source](figures/plot.py)
