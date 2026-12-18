"""Read-only operational progress: no model calls, no credentials, no state mutation."""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from primer.budget import Budget


def report(root):
    root=Path(root)
    output={'budget':Budget(root).summary()}
    for name in ('completion-stages','cloud-handoff'):
        path=root/(name+'.json')
        if path.exists():
            output[name]=json.loads(path.read_text())
    path=root/'live-checks.json'
    if path.exists():
        checks=json.loads(path.read_text()).get('checks',{})
        output['live_checks']={
            'injection':checks.get('injection'),
            'semantic_errors':checks.get('semantic_audit',{}).get('errors'),
            'source_removal':checks.get('source_removal'),
            'company_switch':checks.get('company_switch')}
    if (root/'evidence.sqlite').exists():
        with sqlite3.connect('file:'+str((root/'evidence.sqlite').resolve())+'?mode=ro',uri=True) as db:
            db.row_factory=sqlite3.Row
            output['latest_runs']=[dict(r) for r in db.execute('SELECT id,company,status,started_at,finished_at FROM runs ORDER BY id DESC LIMIT 4')]
            output['counts']={table:db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('sources','documents','claims','primers')}
    return output


if __name__=='__main__':
    print(json.dumps(report(Path(__file__).resolve().parents[1]/'data'),indent=2))