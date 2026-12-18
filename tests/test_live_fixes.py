import json
import tempfile
import unittest
from pathlib import Path

from primer.demo import fixture_claim
from primer.pipeline import canonical_url, extract, source_priority
from primer.models import validate_primer
from primer.network import SafeRedirect
import urllib.request
import urllib.error
from unittest.mock import patch


class LiveRegressionTests(unittest.TestCase):
    def test_308_get_uses_existing_validated_redirect_path(self):
        handler=SafeRedirect()
        request=urllib.request.Request('https://example.com/a')
        with patch.object(handler, 'http_error_302', return_value='redirected') as redirected:
            self.assertEqual(handler.http_error_308(request,None,308,'Moved',{}),'redirected')
        self.assertEqual(redirected.call_args.args[2],301)

    def test_308_does_not_replay_webhook_post(self):
        request=urllib.request.Request('https://example.com/webhook',data=b'{}')
        with self.assertRaises(urllib.error.HTTPError):
            SafeRedirect().http_error_308(request,None,308,'Moved',{})

    def test_citation_ids_not_financial_numbers(self):
        claim = {**fixture_claim(), 'id': 91}
        primer = {'company': 'Test', 'identity': 'Test', 'overview': 'Cloud revenue was 42 billion [91].',
                  'overview_claims': [91], 'sections': [{'heading': 'What matters?', 'assessment': 'Evidence is limited [91].',
                  'supporting': [91], 'opposing': [], 'unknowns': [], 'watch': []}], 'coverage_gaps': []}
        validate_primer(primer, [claim], 'Test')
        primer['overview'] = 'Cloud revenue was 900 billion [91].'
        with self.assertRaisesRegex(ValueError, '900'):
            validate_primer(primer, [claim], 'Test')
        primer['overview'] = 'Cloud revenue was 42 billion [92].'
        with self.assertRaisesRegex(ValueError, 'Inline citation'):
            validate_primer(primer, [claim], 'Test')

    def test_tracking_urls_are_equivalent(self):
        self.assertEqual(canonical_url('https://example.com/report/?utm_source=search&trk=post#section'),
                         canonical_url('https://example.com/report'))
        self.assertIn('page=2', canonical_url('https://example.com/report?page=2&utm_source=search'))

    def test_reporting_document_prioritized_over_blog_index(self):
        report = {'id': 1, 'url': 'https://example.com/investor/earnings/q1/press-release'}
        index = {'id': 99, 'url': 'https://example.com/en-us/blog/'}
        self.assertLess(source_priority(report), source_priority(index))

    def test_rejected_claim_diagnostics_retained(self):
        class Client:
            def request(self, instruction, data, schema):
                return {'claims': [fixture_claim(metric='')]}
        with tempfile.TemporaryDirectory() as root:
            client = Client()
            client.trace = Path(root) / 'api-events.jsonl'
            claims, rejected = extract(client, 'Example', {'url': 'https://example.com'}, fixture_claim()['quote'])
            self.assertEqual(claims, [])
            self.assertEqual(rejected, ['Empty statement or metric'])
            record = json.loads((Path(root) / 'rejected-claims.jsonl').read_text())
            self.assertEqual(record['reason'], rejected[0])