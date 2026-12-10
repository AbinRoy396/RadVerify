# RadVerify accuracy audit

## Actual recovered Phase 3 result

The recovered `data/phase3/v2s_256/best.pt` checkpoint was re-evaluated using 256-pixel preprocessing and three-view TTA on RTX 4050 CUDA.

- Historical: 2307 samples, accuracy `91.2440%`, balanced accuracy `92.2074%`, macro F1 `0.9192`
- External: 589 samples, accuracy `86.7572%`, balanced accuracy `89.0801%`, macro F1 `0.4278` in the raw six-class label space
- External reported three-class accuracy remains `86.7572%`

The result differs from the frozen 91.2874% result by 0.00433 percentage points, within extraction precision.

## Keras discrepancy

The earlier 14.26% result measured `models/best_model.keras`, a separate 224-pixel legacy EfficientNet-B0 TensorFlow artifact. It is not the selected Phase 3 PyTorch EfficientNetV2-S checkpoint.

## Cohorts

The 701-image result and 2307-image result are separate cohorts and must not be pooled or compared as a single test split.

Raw artifacts: `data/recovery/evaluation_results.json` and `data/recovery/raw_predictions/`.
