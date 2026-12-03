"""Check concise reporting, full reports and export gates without imaging tools."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pipeline import Pipeline, validation_counts, dataset_summary


def result(*severities):
    return json.dumps({'issues':[{'severity':s,'code':'EXAMPLE','issueMessage':'Long example details'} for s in severities], 'summary':{}})


class ValidationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        p = Pipeline.__new__(Pipeline)
        p.output = base / 'bids_dataset'
        p.output.mkdir()
        (p.output / 'dataset_description.json').write_text('{"BIDSVersion":"1.11.0"}')
        for name in ('meg/sub-01_task-rest_meg.fif', 'anat/sub-01_T1w.nii.gz', 'pet/sub-01_pet.nii.gz'):
            file = p.output / 'sub-01' / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        p.logdir = base / 'report'
        p.logdir.mkdir()
        p.converted = True
        p.mode = 'sample'
        p.manifest = {}
        p.h = SimpleNamespace(write_json=lambda path, value: path.write_text(json.dumps(value)))
        self.pipe = p

    def run_validation(self, code, stdout, stderr=''):
        out = io.StringIO()
        completed = subprocess.CompletedProcess(['deno'], code, stdout, stderr)
        with patch('pipeline.subprocess.run', return_value=completed) as run, contextlib.redirect_stdout(out):
            status, report, archive = self.pipe.validate(export=True)
        self.assertIn('json_pp',run.call_args.args[0])
        self.assertEqual(report.read_text(),stdout+'\n'+stderr)
        return out.getvalue(), status, archive

    def test_pass_summary(self):
        text, status, archive = self.run_validation(0,result('warning','warning','ignore'))
        self.assertEqual(text.splitlines()[0],'BIDS validation: PASS | Errors: 0 | Warnings: 2')
        self.assertEqual(status,0)
        self.assertTrue(archive.is_file())

    def test_zero_issues(self):
        text,status,archive=self.run_validation(0,result())
        self.assertIn('Errors: 0 | Warnings: 0',text)
        self.assertEqual(status,0)

    def test_errors_summary(self):
        text,status,archive=self.run_validation(1,result('error','warning'))
        self.assertEqual(text.splitlines()[0],'BIDS validation: NOT PASSED | Errors: 1 | Warnings: 1')
        self.assertNotEqual(status,0)
        self.assertIsNone(archive)

    def test_execution_failure(self):
        text,status,archive=self.run_validation(1,'','Network error')
        self.assertIn('NOT VERIFIED',text)
        self.assertIsNone(archive)

    def test_unparseable_success_is_not_pass(self):
        text,status,archive=self.run_validation(0,'unexpected output')
        self.assertIn('NOT VERIFIED',text)
        self.assertNotEqual(status,0)
        self.assertIsNone(archive)

    def test_inconsistent_exit_is_not_pass(self):
        text,status,archive=self.run_validation(0,result('error'))
        self.assertIn('NOT PASSED',text)
        self.assertNotEqual(status,0)
        self.assertIsNone(archive)

    def test_wrapped_issues_and_missing_severity(self):
        self.assertEqual(validation_counts('{"issues":{"issues":[]}}')['error'],0)
        self.assertIsNone(validation_counts('{"issues":[{}]}'))

    def test_dataset_summary_display(self):
        text, status, archive = self.run_validation(0, result('warning'))
        self.assertIn('Subjects: 1 | Modalities: MEG, MRI, PET', text)
        self.assertIn('BIDS (declared): 1.11.0 | Validator (pinned): 2.2.5', text)
        self.assertEqual(len(text.splitlines()), 3)
        self.assertEqual(self.pipe.manifest['validation_dataset_summary']['subjects'], 1)

    def test_summary_does_not_count_empty_dirs_or_sidecars(self):
        path = self.pipe.output / 'sub-02' / 'anat'
        path.mkdir(parents=True)
        (path / 'sub-02_T1w.json').touch()
        self.assertEqual(dataset_summary(self.pipe.output)['subjects'], 1)
        (path / 'sub-02_T1w.nii.gz').touch()
        self.assertEqual(dataset_summary(self.pipe.output)['subjects'], 2)

    def test_summary_missing_version(self):
        (self.pipe.output / 'dataset_description.json').write_text('{}')
        self.assertEqual(dataset_summary(self.pipe.output)['bids_version_declared'], 'unknown')
