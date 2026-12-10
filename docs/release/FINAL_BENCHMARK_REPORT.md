# Final benchmark report

Preserved run on the public HC18 validation frame wrapped in DICOM with source spacing and synthetic report text. Only Phase 3 classification uses CUDA. Segmentation runs on CPU in both cases.

| Measurement | CPU | RTX 4050 CUDA classifier |
|---|---:|---:|
| First measured end-to-end run | 33.99 s | 21.56 s |
| Warm end-to-end median | 18.33 s | 18.06 s |
| Warm classification median | 720.04 ms | 180.75 ms |
| Warm segmentation median | 15.82 s | 15.49 s |
| Peak process working set | 1,140.36 MiB | 2,068.39 MiB |
| Peak CUDA allocated | — | 290.88 MiB |

Source receipts are data/release/final_cpu.json and data/release/final_cuda.json. For the prior frozen CUDA whole-cohort classification-only run, median was 45.52 ms, p95 58.44 ms and total elapsed classification time 116.88 s. The accuracy run in this release was repeated solely for the requested CPU/CUDA comparison. Timing serves as a local engineering measure.

## Final post-remediation benchmark

One historical HC18 validation frame, one initial run and three warm runs per device. Only classification uses CUDA. Both profiles run segmentation on CPU.

| Measurement | Independent CPU | Independent RTX 4050 CUDA |
|---|---:|---:|
| First analysis | 18.32 s | 19.81 s |
| Warm end-to-end median | 11.57 s | 12.07 s |
| Warm p95 across three runs | 11.93 s | 12.30 s |

All eight strict HC comparisons returned unverifiable. These single-frame local timings are descriptive. The earlier receipts above remain part of the research record.
