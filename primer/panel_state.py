"""Local control-panel state. Cloud owns research; local snapshots and human labels are separate."""
import io
import json
import os
import shutil
import sqlite3
import subprocess
import threading
import time
import uuid
import zipfile
from pathlib import Path

from .budget import Budget
from .health import source_health
from .models import trust, relevant, contradictions
from .store import Store, digest, now, write_json
from .verification import audit, human_packet, disagreement_packet, score_human_packet, score_disagreement

REPOSITORY = 'Deniz1998/investor-primer'
REPORT_URL = 'https://deniz1998.github.io/investor-primer-site/'
CLOUD_ACTIONS = {'refresh','rebuild','source-disable','source-enable','injection-check','alert-test','publish','validate'}
PAID_ACTIONS = {'refresh','rebuild','injection-check'}


def gh(*args, binary=False):
    env = dict(os.environ, GH_PAGER='cat', GIT_TERMINAL_PROMPT='0')
    result = subprocess.run(['gh', *args], capture_output=True, timeout=120, env=env)
    if result.returncode:
        # Do not forward unbounded CLI diagnostics or any possible credential-bearing output.
        raise RuntimeError('GitHub operation failed (exit '+str(result.returncode)+'). Check gh auth status and repository access.')
    return result.stdout if binary else result.stdout.decode('utf-8')


