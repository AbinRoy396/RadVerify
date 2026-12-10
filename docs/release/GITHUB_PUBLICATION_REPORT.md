# GitHub publication report

This report records the earlier development-branch clearance. See the [main integration record](MAIN_INTEGRATION.md) for conflict resolutions and the final release path.

[GitHub repository](https://github.com/AbinRoy396/RadVerify) · [Source-only development branch](https://github.com/AbinRoy396/RadVerify/tree/radverify-2.0)

The candidate targets the authenticated owner's development branch. The staged tree was screened for secrets, unexpected binary files, models, clinical images and databases. The Git index provides the source allowlist. The final remote ref and commit are recorded in the local publication receipt.

GitHub main at 1c6f1e6f4c2aeb25778131f29fa088f73d811090 and the candidate baseline at 368ff4974ec741a3d6c5a7a2d536059c5e91b477 have unrelated histories. An isolated Git merge preview found 31 add/add conflicts spanning the frontend, API, verification pipeline, deployment and tests. The existing main tree also lists 101 legacy environment or model paths. Main integration requires reviewed reconciliation of both histories and an inspection of the resulting publication tree. The 2.0.1 tag and prerelease depend on verified main integration. The existing 2.0.0 tag is preserved locally.

Commands for publishing the verified development branch:

```powershell
git push -u origin radverify-2.0
git ls-remote --heads origin radverify-2.0
```

Commands for the prerelease, once main is integrated and verified. Create the tag only when both the local and remote checks show that the name is unused.

```powershell
git fetch origin main
git tag --list v2.0.1-research
git ls-remote --tags origin refs/tags/v2.0.1-research
git tag -a v2.0.1-research origin/main -m 'RadVerify 2.0.1 research prerelease'
git push origin refs/tags/v2.0.1-research
gh release create v2.0.1-research --repo AbinRoy396/RadVerify --verify-tag --prerelease --title 'RadVerify 2.0.1 — RAVEN AI Research Release' --notes-file docs/release/GITHUB_RELEASE_DESCRIPTION_v2.0.1-research.md
gh release view v2.0.1-research --repo AbinRoy396/RadVerify
```
