# Multimodal MEG, MRI and PET → BIDS

A single Jupyter notebook using established open-source converters: MNE-BIDS, dcm2niix and PET2BIDS. Includes official BIDS Validator CLI and ZIP export, plus actual before/after directory trees for each modality and the complete dataset.

## Launch on Binder

1. Create a public GitHub repository (suggested name `multimodal-bids-binder`).
2. Upload the **contents** of this folder, including `binder/environment.yml` at that exact path. Commit to `main`.
3. Go to [mybinder.org](https://mybinder.org/), paste the repository URL, select `main`, enter `multimodal_bids.ipynb` in the path field, and launch.

Reusable URL template (replace `YOUR-USERNAME` with your GitHub username):

```text
https://mybinder.org/v2/gh/YOUR-USERNAME/multimodal-bids-binder/main?labpath=multimodal_bids.ipynb
```

Open the notebook and run cells in order in a fresh repository. If switching from the previous three-subject version, move the previous `bids_dataset/` directory elsewhere first. If MRI series identification is ambiguous, review the table and set `T1_INDEX`. Export the converted dataset before ending the Binder session. Binder instances are ephemeral. No private clinical data should be uploaded to a public Binder instance.

## Run locally

```bash
conda env create -f binder/environment.yml
conda activate multimodal-bids
jupyter lab multimodal_bids.ipynb
```

## Sources and scope

Public teaching archives from [University of Oldenburg](https://ancplaboldenburg.github.io/bids_manager_documentation/start/sample-data/), including [OpenNeuro PET phantom data](https://doi.org/10.70883/RGN3768). About 134 MB compressed. The two archives are downloaded at runtime and retained in `work/downloads/` (including original licence and attribution documents). Only the single 30-second MEG FIF, one complete T1w series and one PET DICOM series plus its dose JSON are extracted to `work/source/selected_raw/`. Other acquisitions are not extracted. MRI selection scans headers directly within the ZIP. Directory trees abbreviate long DICOM file lists; no actual slices are removed. Optional visualization reads one slice per image. Real MEG and MRI recordings and a PET phantom are intentionally grouped under one fictional composite teaching identifier (`sub-01`), containing `meg/`, `anat/` and `pet/`. This is a format demonstration only, not a real matched multimodal participant. The participant table and dataset README explicitly document the composite nature of the data. A successful validator run does not establish that the modalities belong to the same individual. Only resting-state MEG, T1w MRI and PET imaging are converted; blood curves, ECAT, fMRI, DWI and other acquisitions are omitted. MRI is not defaced. Do not treat this as a paired dataset or a clinical production pipeline.

## Verification status

Notebook schema and Python syntax checked. Actual source downloads, environment solve, conversion and BIDS validation have **not** been run in the authoring environment. The source download URLs were obtained from the official sample page but archive bytes were not accessible during authoring. The notebook stops on ambiguous inputs and reports validator failures. Dependencies have compatible-range specifications, not a fully locked or tested environment. Validate before relying on any outputs.

## References and attribution

See [REFERENCES.md](REFERENCES.md) for scholarly citations, documentation, and source-data attribution. The notebook also includes these references and copies them into the exported BIDS README. The PET dataset DOI landing page and original archive licence files were not independently accessible during authoring; verify full upstream attribution and redistribution terms before sharing converted images.
