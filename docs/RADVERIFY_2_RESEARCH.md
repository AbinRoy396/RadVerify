# RadVerify 2.0 research workflow

## Baseline and priorities

The saved production artifact reports 57.50% validation accuracy and 0.5381 macro F1 across 680 images. It reports 58.35% test accuracy and 0.5625 macro F1. Run `python check_metrics.py` to read the archived metrics. Brain-skull validation recall was 0.16, compared with 0.98 for femur. Supports ranged from 66 to 177. These differences motivate label review and per-class evaluation. The local bundle has no patient-labelled training or evaluation cohort, so leakage and overfitting cannot be quantified independently. The archived production selection also referenced test results, so reserve a fresh patient-disjoint final test cohort.

1. Remove fabricated measurements and keep missing evidence out of discrepancy counts.
2. Audit patient identities and duplicate content before training. Review near duplicates and semantic label errors with an annotator.
3. Run the backbone sweep using training and validation only. Select a candidate by validation macro F1 and inspect the per-class errors.
4. Fit probability calibration and abstention thresholds on a separate calibration cohort. Evaluate external cohorts and non-target images before deployment.
5. Train anatomical models with expert contours and caliper endpoints. Evaluate boundary quality, measurement error and coverage before enabling automated biometry.
6. Freeze models, label order, preprocessing, thresholds and the protocol before opening the final test cohort. Measure verification accuracy and false positive and negative rates on independently adjudicated scan/report pairs.

## Application architecture

FastAPI routes upload requests through the root pipeline. It validates and decodes the original scan, runs classifier preprocessing, parses the report and compares structured evidence. Enhancement remains available for presentation. The deterministic report template is the default. Gemini is opt-in via `RADVERIFY_ENABLE_GEMINI=1` and `GEMINI_API_KEY`. Treat any generated text as an explanation and review it against the structured results.

Biometry accepts explicit original-image spacing and anatomically identified masks or caliper endpoints in original-image coordinates. HC and AC use an ellipse fitted in physical coordinates. BPD and FL use the supplied endpoints, with no assumption about a clinical caliper convention. Uploads currently have no validated automated mask or landmark provider and therefore return unavailable biometric values. A thresholded contour without anatomical identity cannot support verification.

## Dataset preparation and training

Use [FETAL_PLANES_DB](https://zenodo.org/records/3904280) for standard-plane classification. Its thorax taxonomy cannot be treated as equivalent to the existing four-chamber target without review. Use [HC18](https://zenodo.org/records/1322001) for head contour and circumference research, with its supplied image spacing and challenge split. HC18 does not provide reference endpoints for BPD or FL or ground truth for AC. [Maternal-fetal US planes in African countries](https://zenodo.org/records/7540448) is a candidate external cohort after class mapping.

Build a CSV with `image,patient,split,label`. Use original patient identities, namespaced by source after checking shared provenance. Assign the train, validation, optional calibration and test groups at patient level before running the script. Preserve source holdouts. The script excludes corrupt images, exact decoded-pixel duplicates and identical images with conflicting labels, flags patient or image overlap and copies retained images to a new output tree.

```sh
python scripts/prepare_research_dataset.py --manifest reviewed.csv --root source_images --output data/research
python scripts/compare_backbones.py --dataset data/research --labels data/research/labels.json --output logs/backbone_comparison --mode backbones
```

Candidate checkpoints use padded RGB inputs on the 0–255 scale and embed any backbone-specific conversion. The legacy classifier uses its original preprocessing. Keep candidate checkpoints out of production until the inference contract and study results are reviewed. The [Colab notebook](../notebooks/radverify_research.ipynb) runs the dataset preparation and classifier sweep from a mounted checkout.

## Final evaluation

For a same-taxonomy, held-out comparison after candidate selection:

```sh
python scripts/benchmark_research_models.py --dataset data/research --baseline models/best_model.keras --baseline-labels models/labels.json --baseline-legacy-preprocess --candidate logs/backbone_comparison/efficientnet_b0_best.keras --output logs/final_comparison
```

Use the actual validation-selected checkpoint in place of the example. The command saves metrics and a comparison plot. Per-class recall reports the proportion of each reference class classified correctly. Latency is measured at model level and includes the first batch. For anatomy, run `python scripts/evaluate_anatomy.py predictions.csv` with columns `finding,reference_mask,prediction_mask,reference_mm,prediction_mm`. Use filled binary masks on the same image grid. Missing masks count as misses where a reference mask is provided. Millimetre errors are reported with measurement coverage.

The segmentation trainer accepts a CSV with `image,mask,patient,split`. Use one anatomical target per experiment and filled expert masks. Run `python scripts/train_anatomy.py --manifest head_masks.csv --output logs/head_unet` for U-Net. Add `--attention` and choose a fresh output directory for Attention U-Net. Return predicted masks to the original image grid before scoring or computing measurements.

No new accuracy, anatomical or verification outcome is claimed. U-Net++ and nnU-Net comparisons, calibrated OOD detection, automated landmarks, Grad-CAM and external clinical validation remain research work.
