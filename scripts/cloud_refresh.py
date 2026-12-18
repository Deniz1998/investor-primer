"""Run research, alert on degraded coverage, and distinguish it from failed publication."""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path


def main():
    root=Path(os.environ['GITHUB_WORKSPACE'])
    company=os.environ.get('COMPANY','Microsoft')
    operation=os.environ.get('OPERATION','refresh')
    base=[sys.executable,'-m','primer','--data',str(root/'data')]
    if operation in ('source-disable','source-enable'):
        identity=int(os.environ.get('SOURCE_ID','0'))
        with sqlite3.connect(str(root/'data'/'evidence.sqlite')) as db:
            row=db.execute('SELECT company FROM sources WHERE id=?',(identity,)).fetchone()
        if not row or row[0]!=company:
            raise ValueError('Source does not belong to the selected company')
        subprocess.run(base+['source',operation.split('-')[1],str(identity)],cwd=root,check=True)
        return
    if operation=='injection-check':
        subprocess.run(base+['injection-check'],cwd=root,check=True)
        return
    if operation not in ('refresh','rebuild'):
        raise ValueError('Unsupported cloud operation')
    command=base+['run','--company',company,'--limit','8']
    if operation=='rebuild':
        command.append('--reuse-evidence')
    process=subprocess.run(command,cwd=root)
    database=root/'data'/'evidence.sqlite'
    if not database.exists():
        raise RuntimeError('Research did not create or restore a database')
    with sqlite3.connect(str(database)) as db:
        row=db.execute('SELECT status,details FROM runs WHERE company=? ORDER BY id DESC LIMIT 1',(company,)).fetchone()
        publication=db.execute('SELECT id FROM primers WHERE company=? ORDER BY id DESC LIMIT 1',(company,)).fetchone()
    if not row or row[0] not in ('succeeded','degraded') or not publication:
        raise RuntimeError('Cloud research failed; prior publication alone is not a successful refresh')
    if row[0]=='degraded':
        env=dict(os.environ,ALERT_MODE='degraded-source-coverage')
        subprocess.run([sys.executable,'scripts/cloud_alert.py'],cwd=root,env=env,check=True)
    elif process.returncode != 0:
        raise RuntimeError('Unexpected nonzero exit despite successful run state')
    print(json.dumps({'research_status':row[0],'publication_present':True,
                      'coverage_alert_created':row[0]=='degraded','details':json.loads(row[1])},indent=2))


if __name__=='__main__':
    main()