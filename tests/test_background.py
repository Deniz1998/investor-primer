import http.client
import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from primer.llm import OpenAIClient
from primer.models import EXTRACTION


def response(value):
    return BytesIO(json.dumps(value).encode())


class BackgroundTests(unittest.TestCase):
    def test_poll_recovers_without_duplicate_post_and_caches_result(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
                'OPENAI_API_KEY': 'test', 'OPENAI_MODEL': 'test', 'REASONING_EFFORT': 'high'}):
            final = {'id': 'resp_test', 'status': 'completed', 'usage': {}, 'output': [
                {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"claims": []}'}]}]}
            with patch('urllib.request.urlopen', side_effect=[
                    response({'id': 'resp_test', 'status': 'queued'}), http.client.RemoteDisconnected(),
                    response(final)]) as transport, patch('time.sleep'):
                client = OpenAIClient(root)
                self.assertEqual(client.request('extract', {}, EXTRACTION), {'claims': []})
                self.assertEqual(client.request('extract', {}, EXTRACTION), {'claims': []})
            methods = [call.args[0].get_method() for call in transport.call_args_list]
            self.assertEqual(methods, ['POST', 'GET', 'GET'])
            self.assertEqual(len((Path(root)/'api-events.jsonl').read_text().splitlines()), 1)

    def test_pending_request_resumes_by_id(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'OPENAI_API_KEY': 'test', 'OPENAI_MODEL': 'test'}):
            with patch('urllib.request.urlopen', side_effect=[response({'id': 'resp_saved', 'status': 'queued'})] +
                       [http.client.RemoteDisconnected() for _ in range(8)]), patch('time.sleep'):
                with self.assertRaisesRegex(RuntimeError, 'safe resume'):
                    OpenAIClient(root).request('extract', {}, EXTRACTION)
            final = {'id': 'resp_saved', 'status': 'completed', 'usage': {}, 'output': [
                {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"claims": []}'}]}]}
            with patch('urllib.request.urlopen', return_value=response(final)) as transport, patch('time.sleep'):
                self.assertEqual(OpenAIClient(root).request('extract', {}, EXTRACTION), {'claims': []})
            self.assertEqual(transport.call_args.args[0].get_method(), 'GET')
            reservations = (Path(root)/'budget-reservations.jsonl').read_text().splitlines()
            self.assertEqual(len(reservations), 1)