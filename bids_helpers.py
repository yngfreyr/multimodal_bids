"""Sample acquisition, conversion utilities and teaching-data attribution."""
from pathlib import Path, PurePosixPath
from collections import defaultdict
import json, shutil, subprocess, zipfile
import requests
import pandas as pd
import mne
import nibabel as nib
import pydicom
from mne_bids import BIDSPath, write_raw_bids, read_raw_bids

from contextlib import contextmanager, redirect_stdout, redirect_stderr
import logging, warnings, traceback
from pypet2bids.dcm2niix4pet import Dcm2niix4PET

ROOT = Path.cwd().resolve()
WORK = ROOT / "work"
SOURCES = WORK / "source"
DOWNLOADS = WORK / "downloads"
STAGING = WORK / "staging"
BIDS = ROOT / "bids_dataset"
LOGS = WORK / "logs"

@contextmanager
def diagnostics(name):
    """Keep detailed logs out of the notebook; never swallow exceptions."""
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / f"{name}.log"
    try:
        with path.open("w", encoding="utf-8") as handle:
            logger = logging.getLogger("pypet2bids")
            handler = logging.StreamHandler(handle)
            old_handlers, old_propagate = logger.handlers[:], logger.propagate
            logger.handlers = [handler]
            logger.propagate = False
            try:
                with redirect_stdout(handle), redirect_stderr(handle), warnings.catch_warnings(record=True) as caught:
                    try:
                        yield
                    except Exception:
                        traceback.print_exc(file=handle)
                        raise
                    finally:
                        for warning in caught:
                            handle.write(warnings.formatwarning(warning.message, warning.category, warning.filename, warning.lineno))
            finally:
                logger.handlers = old_handlers
                logger.propagate = old_propagate
                handler.close()
    except Exception:
        print(f"{name} failed. Details: {path}")
        raise


