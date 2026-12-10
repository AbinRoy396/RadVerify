# Model restoration report

The [registry](../../config/model_registry.json) supplies trusted digests and [backup manifest](../../config/model_manifest.json) records the local artifacts, sizes, provenance and dependencies. The Python restorer verifies sources before staging a local copy, checks the copy, and uses an exclusive hard link within the destination volume. A conflicting existing destination remains untouched. The PowerShell wrapper runs the same restorer with Python 3.12.

Git LFS pointers and checksum mismatches fail explicitly. Missing Phase 3 weights result in unavailable research classification with an explanatory status. Missing HC artifacts or calibration yield unavailable or unverifiable experimental measurement. The legacy model contributes only its scoped baseline pathway and does not replace the selected research model. Strict verification never consumes experimental predictions.

Run the diagnostic before starting a demonstration. Checkpoint redistribution remains blocked pending explicit rights. See [startup commands](STARTUP_COMMANDS.md).
