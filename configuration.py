"""Configuration and input discovery (standard library only)."""
from pathlib import Path
import json, re


def load_config(path):
    path = Path(path).expanduser().resolve()
    config = json.loads(path.read_text(encoding='utf-8'))
    for key in ('data_root', 'bids_root'):
        if config.get(key):
            config[key] = str((path.parent / config[key]).expanduser().resolve())
    return config


def discover(root, subjects=None, task='rest', line_freq=None):
    """One FIF, one T1w DICOM series and one PET DICOM series per subject."""
    root = Path(root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError('data_root must be a directory')
    if not isinstance(task, str) or not re.fullmatch(r'[A-Za-z0-9]+', task):
        raise ValueError('task must be an alphanumeric BIDS label')
    if line_freq is not None and line_freq not in (50, 60):
        raise ValueError('line_freq must be 50, 60 or null (read from FIF)')
    if subjects is None:
        subjects = {p.name[4:]: {} for p in sorted(root.glob('sub-*')) if p.is_dir()}
    if not isinstance(subjects, dict) or not subjects:
        raise ValueError('No subjects found; use sub-<label> directories or an explicit subjects mapping')
    records = []
    for label, paths in sorted(subjects.items()):
        if not re.fullmatch(r'[A-Za-z0-9]+', label):
            raise ValueError(f'Invalid subject label {label!r}; omit sub- prefix')
        if not isinstance(paths, dict) or set(paths) - {'meg','mri','pet','pet_metadata','task','line_freq'}:
            raise ValueError(f'Invalid path mapping for sub-{label}')
        base = root / f'sub-{label}'
        def locate(key, default, kind):
            p = (root / paths[key] if key in paths else default).expanduser().resolve(strict=True)
            if not (p.is_file() if kind == 'file' else p.is_dir()):
                raise ValueError(f'sub-{label}: {key} must be a {kind}: {p}')
            return p
        if 'meg' in paths:
            meg = locate('meg', base/'MEG', 'file')
        else:
            matches = sorted((base/'MEG').glob('*.fif'))
            if len(matches) != 1:
                raise ValueError(f'sub-{label}: specify one MEG FIF explicitly; found {len(matches)}')
            meg = matches[0].resolve(strict=True)
        if meg.suffix.lower() != '.fif':
            raise ValueError('Only MEG FIF is supported')
        rec = dict(subject=label, meg=meg,
                   mri=locate('mri',base/'MRI','dir'),
                   pet=locate('pet',base/'PET'/'DICOM','dir'),
                   pet_metadata=locate('pet_metadata',base/'PET'/'dose.json','file'),
                   task=paths.get('task',task), line_freq=paths.get('line_freq',line_freq))
        if not isinstance(rec['task'],str) or not re.fullmatch(r'[A-Za-z0-9]+',rec['task']):
            raise ValueError(f'sub-{label}: invalid task')
        if rec['line_freq'] is not None and rec['line_freq'] not in (50,60):
            raise ValueError(f'sub-{label}: invalid line_freq')
        records.append(rec)
    # Reject duplicate acquisitions assigned to different people.
    for key in ('meg','mri','pet'):
        if len({r[key] for r in records}) != len(records):
            raise ValueError(f'Duplicate {key} acquisition paths across subjects')
    return records


def safe_output(path, inputs):
    """Never overwrite existing data or write into/above source locations."""
    out = Path(path).expanduser().resolve()
    for p in inputs:
        p = Path(p).resolve()
        if out == p or out.is_relative_to(p) or p.is_relative_to(out):
            raise ValueError(f'Output overlaps source: {out} / {p}')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise FileExistsError(f'Choose a new or empty BIDS output folder: {out}')
    return out
