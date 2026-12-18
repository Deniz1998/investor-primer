import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.cloud_refresh import main
from primer.store import Store, now


class CloudRefreshTests(unittest.TestCase):
    def test_degraded_publication_requires_alert(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{'GITHUB_WORKSPACE':root,'COMPANY':'Example'}):
            store=Store(Path(root)/'data')
            store.execute('INSERT INTO runs(company,started_at,status,details) VALUES(?,?,?,?)',('Example',now(),'degraded','{}'))
            store.execute('INSERT INTO primers(company,created_at,fingerprint,body) VALUES(?,?,?,?)',('Example',now(),'test','{}'))
            store.close()
            with patch('subprocess.run',return_value=subprocess.CompletedProcess([],1)) as command:
                main()
            self.assertEqual(command.call_count,2)
            self.assertIn('cloud_alert.py',command.call_args.args[0][1])

    def test_failed_run_not_masked_by_old_publication(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{'GITHUB_WORKSPACE':root,'COMPANY':'Example'}):
            store=Store(Path(root)/'data')
            store.execute('INSERT INTO runs(company,started_at,status,details) VALUES(?,?,?,?)',('Example',now(),'failed','{}'))
            store.execute('INSERT INTO primers(company,created_at,fingerprint,body) VALUES(?,?,?,?)',('Example',now(),'test','{}'))
            store.close()
            with patch('subprocess.run',return_value=subprocess.CompletedProcess([],1)), self.assertRaisesRegex(RuntimeError,'prior publication'):
                main()