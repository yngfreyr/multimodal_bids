"""Exercise the actual prepare() path, using fixtures instead of real images.
External imaging packages and converter calls are not tested here.
"""
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from pipeline import Pipeline, REPO

class PrepareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.work = self.base/'work'
        self.sample = self.work/'source'/'selected_raw'
        self.make_subject(self.sample, 'task-rest_meg.fif')
        self.helper = SimpleNamespace(prepare_sample=lambda: self.sample,
            URLS={'multimodal':'fixture:multimodal','pet':'fixture:pet'},
            write_json=lambda p,d: p.write_text(json.dumps(d)),
            print_tree=Mock())
        self.patchers = [patch.dict('sys.modules', {'bids_helpers': self.helper}),
                         patch('pipeline.REPO', self.base),
                         patch('pipeline.shutil.which', return_value='/fixture/tool'),
                         patch('pipeline.subprocess.run', return_value=SimpleNamespace(stdout='fixture',stderr='')),
                         patch.object(Pipeline, '_check_series', return_value=1)]
        for p in self.patchers:
            p.start(); self.addCleanup(p.stop)
        for name in ('pipeline.py','configuration.py','bids_helpers.py','binder/environment.yml'):
            p=self.base/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text('fixture')
        for name in self.helper.URLS:
            p=self.work/'downloads'/f'{name}.zip'; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b'fixture')

    def make_subject(self, root, filename='recording.fif'):
        for folder in ('MEG','MRI','PET/DICOM'):
            (root/folder).mkdir(parents=True,exist_ok=True)
        (root/'MEG'/filename).write_bytes(b'fixture')
        (root/'PET/dose.json').write_text('{"nifti_json":{"TracerName":"FDG"}}')

    def test_sample_prepare_flat_layout(self):
        p=Pipeline({'mode':'sample','bids_root':str(self.base/'bids')})
        r,=p.prepare()
        self.assertEqual(r['subject'],'01')
        self.assertEqual(r['meg'],self.sample/'MEG/task-rest_meg.fif')
        self.assertEqual(r['mri'],self.sample/'MRI')
        self.assertEqual(r['pet'],self.sample/'PET/DICOM')
        self.assertEqual(r['pet_metadata'],self.sample/'PET/dose.json')
        self.assertTrue((p.logdir/'run_manifest.json').is_file())
        self.assertFalse(any(p.output.iterdir()))

    def test_local_prepare_two_subjects(self):
        root=self.base/'raw'
        for sub in ('sub-01','sub-02'): self.make_subject(root/sub)
        p=Pipeline({'mode':'local','data_root':str(root),'bids_root':str(self.base/'bids'), 'confirm_deidentified':True})
        records=p.prepare()
        self.assertEqual([r['subject'] for r in records],['01','02'])
        self.assertEqual(records[1]['meg'],root/'sub-02/MEG/recording.fif')
        self.assertTrue((p.logdir/'run_manifest.json').is_file())

    def test_sample_missing_meg_fails_before_output(self):
        (self.sample/'MEG/task-rest_meg.fif').unlink()
        p=Pipeline({'mode':'sample','bids_root':str(self.base/'bids')})
        with self.assertRaises(FileNotFoundError): p.prepare()
        self.assertFalse(p.output.exists())

if __name__=='__main__': unittest.main()
