# RadVerify 2.0 research release

See [2.0.1 startup commands](STARTUP_COMMANDS.md) for the primary same-origin frontend and separate CPU/CUDA profiles. The original dashboard is served at http://127.0.0.1:8000/.

## Windows installation

Use 64-bit Python 3.12 and run PowerShell from the repository root. Model artifacts are local and the runtime verifies their SHA-256 values against config/model_registry.json. Restore artifacts from the original researcher-controlled experiment folders or an authorized backup using the exact registry paths. A missing or mismatched checkpoint disables its evidence. Download permissions and model redistribution rights must be checked with the relevant custodians.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_research.ps1
# Use -Cuda for an NVIDIA CUDA-enabled classifier instead.
$env:RADVERIFY_API_KEY = [guid]::NewGuid().ToString()
powershell -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service API
# In a separate PowerShell terminal, set the same API key and run:
powershell -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service Workspace
powershell -ExecutionPolicy Bypass -File scripts/test_research.ps1
```

Open http://127.0.0.1:8000 for the original dashboard and API. The optional Streamlit workspace runs on port 8501. Use a de-identified frame and plain-text report. The example in data/phase2/hc18.csv is distributed by the HC18 organizers. The benchmark generates a DICOM envelope from its PNG and source spacing, plus a clearly synthetic report. To reproduce the example and save a demo upload, add the optional --demo-frame flag.

```powershell
New-Item -ItemType Directory -Force data/release | Out-Null
.\.venv_release\Scripts\python.exe -m scripts.benchmark_release --device cpu --output data/release/benchmark_cpu.json --demo-frame data/release/public_hc18_demo.dcm
.\.venv_release\Scripts\python.exe -m scripts.benchmark_release --device auto --output data/release/benchmark_cuda.json
```

In the workspace confirm the disclosed frame review only if the frame was reviewed for HC suitability. Refresh the asynchronous analysis, inspect the experimental label and HC outputs, and download minimal-disclosure JSON and PDF. Deleting the analysis drops the in-memory response. Retention is disabled by default. For benchmarking the same image is repeated, and the warm median and p95 summarize three observations. Segmentation runs on CPU in both profiles.

## Troubleshooting

For an unauthorized response use the same key in both terminals. For a missing checkpoint compare Get-FileHash output to the registry. For CUDA fallback run `nvidia-smi` and check `torch.cuda.is_available()` in .venv_release. Open a PNG or single-frame DICOM if the source uses a compressed syntax unsupported by the local decoder. Keep a DICOM with valid calibrated ultrasound region geometry to exercise experimental HC. Unavailable, unverifiable and uncertain are expected outcomes when evidence requirements are absent.

## Local security assessment

API key comparison is constant time, uploads are size and dimension limited before application image decode, and generated filenames are independent of client paths. Checkpoints are verified before deserialization. API responses suppress native tracebacks. Persistent case data requires opting in. JSON and PDF omit raw report text and original images, and visualization inclusion requires an explicit selection. Gemini additionally requires server configuration and case-level consent. Limit use to a single trusted local operator with de-identified inputs. Retained data uses local files and SQLite and relies on OS access controls and disk encryption. Multipart parsing may spool before the application byte cap. This deployment has no per-user authorization, TLS, hardened upload proxy, or independently audited deletion guarantees. Cancelling or deleting a job does not interrupt native inference already running. Legacy exports and browser session state can contain report text. Older retained cases with unmanaged image names require local administrator review for removal. DICOM pixels may contain burned-in identifiers.

## Reproduce the browser demonstration

With the API and workspace running, generate public_hc18_demo.dcm using the benchmark command above. Install the optional Playwright package in a tool environment that can launch Microsoft Edge. Set the same API key in that terminal and run python -m scripts.smoke_research_browser. The script saves local screenshots and verifies both download types and deletion. It expects ports 8000 and 8501 by default. The exact Windows CPU dependency snapshot is windows-cpu-frozen.txt.
