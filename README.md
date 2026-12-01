# HMM–MENS covariance estimation research

Research snapshot exploring HMM-based grouping and MENS covariance estimation, with simulations, chronological evaluation and model-selection experiments. Claims are conditional on the recorded protocols. The latest update reports that the 2026 holdout gates chose EWMA throughout; that gain is not evidence of incremental HMM improvement.

## Start here

- [Combined report](hmm_mens_project/HMM_MENS_Complete_Report.pdf)
- [Word report](hmm_mens_project/HMM_MENS_Complete_Report.docx)
- [Original release instructions](hmm_mens_project/README.md)
- [Latest improvement stage](hmm_mens_project/improvements/UPDATE.md)
- [Colab notebook](hmm_mens_project/Reproduce_Colab.ipynb)

## Run the existing checks

Use a separate Python environment for this project. The original package specifies its environment and dependencies; dependency installation and full numerical reproduction were not rerun during this packaging pass.

```bash
cd hmm_mens_project
python -m pip install -r requirements.txt
python verify_manifest.py
python verify_project.py
```

For full experiments, follow the linked original instructions. Some scripts overwrite existing result files, so run them in a working copy.

## Repository layout

The original project is kept intact under `hmm_mens_project/` to preserve relative paths, historical evidence and recorded checksums. Its folder names and original report wording are historical labels, not a new certification of completion.

## Packaging checks — 2026-12-01

Original archive: `HMM_MENS_Complete_Project.zip`. All original files are preserved byte-for-byte. Python source files were parsed for syntax without executing the experiments. See `PACKAGING_CHECKS.json` for counts and `PACKAGE_SHA256.json` for the new file inventory.

All 67 files listed in the original SHA256SUMS.json match their recorded digests. Earlier evidence archives are retained as archives, not presented as newly rerun experiments.

These are file-integrity and syntax checks, not an independent validation of mathematical proofs, numerical accuracy or all reported findings.

## Contribution and provenance

This is an AI-assisted research working snapshot. AI assistance was used in developing code and written materials. Individual mathematical, implementation and verification contributions have not been independently audited for this repository; no claim of sole personal implementation or proof verification is made here. Original method and data attributions remain in the project documents.

## Third-party material

Bundled source data and reference archives retain their existing attributions. This packaging step grants no new license to third-party material. The complete bundle is prepared for private archival upload first; check redistribution terms before publishing bundled third-party files publicly.
