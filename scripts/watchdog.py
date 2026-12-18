"""Separate workflow checks for a missing successful research step (not just a green test run)."""
import json
import os
import subprocess
from datetime import datetime,timezone


def api(path):
    return json.loads(subprocess.run(['gh','api',path],check=True,capture_output=True,text=True).stdout)


def last_research_success(repository):
    runs=api('repos/'+repository+'/actions/workflows/refresh.yml/runs?per_page=20')['workflow_runs']
    for run in runs:
        if run['status']!='completed':
            continue
        if ' / ' in run.get('display_title','') and not run['display_title'].startswith('refresh /'):
            continue
        jobs=api('repos/'+repository+'/actions/runs/'+str(run['id'])+'/jobs')['jobs']
        for job in jobs:
            for step in job.get('steps',[]):
                if step['name']=='Refresh' and step.get('conclusion')=='success':
                    return step.get('completed_at') or run['updated_at']
    return None


def main():
    repository=os.environ['GITHUB_REPOSITORY']
    last=last_research_success(repository)
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(last.replace('Z','+00:00'))).total_seconds()/3600 if last else None
    stale=age is None or age>9
    print(json.dumps({'last_successful_research':last,'age_hours':age,'stale':stale,
                      'limitation':'Shares GitHub infrastructure; external heartbeat remains recommended.'}))
    if stale:
        issues=api('repos/'+repository+'/issues?state=open&per_page=100')
        if not any('[Investor primer] missed-refresh' in issue['title'] for issue in issues):
            env=dict(os.environ,ALERT_MODE='missed-refresh')
            subprocess.run([__import__('sys').executable,'scripts/cloud_alert.py'],env=env,check=True)


if __name__=='__main__':
    main()