# Submission acceptance checklist

This checklist distinguishes implementation from observed behavior. Consult the private data directory's run logs, `verification.json`, `live-checks.json`, budget journal and GitHub Actions history for evidence. Do not mark an item complete merely because code exists.

| Requirement | Implementation | Acceptance evidence |
|---|---|---|
| Start from a company name | Search discovery, generic questions, company-scoped storage | Live company-switch test with isolated evidence and a reviewed primer |
| Find and maintain sources | Discovery every refresh, targeted gap searches, source selection, failure/quiet-feed rules | Real discovery trace, selected sources and replacement after disabled source |
| Beyond filings/calls | Public newsletters, interviews, engineering and competitor sources requested | Inspect actually fetched sources; search intent alone is insufficient |
| Extract numbers/claims with provenance | Exact passages, units, periods, scope, versioned documents | Mechanical audit plus semantic spot checks and human review |
| Keep revisions | Hash-addressed documents and superseded claim state | Revision/reversion tests and retained original snapshots |
| Restore database | Logical export, SQLite backup, isolated reconstruction and checksums | Successful local and cloud restore checks |
| Tool design | Search, fetch, extraction, claim retrieval, comparison, review and publication gates | Inspect tool boundaries, missing/stale/conflicting states and call traces |
| Injection resistance | Untrusted-data boundary, no extraction tools, structured outputs | Live adversarial fixture; disclose the narrow scope and model used |
| Investor presentation | Cited overview, required questions, counterevidence, unknowns and watch items | Published report, not synthetic demo |
| Scheduled cloud operation | GitHub Actions schedule and persistent state artifacts | Successful real cloud refresh; subsequent actual scheduled executions |
| Failure alerts | Assigned private GitHub issue and optional webhook | Alert issue creation; user confirms notification receipt |
| Trust/disagreement/relevance | Explicit rules and visible decision rationales | Candidate-authored reference labels, scored errors and difficult cases |
| Model choices | Recorded model/settings, prior failures, budget and usage | Explain empirical choices; strongest model is not proof of correctness |
| Costs | Usage estimates, conservative reservations, project guard | Reconcile provider billing; estimates are not invoices |
| Live defense | Source removal, company change, small code change | Rehearse without AI; explain trade-offs and changed requirements |
| Personal report | Candidate's own account of decisions and experience | Must be written by the candidate, not represented as AI-independent work |

## Explicit limitations to disclose

- Model review is not independent human verification. Mechanical quotation checks do not prove semantic entailment.
- Public accessible HTML/plain text only. No authenticated X, audio transcription, JavaScript browser or PDF connector.
- Source categories are sought dynamically, not guaranteed. Podcast descriptions are not full interview transcripts.
- Numeric matching is not a financial ontology. Qualitative disagreements require review; no exhaustive contradiction graph exists.
- GitHub scheduling is best-effort; the independent missed-run heartbeat destination remains user-configured.
- Public website includes only derived report text and source links, not raw evidence snapshots or confidential assignment content.
- Human labels and a personal report cannot be manufactured by the agent while claiming candidate authorship.