import tempfile
import unittest
import zipfile
from pathlib import Path
from primer.demo import demo
from scripts.package_state import package


class PackageTests(unittest.TestCase):
    def test_secrets_and_process_files_excluded(self):
        with tempfile.TemporaryDirectory() as root:
            demo('Test',root)
            p=Path(root)
            for name in ('.env','site-deploy-key','site-deploy-key.pub','server.log','server.pid'):
                (p/name).write_text('do not upload')
            result=package(p,p/'state.zip')
            self.assertEqual(result['restore_check']['status'],'passed')
            with zipfile.ZipFile(p/'state.zip') as archive:
                names=archive.namelist()
            self.assertIn('evidence.sqlite',names)
            self.assertFalse(any('deploy-key' in name or name.endswith(('.log','.pid')) or name=='.env' for name in names))