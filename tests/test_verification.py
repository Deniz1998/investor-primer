import json
import tempfile
import unittest
from pathlib import Path

from primer.demo import demo
from primer.verification import audit, human_packet, score_human_packet


class VerificationTests(unittest.TestCase):
    def test_audit_and_unlabeled_packet(self):
        with tempfile.TemporaryDirectory() as root:
            demo('Example', root)
            report = audit(root, 'Example')
            self.assertEqual(report['mechanical_failures'], [])
            self.assertTrue(report['publication']['validated'])
            result = human_packet(root, 'Example')
            packet = json.loads(Path(result['path']).read_text())
            self.assertNotIn('trust_reason', packet['cases'][0])
            with self.assertRaisesRegex(ValueError, 'independent trust'):
                score_human_packet(root, result['path'])
            with self.assertRaisesRegex(ValueError, 'overwrite'):
                human_packet(root, 'Example')