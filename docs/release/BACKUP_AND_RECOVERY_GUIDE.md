# Backup and recovery guide

A local recovery branch and full Git bundle were created before modifying the release. The bundle passed git bundle verify. The local inventory records SHA-256 for copied source, stabilization files, registered checkpoints, evaluation predictions, manifests and academic artifacts. Each copied file was read back and hash-checked. The backup excludes duplicated environments and full datasets. The source dataset archive remains in place.

Local backup pointer: data/release/master-backup-path.txt. Keep the target directory private. Git bundles may include local IDE recovery refs. Never upload this bundle or use an all-refs push.

To inspect the backup, use git bundle verify against history.bundle in the recorded directory. Restore authorized weights individually via [startup commands](STARTUP_COMMANDS.md). Restore a conflicting working tree into a separate directory before reconciling files.
