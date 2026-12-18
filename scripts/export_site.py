"""Export a report-only static site: no raw snapshots, logs, evaluation labels or secrets."""
import argparse
import html
import json
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit


def esc(value):
    return html.escape(str(value), quote=True)


def export(data, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(Path(data)/'evidence.sqlite'))
    db.row_factory = sqlite3.Row
    try:
        publications = db.execute('SELECT p.* FROM primers p JOIN (SELECT company,MAX(id) AS id FROM primers GROUP BY company) latest ON p.id=latest.id ORDER BY p.company').fetchall()
        links = []
        for row in publications:
            primer = json.loads(row['body'])
            if primer.get('demo'):
                continue
            rejected = {r[0] for r in db.execute('SELECT claim_id FROM claim_reviews WHERE accepted=0')}
            referenced = set(primer['overview_claims']) | {i for section in primer['sections'] for i in section['supporting']+section['opposing']}
            withheld = bool(rejected & referenced)
            claims = {r['id']: dict(r) for r in db.execute('SELECT c.id,c.body,s.url,s.title FROM claims c JOIN documents d ON c.document_id=d.id JOIN sources s ON d.source_id=s.id WHERE s.company=?', (row['company'],))}
            from hashlib import sha256
            slug = sha256(row['company'].casefold().encode()).hexdigest()[:12]
            filename = 'company-' + slug + '.html'
            links.append((row['company'], filename))
            if withheld:
                message='<h1>'+esc(row['company'])+'</h1><div class="notice">Report temporarily withheld: a later evidence audit identified a claim requiring correction. Historical evidence is preserved privately. A replacement must pass citation, numerical and model review before publication.</div>'
                (destination/filename).write_text(page(row['company'],message),encoding='utf-8')
                continue

            def refs(ids):
                return ' '.join('<a class="cite" href="#source-' + str(i) + '">[' + str(i) + ']</a>' for i in ids if i in claims)

            content = '<div class="eyebrow">Investor research · evidence-first</div><h1>' + esc(row['company']) + '</h1>'
            content += '<p class="meta">Published ' + esc(primer['created_at']) + ' · AI-assisted research · not a buy/sell recommendation</p>'
            content += '<div class="notice">This is a model-reviewed research aid, not independently verified investment advice. Unknowns and coverage gaps are part of the report.</div>'
            content += '<h2>Five-minute overview</h2><p class="lead">' + esc(primer['overview']) + ' ' + refs(primer['overview_claims']) + '</p>'
            content += '<h2>The questions that matter</h2>'
            all_ids = set(primer['overview_claims'])
            for section in primer['sections']:
                ids = section['supporting'] + section['opposing']
                all_ids.update(ids)
                content += '<article><h3>' + esc(section['heading']) + '</h3><p>' + esc(section['assessment']) + '</p>'
                content += '<div class="grid"><div><h4>Supporting references</h4>' + refs(section['supporting']) + '</div><div><h4>Contrary references</h4>'
                content += refs(section['opposing']) if section['opposing'] else '<p>No direct counterevidence included; treat this as a gap.</p>'
                content += '</div></div><div class="grid"><div><h4>What remains unknown</h4><ul>' + ''.join('<li>'+esc(x)+'</li>' for x in section['unknowns']) + '</ul></div>'
                content += '<div><h4>What to watch</h4><ul>' + ''.join('<li>'+esc(x)+'</li>' for x in section['watch']) + '</ul></div></div></article>'
            content += '<h2>Coverage gaps</h2><ul>' + ''.join('<li>'+esc(x)+'</li>' for x in primer['coverage_gaps']) + '</ul>'
            changes = primer.get('changes', {})
            content += '<h2>Changes in this publication</h2><p>' + str(len(changes.get('new_claims', []))) + ' new evidence items; ' + str(len(changes.get('changed_sections', []))) + ' changed assessments.</p>'
            for change in changes.get('new_claims', [])[:10]:
                if change['id'] in claims:
                    all_ids.add(change['id'])
                    content += '<p>'+esc(change['statement'])+' '+refs([change['id']])+'<br><small>Why it matters: '+esc(change['why_it_matters'])+'</small></p>'
            if changes.get('removed_or_superseded_ids'):
                content += '<p>'+str(len(changes['removed_or_superseded_ids']))+' previous references were removed from the synthesis or superseded. Historical versions remain in the private evidence ledger.</p>'
            content += '<h2>Source references</h2><p>Original documents are linked below. Raw snapshots and internal logs remain private.</p><ol>'
            for identity in sorted(all_ids):
                if identity not in claims:
                    continue
                claim = claims[identity]
                body = json.loads(claim['body'])
                url = claim['url']
                if urlsplit(url).scheme not in ('http', 'https'):
                    continue
                content += '<li id="source-'+str(identity)+'"><span class="cite">['+str(identity)+']</span> <a href="'+esc(url)+'" rel="noopener noreferrer">'+esc(claim['title'])+'</a><br><small>Period: '+esc(body['period'] or 'not specified')+' · Type: '+esc(body['kind'])+'</small></li>'
            content += '</ol>'
            (destination/filename).write_text(page(row['company'], content), encoding='utf-8')
        if not links:
            raise ValueError('No accepted non-demo report available for publication')
        home = '<div class="eyebrow">Fieldnotes</div><h1>Investor primers</h1><p class="lead">Business economics, open questions, and the evidence that could change your mind.</p>'
        home += ''.join('<article><h2><a href="'+name+'">'+esc(company)+'</a></h2><p>Read the overview, competing evidence and unresolved questions.</p></article>' for company,name in links)
        (destination/'index.html').write_text(page('Investor primers', home), encoding='utf-8')
        (destination/'.nojekyll').write_text('')
        return {'reports': len(links), 'destination': str(destination)}
    finally:
        db.close()


def page(title, content):
    style = 'body{margin:0;background:#faf8f3;color:#182d40;font:17px/1.7 system-ui,sans-serif}main,header,footer{max-width:1000px;margin:auto;padding:30px}header{border-bottom:1px solid #ddd}h1,h2,h3{font-family:Georgia,serif;line-height:1.2}h1{font-size:56px;font-weight:400}h2{margin-top:40px}h3{font-size:26px}a{color:#285c50}.eyebrow{letter-spacing:.12em;text-transform:uppercase;font-size:12px}.meta,small{color:#627181}.lead{font-size:21px}.notice{background:#fff1d5;padding:16px;border-left:4px solid #b77c28}article{background:#fffefb;border:1px solid #dfded6;padding:26px;margin:22px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:25px}.cite{font-size:13px}li{margin-bottom:12px;overflow-wrap:anywhere}footer{border-top:1px solid #ddd;font-size:13px}@media(max-width:650px){.grid{grid-template-columns:1fr}main,header,footer{padding:20px}h1{font-size:40px}}'
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>'+esc(title)+' · Fieldnotes</title><style>'+style+'</style></head><body><header><a href="index.html">FIELDNOTES / INVESTOR RESEARCH</a></header><main>'+content+'</main><footer>AI-assisted research. Check original disclosures before relying on any conclusion. No raw research data or credentials are hosted here.</footer></body></html>'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.data, args.output), indent=2))