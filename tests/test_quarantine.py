import json
import tempfile
import unittest
from primer.demo import demo
from primer.store import Store, now
from primer.models import PRIMER, validate_primer


class QuarantineTests(unittest.TestCase):
    def test_failed_semantic_review_preserves_history_and_blocks_citation(self):
        with tempfile.TemporaryDirectory() as root:
            demo('Example', root)
            store = Store(root)
            try:
                primer=store.latest('Example')
                identity=primer['overview_claims'][0]
                store.execute('INSERT INTO claim_reviews VALUES(?,?,?,?,?)', (identity,now(),0,'test','Unsupported scope'))
                claims=store.evidence('Example')
                self.assertEqual(next(c for c in claims if c['id']==identity)['state'],'quarantined')
                self.assertEqual(len(claims),6)
                with self.assertRaisesRegex(ValueError,'Semantically rejected'):
                    validate_primer({k:primer[k] for k in PRIMER['properties']},claims,'Example')
                self.assertEqual(store.verify_restore()['tables']['claim_reviews'],1)
            finally:
                store.close()