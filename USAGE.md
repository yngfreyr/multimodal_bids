# Usage and scope

## Sample mode

Run the five notebook cells or execute `python pipeline.py` from the repository directory. The default output is `bids_dataset/`. The public samples contain a short FIF recording, one anatomical DICOM series and a PET phantom DICOM series plus supplementary metadata. Their common label is a teaching convention, not a claim of common identity or spatial registration.

## Local mode

Use the notebook configuration cell or copy `config.example.json` to `config.local.json`. Set the input and output paths, and set `confirm_deidentified` to true only after checking authorization and de-identification. Relative paths in JSON configuration files resolve relative to the configuration file for `data_root` and `bids_root`, and relative to `data_root` for subject acquisition paths. Absolute paths are also supported.

The `subjects` field is optional. Omit it (or use `null`) to discover `sub-*` directories using the layout below.

```text
raw_data/sub-01/
├── MEG/recording.fif
├── MRI/            # one T1w DICOM series
└── PET/
    ├── DICOM/      # one PET DICOM series
    └── dose.json   # verified supplementary metadata
```

Install locally with `conda env create -f binder/environment.yml`, then `conda activate multimodal-bids` and `jupyter lab`. For command-line use, run `python pipeline.py --config config.local.json`. To override the paths, supply a mapping keyed by BIDS subject label, for example:

```json
{
  "01": {
    "meg": "participant_a/meg/rest.fif",
    "mri": "participant_a/mri/t1_series",
    "pet": "participant_a/pet/series",
    "pet_metadata": "participant_a/pet/dose.json",
    "task": "rest",
    "line_freq": 50
  }
}
```

Only group acquisitions under one subject if they actually belong to that participant. `line_freq` is used when the FIF header does not specify it; enter the correct site value. `meg_daysback` can specify an MNE-BIDS date shift; omit it if the input has already been appropriately de-identified. Date shifts are not automatically coordinated across modalities. The PET metadata JSON may be a flat object or a `nifti_json` object containing verified PET-BIDS fields; do not reuse the phantom metadata for human acquisitions. Consult PET-BIDS for required tracer, timing, reconstruction and injection metadata. No missing acquisition values should be fabricated.

## Scope and safeguards

- One unsplit MEG FIF, one 3D T1w MRI DICOM series and one PET DICOM series per subject; select the appropriate acquisition before running. No automatic multi-session, multiple-run, fMRI, DWI, ECAT, blood data or other vendor-format conversion.
- DICOM series membership and modality are checked; a series check does not prove that the scan is T1w or that the series is complete. Confirm those before conversion.
- Source directories are not modified in local mode. Choose a new or empty output directory outside the source tree. On failure, partial output is retained for inspection; use a different output directory to rerun.
- Conversion is not defacing, comprehensive anonymization, spatial registration or scientific quality control. The local mode assumes authorized, de-identified inputs, including headers and metadata; logs and run manifests may contain sensitive filenames and metadata. Keep them private.
- The notebook shows the validation status and counts of reported issue entries, with a link to the full JSON output and diagnostics in the saved log. Review warnings even if validation passes. If the report cannot be parsed, validation is not verified and export is disabled. Local outputs outside the Jupyter server root may need to be opened directly from disk. Validation is not a guarantee of correct metadata or scientific validity. Local automatic ZIP export is disabled. Sample ZIP export occurs only after a successful validator exit.

## Reproducibility

The environment pins the core Python converters to versions observed in the earlier Binder run and pins the BIDS Validator. Other dependencies and system tools are resolved by Conda. Each run records the actual resolved versions, code hashes, input-file hashes, sample archive hashes (in sample mode) and conversion diagnostics in a separate `<output>-run-*` folder. This is provenance recording rather than a byte-identical environment lock or a guarantee that remote samples never change.

For deterministic reruns, preserve the input files, configuration, commit hash and run manifest. Keep private data, local configuration and logs out of public GitHub repositories.

Configuration tests: `python -m unittest discover -s tests -v`.
