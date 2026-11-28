# Reporting a replication

A useful replication includes the version or commit, Python and compressor versions, the public input or a reproducible generator, and complete output sizes. Verify the decoder against the original input. State whether the input is native JSONL, raw logs, or text wrapped in a JSON field. Identify nested samples from the same file or hour. Include raw and transformed byte hashes, direct XZ with the matched preset, plain separation, template, automatic selection, gzip and the applicable Zstandard level. Keep customer logs private and share a synthetic reproduction when necessary.

For a proposed code change, run the commands in the root README and describe any change to the format or benchmark. Include a minimal fixture you have permission to redistribute.
