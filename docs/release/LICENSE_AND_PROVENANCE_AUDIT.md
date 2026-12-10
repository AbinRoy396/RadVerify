# License and provenance audit

The source license is MIT. The tag is intended to be source-only. Every checkpoint in config/model_manifest.json remains authorization-required for redistribution. The manifest covers the legacy EfficientNet-B0, the Phase 2 encoder paired with the Phase 4 gate, Phase 3 EfficientNetV2-S, and the two experimental HC estimators. The Phase 3 training lineage includes Fetal Planes DB and FOCUS. The legacy checkpoint's training membership remains unknown. Upstream initialization and rights for any derivative checkpoint must be established separately. No raw data or pretrained checkpoint is included in the release candidate.

| Dataset or asset | Provenance and release disposition |
|---|---|
| Fetal Planes DB 1.0 | Burgos-Artizzu et al., CC BY 4.0. Credit the authors and DOI, retain the license, and indicate changes to any redistributed dataset material. [Record](https://zenodo.org/records/3904280) |
| Five-country African fetal planes v1.0 | Sendra-Balcells et al. Acquire from the original Zenodo record and retain its terms and citation. [Record](https://zenodo.org/records/7540448) |
| FOCUS 1.0 | Wu et al., CC BY 4.0. Data use under attribution conditions. The RadVerify model is a separate artifact. [Record](https://zenodo.org/records/14597550) |
| HC18 | Van den Heuvel et al. Cite the source paper and check the separate challenge download terms before repackaging any frames or annotations. Dataset redistribution is excluded. [Paper](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0200412) |
| UCL landmark annotation, other evaluated collections | Only acquire each version from its original repository or custodian. Release candidate excludes these files pending a complete rights and attribution review. [UCL record](https://doi.org/10.5522/04/30819911) |
| Manrope and Lexend | SIL OFL 1.1. Source copies and each font license ship together without modification. [Notices](../../frontend/fonts/README.md) |
| Dashboard and symbol fallbacks | Existing repository RAVEN design and local Unicode fallback. No remote font or icon package is required at runtime. |

Existing public main already references legacy model artifacts in LFS and includes historical generated files. The candidate release tree must exclude those artifacts, regardless of the status of prior public pointers. A new source-only tag would not revoke pre-existing access on older refs.
