# RadVerify: An uncertainty-aware framework for fetal ultrasound analysis and evidence-based radiology report verification

[Authors] · [Affiliations] · [Corresponding author]

## Abstract

We evaluated a research workflow for fetal ultrasound anatomy recognition and conservative evidence checks against measurement report text. The selected EfficientNetV2-S model achieved 91.29% historical six-class accuracy on 2,307 images versus 45.77% for the original checkpoint, whose historical training membership is unknown. Accuracy was 86.76% on 589 images from an external three-class source. A hierarchical alternative improved near-OOD rejection from 11/42 to 17/42 and showed lower historical and external accuracy. On HC18, a dual-segmentation disagreement rule retained 140/160 historical test images at 2.92 mm mean absolute error. Software integration withheld verification when image evidence lacked demonstrated eligibility. These evaluations do not establish clinical discrepancy detection.

Keywords — fetal ultrasound, selective prediction, out-of-distribution detection, head circumference, report verification.

## I. Introduction

Fetal ultrasound analysis combines view recognition, anatomical localization, and calibrated geometry. A report comparison adds a separate requirement: the image and reported measurement must refer to evidence applicable to the same finding. We ask how improved training changes historical accuracy, whether it transfers to a separate source, how well unsupported views are rejected, whether HC abstention trades coverage for error, and whether controlled software tests enforce evidence eligibility.

## II. Related work and contributions

Fetal Planes DB supports standard-plane classification at scale [1]. EfficientNetV2 and ConvNeXt represent established model families [2], [3]. Temperature scaling and score-based OOD detection are existing methods [4], [8]. U-Net and Attention U-Net support segmentation [5], [6]. Grad-CAM provides class-conditioned visual explanations [7]. Open-set detection and selective prediction motivate explicit rejection [12], [13]. Prior medical imaging work demonstrates cross-source generalization failures [14]. Recent multicentre landmark data offer a separate opportunity for biometry validation [15]. Our contributions are repository-specific empirical comparisons, including a documented near-OOD failure mode, a selective dual-model HC study, and an integrated software evidence boundary. The underlying learning methods are established and priority for a novel method has not been established.

## III. Materials and methods

The historical six-class task covers abdomen, femur, cerebellum, skull, ventricles and four-chamber heart. Historical testing used 2,307 images, with patient groups available for the Phase 4 bootstrap. The external test comprises 589 Romanian images with three mapped brain labels and no patient IDs available in the evaluated manifest. An independent six-class clinical cohort was unavailable. HC18 provides segmentation and source scale [9]. ACOUSLIC, UCL femur and FOCUS supported scoped ancillary experiments. Dataset inclusion, paths and provenance appear in the supplementary notes.

The selected 256×256 model uses grayscale RGB, ImageNet normalization and three translated inference views. The frozen temperature rescales log-mean probabilities across TTA views before the final softmax, preserving label rank. The Phase 4 hierarchy uses a shared encoder and a learned head. Score-based gates were evaluated on known images, near unsupported views and far proxies. HC uses binary masks, calibrated geometry and an ellipse fit. An agreement gate and interval policy were selected from development data. The FastAPI service, original same-origin browser dashboard and optional Streamlit workspace separate experimental evidence from verification-eligible evidence.

## IV. Experimental setup and metrics

We report accuracy, macro F1, expected calibration error, OOD rejection by group, Dice and IoU for overlap, absolute errors in millimetres, and selective coverage. Patient-level resampling is used where identifiers were available. Near-OOD intervals in the Phase 4 audit are descriptive resampling intervals. No unpaired image-level test is used to infer patient-level significance. Saved development and historical evaluation artifacts define the test protocol and checkpoint selection.

## V. Results

The original, Phase 2 and Phase 3 historical accuracies were 45.77%, 89.16%, and 91.29%. The improvement is 45.52 percentage points between the displayed rounded endpoints and 45.51 points from full precision. Phase 3 macro F1 was 0.920 and ECE 0.0254. In a paired runtime comparison, CPU and CUDA each achieved 91.29% accuracy, with five predicted-label disagreements across 2,307 images. CUDA matched all frozen reference labels. The external Phase 3 result was 86.76%. Phase 4 achieved 90.07% historical accuracy with a patient-bootstrap interval of 88.88–91.25% and 81.49% external accuracy. Near-OOD rejection was 17/42 versus 11/42 for the Phase 3 operating point. The Phase 4 approach rejected all 450 far proxies and accepted 94.10% of knowns. The near-OOD interval was 26.19–54.76%.

HC18 segmentation achieved Dice 0.948 and IoU 0.911 in the Phase 2 experiment. Phase 3 ungated historical HC MAE was 4.505 mm across 160 images. Its selected gate retained 143 images at approximately 2.91 mm MAE. Phase 4 retained 140/160 at 2.916 mm MAE under its distinct dual-model policy. Interval coverage was 85.00% after gating and 85.53% before gating among geometrically measurable cases. External femur MAE was 11.04 mm, with 9.23 mm on 95/106 after gating. BPD development MAE was 19.49 mm, AC test MAE 39.68 mm, and AC Dice 0.625. Cardiac Dice was 0.657 versus 0.624 on the matched resized grid. These separate endpoints do not transfer to clinical verification.

