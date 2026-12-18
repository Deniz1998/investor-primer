"""Transfer verified local state, run a real cloud refresh, then enable scheduling only on success."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from primer.store import now,write_json
from package_state import package


def gh(*args):
    return subprocess.run(['gh',*args],check=True,capture_output=True,text=True).stdout


def main():
    project=Path(__file__).resolve().parents[1]
    data=project/'data'
    report={'started_at':now(),'status':'waiting for local verification','schedule_enabled':False}
    checkpoint=data/'cloud-handoff.json'
    write_json(checkpoint,report)
    deadline=time.monotonic()+7200
    while True:
        stage=data/'completion-stages.json'
        state=json.loads(stage.read_text()) if stage.exists() else {}
        if state.get('status')=='finished':
            break
        if time.monotonic()>deadline:
            raise TimeoutError('Local verification has not finished; cloud state was not forked')
        time.sleep(10)
    try:
        stages = {s['name']:s for s in state.get('stages',[])}
        for required in ('final_microsoft_publication','mechanical_audit','restore_check'):
            if stages.get(required,{}).get('status') != 'passed':
                raise RuntimeError('Local prerequisite failed: '+required+'; automatic handoff blocked')
        audit=json.loads((data/'verification.json').read_text())
        if audit.get('mechanical_failures') or not audit.get('publication',{}).get('validated'):
            raise RuntimeError('Final evidence audit failed; cloud handoff blocked')
        recovery=data/'recovery-verification.json'
        if recovery.exists() and not json.loads(recovery.read_text()).get('passed'):
            raise RuntimeError('Source-removal regression failed; cloud handoff blocked')
        # Research state is now frozen locally; all subsequent paid scheduled work uses cloud state.
        tag='state-bootstrap-'+str(int(time.time()))
        archive=data/'primer-state.zip'
        report['package']=package(data,archive)
        gh('release','create',tag,str(archive),'--repo','Deniz1998/investor-primer',
           '--title','Private research state bootstrap','--notes','Private evidence and budget continuity. No secrets included.')
        gh('variable','set','BOOTSTRAP_RELEASE_TAG','--body',tag,'--repo','Deniz1998/investor-primer')
        report.update({'status':'cloud refresh dispatched','bootstrap_tag':tag})
        before = json.loads(gh('run','list','--repo','Deniz1998/investor-primer','--workflow','refresh.yml','--limit','20','--json','databaseId'))
        previous_ids={r['databaseId'] for r in before}
        gh('workflow','run','refresh.yml','--repo','Deniz1998/investor-primer','-f','mode=refresh','-f','company=Microsoft')
        write_json(checkpoint,report)
        time.sleep(8)
        runs=json.loads(gh('run','list','--repo','Deniz1998/investor-primer','--workflow','refresh.yml','--limit','5',
                          '--json','databaseId,status,conclusion,event,createdAt'))
        dispatched=[r for r in runs if r['event']=='workflow_dispatch' and r['databaseId'] not in previous_ids]
        if not dispatched:
            raise RuntimeError('New workflow dispatch not yet visible; refusing to monitor an unrelated old run')
        run_id=dispatched[0]['databaseId']
        report['run_id']=run_id
        write_json(checkpoint,report)
        deadline=time.monotonic()+6000
        while time.monotonic()<deadline:
            run=json.loads(gh('run','view',str(run_id),'--repo','Deniz1998/investor-primer','--json','status,conclusion,url'))
            if run['status']=='completed':
                report['run']=run
                if run['conclusion']=='success':
                    gh('variable','set','LIVE_ENABLED','--body','true','--repo','Deniz1998/investor-primer')
                    report['schedule_enabled']=True
                    report['status']='verified cloud refresh; schedule enabled'
                else:
                    report['status']='cloud run failed; schedule remains disabled'
                break
            time.sleep(15)
        else:
            report['status']='cloud run still pending; schedule remains disabled'
    except Exception as exc:
        report['status']='handoff failed'
        report['error']=str(exc)
        raise
    finally:
        report['finished_at']=now()
        write_json(checkpoint,report)
        print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()