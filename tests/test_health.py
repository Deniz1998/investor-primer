import unittest
from datetime import datetime, timezone
from primer.health import source_health
from primer.pipeline import document_excerpt


class HealthTests(unittest.TestCase):
    def test_quiet_index_not_static_filing(self):
        source = {'url': 'https://example.com/blog', 'changed_at': '2026-01-01T00:00:00+00:00',
                  'checked_at': '2026-12-18T00:00:00+00:00'}
        at = datetime(2026, 12, 18, tzinfo=timezone.utc)
        self.assertTrue(source_health(source, at)['replace'])
        source['url'] = 'https://example.com/reports/2025-annual-report'
        self.assertFalse(source_health(source, at)['replace'])

    def test_failed_source_requests_alternative(self):
        self.assertEqual(source_health({'url': 'https://example.com/a', 'failures': 2})['state'], 'broken')

    def test_long_document_keeps_late_backlog_evidence(self):
        text = 'Intro. ' + ('ordinary content. ' * 4000) + 'Remaining performance obligations were substantial. ' + ('end. ' * 20000)
        excerpt = document_excerpt(text)
        self.assertIn('Remaining performance obligations', excerpt)
        self.assertLessEqual(len(excerpt), 60000)