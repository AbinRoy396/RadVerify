# Publication preparation

## Literature comparison

| Source | Established result | RadVerify comparison |
|---|---|---|
| Burgos-Artizzu et al. | Automatic standard-plane recognition | RadVerify uses a different six-class taxonomy with finer brain labels and a cardiac view. |
| Tan and Le, Liu et al. | EfficientNetV2 and ConvNeXt backbone families | Established backbones form development candidates. |
| Guo et al. | Post-hoc temperature scaling | Calibration is assessed using the frozen classification pipeline. |
| Hendrycks and Gimpel | Score-based detection baseline | Adjacent fetal anatomy provides a more difficult near-shift scenario than far image proxies. |
| Ronneberger et al., Oktay et al. | Encoder–decoder segmentation and attention gates | Two predictors are compared by physical HC disagreement. |
| van den Heuvel et al. | Source dataset and automated fetal HC estimation | RadVerify reports selective HC error and interval coverage on a historical split. |
| Selvaraju et al. | Gradient-based localization | Heatmaps are exposed as model evidence only. |
| CLAIM and TRIPOD+AI | Structured reporting of medical imaging AI and prediction studies | The manuscript separates data provenance, software behavior and independent clinical validation. |

## Candidate journals

Journal of Imaging covers imaging research, uses editorial screening and peer review, and lists Scopus, Web of Science ESCI, PubMed and PMC. Its general research article route takes rolling submissions, with author formatting instructions and a cover letter. The publisher lists a CHF 1,800 APC upon acceptance before applicable taxes. https://www.mdpi.com/journal/jimaging · https://www.mdpi.com/journal/jimaging/instructions · https://www.mdpi.com/journal/jimaging/apc

BMC Medical Imaging covers medical imaging methods. Its research article format requires structured reporting and declaration sections. Its author instructions contain the review, fee and indexing information. General submissions are rolling. An independent evaluation would strengthen fit for a clinical evidence framing. https://bmcmedimaging.biomedcentral.com/submission-guidelines · https://bmcmedimaging.biomedcentral.com/about

## Draft cover letter

Dear [Editor],

Please consider “[Manuscript title]” for [Journal]. We describe a local research workflow for fetal ultrasound classification, selective head circumference measurement and conservative report evidence checks. The manuscript reports a limited external anatomy evaluation and near-OOD generalization failures, distinguishes software enforcement from clinical discrepancy detection, and documents historical provenance limitations. The authors will confirm exclusive submission, declarations and data availability before submission.

[Corresponding author, affiliation and contact]

## Highlights

- Selected EfficientNetV2-S achieved 91.29% historical six-class accuracy.
- Near-OOD rejection improved with a hierarchy while external classification accuracy declined.
- An HC disagreement gate quantified selective error and coverage.
- Experimental measurements were withheld from strict report verification.

## Declarations for author completion

- Author contributions — [CRediT roles and initials for each author].
- Competing interests — [Each author to declare].
- Funding — [Funding sources or verified no funding statement].
- Data availability — Public upstream dataset records are indexed in REPRODUCIBILITY.md. Restricted derived artifacts require original custodian permissions.
- Code availability — Local branch radverify-2.0. A public access URL awaits author approval.
- Ethics and consent — [Confirm documented upstream provisions and any required local determination].
- Generative AI disclosure — [Confirm tool, dates, purpose and author review using the target venue wording].

## Submission checklist

- [ ] Confirm authors, declarations, rights and institutional determination.
- [ ] Select venue and check original manuscript formatting, figures, review requirements and current fee.
- [ ] Verify dataset citations, deployment provenance and supplement against archived sources.
- [ ] Review clinical language and retain the missing adjudicated-cohort limitation.
- [ ] Obtain explicit authorization for any external submission or payment.
