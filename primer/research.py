"""Close a named evidence gap without restarting research or changing publication gates."""
import json
from .llm import OpenAIClient
from .network import public_url, fetch_document
from .pipeline import locked, extract, canonical_url, select_sources
from .store import Store, now, write_json


def research(root, company, focus, limit=8):
    if not 1 <= limit <= 16:
        raise ValueError('Gap research limit must be 1–16')
    with locked(root):
        store = Store(root)
        report = {'company': company, 'focus': focus, 'at': now(), 'sources': [], 'warnings': []}
        try:
            client = OpenAIClient(root)
            blocked = [s['url'] for s in store.sources(company) if s['disabled'] or s['failures'] >= 2]
            found = client.discover(company, blocked, focus=focus)
            candidates = []
            seen = set()
            for item in found:
                url = canonical_url(item['url'])
                if url in seen:
                    continue
                seen.add(url)
                try:
                    public_url(url)
                    candidates.append(store.source(company, url, item['title'], 'Focused search: '+focus))
                except (ValueError, OSError) as exc:
                    report['warnings'].append(str(exc))
            selected = select_sources(client, company, candidates, [focus], min(len(candidates), limit+4))
            successes = 0
            for source in selected:
                if successes >= limit:
                    break
                try:
                    text, raw = fetch_document(source['url'])
                except Exception as exc:
                    store.fail_source(source['id'], str(exc))
                    report['warnings'].append(source['url']+': '+str(exc))
                    continue
                doc = store.document(source['id'], text, raw)
                if doc['extracted']:
                    report['sources'].append({'id': source['id'], 'url': source['url'], 'status': 'existing evidence reused'})
                    successes += 1
                    continue
                claims, rejected = extract(client, company, source, text)
                for claim in claims:
                    store.add_claim(doc['id'], claim)
                if claims or not rejected:
                    store.execute('UPDATE documents SET extracted=1 WHERE id=?', (doc['id'],))
                report['sources'].append({'id': source['id'], 'url': source['url'], 'claims': len(claims), 'rejected': rejected})
                successes += 1
            report['status'] = 'completed' if successes else 'no usable documents'
            return report
        finally:
            write_json(store.root/'gap-research.json', report)
            store.backup()
            store.close()