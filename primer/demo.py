"""Offline fixtures: deliberately fictional, never represented as real research."""
import json

from .models import contradictions, validate_claim, validate_primer
from .pipeline import change_summary, locked
from .render import render
from .store import Store, digest, now


def fixture_claim(statement="The fictional company reported cloud revenue of 42 billion dollars.", **overrides):
    claim = {"statement": statement, "quote": statement, "metric": "cloud revenue", "value": "42", "unit": "USD billion",
             "period": "fictional quarter", "scope": "fictional cloud division", "published_at": "",
             "kind": "fact", "authority": "primary", "direct": True, "incentives": "Issuer has promotional incentives.",
             "trust_reason": "Synthetic direct issuer statement; demonstrates a rule, not real credibility.",
             "impact": "high", "durable": True, "question_relevant": True,
             "relevance_reason": "Cloud economics would affect the durability of the business."}
    claim.update(overrides)
    return claim


def demo(company, root):
    with locked(root):
        store = Store(root)
        try:
            marker = store.root / "DEMO_ONLY"
            if not marker.exists() and (store.rows("SELECT id FROM sources") or store.rows("SELECT id FROM runs")):
                raise ValueError("Refusing to mix synthetic fixtures with an existing live data directory")
            marker.write_text("Synthetic fixtures only. Do not use for live research.\n")
            fixtures = [
                fixture_claim(),
                fixture_claim("An independent fictional analyst estimated cloud revenue at 39 billion dollars.", value="39", authority="expert",
                              incentives="Independent commentator; methodology not verified.", trust_reason="Synthetic expert estimate, weaker than a direct reported metric."),
                fixture_claim("The fictional company bundles productivity subscriptions with enterprise distribution.",
                              metric="distribution", value="", unit="", period="", scope="company"),
                fixture_claim("A fictional competitor argued that agents could reduce demand for software seats.",
                              metric="seat pricing risk", value="", unit="", period="", scope="productivity", kind="opinion", authority="secondary"),
                fixture_claim("The fictional company did not disclose revenue concentration for its model partner.",
                              metric="partner concentration", value="", unit="", period="", scope="cloud"),
                fixture_claim("A fictional engineering note describes routing enterprise workloads across multiple model providers.",
                              metric="model optionality", value="", unit="", period="", scope="cloud"),
            ]
            for index, claim in enumerate(fixtures):
                source = store.source(company, "https://example.com/synthetic-source-" + str(index),
                                      "Synthetic fixture " + str(index + 1), "OFFLINE SYNTHETIC DEMO — not discovered")
                text = "SYNTHETIC TEST DOCUMENT. " + claim["quote"] + " No statement in this fixture describes a real company."
                doc = store.document(source["id"], text)
                validate_claim(claim, text)
                store.add_claim(doc["id"], claim)
                store.execute("UPDATE documents SET extracted=1 WHERE id=?", (doc["id"],))
            claims = store.evidence(company)
            ids = [c["id"] for c in claims]
            primer = {"company": company, "identity": "Fictional demonstration using the requested company label; no entity verification performed.",
                      "overview": "The synthetic evidence illustrates a business combining cloud economics and enterprise software distribution. It is not a factual account of this company.",
                      "overview_claims": [ids[0], ids[2]],
                      "sections": [
                          {"heading": "Could agents undermine seat-based software economics?",
                           "assessment": "The fictional distribution advantage offers a potential defense, while the competitor's argument illustrates a seat-pricing risk. Neither establishes the outcome.",
                           "supporting": [ids[2]], "opposing": [ids[3]],
                           "unknowns": ["What would measured customer adoption and spending show?"], "watch": ["Check actual pricing changes and customer retention."]},
                          {"heading": "How exposed is cloud growth to a model partner?",
                           "assessment": "The synthetic disclosure gap prevents a concentration estimate. Conflicting revenue figures should not be averaged; the direct issuer figure is provisionally preferred.",
                           "supporting": [ids[0], ids[4]], "opposing": [ids[1]],
                           "unknowns": ["What share of contracted demand is attributable to the partner?"], "watch": ["Look for a disaggregated concentration disclosure."]},
                          {"heading": "What leverage survives a change in model leadership?",
                           "assessment": "The fictional routing note suggests technical flexibility, but it does not establish bargaining power or attractive economics.",
                           "supporting": [ids[5]], "opposing": [],
                           "unknowns": ["What are the switching costs and contractual restrictions?"], "watch": ["Seek opposing evidence and independently verified workload economics."]},
                      ], "coverage_gaps": ["All evidence is synthetic; no real investment conclusion is supported.",
                                           "Management, financial statements, competitors and live source coverage have not been researched."]}
            validate_primer(primer, claims, company)
            previous = store.latest(company)
            primer.update({"demo": True, "created_at": now(), "evidence_ids": ids, "fingerprint": digest(json.dumps(ids)),
                           "conflicts": contradictions(claims), "review": {"approved": False, "issues": ["Synthetic demo; no model review executed."]}})
            primer["changes"] = change_summary(previous, claims, primer)
            store.execute("INSERT INTO primers(company,created_at,fingerprint,body) VALUES(?,?,?,?)",
                          (company, now(), primer["fingerprint"], json.dumps(primer)))
            store.execute("INSERT INTO runs(company,started_at,finished_at,status,details) VALUES(?,?,?,?,?)",
                          (company, now(), now(), "demo", json.dumps({"synthetic": True, "api_calls": 0})))
            path = render(store, company)
            restore = store.verify_restore()
            return {"html": str(path), "synthetic": True, "restore": restore}
        finally:
            store.close()