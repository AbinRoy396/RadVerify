# Dependency security report

The supported profile uses FastAPI 0.166.0 with Starlette 1.10.0 and HTTPX 0.29.0. This replaces the old FastAPI 0.115.0 and Starlette 0.38.6 stack. Applicable upstream ranges and chosen disposition follow.

| Advisory and component | Exposure | Disposition |
|---|---|---|
| Starlette GHSA-f96h-pmfr-66vw and GHSA-2c2j-9gv5-cj73 | Multipart resource exhaustion and parser event-loop blocking | Fixed by the Starlette update and bounded application transport. Upstream patched ranges are documented in the advisory records. |
| Starlette GHSA-82w8-qh3p-5jfq and GHSA-7f5h-v6xp-fcq8 | URL-encoded form resource exhaustion and response range processing | Patched by Starlette 1.10.0. Upload routes also accept multipart only. |
| Pillow JPEG, BMP, TIFF and related parser findings | The application accepts raster uploads, so parser findings can apply locally after authentication | Pillow 12.3.0 replaced with 13.0.0, and optional Streamlit moved to 1.68.0 for compatibility. |
| pytest PYSEC-2026-1845 | Local test temporary-directory behavior | pytest updated from 8.3.3 to 9.2.0. |
| PyTorch PYSEC-2025-194 | Unsafe use of torch.jit.script with untrusted inputs | Listed for 2.11.0. The supported path uses local, hash-pinned state dictionaries with weights_only=True and does not accept TorchScript or execute caller-provided scripts. Keep this limitation visible. Upstream lists 2.13.0 as a fix. |

The full frozen CPU inventory audit reported four entries across two packages, including a duplicate alias for the same setuptools advisory. filelock 4.3.0 resolved all filelock entries. setuptools 81.0.0 resolved PYSEC-2025-49 and is within PyTorch 2.11.0's setuptools <82 constraint. The remaining setuptools findings are PYSEC-2026-3447 for macOS source distributions and GHSA-xmj3-9gf7-h52w for the legacy wheel installer. The verified application runs on Windows and uses pip to install wheels. It invokes neither affected installer path. The remaining PyTorch finding concerns TorchScript, which is absent from the verified inference path. The evaluation and browser receipts distinguish the patched release-profile results from prior measurements. The supported profile is loopback-only. Third-party and legacy operational scripts are outside that verified profile.

- https://github.com/Kludex/starlette/security/advisories
- https://osv.dev/vulnerability/PYSEC-2025-194
- https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html
- https://github.com/pypa/setuptools/security/advisories/GHSA-h35f-9h28-mq5c
- https://github.com/pypa/setuptools/security/advisories/GHSA-xmj3-9gf7-h52w