def safe_extract(blob, destination):
    destination = Path(destination).resolve()
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if len(archive.infolist()) > 20000 or sum(m.file_size for m in archive.infolist()) > 300_000_000:
            raise ValueError('State archive exceeds panel limits')
        for member in archive.infolist():
            target = (destination/member.filename).resolve()
            if destination not in target.parents or (member.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Unsafe state archive path or symlink')
        archive.extractall(destination)


def validate_snapshot(root):
    root = Path(root).resolve()
    database = root/'evidence.sqlite'
    if not database.is_file():
        raise ValueError('Cloud artifact has no evidence database')
    with sqlite3.connect('file:'+str(database)+'?mode=ro', uri=True) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Cloud database integrity check failed')
        for snapshot, expected in db.execute('SELECT snapshot,hash FROM documents'):
            path = (root/snapshot).resolve()
            if root not in path.parents or not path.is_file():
                raise ValueError('Missing or unsafe evidence snapshot')
            if digest(json.loads(path.read_text())['text']) != expected:
                raise ValueError('Evidence snapshot checksum failed')


class PanelState:
    def __init__(self, root, seed=None, runner=gh):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.runner = runner
        self.mutex = threading.RLock()
        self.job_mutex = threading.Lock()
        self.active = None
        self.cloud = {'checked_at': None, 'schedule_enabled': None, 'runs': [], 'issues': []}
        self.pointer = self.root/'snapshot.json'
        if not self.pointer.exists() and seed and (Path(seed)/'evidence.sqlite').exists():
            generation = self.root/'snapshots'/('local-'+uuid.uuid4().hex[:10])
            generation.mkdir(parents=True)
            with sqlite3.connect(str(Path(seed)/'evidence.sqlite')) as source, sqlite3.connect(str(generation/'evidence.sqlite')) as target:
                source.backup(target)
            for name in ('snapshots','public'):
                if (Path(seed)/name).is_dir():
                    shutil.copytree(Path(seed)/name,generation/name)
            for name in ('api-events.jsonl','budget-reservations.jsonl','verification.json','live-checks.json','recovery-verification.json',
                         'human-evaluation-packet.json','human-disagreement-packet.json','cloud-handoff.json'):
                if (Path(seed)/name).is_file():
                    shutil.copy2(Path(seed)/name,generation/name)
            validate_snapshot(generation)
            write_json(self.pointer,{'path':str(generation),'origin':'local seed — sync cloud before relying on freshness','synced_at':now()})
        for path in (self.root/'jobs').glob('*.json'):
            job = json.loads(path.read_text())
            if job.get('status')=='running':
                job.update({'status':'interrupted','message':'Panel restarted. Cloud work may still be running; check Cloud before retrying.'})
                write_json(path,job)

    def snapshot(self):
        if not self.pointer.exists():
            raise ValueError('No snapshot yet. Choose Sync cloud state.')
        return Path(json.loads(self.pointer.read_text())['path'])

    def jobs(self):
        return [json.loads(p.read_text()) for p in sorted((self.root/'jobs').glob('*.json'),reverse=True)][:20]

    def progress(self, job, message, **fields):
        with self.mutex:
            job.update({'message':message,'updated_at':now(),**fields})
            write_json(self.root/'jobs'/(job['id']+'.json'),job)

    def submit(self, action, company='Microsoft', source_id=None, confirmed=False):
        if action not in CLOUD_ACTIONS | {'sync','cloud-status','audit','restore','score','score-disagreement','create-packet','create-disagreements'}:
            raise ValueError('Unknown action')
        if not isinstance(company,str) or not company.strip() or len(company)>150 or any(ord(c)<32 for c in company):
            raise ValueError('Provide a company name of 1–150 printable characters')
        if action in PAID_ACTIONS and confirmed is not True:
            raise ValueError('Explicit paid-action confirmation required')
        if action in ('source-disable','source-enable'):
            if type(source_id) is not int or source_id<1:
                raise ValueError('Select a valid source ID')
            with self.mutex:
                store = Store(self.snapshot())
                try:
                    if not store.rows('SELECT id FROM sources WHERE id=? AND company=?',(source_id,company)):
                        raise ValueError('Source does not belong to this company')
                finally:
                    store.close()
        if not self.job_mutex.acquire(blocking=False):
            raise RuntimeError('Another panel action is running. Wait for it to finish.')
        identity = str(time.time_ns())+'-'+uuid.uuid4().hex[:6]
        job = {'id':identity,'action':action,'company':company,'source_id':source_id,'status':'running',
               'started_at':now(),'message':'Starting','paid_action':action in PAID_ACTIONS}
        self.progress(job,'Starting')
        self.active = identity
        thread = threading.Thread(target=self._worker,args=(job,),daemon=True)
        thread.start()
        return job

    def _worker(self,job):
        try:
            action=job['action']
            if action=='sync':
                result=self.sync(job)
            elif action=='cloud-status':
                result=self.cloud_status()
            elif action in CLOUD_ACTIONS:
                result=self.dispatch(job)
            else:
                with self.mutex:
                    root=self.snapshot()
                    if action=='audit':
                        result=audit(root,job['company'])
                        if result['mechanical_failures'] or not result['publication']['validated']:
                            raise ValueError('Audit failed; inspect the Results tab')
                    elif action=='restore':
                        store=Store(root)
                        try: result=store.verify_restore()
                        finally: store.close()
                    elif action in ('create-packet','create-disagreements'):
                        destination=self.label_path(job['company'],action=='create-disagreements')
                        if destination.exists():
                            raise ValueError('Evaluation packet already exists; your work was not overwritten')
                        filename='human-disagreement-packet.json' if action=='create-disagreements' else 'human-evaluation-packet.json'
                        original=root/filename
                        if original.exists() and json.loads(original.read_text()).get('company')==job['company']:
                            result={'path':str(original)}
                        else:
                            # Generate in a disposable snapshot to avoid overwriting another company's packet.
                            import tempfile
                            with tempfile.TemporaryDirectory() as temp:
                                shutil.copy2(root/'evidence.sqlite',Path(temp)/'evidence.sqlite')
                                maker=disagreement_packet if action=='create-disagreements' else human_packet
                                made=maker(temp,job['company'])
                                write_json(destination,json.loads(Path(made['path']).read_text()))
                            result={'path':str(destination)}
                        if not destination.exists():
                            write_json(destination,json.loads(original.read_text()))
                        result={'cases':len(json.loads(destination.read_text())['cases']),'labeled':False}
                    else:
                        disagreement=action=='score-disagreement'
                        path=self.label_path(job['company'],disagreement)
                        scorer=score_disagreement if disagreement else score_human_packet
                        result=scorer(root,path)
                        write_json(path.with_name(path.stem+'-results.json'),result)
            self.progress(job,'Completed',status='succeeded',finished_at=now(),result=result)
        except Exception as exc:
            self.progress(job,str(exc),status='failed',finished_at=now())
        finally:
            self.active=None
            self.job_mutex.release()

    def cloud_status(self):
        runs=json.loads(self.runner('run','list','--repo',REPOSITORY,'--workflow','refresh.yml','--limit','12',
                          '--json','databaseId,displayTitle,status,conclusion,url,createdAt'))
        enabled=self.runner('variable','get','LIVE_ENABLED','--repo',REPOSITORY).strip()=='true'
        issues=json.loads(self.runner('issue','list','--repo',REPOSITORY,'--limit','10','--json','number,title,url,state'))
        self.cloud={'checked_at':now(),'schedule_enabled':enabled,'runs':runs,'issues':issues}
        return self.cloud

    def sync(self,job=None,run_id=None):
        artifacts=json.loads(self.runner('api','repos/'+REPOSITORY+'/actions/artifacts?name=primer-state&per_page=100'))['artifacts']
        candidates=[a for a in artifacts if not a['expired'] and (not run_id or a.get('workflow_run',{}).get('id')==run_id)]
        if not candidates:
            raise ValueError('No retained cloud state artifact available for this run')
        chosen=max(candidates,key=lambda a:a['created_at'])
        if job: self.progress(job,'Downloading and verifying cloud state',artifact_id=chosen['id'])
        blob=self.runner('api','repos/'+REPOSITORY+'/actions/artifacts/'+str(chosen['id'])+'/zip',binary=True)
        generation=self.root/'snapshots'/('cloud-'+str(chosen['id'])+'-'+uuid.uuid4().hex[:6])
        generation.mkdir(parents=True)
        try:
            safe_extract(blob,generation)
            validate_snapshot(generation)
            metadata={'path':str(generation),'origin':'GitHub Actions artifact','artifact_id':chosen['id'],
                      'artifact_created_at':chosen['created_at'],'synced_at':now(),'run_id':chosen.get('workflow_run',{}).get('id')}
            with self.mutex:
                write_json(self.pointer,metadata)
            return metadata
        except Exception:
            shutil.rmtree(generation,ignore_errors=True)
            raise

    def dispatch(self,job):
        cloud=self.cloud_status()
        if any(r['status']!='completed' for r in cloud['runs']):
            raise RuntimeError('A cloud operation is already queued or running. Wait before dispatching another.')
        before={r['databaseId'] for r in cloud['runs']}
        args=['workflow','run','refresh.yml','--repo',REPOSITORY,'-f','mode='+job['action'],'-f','company='+job['company']]
        if job['source_id'] is not None:
            args+=['-f','source_id='+str(job['source_id'])]
        self.runner(*args)
        self.progress(job,'Dispatched to GitHub; locating run')
        run_id=None
        for _ in range(20):
            time.sleep(3)
            runs=json.loads(self.runner('run','list','--repo',REPOSITORY,'--workflow','refresh.yml','--limit','10',
                                       '--json','databaseId,displayTitle,event,status,conclusion,url'))
            title=job['action']+' / '+job['company']
            matches=[r for r in runs if r['databaseId'] not in before and r['event']=='workflow_dispatch' and r['displayTitle']==title]
            if matches:
                run_id=matches[0]['databaseId']
                self.progress(job,'Cloud job queued',run_id=run_id,run_url=matches[0]['url'])
                break
        if not run_id:
            raise RuntimeError('Dispatch sent but run not yet identifiable. Check Cloud before retrying.')
        deadline=time.monotonic()+6000
        while time.monotonic()<deadline:
            result=json.loads(self.runner('run','view',str(run_id),'--repo',REPOSITORY,'--json','status,conclusion,jobs,url'))
            steps=[{'name':s['name'],'status':s['status'],'conclusion':s.get('conclusion')} for j in result.get('jobs',[]) for s in j.get('steps',[])]
            current=next((s['name'] for s in steps if s['status']=='in_progress'),result['status'])
            self.progress(job,'Cloud: '+current,steps=steps)
            if result['status']=='completed':
                if job['action']!='alert-test':
                    try: self.sync(job,run_id)
                    except Exception as exc: self.progress(job,'Cloud finished; state sync failed: '+str(exc),sync_error=str(exc))
                self.cloud_status()
                if result['conclusion']!='success':
                    raise RuntimeError('Cloud operation '+result['conclusion']+'. Saved state was retained where available; inspect the run link.')
                return {'run_id':run_id,'conclusion':result['conclusion'],'url':result['url'],'sync_error':job.get('sync_error')}
            time.sleep(12)
        raise TimeoutError('Panel stopped monitoring after 100 minutes; cloud work may still be running.')

    def label_path(self,company,disagreement=False):
        return self.root/'labels'/(digest(company.casefold())[:12]+('-disagreements' if disagreement else '-trust')+'.json')

    def packet(self,company,disagreement=False):
        path=self.label_path(company,disagreement)
        if path.exists(): return json.loads(path.read_text())
        root=self.snapshot()
        original=root/('human-disagreement-packet.json' if disagreement else 'human-evaluation-packet.json')
        if original.exists():
            packet=json.loads(original.read_text())
            if packet.get('company')==company:
                write_json(path,packet)
                return packet
        return None

    def save_labels(self,company,disagreement,index,values):
        with self.mutex:
            packet=self.packet(company,disagreement)
            if not packet or type(index) is not int or not 0<=index<len(packet['cases']):
                raise ValueError('Invalid evaluation case')
            case=packet['cases'][index]
            rationale=values.get('your_rationale','')
            if not isinstance(rationale,str) or len(rationale)>5000:
                raise ValueError('Rationale must be text of at most 5000 characters')
            if disagreement:
                conflict=values.get('your_conflict')
                preferred=values.get('your_preferred')
                if conflict is not None and type(conflict) is not bool:
                    raise ValueError('Conflict must be true, false, or unset')
                if preferred is not None and (type(preferred) is not int or preferred not in case['claim_ids']):
                    raise ValueError('Preferred claim must be in this case')
                if conflict is False and preferred is not None:
                    raise ValueError('Non-conflicting pairs should not have a preferred claim')
                case.update(your_conflict=conflict,your_preferred=preferred,your_rationale=rationale)
            else:
                tier=values.get('your_trust_tier')
                include=values.get('your_include')
                if tier not in (None,'interpretation','primary-evidence','expert-evidence','needs-corroboration'):
                    raise ValueError('Invalid trust tier')
                if include is not None and type(include) is not bool:
                    raise ValueError('Inclusion must be true, false, or unset')
                case.update(your_trust_tier=tier,your_include=include,your_rationale=rationale)
            packet['last_saved_at']=now()
            packet['label_provenance']='User-entered labels via private local panel; independence is the candidate’s responsibility.'
            write_json(self.label_path(company,disagreement),packet)
            return {'saved':True,'at':packet['last_saved_at']}

    def view(self,company):
        with self.mutex:
            root=self.snapshot()
            store=Store(root)
            try:
                companies=[r['company'] for r in store.rows('SELECT DISTINCT company FROM sources ORDER BY company')]
                sources=store.sources(company)
                evidence=store.evidence(company)
                for claim in evidence:
                    claim['trust_tier']=trust(claim)
                    claim['included_by_rule']=relevant(claim)
                for source in sources: source['health']=source_health(source)
                runs=store.rows('SELECT * FROM runs WHERE company=? ORDER BY id DESC LIMIT 30',(company,))
                for run in runs: run['details']=json.loads(run['details'])
                versions=store.rows('SELECT id,created_at,fingerprint FROM primers WHERE company=? ORDER BY id DESC LIMIT 20',(company,))
                results={}
                for name in ('verification','live-checks','recovery-verification','injection-check'):
                    path=root/(name+'.json')
                    if path.exists(): results[name]=json.loads(path.read_text())
                for kind in (False,True):
                    path=self.label_path(company,kind)
                    result_path=path.with_name(path.stem+'-results.json')
                    if result_path.exists(): results['human-disagreement' if kind else 'human-trust']=json.loads(result_path.read_text())
                return {'company':company,'companies':companies,'sources':sources,'claims':evidence,'runs':runs,
                        'primer':store.latest(company),'versions':versions,'conflicts':contradictions(evidence),
                        'budget':Budget(root).summary(),'snapshot':json.loads(self.pointer.read_text()),
                        'cloud':self.cloud,'jobs':self.jobs(),'active_job':self.active,'results':results,
                        'report_url':REPORT_URL,'repository':REPOSITORY}
            finally: store.close()