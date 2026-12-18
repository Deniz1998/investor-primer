"""Evidence audit and blind human-label packet; no invented independent answers."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from .budget import Budget
from .models import validate_claim, validate_primer, trust, relevant
from .store import Store, now, write_json


def audit(root, company):
    store = Store(root)
    try:
        claims = store.evidence(company)
        failures = []
        for claim in claims:
            row = store.rows('SELECT snapshot FROM documents WHERE id=?', (claim['document_id'],))[0]
            snapshot = json.loads((store.root / row['snapshot']).read_text())
            from .models import CLAIM
            body = {key: claim[key] for key in CLAIM['properties']}
            try:
                validate_claim(body, snapshot['text'])
            except ValueError as exc:
                failures.append({'claim_id': claim['id'], 'error': str(exc)})
        primer = store.latest(company)
        publication = {'present': bool(primer), 'validated': False}
        if primer:
            from .models import PRIMER
            try:
                validate_primer({key: primer[key] for key in PRIMER['properties']}, claims, company)
                publication['validated'] = True
            except ValueError as exc:
                publication['error'] = str(exc)
        domains = sorted({urlsplit(c['url']).hostname for c in claims})
        report = {'at': now(), 'company': company, 'claim_count': len(claims),
                  'mechanical_failures': failures, 'publication': publication,
                  'domains_with_claims': domains, 'budget': Budget(root).summary(),
                  'quarantined_claim_ids': [c['id'] for c in claims if c['state'] == 'quarantined'],
                  'limits': ['Mechanical support is not semantic entailment.',
                             'Domain diversity is not proof of independent origin.',
                             'Human reference answers and personal report remain candidate-authored.']}
        write_json(Path(root) / 'verification.json', report)
        return report
    finally:
        store.close()


def human_packet(root, company):
    store = Store(root)
    try:
        claims = [c for c in store.evidence(company) if not c['superseded']]
        # Omit model labels/rationales so the candidate can make independent judgments.
        selected, domains = [], set()
        for claim in claims:
            domain = urlsplit(claim['url']).hostname
            if domain not in domains:
                selected.append(claim)
                domains.add(domain)
        for claim in claims:
            if claim not in selected:
                selected.append(claim)
            if len(selected) >= 12:
                break
        packet = {'company': company, 'created_at': now(), 'label_provenance': 'UNLABELED — awaiting candidate judgments',
                  'instructions': 'Read original evidence before inspecting model predictions. Record your own trust, relevance, and disagreement decisions and rationale. Do not call these AI-generated labels independent.',
                  'cases': [{'claim_id': c['id'], 'statement': c['statement'], 'quote': c['quote'], 'url': c['url'],
                             'period': c['period'], 'scope': c['scope'],
                             'your_trust_tier': None, 'your_include': None, 'your_rationale': None} for c in selected[:12]]}
        path = Path(root) / 'human-evaluation-packet.json'
        if path.exists():
            raise ValueError('Human evaluation packet already exists; refusing to overwrite your work')
        write_json(path, packet)
        return {'path': str(path), 'cases': len(packet['cases']), 'labeled': False}
    finally:
        store.close()


def score_human_packet(root, path):
    packet = json.loads(Path(path).read_text())
    store = Store(root)
    try:
        by_id = {c['id']: c for c in store.evidence(packet['company'])}
        results = []
        for case in packet['cases']:
            if case['your_trust_tier'] not in ('interpretation', 'primary-evidence', 'expert-evidence', 'needs-corroboration'):
                raise ValueError('Every case requires your independent trust label')
            if type(case['your_include']) is not bool or not case.get('your_rationale'):
                raise ValueError('Every case requires your inclusion decision and rationale')
            claim = by_id[case['claim_id']]
            results.append({'claim_id': claim['id'], 'expected_trust': case['your_trust_tier'], 'actual_trust': trust(claim),
                            'expected_include': case['your_include'], 'actual_include': relevant(claim),
                            'trust_correct': trust(claim) == case['your_trust_tier'],
                            'inclusion_correct': relevant(claim) == case['your_include']})
        if not results:
            raise ValueError('No labeled cases')
        report = {'at': now(), 'scope': 'Human-labeled trust and relevance only; disagreement cases still required.',
                  'cases': len(results), 'trust_accuracy': sum(r['trust_correct'] for r in results)/len(results),
                  'relevance_accuracy': sum(r['inclusion_correct'] for r in results)/len(results),
                  'errors': [r for r in results if not r['trust_correct'] or not r['inclusion_correct']], 'results': results}
        write_json(Path(root) / 'human-evaluation-results.json', report)
        return report
    finally:
        store.close()