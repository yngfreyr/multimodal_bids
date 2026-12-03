import json
from pathlib import Path
import tempfile
import unittest
from configuration import discover, safe_output, load_config
from pipeline import pet_metadata, sha256

class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / 'raw'
        self.subject = self.root / 'sub-01'
        for p in ('MEG','MRI','PET/DICOM'):
            (self.subject/p).mkdir(parents=True,exist_ok=True)
        (self.subject/'MEG/a.fif').write_bytes(b'test')
        (self.subject/'PET/dose.json').write_text('{"nifti_json":{"TracerName":"FDG"}}')

    def test_discovery(self):
        record, = discover(self.root)
        self.assertEqual(record['subject'],'01')
        self.assertEqual(record['meg'], self.subject/'MEG/a.fif')
        self.assertEqual(record['task'], 'rest')

    def test_explicit_paths(self):
        record, = discover(self.root, {'A':{'meg':'sub-01/MEG/a.fif','mri':'sub-01/MRI','pet':'sub-01/PET/DICOM','pet_metadata':'sub-01/PET/dose.json','task':'eyesopen','line_freq':50}})
        self.assertEqual((record['subject'],record['task'],record['line_freq']),('A','eyesopen',50))

    def test_duplicate_meg(self):
        (self.subject/'MEG/b.fif').touch()
        with self.assertRaises(ValueError): discover(self.root)

    def test_missing_metadata(self):
        (self.subject/'PET/dose.json').unlink()
        with self.assertRaises(FileNotFoundError): discover(self.root)

    def test_output_safety(self):
        for output in (self.base,self.root,self.root/'bids'):
            with self.assertRaises(ValueError): safe_output(output,[self.root])
        output=self.base/'bids'; output.mkdir()
        self.assertEqual(safe_output(output,[self.root]),output)
        (output/'existing.txt').touch()
        with self.assertRaises(FileExistsError): safe_output(output,[self.root])

    def test_config_resolution(self):
        config=self.base/'config.json'
        config.write_text(json.dumps({'data_root':'raw','bids_root':'bids'}))
        self.assertEqual(load_config(config)['data_root'],str(self.root))

    def test_metadata_and_hash(self):
        self.assertEqual(pet_metadata(self.subject/'PET/dose.json'),{'TracerName':'FDG'})
        self.assertEqual(sha256(self.subject/'MEG/a.fif'),'9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08')

if __name__=='__main__': unittest.main()
