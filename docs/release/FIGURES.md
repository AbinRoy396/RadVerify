# Figure captions and sources

| Figure | Caption |
|---|---|
| classification | Historical six-class accuracy on 2,307 images. The original checkpoint's training membership is unknown. Phase changes bundle multiple changes. |
| per_class and classification_confusion | Precision, recall and confusion for the frozen 256-pixel Phase 3 model. The historical evaluation has 2,307 images across six classes. |
| classification_calibration | Phase 3 historical reliability plot. Calibration depends on the source cohort and binning. |
| ood and ood_curves | Near unsupported brain views (42) and far proxies (450) at the selected Phase 4 operating point. The archived Phase 3 ROC and precision–recall study includes 792 heterogeneous OOD examples and 2,307 known images. |
| cardiac_validation_overlay | Cardiac segmentation example on the Phase 3 validation grid. This visual represents a separate segmentation experiment. |
| frozen_gradcam | Frozen Phase 3 saliency example. Attribution is an exploratory model visualization. |
| hc_bland_altman_historical | Phase 3 geometric HC residual versus mean in the historical HC18 test (160 images). Millimetres derive from source spacing. |
| hc_coverage_error | Phase 4 dual-model disagreement gate on the historical HC18 split. The selected operating point retains 140 of 160 images. |
| latency | Warm end-to-end median from a public HC18 frame wrapped in DICOM with synthetic report text. Three warm observations per profile. CPU runs both segmenters. |
| architecture through storage | Diagrams of local application, training and storage. SVG and PNG exports accompany editable Mermaid sources. |
| workspace and workspace-result | Screenshots from the local browser test with an actual public HC18 frame and synthetic report text. |