def run(cmd):
    """Run an external converter, showing output and failing on nonzero exit."""
    print("Command:", subprocess.list2cmdline([str(x) for x in cmd]))
    result = subprocess.run([str(x) for x in cmd], text=True, capture_output=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    result.check_returncode()
    return result


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def fresh_stage(name):
    # Only remove a named temporary conversion directory, not source or BIDS data.
    p = STAGING / name
    if p.exists():
        shutil.rmtree(p)
    p.mkdir()
    return p

def print_tree(root, max_files=2):
    """Print real paths, showing only the first few files in each directory."""
    root = Path(root)
    files = [p for p in root.rglob("*") if p.is_file()]
    print(f"{root.name}/  [{len(files)} files; {sum(p.stat().st_size for p in files)/1e6:.2f} MB]")
    def walk(folder, prefix=""):
        dirs = sorted(p for p in folder.iterdir() if p.is_dir())
        fs = sorted(p for p in folder.iterdir() if p.is_file())
        shown = fs if max_files is None else fs[:max_files]
        entries = dirs + shown
        if len(fs) > len(shown):
            entries.append(None)
        for i, p in enumerate(entries):
            last = i == len(entries)-1
            branch = "└── " if last else "├── "
            if p is None:
                print(prefix + branch + f"… {len(fs)-len(shown)} more files (display only)")
            elif p.is_dir():
                print(prefix + branch + p.name + "/")
                walk(p, prefix + ("    " if last else "│   "))
            else:
                print(prefix + branch + f"{p.name}  ({p.stat().st_size/1e6:.3f} MB)")
    walk(root)

URLS = {
    "multimodal": "https://cloud.uol.de/s/e9oZzrJbfBtiaTQ/download",
    "pet": "https://cloud.uol.de/s/Sfmdo6m2GCrKyfi/download",
}

def fetch_sample(key):
    archive = DOWNLOADS / f"{key}.zip"
    if not archive.exists():
        part = archive.with_suffix(".part")
        print("Downloading", key, "to", archive)
        try:
            with requests.get(URLS[key], stream=True, timeout=(20, 120)) as response:
                response.raise_for_status()
                with part.open("wb") as handle:
                    for block in response.iter_content(chunk_size=1024*1024):
                        if block:
                            handle.write(block)
            if not zipfile.is_zipfile(part):
                raise ValueError("Download is not a ZIP archive")
            part.replace(archive)
        finally:
            part.unlink(missing_ok=True)
    if not zipfile.is_zipfile(archive):
        raise ValueError(f"Replace invalid archive: {archive}")
    print(key, f"{archive.stat().st_size/1e6:.1f} MB downloaded")
    return archive


def members(z, folder):
    return [i for i in z.infolist() if not i.is_dir()
            and folder.lower() in [x.lower() for x in PurePosixPath(i.filename).parts[:-1]]
            and not any(x.startswith(".") or x == "__MACOSX" for x in PurePosixPath(i.filename).parts)]

def dicom_inventory_zip(z, candidates, modality):
    groups, headers = defaultdict(list), {}
    for item in candidates:
        try:
            with z.open(item) as f:
                d = pydicom.dcmread(f, stop_before_pixels=True, force=True,
                    specific_tags=["Modality", "SeriesInstanceUID", "SeriesDescription",
                                   "ProtocolName", "SeriesNumber", "ImageType"])
        except Exception:
            continue
        uid = str(d.get("SeriesInstanceUID", ""))
        if str(d.get("Modality", "")) != modality or not uid:
            continue
        groups[uid].append(item)
        headers[uid] = d
    rows = []
    for uid, files in groups.items():
        d = headers[uid]
        rows.append(dict(uid=uid, series=str(d.get("SeriesNumber", "")),
                         description=str(d.get("SeriesDescription", "")),
                         protocol=str(d.get("ProtocolName", "")),
                         image_type=str(d.get("ImageType", "")), n_files=len(files)))
    if not rows:
        raise ValueError(f"No {modality} DICOM series found")
    return pd.DataFrame(rows), groups

def extract_selected(z, items, destination, anchor=None):
    destination.mkdir(parents=True, exist_ok=True)
    output = []
    for item in items:
        parts = PurePosixPath(item.filename).parts
        if anchor:
            k = [p.lower() for p in parts[:-1]].index(anchor.lower())
            parts = parts[k+1:]
        else:
            parts = parts[-1:]
        if not parts or any(p in ("..", "/", "") for p in parts):
            raise ValueError(f"Unsafe path: {item.filename}")
        target = destination.joinpath(*parts)
        if not target.resolve().is_relative_to(destination.resolve()):
            raise ValueError(f"Unsafe path: {item.filename}")
        if target in output:
            raise ValueError(f"Duplicate selected source path: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(item) as src, target.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1024*1024)
        output.append(target)
    return output

def prepare_sample(t1_index=None):
    print("Preparing public samples (downloads are cached within this session)…")
    with diagnostics("prepare"):
        multi_zip = fetch_sample("multimodal")
        pet_zip = fetch_sample("pet")

        with zipfile.ZipFile(multi_zip) as z:
            mri_table, mri_groups = dicom_inventory_zip(z, members(z, "mri"), "MR")
        print(mri_table.drop(columns="uid").to_string(index=True))

        T1_INDEX = t1_index
        text = (mri_table.description + " " + mri_table.protocol).str.lower()
        plausible = text.str.contains(r"mprage|mp[-_ ]?rage|t1w|t1[-_ ]?weighted|t1[-_ ]?mpr|t1.*sag", regex=True)
        plausible &= ~text.str.contains(r"locali[sz]er|scout|survey|phoenix|report|prescan|calib|derived|moco", regex=True)
        indices = mri_table.index[plausible].tolist()
        if T1_INDEX is None:
            if len(indices) != 1:
                raise ValueError(f"T1 candidates: {indices}. Inspect work/logs/prepare.log and pass t1_index=... to prepare_sample().")
            T1_INDEX = indices[0]
        if T1_INDEX not in indices:
            raise ValueError("Select a T1-weighted anatomical candidate, not another sequence.")
        selected = mri_table.loc[T1_INDEX]
        print(selected.drop(labels="uid"))


        # Refresh only this tutorial's selected-input directory.
        selected_root = SOURCES / "selected_raw"
        if selected_root.exists():
            shutil.rmtree(selected_root)
        selected_root.mkdir()
        with zipfile.ZipFile(multi_zip) as z:
            meg_items = [i for i in members(z, "meg") if i.filename.lower().endswith(".fif")]
            if len(meg_items) != 1:
                raise ValueError(f"Expected one MEG FIF, found {[i.filename for i in meg_items]}")
            meg_file, = extract_selected(z, meg_items, selected_root / "MEG", "meg")
            mri_files = extract_selected(z, mri_groups[selected.uid], selected_root / "MRI", "mri")
        with zipfile.ZipFile(pet_zip) as z:
            pet_items = [i for i in members(z, "pet") if "extra_ecat" not in i.filename.lower().split("/")]
            pet_table, pet_groups = dicom_inventory_zip(z, pet_items, "PT")
            if len(pet_table) != 1:
                print(pet_table.to_string(index=False))
                raise ValueError("Expected exactly one PET DICOM series")
            print(pet_table.drop(columns="uid").to_string(index=False))
            pet_files = extract_selected(z, pet_groups[pet_table.iloc[0].uid], selected_root / "PET" / "DICOM", "pet")
            dose_items = [i for i in z.infolist() if PurePosixPath(i.filename).name == "dose.json"
                          and "extra_ecat" not in i.filename.lower().split("/")]
            if len(dose_items) != 1:
                raise ValueError("Expected one matching PET dose.json")
            dose_file, = extract_selected(z, dose_items, selected_root / "PET")
        print("Selected:", len(meg_items), "MEG FIF;", len(mri_files), "MRI DICOM files;",
              len(pet_files), "PET DICOM files; one dose JSON")

        return selected_root


def nifti_json_pair(folder):
    images = sorted(p for p in folder.rglob("*") if p.is_file() and
                    (p.name.endswith(".nii.gz") or p.name.endswith(".nii")))
    if len(images) != 1:
        raise ValueError(f"Expected a single NIfTI output. Inspect outputs: {images}")
    image = images[0]
    stem = image.name.removesuffix(".gz").removesuffix(".nii")
    sidecar = image.with_name(stem + ".json")
    if not sidecar.is_file():
        raise FileNotFoundError(sidecar)
    return image, sidecar

def copy_bids_pair(image, sidecar, destination, stem):
    destination.mkdir(parents=True, exist_ok=True)
    out_image = destination / (stem + (".nii.gz" if image.name.endswith(".nii.gz") else ".nii"))
    out_json = destination / (stem + ".json")
    # Remove stale output of the alternate compression format on reruns.
    for suffix in (".nii", ".nii.gz"):
        candidate = destination / (stem + suffix)
        if candidate != out_image:
            candidate.unlink(missing_ok=True)
    shutil.copyfile(image, out_image)
    shutil.copyfile(sidecar, out_json)
    return out_image, out_json



def finalize_dataset(mri_bids_image, pet_bids_image):
    with diagnostics("metadata"):
        write_json(BIDS / "dataset_description.json", {
            "Name": "MEG MRI PET BIDS conversion — composite teaching subject",
            "BIDSVersion": "1.11.0",
            "DatasetType": "raw",
            "Acknowledgements": "University of Oldenburg BIDS Manager teaching samples; OpenNeuro PET brain phantoms (DOI:10.70883/RGN3768). See source archives for attribution and licence terms.",
            "HowToAcknowledge": "Credit the University of Oldenburg BIDS Manager teaching archives and original data contributors; cite OpenNeuro PET brain phantoms (10.70883/RGN3768) and the conversion tools. Check original archive attribution and terms before redistribution. See README.",
            "ReferencesAndLinks": [
                "https://ancplaboldenburg.github.io/bids_manager_documentation/start/sample-data/",
                "https://doi.org/10.70883/RGN3768",
                "https://doi.org/10.1038/sdata.2016.44",
                "https://doi.org/10.1038/sdata.2018.110",
                "https://doi.org/10.1038/s41597-022-01164-1",
                "https://doi.org/10.1177/0271678X20905433",
                "https://doi.org/10.3389/fnins.2013.00267",
                "https://doi.org/10.21105/joss.01896",
                "https://doi.org/10.1016/j.jneumeth.2016.03.001",
                "https://doi.org/10.21105/joss.06067",
                "https://doi.org/10.5281/zenodo.3688707"
            ]
        })
        participants = pd.DataFrame({"participant_id": ["sub-01"],
                                     "sample_type": ["composite_teaching"],
                                     "meg_source_type": ["human"],
                                     "mri_source_type": ["human"],
                                     "pet_source_type": ["phantom"]})
        participants.to_csv(BIDS / "participants.tsv", sep="\t", index=False)
        write_json(BIDS / "participants.json", {
            "sample_type": {"Description": "Fictional teaching identifier; modalities are unrelated acquisitions.",
                            "Levels": {"composite_teaching": "Unrelated human MEG, human MRI and PET phantom."}},
            "meg_source_type": {"Description": "Type of MEG source acquisition."},
            "mri_source_type": {"Description": "Type of MRI source acquisition."},
            "pet_source_type": {"Description": "Type of PET source acquisition."}
        })
        # Preserve MNE-BIDS scan filenames and any other scan metadata, but do not imply
        # a common acquisition timeline. Record unknown times rather than inventing dates.
        subject_root = BIDS / "sub-01"
        scans_path = subject_root / "sub-01_scans.tsv"
        scans = pd.read_csv(scans_path, sep="\t", dtype=str, keep_default_na=False) if scans_path.exists() else pd.DataFrame(columns=["filename", "acq_time"])
        scans = scans[scans["filename"].map(lambda name: (subject_root / name).is_file())].copy()
        scans["acq_time"] = "n/a"
        for path in (mri_bids_image, pet_bids_image):
            filename = path.relative_to(subject_root).as_posix()
            if filename not in scans["filename"].values:
                scans = pd.concat([scans, pd.DataFrame([{"filename": filename, "acq_time": "n/a"}])], ignore_index=True)
        scans.fillna("n/a").to_csv(scans_path, sep="\t", index=False)
        (BIDS / "README").write_text(
            "FORMAT DEMONSTRATION ONLY — sub-01 is a fictional composite teaching identifier.\n"
            "The human MEG, human MRI and PET phantom are unrelated source acquisitions.\n"
            "Do not infer a shared participant, acquisition timeline, or spatial registration.\n"
            "Do not use for multimodal scientific or clinical analysis.\n"
            "Sources: University of Oldenburg BIDS Manager teaching archives and OpenNeuro PET brain phantoms (10.70883/RGN3768).\n"
            "Original source licences and attribution are in the downloaded archives.\n"
            "MRI is not defaced. PET is a phantom. PET blood curves and ECAT are not included.\n"
            "MEG: MNE-BIDS; MRI: dcm2niix; PET: PET2BIDS.\n"
            "No processing beyond conversion and MEG metadata anonymization.\n", encoding="utf-8")
        (BIDS / "README").write_text((BIDS / "README").read_text(encoding="utf-8") + "\n" + (ROOT / "REFERENCES.md").read_text(encoding="utf-8"), encoding="utf-8")
        assert set(p.name for p in subject_root.iterdir() if p.is_dir()) == {"meg", "anat", "pet"}
        assert list(participants.participant_id) == ["sub-01"]
        print(participants.to_string(index=False))

