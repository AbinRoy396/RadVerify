# Model distribution audit

Option A is a source-only research prerelease with local restoration instructions and SHA-256 pins. No binaries or source datasets are required to start the UI and API. The full research inference demonstration needs authorized weights. Git LFS has no checkpoint pointers on the candidate HEAD and cannot restore its untracked artifacts. Other refs and older tags do include legacy LFS pointers. Do not include those refs in a candidate push.

Option B includes trained models only after the owner verifies rights for each artifact. Status is blocked for Phase 3, both HC segmenters, the legacy rollback model, and the Phase 4 encoder and gate. Neither dataset download terms nor the project's MIT source license establish permission to distribute derivative checkpoints. Treat raw ultrasound data, local reports, worktrees, virtual environments, and all logs as excluded. Review each genuine screenshot or plot separately before attaching to GitHub.

The bundled Manrope and Lexend fonts ship with their respective SIL Open Font License 1.1 notices. No remote font or icon library is required for the main dashboard. Source links are in frontend/fonts.

- https://zenodo.org/records/3904280
- https://zenodo.org/records/14597550
- https://doi.org/10.1371/journal.pone.0200412

Audit receipts: Git LFS 3.8.1 reports fsck OK. Local Git storage was approximately 97 MiB across loose and packed objects. The proposed stage list excludes working-tree databases, datasets, checkpoints, histories, outputs and virtual environments. The audit detected no provider-key pattern in tracked HEAD. Historical example credentials remain in reachable commits.
