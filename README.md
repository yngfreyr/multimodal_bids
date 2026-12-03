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

Run locally with authorized, de-identified data. Set `mode="local"` and specify input and output paths in the notebook. See [USAGE.md](USAGE.md).

## Reproducibility

Core software versions are pinned. Provenance is recorded automatically and a BIDS validation summary and full report link are displayed in the notebook. The sample is a composite demonstration subject. See [REFERENCES.md](REFERENCES.md).

**Status:** End-to-end conversion and validation pending verification.
