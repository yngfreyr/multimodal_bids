"""Check inline reporting and export gates without running imaging tools."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pipeline import Pipeline

class ValidationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        p = Pipeline.__new__(Pipeline)
        p.output = base / 'bids_dataset'
        p.output.mkdir()
        (p.output / 'dataset_description.json').write_text('{}')
        p.logdir = base / 'report'
        p.logdir.mkdir()
        p.converted = True
        p.mode = 'sample'
        p.manifest = {}
        p.h = SimpleNamespace(write_json=lambda path, value: path.write_text(json.dumps(value)))
        self.pipe = p

    def run_validation(self, code, stdout, stderr=''):
        out = io.StringIO()
        result = subprocess.CompletedProcess(['deno'], code, stdout, stderr)
        with patch('pipeline.subprocess.run', return_value=result), contextlib.redirect_stdout(out):
            status, report, archive = self.pipe.validate(export=True)
        self.assertEqual(status, code)
        self.assertIn(stdout, report.read_text())
        return out.getvalue(), archive

    def test_pass_report_inline(self):
        text, archive = self.run_validation(0, 'No errors found. WARNING: Example warning')
        self.assertIn('PASS (review any warnings)', text)
        self.assertIn('WARNING: Example warning', text)
        self.assertTrue(archive.is_file())

    def test_errors_inline(self):
        text, archive = self.run_validation(1, 'ERROR: Missing metadata')
        self.assertIn('NOT PASSED', text)
        self.assertIn('ERROR: Missing metadata', text)
        self.assertIsNone(archive)

    def test_execution_failure_inline(self):
        text, archive = self.run_validation(1, '', 'Network error')
        self.assertIn('NOT PASSED', text)
        self.assertIn('Network error', text)
        self.assertIsNone(archive)
