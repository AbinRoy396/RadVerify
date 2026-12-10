# CPU and CUDA consistency report

The same 2,307 historical images, label ordering, checkpoint digest, grayscale RGB resize, normalization, translations and frozen temperature were used in both application runs. The runtime uses CPU float32 and CUDA autocast followed by float32 probability aggregation. Pairing checks confirm identical file order, reference labels and frozen probabilities. No mapping, thresholds or evaluation preprocessing changed for this comparison.

| Metric | CPU | RTX 4050 CUDA |
|---|---:|---:|
| Accuracy | 91.287386% | 91.287386% |
| Correct / incorrect | 2,106 / 201 | 2,106 / 201 |
| Balanced accuracy | 92.259128% | 92.294888% |
| Macro F1 | 0.919567 | 0.919733 |
| Weighted F1 | 0.912870 | 0.912913 |
| Label agreement with frozen reference | 99.783268% | 100.000000% |
| Mean absolute probability difference vs frozen | 0.0009766583 | 0.0002377018 |
| Maximum absolute probability difference vs frozen | 0.1797513 | 0.04079330 |
| Classification-only latency median | 193.84 ms | 57.64 ms |
| Classification-only latency p95 | 351.78 ms | 121.15 ms |

CPU and CUDA agreed on 2,302 labels and disagreed on five, giving 99.783268% agreement. The mean absolute probability difference was 0.0009874894 and the maximum was 0.1785173. Equal accuracy therefore does not establish identical predictions. The new timing ran alongside release checks and is separate from the previously reported benchmark.

Raw per-sample outputs and both confusion matrices remain local at data/recovery/consistency/{cpu,cuda}/. The paired report is data/recovery/consistency/comparison.json, with input digests and package versions in metadata.json. The NPZ paths reference the local research archive and should stay outside release assets. See [startup commands](STARTUP_COMMANDS.md) to reproduce the comparison.
