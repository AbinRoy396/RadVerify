#!/usr/bin/env bash
set -euo pipefail
cd /mnt/c/Users/abinr/RadVerify
source /mnt/c/Users/abinr/RadVerify/.venv_wsl/bin/activate
: "${RADVERIFY_API_KEY:?Set RADVERIFY_API_KEY before starting RadVerify}"
export LD_LIBRARY_PATH=/usr/lib/wsl/lib:/usr/local/cuda/targets/x86_64-linux/lib:/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}
exec uvicorn api_server:app --host 127.0.0.1 --port 8000