"""Run the same conversion workflow in Jupyter or from the command line."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys, platform, tempfile
from datetime import datetime, timezone
from importlib.metadata import distributions
from configuration import discover, safe_output, load_config

VALIDATOR = 'jsr:@bids/validator@2.2.5'
REPO = Path(__file__).resolve().parent


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def pet_metadata(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('PET metadata must be a JSON object')
    data = data.get('nifti_json', data)
    if not isinstance(data, dict):
        raise ValueError('PET nifti_json must be an object')
    return data


def validation_counts(stdout):
    """Count reported issue entries, never infer zero from an unreadable report."""
    try:
        data=json.loads(stdout)
        if not isinstance(data,dict): return None
        issues=data.get('issues')
        # Schema validator reports a flat issue list (possibly wrapped).
        if isinstance(issues,dict): issues=issues.get('issues')
        if not isinstance(issues,list): return None
        counts={'error':0,'warning':0,'ignore':0}
        for issue in issues:
            if not isinstance(issue,dict) or issue.get('severity') not in counts:
                return None
            counts[issue['severity']]+=1
        return counts
    except (ValueError,TypeError):
        return None


def dataset_summary(root):
    """Describe converted files; do not infer compliance from this inventory."""
    root = Path(root)
    subjects = set()
    modalities = set()
    for sub in root.glob('sub-*'):
        if not sub.is_dir():
            continue
        for folder, label, pattern in (
            ('meg', 'MEG', '*_meg.fif'),
            ('anat', 'MRI', '*_T1w.nii*'),
            ('pet', 'PET', '*_pet.nii*'),
        ):
            if any(p.is_file() and p.name.endswith(('.fif', '.nii', '.nii.gz'))
                   for p in (sub / folder).glob(pattern)):
                subjects.add(sub.name)
                modalities.add(label)
    try:
        version = json.loads((root / 'dataset_description.json').read_text(encoding='utf-8')).get('BIDSVersion')
        if not isinstance(version, str) or not version.strip():
            version = 'unknown'
    except (OSError, ValueError, AttributeError):
        version = 'unknown'
    return {'subjects': len(subjects),
            'modalities': [m for m in ('MEG', 'MRI', 'PET') if m in modalities],
            'bids_version_declared': version,
            'validator_version_pinned': VALIDATOR.rsplit('@', 1)[-1]}


class Pipeline:
    def __init__(self, config):
        import bids_helpers as h
        self.h = h
        # Reset helper state for repeated runs within one Python session.
        h.ROOT = REPO
        h.WORK = REPO / "work"
        h.SOURCES = h.WORK / "source"
        h.DOWNLOADS = h.WORK / "downloads"
        h.STAGING = h.WORK / "staging"
        h.LOGS = h.WORK / "logs"
        self.config = dict(config)
        self.mode = self.config.get('mode','sample')
        if self.mode not in ('sample','local'):
            raise ValueError('mode must be sample or local')
        if self.mode == 'local' and self.config.get('confirm_deidentified') is not True:
            raise ValueError('Use only locally authorized, appropriately de-identified data; set confirm_deidentified=true after review.')
        if self.mode == 'local' and not self.config.get('data_root'):
            raise ValueError('Set data_root for local mode')
        for cmd in ('dcm2niix','deno'):
            if not shutil.which(cmd):
                raise RuntimeError(f'Missing {cmd}; activate the repository environment')
        self.output = Path(self.config.get('bids_root') or ('bids_dataset' if self.mode=='sample' else 'bids_local')).expanduser().resolve()
        self.records = None
        self.logdir = None
        self.converted = False
        self.validator_status = None
        print(f'Ready | mode: {self.mode} | output: {self.output}')

    def prepare(self):
        h = self.h
        if self.records is not None:
            raise RuntimeError('Already prepared; create a new Pipeline to start another run')
        # Sample cache is fixed to a repository-owned location, independent of user inputs.
        if self.mode=='sample':
            for p in (h.SOURCES,h.DOWNLOADS,h.STAGING,h.LOGS): p.mkdir(parents=True,exist_ok=True)
            safe_output(self.output,[h.WORK])
            self.source = h.prepare_sample()
            self.records = discover(self.source, {'01': {
                'meg': 'MEG/task-rest_meg.fif',
                'mri': 'MRI', 'pet': 'PET/DICOM',
                'pet_metadata': 'PET/dose.json',
            }}, line_freq=50)
        else:
            self.source = Path(self.config['data_root']).expanduser().resolve(strict=True)
            self.records = discover(self.source,self.config.get('subjects'),self.config.get('task','rest'),self.config.get('line_freq'))
            safe_output(self.output,[self.source,h.WORK]+[r[k] for r in self.records for k in ('meg','mri','pet','pet_metadata')])
        # Verify one series per modality before any BIDS output is written.
        for r in self.records:
            self._check_series(r['mri'],'MR'); self._check_series(r['pet'],'PT')
            pet_metadata(r['pet_metadata'])
        self.output.mkdir(parents=True,exist_ok=True)
        self.logdir = Path(tempfile.mkdtemp(prefix=self.output.name+'-run-',dir=self.output.parent))
        self.manifest = {'mode':self.mode,'config':self.config,'created_utc':datetime.now(timezone.utc).isoformat(),
                         'subjects':[], 'status':'prepared','validator':VALIDATOR,
                         'python':sys.version,'platform':platform.platform(),
                         'packages':{d.metadata['Name']:d.version for d in distributions() if d.metadata.get('Name')},
                         'tools':{}}
        for command in (['dcm2niix','--version'],['deno','--version']):
            p=subprocess.run(command,capture_output=True,text=True)
            self.manifest['tools'][command[0]]=p.stdout+'\n'+p.stderr
        self.manifest['code_sha256']={name:sha256(REPO/name) for name in ('pipeline.py','configuration.py','bids_helpers.py','binder/environment.yml')}
        if self.mode=='sample':
            self.manifest['sample_archives']={k:{'url':u,'sha256':sha256(h.DOWNLOADS/f'{k}.zip')} for k,u in h.URLS.items()}
        self._save_manifest()
        print(f'BEFORE — {len(self.records)} subject(s)')
        if self.mode=='sample': h.print_tree(self.source)
        else:
            for r in self.records:
                print(f"sub-{r['subject']}/")
                print(f"  MEG: {r['meg'].name} ({r['meg'].stat().st_size/1e6:.2f} MB)")
                for key in ('mri','pet'):
                    print(f"  {key.upper()}:")
                    h.print_tree(r[key], max_files=2)
                print(f"  PET metadata: {r['pet_metadata'].name}")
        return self.records

    def _check_series(self,folder,modality):
        h=self.h; series=set(); count=0
        for path in folder.rglob('*'):
            if not path.is_file(): continue
            try:
                d=h.pydicom.dcmread(path,stop_before_pixels=True,force=True,specific_tags=['Modality','SeriesInstanceUID'])
            except Exception: continue
            uid=str(d.get('SeriesInstanceUID',''))
            if not uid: continue
            if str(d.get('Modality',''))!=modality:
                raise ValueError(f'Unexpected DICOM modality in {folder}: {d.get("Modality")}')
            series.add(uid); count+=1
        if len(series)!=1:
            raise ValueError(f'{folder}: expected exactly one {modality} DICOM series; found {len(series)}')
        return count

    def _save_manifest(self):
        self.h.write_json(self.logdir/'run_manifest.json',self.manifest)

    def convert(self):
        h=self.h
        if self.records is None or self.logdir is None: raise RuntimeError('Run prepare() first')
        if self.converted or any(self.output.iterdir()): raise RuntimeError('Output is not empty; use a new run folder')
        # Reuse the sample helper's diagnostics and staging without modifying source files.
        h.LOGS=self.logdir; h.STAGING=self.logdir/'staging'; h.STAGING.mkdir()
        h.BIDS=self.output
        try:
            for r in self.records:
                subject=r['subject']; stem=f'sub-{subject}'
                record={k:str(v) if isinstance(v,Path) else v for k,v in r.items()}
                record['input_sha256']={'meg':sha256(r['meg']),'pet_metadata':sha256(r['pet_metadata'])}
                for key in ('mri','pet'):
                    record['input_sha256'][key]={p.relative_to(r[key]).as_posix():sha256(p) for p in sorted(r[key].rglob('*')) if p.is_file()}
                self.manifest['subjects'].append(record); self._save_manifest()
                with h.diagnostics(stem+'-meg'):
                    raw=h.mne.io.read_raw_fif(r['meg'],preload=False)
                    try:
                        if len(raw.filenames) != 1:
                            raise ValueError('Split MEG FIF recordings are outside the supported scope')
                        if self.mode == 'sample' and raw.n_times / raw.info['sfreq'] > 31:
                            raise ValueError('Expected the documented 30-second sample')
                        if raw.info['line_freq'] is None:
                            if r['line_freq'] is None: raise ValueError('MEG line frequency missing; set line_freq to the acquisition site value')
                            raw.info['line_freq']=float(r['line_freq'])
                        daysback=self.config.get('meg_daysback')
                        if self.mode=='sample':
                            date=raw.info['meas_date']; daysback=max(0,(date-datetime(1920,1,1,tzinfo=timezone.utc)).days) if date else 0
                        anon=None if daysback is None else {'daysback':int(daysback),'keep_his':False}
                        bp=h.BIDSPath(subject=subject,task=r['task'],datatype='meg',suffix='meg',root=self.output)
                        h.write_raw_bids(raw,bp,format='FIF',anonymize=anon,overwrite=False)
                        check=h.read_raw_bids(bp)
                        try:
                            if (raw.n_times,raw.ch_names,raw.info['sfreq'])!=(check.n_times,check.ch_names,check.info['sfreq']): raise ValueError('MEG round-trip structural mismatch')
                        finally: check.close()
                    finally: raw.close()
                print(f'{stem} | MEG converted')
                with h.diagnostics(stem+'-mri'):
                    stage=h.fresh_stage(stem+'-mri')
                    h.run(['dcm2niix','-b','y','-ba','y','-z','y','-f','T1w','-o',stage,r['mri']])
                    image,meta=h.nifti_json_pair(stage)
                    if len(h.nib.load(image).shape)!=3: raise ValueError('Expected a 3D T1w image')
                    mri,_=h.copy_bids_pair(image,meta,self.output/stem/'anat',stem+'_T1w')
                print(f'{stem} | MRI converted')
                with h.diagnostics(stem+'-pet'):
                    stage=h.fresh_stage(stem+'-pet')
                    converter=h.Dcm2niix4PET(image_folder=str(r['pet']),destination_path=str(stage),additional_arguments=pet_metadata(r['pet_metadata']))
                    converter.convert()
                    image,meta=h.nifti_json_pair(stage)
                    pet,sidecar=h.copy_bids_pair(image,meta,self.output/stem/'pet',stem+'_pet')
                    shape=h.nib.load(pet).shape
                    if len(shape) not in (3,4): raise ValueError(f'Unexpected PET shape {shape}')
                    record['pet_shape']=list(shape)
                    print(sidecar.read_text())
                print(f'{stem} | PET converted')
                if self.mode=='sample':
                    # Original teaching attribution; locate REFERENCES relative to repository.
                    old_root=h.ROOT; h.ROOT=REPO
                    try: h.finalize_dataset(mri,pet)
                    finally: h.ROOT=old_root
                else:
                    scans=self.output/stem/(stem+'_scans.tsv')
                    df=h.pd.read_csv(scans,sep='\t',dtype=str,keep_default_na=False)
                    for image in (mri,pet):
                        df=h.pd.concat([df,h.pd.DataFrame([{'filename':image.relative_to(self.output/stem).as_posix(),'acq_time':'n/a'}])],ignore_index=True)
                    df.fillna('n/a').to_csv(scans,sep='\t',index=False)
                self._save_manifest()
            if self.mode=='local':
                desc=self.output/'dataset_description.json'
                data=json.loads(desc.read_text()); data.update(Name=self.config.get('dataset_name','Multimodal imaging'),BIDSVersion='1.11.0',DatasetType='raw')
                h.write_json(desc,data)
                with (self.output/'README').open('a',encoding='utf-8') as f:
                    f.write('\nConverted with MNE-BIDS, dcm2niix and PET2BIDS. MRI and PET acquisition timestamps in scans.tsv are unknown (n/a). No defacing or registration performed.\n')
            self.converted=True; self.manifest['status']='converted'
        except Exception:
            self.manifest['status']='conversion_failed'; raise
        finally: self._save_manifest()

    def show(self):
        if not self.converted: raise RuntimeError('Complete conversion first')
        print('AFTER — BIDS dataset'); self.h.print_tree(self.output,max_files=None)

    def validate(self, export=False):
        if not self.converted: raise RuntimeError('Complete conversion first')
        if export and self.mode=='local':
            raise ValueError('Automatic ZIP export disabled for local data; review privacy and validation first')
        command=['deno','run','-ERWN',VALIDATOR,'--format','json_pp',str(self.output)]
        try:
            p=subprocess.run(command,text=True,capture_output=True,
                             env={**os.environ, 'NO_COLOR':'1'})
        except OSError as exc:
            p=subprocess.CompletedProcess(command,1,'',str(exc))
        report=self.logdir/'bids-validator.log'
        report.write_text(p.stdout+'\n'+p.stderr,encoding='utf-8')
        counts=validation_counts(p.stdout)
        passed=p.returncode==0 and counts is not None and counts['error']==0
        status=0 if passed else (p.returncode or 1)
        self.validator_status=status
        self.manifest['validator_exit_code']=p.returncode
        self.manifest['validation_issue_counts']=counts
        summary=dataset_summary(self.output)
        self.manifest['validation_dataset_summary']=summary
        self.manifest['status']='validator_exit_0' if passed else 'validation_unsuccessful'
        self._save_manifest()
        if counts is None:
            print('BIDS validation: NOT VERIFIED | Report unavailable or unreadable')
        else:
            label='PASS' if passed else 'NOT PASSED'
            print(f"BIDS validation: {label} | Errors: {counts['error']} | Warnings: {counts['warning']}")
        print(f"Subjects: {summary['subjects']} | Modalities: {', '.join(summary['modalities']) or 'none detected'}")
        print(f"BIDS (declared): {summary['bids_version_declared']} | Validator (pinned): {summary['validator_version_pinned']}")
        archive=None
        if export and passed:
            archive=Path(shutil.make_archive(str(self.logdir/'bids_dataset'),'zip',root_dir=self.output.parent,base_dir=self.output.name))
        return status,report,archive


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,help='JSON configuration file; omit for sample mode')
    args=parser.parse_args(); pipe=Pipeline(load_config(args.config) if args.config else {'mode':'sample'})
    pipe.prepare(); pipe.convert(); pipe.show(); status,report,_=pipe.validate()
    print(f"Full validation report: {report}")
    return 0 if status==0 else 1

if __name__=='__main__': raise SystemExit(main())
