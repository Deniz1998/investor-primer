import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from primer.budget import Budget, estimated_cost


class BudgetTests(unittest.TestCase):
    def test_unknown_request_remains_reserved(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
                'PROJECT_BUDGET_USD': '10', 'BUDGET_RESERVE_USD': '2', 'REQUEST_RESERVE_USD': '5'}):
            budget = Budget(root)
            identity = budget.reserve()
            self.assertEqual(budget.summary()['unresolved_reserved_usd'], 5)
            with self.assertRaisesRegex(RuntimeError, 'spend guard'):
                budget.reserve()
            (Path(root) / 'api-events.jsonl').write_text(json.dumps({'reservation_id': identity, 'estimated_usd': 1})+'\n')
            self.assertEqual(budget.summary()['accounted_usd'], 1)
            budget.reserve()
            self.assertEqual(budget.summary()['accounted_usd'], 6)

    def test_old_costs_count_toward_project(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'api-events.jsonl').write_text('{"estimated_usd": 2.5}\n')
            self.assertEqual(Budget(root).summary()['estimated_usd'], 2.5)

    def test_resumed_billable_response_not_double_counted(self):
        with tempfile.TemporaryDirectory() as root:
            event = json.dumps({'reservation_id': 'same', 'estimated_usd': .5})+'\n'
            (Path(root)/'api-events.jsonl').write_text(event+event)
            self.assertEqual(Budget(root).summary()['estimated_usd'], .5)

    def test_cached_and_write_costs_not_double_counted(self):
        with patch.dict(os.environ, {'INPUT_USD_PER_MILLION': '8', 'OUTPUT_USD_PER_MILLION': '40',
                                   'SEARCH_USD_PER_CALL': '.01', 'CACHED_INPUT_USD_PER_MILLION': '.4',
                                   'CACHE_WRITE_USD_PER_MILLION': '20'}):
            usage = {'input_tokens': 1000, 'output_tokens': 100,
                     'input_tokens_details': {'cached_tokens': 200, 'cache_write_tokens': 300}}
            self.assertEqual(estimated_cost(usage, 2), .03408)

    def test_missing_rates_are_unknown(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(estimated_cost({}, 0))