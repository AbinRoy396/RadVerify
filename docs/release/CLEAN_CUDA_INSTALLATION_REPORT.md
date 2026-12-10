# Clean CUDA installation report

The existing .venv_gpu_release shares the .venv_ml site-packages through a .pth file. A separate audit-cuda environment previously installed the official Windows PyTorch 2.11.0 cu128 wheel and Torchvision 0.26.0 using independent packages. The approximately 2.75 GB PyTorch wheel was verified against the package index SHA-256 before installation. This cycle reuses that isolate for the updated web dependencies and final verification. Existing working environments remain intact. No model training or new CUDA wheel download is needed.

## Final Windows launch and regression

The installed CPU and CUDA profiles both passed pip check and all 54 regression tests on Python 3.12. A clean startup script run verified the CPU API and RAVEN dashboard on port 8773, the RTX 4050 dashboard on port 8774, and optional Streamlit on port 8775. The CPU and CUDA runtime status identified the requested device and a valid restored checkpoint.
