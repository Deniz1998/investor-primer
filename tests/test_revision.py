import copy
import tempfile
import unittest
from pathlib import Path

from primer.demo import fixture_claim
from primer.models import PRIMER,REVIEW
from primer.pipeline import draft


class RevisionTests(unittest.TestCase):
    def test_review_revision_gets_bounded_numeric_repair(self):
        claim={**fixture_claim(),'id':1,'url':'https://example.com','fetched_at':'2026-12-18',
               'checked_at':'2026-12-18','state':'available'}
        good={'company':'Example','identity':'Example','overview':'The fictional company reported cloud revenue of 42 billion dollars.',
              'overview_claims':[1],'sections':[{'heading':'What matters?','assessment':'Evidence remains limited.',
              'supporting':[1],'opposing':[],'unknowns':[],'watch':[]}],'coverage_gaps':[]}
        bad=copy.deepcopy(good)
        bad['overview']='Revenue was 900 billion.'
        class Client:
            def __init__(self,root):
                self.trace=Path(root)/'events.jsonl'
                self.outputs=[good,{'approved':False,'issues':['Clarify uncertainty']},bad,good,{'approved':True,'issues':[]}]
            def request(self,*args,**kwargs):
                return copy.deepcopy(self.outputs.pop(0))
        with tempfile.TemporaryDirectory() as root:
            client=Client(root)
            primer,review=draft(client,'Example',[claim],[],None)
            self.assertTrue(review['approved'])
            self.assertEqual(primer,good)
            self.assertEqual(client.outputs,[])
            self.assertTrue((Path(root)/'rejected-revision.json').exists())