# Model cards

| Artifact | Intended research use | Limitations |
|---|---|---|
| Phase 3 EfficientNetV2-S | 256-pixel six-class anatomical plane classification with three translated views and frozen temperature | Historical accuracy 91.29% on 2,307 images. External accuracy 86.76% on 589 images spanning three brain classes. No compatible validated runtime OOD gate. |
| HC18 U-Net and Attention U-Net | Experimental calibrated head circumference after plane review and disagreement gating | Historical selected evaluation retained 140/160 at 2.916 mm MAE and 85% empirical interval coverage. Cannot confirm or contradict a report finding. |
| Phase 4 encoder and gate | Retrospective OOD and hierarchy research | Applies to its registered encoder. Keep it out of Phase 3 runtime decisions. |
| Legacy EfficientNet-B0 | Rollback and historic contrast | Historical training membership unknown. The Phase 3 research path requires its matched checkpoint. |

See the [model backup manifest](../../config/model_manifest.json) for exact integer byte sizes, SHA-256 values and local restoration commands. Redistribution of all checkpoint files remains blocked pending explicit permissions.