## VI. Ablations

Temperature scaling can be isolated on fixed logits. Replay of measurement gating compares retained coverage and error under a fixed set of predictions, with selection conditioning the error. Changes in classifier phase include simultaneous changes in training, preprocessing, architecture and other settings. Resolution and contrastive variants are documented as development comparisons. The hierarchical result combines a change of classifier with a different rejection policy, so its external degradation cannot be assigned to one component.

## VII. Discussion and limitations

A stronger historical classifier showed partial transfer to the three-class source. Lower external performance and near-OOD acceptance demonstrate the importance of both source shift and adjacent anatomy. Dataset labels and patient clustering can confound comparisons. Historical checkpoint training membership is unknown, and the historical split has been reused. The external subset lacks patient IDs. Absolute measurement errors and interval undercoverage warrant abstention. Software integration tests show that evidence requirements are enforced on controlled inputs. Clinical sensitivity, specificity, and agreement on paired adjudicated cases remain unknown.

## VIII. Ethics and future work

Research use requires de-identified data, authorized access, oversight and independent clinical evaluation. Source licensing, equipment, demographic representation and selection criteria constrain generalization. A high score or plausible overlay may provide false reassurance. Unknown author, consent, funding and ethics information remains pending. A future study should predefine endpoints, lock checkpoints, obtain patient-disjoint multicentre images and use adjudicated paired reports. Reporting follows relevant principles from CLAIM and TRIPOD+AI [10], [11].

## IX. Conclusion

The integrated workflow supports reproducible research into fetal ultrasound classification, selective measurement and evidence-gated report comparison. The strongest current findings are scoped to the evaluated benchmarks and controlled application behavior.

## References

[1] X. P. Burgos-Artizzu et al., “Evaluation of deep convolutional neural networks for automatic classification of common maternal fetal ultrasound planes,” Scientific Reports, 2020. https://doi.org/10.1038/s41598-020-67076-5

[2] M. Tan and Q. Le, “EfficientNetV2: Smaller Models and Faster Training,” ICML, 2021. https://proceedings.mlr.press/v139/tan21a.html

[3] Z. Liu et al., “A ConvNet for the 2020s,” CVPR, 2022. https://doi.org/10.1109/CVPR52688.2022.01167

[4] C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, “On Calibration of Modern Neural Networks,” ICML, 2017. https://proceedings.mlr.press/v70/guo17a.html

[5] O. Ronneberger, P. Fischer, and T. Brox, “U-Net: Convolutional Networks for Biomedical Image Segmentation,” MICCAI, 2015. https://doi.org/10.1007/978-3-319-24574-4_28

[6] O. Oktay et al., “Attention U-Net: Learning Where to Look for the Pancreas,” 2018 preprint. https://arxiv.org/abs/1804.03999

[7] R. R. Selvaraju et al., “Grad-CAM: Visual Explanations From Deep Networks via Gradient-Based Localization,” ICCV, 2017. https://openaccess.thecvf.com/content_iccv_2017/html/Selvaraju_Grad-CAM_Visual_Explanations_ICCV_2017_paper.html

[8] D. Hendrycks and K. Gimpel, “A Baseline for Detecting Misclassified and Out-of-Distribution Examples in Neural Networks,” ICLR, 2017. https://openreview.net/forum?id=Hkg4TI9xl

[9] T. L. A. van den Heuvel et al., “Automated measurement of fetal head circumference using 2D ultrasound images,” PLOS ONE, 2018. https://doi.org/10.1371/journal.pone.0200412

[10] A. S. Tejani et al., “Checklist for Artificial Intelligence in Medical Imaging (CLAIM): 2024 Update,” Radiology: Artificial Intelligence, 2024. https://doi.org/10.1148/ryai.240300

[11] G. S. Collins et al., “TRIPOD+AI statement: updated guidance for reporting clinical prediction models that use regression or machine learning methods,” BMJ, 2024. https://doi.org/10.1136/bmj-2023-078378

[12] W. J. Scheirer, A. de Rezende Rocha, A. Sapkota, and T. E. Boult, “Toward Open Set Recognition,” IEEE Transactions on Pattern Analysis and Machine Intelligence, 2013. https://doi.org/10.1109/TPAMI.2012.256

[13] Y. Geifman and R. El-Yaniv, “Selective Classification for Deep Neural Networks,” NeurIPS, 2017. https://papers.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html

[14] J. R. Zech et al., “Variable generalization performance of a deep learning model to detect pneumonia in chest radiographs: A cross-sectional study,” PLOS Medicine, 2018. https://doi.org/10.1371/journal.pmed.1002683

[15] “A multicentre benchmark dataset for comprehensive landmark-based fetal ultrasound biometry,” Scientific Reports, 2026. https://doi.org/10.1038/s41598-026-47854-3
