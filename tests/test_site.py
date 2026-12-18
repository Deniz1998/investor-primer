import json
import tempfile
import unittest
from pathlib import Path
from primer.demo import demo
from primer.store import Store
from scripts.export_site import export


class SiteTests(unittest.TestCase):
    def test_demo_not_exported_and_private_data_omitted(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as output:
            demo('Example', root)
            with self.assertRaisesRegex(ValueError, 'No accepted'):
                export(root, output)
            store = Store(root)
            primer = store.latest('Example')
            primer['demo'] = False
            store.execute('UPDATE primers SET body=?', (json.dumps(primer),))
            store.close()
            self.assertEqual(export(root, output)['reports'], 1)
            files = list(Path(output).iterdir())
            self.assertTrue(all(p.suffix == '.html' or p.name == '.nojekyll' for p in files))
            content = ''.join(p.read_text() for p in files)
            self.assertNotIn('api-events', content)
            self.assertNotIn('snapshot', content.replace('snapshots', ''))
            self.assertIn('Source references', content)

    def test_quarantined_report_replaced_with_notice(self):
        with tempfile.TemporaryDirectory() as root,tempfile.TemporaryDirectory() as output:
            demo('Example',root)
            store=Store(root)
            primer=store.latest('Example')
            primer['demo']=False
            store.execute('UPDATE primers SET body=?',(json.dumps(primer),))
            store.execute('INSERT INTO claim_reviews VALUES(?,?,?,?,?)',(primer['overview_claims'][0],'2026-12-18',0,'test','date ambiguity'))
            store.close()
            export(root,output)
            report=next(Path(output).glob('company-*.html')).read_text()
            self.assertIn('temporarily withheld',report)
            self.assertNotIn(primer['overview'],report)