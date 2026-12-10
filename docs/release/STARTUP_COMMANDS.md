# Startup commands for RadVerify 2.0.1

Run from the repository root in PowerShell. Use Python 3.12 x64. The tagged research interface is intended for loopback. Keep the API key private and use only authorized, de-identified inputs. Launching the primary frontend starts the API in the same process.

```powershell
py -3.12 --version
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup_research.ps1
# For a separate CUDA profile, use the following setup instead.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup_research.ps1 -Cuda

# Restore authorized files. Repeat with the model identifiers in config/model_manifest.json.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/restore_model.ps1 -Model phase3 -SourcePath 'D:\Authorized backup\best.pt'
py -3.12 scripts/model_diagnostic.py

# For a single local launch, generate the key once and keep it in this PowerShell session.
$env:RADVERIFY_API_KEY = [guid]::NewGuid().ToString('N')
# Copy to your clipboard immediately before entering it in the local connect dialog.
Set-Clipboard -Value $env:RADVERIFY_API_KEY

# Run one startup command. Both serve the original frontend at http://127.0.0.1:8000/.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service Frontend -Device CUDA
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service API -Device CPU

# Optional Streamlit. Set RADVERIFY_API_KEY to the same value in the second PowerShell session.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service Workspace -Device CPU
```

Use -Port to avoid an occupied port. For example, add -Port 8764 to the CUDA launch and open http://127.0.0.1:8764/. If the API uses a nondefault port, set RADVERIFY_API_PORT to that port in the optional Streamlit terminal.

Enter the key using the RAVEN Operator button. Clear your clipboard after use. Streamlit listens at http://127.0.0.1:8501/ and shuts off usage telemetry in this startup script. Authentication relies on the X-API-Key request header. The primary browser holds the key in tab memory. Keep default case retention disabled for demonstrations. Gemini remains optional and disabled. The local demonstration uses labeled synthetic measurements such as HC: 175 mm.

```powershell
.\.venv_release\Scripts\python.exe -m pytest -q --junitxml=data/recovery/tests-2.0.1-cpu.xml
.\.venv_gpu_release\Scripts\python.exe -m pytest -q --junitxml=data/recovery/tests-2.0.1-cuda.xml

.\.venv_release\Scripts\python.exe scripts/evaluate_application_phase3.py --device cpu --output data/recovery/consistency/cpu
.\.venv_gpu_release\Scripts\python.exe scripts/evaluate_application_phase3.py --device cuda --output data/recovery/consistency/cuda
py -3.12 scripts/compare_application_predictions.py data/recovery/consistency

# Install Playwright in the browser-tool Python environment and ensure Edge is available.
py -3.12 -m pip install playwright
py -3.12 scripts/smoke_original_frontend.py --python .venv_gpu_release/Scripts/python.exe --scan data/release/public_hc18_demo.dcm

.\.venv_release\Scripts\python.exe -m scripts.benchmark_release --device cpu --output data/release/benchmark_2_0_1_cpu.json
.\.venv_gpu_release\Scripts\python.exe -m scripts.benchmark_release --device auto --output data/release/benchmark_2_0_1_cuda.json
```

The benchmark expects an authorized HC18 manifest and validation image. Add --demo-frame data/release/public_hc18_demo.dcm to prepare the local DICOM wrapper on first use. Leave existing benchmark JSON and PDF artifacts intact.

The CUDA environment used here has a .pth entry for .venv_ml and is shared. A new CUDA environment created by the setup script uses CPU TensorFlow and CUDA 12.8 PyTorch 2.11.0 with Torchvision 0.26.0, without requiring a .pth dependency. Use an isolated new directory when reproducing a clean install. The prior separate CUDA audit environment remains available locally under data/release/audit-cuda.

## Security clearance environment

The supported pins now include FastAPI 0.166.0, Starlette 1.10.0, HTTPX 0.29.0 and Pillow 13.0.0. Run the setup script before using an existing environment with older dependencies. To use a separately verified environment, pass -EnvironmentPath to start_research.ps1. The local CUDA audit used data/release/audit-cuda/.venv_release, which does not need the .venv_ml path injection.

## Verified isolated launches

From the repository root with the local key set:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service API -Device CPU -Port 8773 -EnvironmentPath data/release/audit-cpu/.venv_release
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service Frontend -Device CUDA -Port 8774 -EnvironmentPath data/release/audit-cuda/.venv_release
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_research.ps1 -Service Workspace -Device CPU -Port 8775 -EnvironmentPath data/release/audit-cpu/.venv_release
```

These paths refer to existing local audit environments. Fresh checkouts create their own environments with the setup commands above. Clear the clipboard after using the dashboard's Operator dialog with `Set-Clipboard -Value ''`.
