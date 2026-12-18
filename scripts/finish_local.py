"""Finish sequential live verification after the current gap search, with durable stage logs."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from primer.pipeline import locked
from primer.store import now,write_json


def main():
    project=Path(__file__).resolve().parents[1]
    data=project/'data'
    state={'started_at':now(),'stages':[],'status':'waiting for current research'}
    checkpoint=data/'completion-stages.json'
    write_json(checkpoint,state)
    deadline=time.monotonic()+1800
    while True:
        try:
            with locked(data):
                pass
            break
        except RuntimeError:
            if time.monotonic()>deadline:
                raise TimeoutError('Existing research still running; did not launch concurrent API work')
            time.sleep(5)
    commands=[
        ('publish_updated_primer',[sys.executable,'-m','primer','run','--company','Microsoft','--reuse-evidence']),
        ('live_resilience_and_semantic_checks',[sys.executable,'scripts/live_checks.py']),
        ('final_microsoft_publication',[sys.executable,'-m','primer','run','--company','Microsoft','--reuse-evidence']),
        ('mechanical_audit',[sys.executable,'-m','primer','audit','--company','Microsoft']),
        ('restore_check',[sys.executable,'-m','primer','restore-check']),
    ]
    for label,command in commands:
        stage={'name':label,'started_at':now(),'status':'running'}
        state['stages'].append(stage)
        state['status']=label
        write_json(checkpoint,state)
        with (data/(label+'.log')).open('a') as log:
            result=subprocess.run(command,cwd=project,stdout=log,stderr=log,timeout=5400)
        stage.update({'finished_at':now(),'exit_code':result.returncode,'status':'passed' if result.returncode==0 else 'failed'})
        write_json(checkpoint,state)
        # Retain diagnostics and continue audits; never weaken publication gates.
    state.update({'status':'finished','finished_at':now()})
    write_json(checkpoint,state)
    print(json.dumps(state,indent=2))


if __name__=='__main__':
    main()