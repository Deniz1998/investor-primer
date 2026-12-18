"""Recover previously discovered redirect failures and retest publication with one source disabled."""
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from primer.config import load_env
from primer.llm import OpenAIClient
from primer.network import fetch_document
from primer.pipeline import extract,locked,run
from primer.store import Store,now,write_json
from primer.verification import audit,disagreement_packet


def main():
    load_env()
    root=Path(__file__).resolve().parents[1]/'data'
    report={'at':now(),'scope':'Regression after original live source-removal failure; original failure retained.',
            'recovered_sources':[]}
    try:
        with locked(root):
            store=Store(root)
            client=OpenAIClient(root)
            try:
                sources=store.rows("SELECT * FROM sources WHERE company=? AND disabled=0 AND error LIKE '%308%' LIMIT 3",('Microsoft',))
                for source in sources:
                    try:
                        text,raw=fetch_document(source['url'])
                        doc=store.document(source['id'],text,raw)
                        claims,rejected=extract(client,'Microsoft',source,text)
                        for claim in claims:
                            store.add_claim(doc['id'],claim)
                        store.execute('UPDATE documents SET extracted=1 WHERE id=?',(doc['id'],))
                        report['recovered_sources'].append({'id':source['id'],'url':source['url'],'claims':len(claims),'rejected':rejected})
                    except Exception as exc:
                        report['recovered_sources'].append({'id':source['id'],'error':str(exc)})
                original=json.loads((root/'live-checks.json').read_text())['checks']['source_removal']
                identity=original['source_id']
                source=store.rows('SELECT * FROM sources WHERE id=?',(identity,))[0]
                store.execute('UPDATE sources SET disabled=1 WHERE id=?',(identity,))
                before=len(store.evidence('Microsoft'))
            finally:
                store.close()
        try:
            report['source_removal_regression']=run('Microsoft',root,reuse_evidence=True)
            with locked(root):
                store=Store(root)
                try:
                    report['historical_claims_retained']=len(store.evidence('Microsoft'))>=before
                    report['disabled_state_visible']=any(c['source_id']==identity and c['state']=='unavailable' for c in store.evidence('Microsoft'))
                finally:
                    store.close()
        finally:
            with locked(root):
                store=Store(root)
                store.execute('UPDATE sources SET disabled=? WHERE id=?',(source['disabled'],identity))
                store.close()
        report['final_publication']=run('Microsoft',root,reuse_evidence=True)
        with locked(root):
            report['audit']=audit(root,'Microsoft')
            if not (root/'human-disagreement-packet.json').exists():
                report['disagreement_packet']=disagreement_packet(root,'Microsoft')
            store=Store(root)
            try:
                report['restore']=store.verify_restore()
            finally:
                store.close()
        report['passed']=bool(report['audit']['publication']['validated'] and not report['audit']['mechanical_failures']
                              and report.get('historical_claims_retained') and report.get('disabled_state_visible'))
    except Exception as exc:
        report.update({'passed':False,'error':str(exc)})
        raise
    finally:
        write_json(root/'recovery-verification.json',report)
        print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()