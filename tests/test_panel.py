import io
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import patch

from primer.demo import demo
from primer.panel import PanelServer
from primer.panel_state import PanelState,safe_extract,validate_snapshot
from primer.store import Store,write_json


class PanelStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.seed=self.root/'seed'
        demo('Microsoft',self.seed)
        self.state=PanelState(self.root/'panel',self.seed)

    def tearDown(self): self.tmp.cleanup()

    def test_snapshot_and_rule_views(self):
        result=self.state.view('Microsoft')
        self.assertEqual(len(result['claims']),6)
        self.assertIn('trust_tier',result['claims'][0])
        self.assertIn('health',result['sources'][0])
        self.assertNotEqual(self.state.snapshot(),self.seed)
        self.assertIn('local seed',result['snapshot']['origin'])

    def test_paid_action_requires_confirmation(self):
        with self.assertRaisesRegex(ValueError,'confirmation'):
            self.state.submit('refresh')

    def test_arbitrary_command_and_wrong_company_source_blocked(self):
        with self.assertRaisesRegex(ValueError,'Unknown'):
            self.state.submit('shell')
        with self.assertRaisesRegex(ValueError,'does not belong'):
            self.state.submit('source-disable','Adobe',1)

    def test_single_panel_action(self):
        self.state.job_mutex.acquire()
        try:
            with self.assertRaisesRegex(RuntimeError,'Another'):
                self.state.submit('audit')
        finally: self.state.job_mutex.release()

    def test_local_audit_finishes_without_cloud(self):
        self.state.runner=lambda *args,**kwargs: (_ for _ in ()).throw(AssertionError('No cloud call expected'))
        job=self.state.submit('audit')
        deadline=time.monotonic()+5
        while self.state.active and time.monotonic()<deadline: time.sleep(.01)
        saved=json.loads((self.state.root/'jobs'/(job['id']+'.json')).read_text())
        self.assertEqual(saved['status'],'succeeded')
        self.assertTrue(saved['result']['publication']['validated'])

    def test_user_labels_survive_snapshot_replacement(self):
        job=self.state.submit('create-packet')
        deadline=time.monotonic()+5
        while self.state.active and time.monotonic()<deadline: time.sleep(.01)
        packet=self.state.packet('Microsoft')
        self.assertIsNone(packet['cases'][0]['your_trust_tier'])
        self.state.save_labels('Microsoft',False,0,{'your_trust_tier':'primary-evidence','your_include':True,'your_rationale':'My independent assessment'})
        pointer=json.loads(self.state.pointer.read_text())
        pointer['origin']='new sync'
        write_json(self.state.pointer,pointer)
        self.assertEqual(self.state.packet('Microsoft')['cases'][0]['your_rationale'],'My independent assessment')
        with self.assertRaisesRegex(ValueError,'Invalid trust'):
            self.state.save_labels('Microsoft',False,0,{'your_trust_tier':'fake'})

    def test_sync_validates_archive_before_switch(self):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as archive:
            for path in self.seed.rglob('*'):
                if path.is_file() and (path.suffix in ('.sqlite','.json')):
                    archive.write(path,str(path.relative_to(self.seed)))
        def runner(*args,**kwargs):
            if args[-1].endswith('/zip'): return buffer.getvalue()
            return json.dumps({'artifacts':[{'id':10,'expired':False,'created_at':'2026-12-18','workflow_run':{'id':7}}]})
        self.state.runner=runner
        metadata=self.state.sync(run_id=7)
        self.assertEqual(metadata['artifact_id'],10)
        self.assertEqual(len(self.state.view('Microsoft')['claims']),6)

    def test_corrupted_snapshot_fails(self):
        root=self.state.snapshot()
        snapshot=next((root/'snapshots').glob('*.json'))
        data=json.loads(snapshot.read_text());data['text']='tampered';snapshot.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,'checksum'):
            validate_snapshot(root)

    def test_zip_traversal_and_symlink_rejected(self):
        for name,symlink in (('../escape',False),('link',True)):
            buffer=io.BytesIO()
            with zipfile.ZipFile(buffer,'w') as archive:
                member=zipfile.ZipInfo(name)
                if symlink: member.external_attr=0o120777<<16
                archive.writestr(member,'/etc/passwd')
            with self.assertRaisesRegex(ValueError,'Unsafe'):
                safe_extract(buffer.getvalue(),self.root/'target')

    def test_active_cloud_run_prevents_duplicate_dispatch(self):
        self.state.cloud_status=lambda:{'runs':[{'databaseId':7,'status':'in_progress'}]}
        with self.assertRaisesRegex(RuntimeError,'already queued'):
            self.state.dispatch({'action':'refresh','company':'Microsoft','source_id':None})

    def test_sync_failure_keeps_previous_snapshot(self):
        previous=self.state.snapshot()
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as archive: archive.writestr('not-a-database.txt','broken')
        self.state.runner=lambda *args,**kwargs: buffer.getvalue() if kwargs.get('binary') else json.dumps({'artifacts':[{'id':99,'expired':False,'created_at':'2026-12-18'}]})
        with self.assertRaisesRegex(ValueError,'no evidence database'): self.state.sync()
        self.assertEqual(self.state.snapshot(),previous)

    def test_cloud_dispatch_waits_for_exact_new_run(self):
        self.state.cloud_status=lambda:{'runs':[]}
        replies=[
            '',
            json.dumps([{'databaseId':77,'displayTitle':'refresh / Microsoft','event':'workflow_dispatch','url':'https://github.com/test/run'}]),
            json.dumps({'status':'completed','conclusion':'success','jobs':[],'url':'https://github.com/test/run'})]
        calls=[]
        def runner(*args,**kwargs):
            calls.append(args)
            return replies.pop(0)
        self.state.runner=runner
        job={'id':'test-job','action':'refresh','company':'Microsoft','source_id':None}
        with patch('primer.panel_state.time.sleep'),patch.object(self.state,'sync',return_value={}) as sync:
            result=self.state.dispatch(job)
        self.assertEqual(result['run_id'],77)
        sync.assert_called_once_with(job,77)
        self.assertIn('mode=refresh',calls[0])

    def test_restart_marks_abandoned_panel_job_interrupted(self):
        write_json(self.state.root/'jobs'/'old.json',{'id':'old','status':'running'})
        state=PanelState(self.state.root)
        self.assertEqual(state.jobs()[0]['status'],'interrupted')


class PanelHTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        demo('Microsoft',root/'seed')
        self.state=PanelState(root/'panel',root/'seed')
        self.server=PanelServer(('127.0.0.1',0),self.state)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base='http://127.0.0.1:'+str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()

    def request(self,path,body=None,token=True,headers=None):
        supplied={'X-Panel-Token':self.server.token} if token else {}
        if body is not None: supplied['Content-Type']='application/json'
        supplied.update(headers or {})
        return urllib.request.urlopen(urllib.request.Request(self.base+path,
            data=json.dumps(body).encode() if body is not None else None,headers=supplied),timeout=5)

    def test_static_shell_has_no_private_data_or_token(self):
        with self.request('/',token=False) as response:
            text=response.read().decode()
            self.assertNotIn(self.server.token,text)
            self.assertNotIn('fictional company reported',text)
            self.assertIn('frame-ancestors',response.headers['Content-Security-Policy'])

    def test_data_requires_token_and_valid_host(self):
        for token,headers in ((False,{}),(True,{'Host':'attacker.example'})):
            with self.assertRaises(urllib.error.HTTPError) as exc: self.request('/api/state',token=token,headers=headers)
            self.assertEqual(exc.exception.code,403)
        with self.request('/api/state') as response:
            self.assertEqual(len(json.load(response)['claims']),6)

    def test_cross_origin_mutation_blocked(self):
        with self.assertRaises(urllib.error.HTTPError) as exc:
            self.request('/api/action',{'action':'audit'},headers={'Origin':'https://attacker.example'})
        self.assertEqual(exc.exception.code,403)
        self.assertEqual(self.state.jobs(),[])

    def test_database_and_path_traversal_not_served(self):
        for path in ('/evidence.sqlite','/../.env','/api/../snapshots'):
            with self.assertRaises(urllib.error.HTTPError) as exc: self.request(path)
            self.assertEqual(exc.exception.code,404)

    def test_paid_request_not_started_without_confirmation(self):
        with self.assertRaises(urllib.error.HTTPError) as exc: self.request('/api/action',{'action':'refresh','company':'Microsoft'})
        self.assertEqual(exc.exception.code,400)
        self.assertEqual(self.state.jobs(),[])

    def test_json_only_and_body_limit(self):
        with self.assertRaises(urllib.error.HTTPError) as exc:
            self.request('/api/action',{'action':'audit'},headers={'Content-Type':'text/plain'})
        self.assertEqual(exc.exception.code,400)
        with self.assertRaises(urllib.error.HTTPError) as exc:
            self.request('/api/action',{'action':'audit','padding':'x'*33000})
        self.assertEqual(exc.exception.code,400)

    def test_public_bind_rejected(self):
        with self.assertRaisesRegex(ValueError,'127.0.0.1'):
            PanelServer(('0.0.0.0',0),self.state)