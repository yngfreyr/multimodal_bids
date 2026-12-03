# Multimodal neuroimaging data conversion to BIDS

[![Launch Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/yngfreyr/multimodal_bids/main?labpath=multimodal_bids.ipynb)

A reproducible example workflow for organizing magnetoencephalography (MEG), magnetic resonance imaging (MRI) and positron emission tomography (PET) data according to the Brain Imaging Data Structure (BIDS). The notebook illustrates the source and converted directory structures, using established conversion tools and the BIDS Validator.

## Quick start

Launch Binder, open `multimodal_bids.ipynb` and run the five cells in order. Public sample data are downloaded automatically (~134 MB compressed).

| Modality | Input | Converter |
|---|---|---|
| MEG | FIF | [MNE-BIDS](https://mne.tools/mne-bids/stable/) |
| MRI | T1w DICOM series | [dcm2niix](https://github.com/rordenlab/dcm2niix) |
| PET | DICOM series and metadata JSON | [PET2BIDS](https://github.com/openneuropet/PET2BIDS) |

## Use your own data

Run locally (not on public Binder). Clone the repository, then create and activate the environment:

```bash
conda env create -f binder/environment.yml
conda activate multimodal-bids
jupyter lab
```

In the notebook setup cell, set `mode` to `local`, enter `data_root` and a new or empty `bids_root`, and confirm that the data are authorized and de-identified. The default input layout is:

```text
raw_data/sub-01/
├── MEG/recording.fif
├── MRI/            # one T1w DICOM series
└── PET/
    ├── DICOM/      # one PET DICOM series
    └── dose.json   # verified acquisition/tracer metadata
```

Each `sub-*` directory is discovered automatically. For other layouts, copy [config.example.json](config.example.json) to `config.local.json` and specify acquisition paths per subject. Run without Jupyter using `python pipeline.py --config config.local.json`. See [usage and scope](USAGE.md).

## Reproducibility and attribution

Each run records input SHA-256 checksums, software versions, conversion logs and validation output outside the BIDS dataset. Core converter versions are pinned; this is not a full platform-specific environment lock. The sample combines unrelated MEG, MRI and phantom PET acquisitions under one fictional identifier, not a matched participant. MRI is not defaced. Review source data-use terms before redistribution. See [references and data attribution](REFERENCES.md).

**Status:** Earlier Binder setup, download, selection and MEG conversion succeeded. The revised pipeline, PET conversion and final validation still require end-to-end testing.
