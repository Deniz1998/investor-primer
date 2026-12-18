import unittest
from unittest.mock import patch
from scripts.watchdog import last_research_success


class WatchdogTests(unittest.TestCase):
    def test_control_panel_action_not_counted_as_refresh(self):
        runs={'workflow_runs':[{'id':3,'status':'completed','display_title':'injection-check / Microsoft'},
                              {'id':2,'status':'completed','display_title':'refresh / Microsoft','updated_at':'2026-12-18T06:00:00Z'}]}
        research={'jobs':[{'steps':[{'name':'Refresh','conclusion':'success','completed_at':'2026-12-18T06:02:00Z'}]}]}
        with patch('scripts.watchdog.api',side_effect=[runs,research]) as api:
            self.assertEqual(last_research_success('test/repo'),'2026-12-18T06:02:00Z')
        self.assertEqual(api.call_count,2)

    def test_green_alert_test_not_mistaken_for_research(self):
        runs={'workflow_runs':[{'id':2,'status':'completed','updated_at':'2026-12-18T12:00:00Z'},
                               {'id':1,'status':'completed','updated_at':'2026-12-18T06:00:00Z'}]}
        alert={'jobs':[{'steps':[{'name':'Refresh','conclusion':'skipped'}]}]}
        research={'jobs':[{'steps':[{'name':'Refresh','conclusion':'success','completed_at':'2026-12-18T06:02:00Z'}]}]}
        with patch('scripts.watchdog.api',side_effect=[runs,alert,research]):
            self.assertEqual(last_research_success('test/repo'),'2026-12-18T06:02:00Z')