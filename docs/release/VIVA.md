# Viva preparation

| Question | Answer |
|---|---|
| Why build RadVerify? | To study plane recognition, selective measurements and the software boundary for evidence-based report checks. |
| Why EfficientNetV2-S? | It was the preferred development-selected classifier with a useful speed and accuracy trade-off on local hardware. |
| How does a CNN work? | Convolution shares spatial kernels, nonlinear layers compose features, and progressively larger receptive fields capture context. |
| What is transfer learning? | Start with a learned representation and adapt it to the target task using target data and an explicit validation protocol. |
| Why augment? | Label-preserving transformations can help generalization. Ultrasound augmentation must preserve meaningful anatomy and geometry. |
| Why group by patient? | Images of the same patient can share anatomy and acquisition conditions, so image-level splitting can overstate transfer. |
| Is the old baseline leakage-free? | Historical training membership for the original checkpoint was not available to verify. |
| Accuracy versus macro F1? | Accuracy weights each image equally. Macro F1 weights each class equally after calculating its F1. |
| What are precision and recall? | Precision conditions on positive predictions. Recall conditions on reference positives. A confusion matrix records cross-label counts. |
| What is OOD detection? | A decision to flag inputs outside the defined known task. Near-OOD shares modality or anatomy with known examples. Far proxies differ considerably. |
| Why temperature scaling? | The positive temperature scales the logarithm of the mean per-view probabilities before the final softmax, preserving label rank. |
| What is ECE? | Weighted average confidence-to-accuracy gap across bins. It is sample, cohort and bin dependent. |
| U-Net versus Attention U-Net? | Both use multi-scale skip connections. Attention gates learn to modulate skip features. |
| Dice versus IoU? | They are overlap metrics. For binary masks Dice is twice the intersection over summed areas, while IoU uses the union. |
| MAE and RMSE? | MAE averages absolute residuals. RMSE gives larger residuals more influence. Both have the endpoint unit. |
| Where does uncertainty enter? | Geometry and review gate availability. Predictor disagreement governs selection and a validation-derived interval expresses estimated error. |
| What is Grad-CAM? | A weighted convolutional feature map derived from class-specific gradients. Its spatial attribution needs careful interpretation. |
| How is report text handled? | A local parser extracts supported measurements, converts units and records evidence states. Text extraction alone adds no image evidence. |
| What does Gemini receive? | If enabled and explicitly accepted, only a small structured finding summary. The optional explanation cannot change verification states. |
| What is the API design? | An authenticated loopback FastAPI service queues jobs and exposes stage, result, export and deletion. The original RAVEN dashboard is the primary same-origin client. Streamlit is optional. |
| What did CUDA improve? | The measured GPU path accelerates classification. CPU segmentation dominates end-to-end time. |
| What about privacy? | Use authorized de-identified inputs. The local service is transient by default. Medical pixels may retain identifiers even after metadata removal. |
| What do the automated tests establish? | Expected behavior under chosen software fixtures, including rejection, abstention and exports. They provide no estimate of clinical accuracy. |
| Why is clinical validation incomplete? | The project lacks an independent six-class patient cohort and adjudicated paired scan/report discrepancies. |
| Is the contribution novel? | The concrete contribution is the combined empirical audit and evidence separation in this implementation. Priority for a new model or algorithm has not been established. |
| Can the Phase 4 OOD gate be applied directly to Phase 3? | It was evaluated with a different model and paired scores. Transferring it requires calibration and joint validation. |
| Is the external result statistically significant? | No paired patient-level inference is claimed. The external evaluated manifest lacks patient IDs. |
| What happened to FL and AC? | FL external error remained substantial after selective gating and AC errors remained high. These experiments stay outside strict verification. |
