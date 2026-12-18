# Personal report: Fieldnotes investor primer

*Drafted with AI assistance from run logs, stored evidence and repo documentation. Sections marked **[TO COMPLETE]** require my own independent judgment and are not filled in by the assistant.*

## 1. Customer and priorities

The customer is a portfolio manager with about an hour who wants a company's business economics, its open questions, and the evidence that could change their mind. Each primer therefore leads with an overview, then the required questions, each with supporting and opposing evidence, followed by unknowns, watch items and changes since the last version. I deliberately left out buy/sell recommendations and any statement that cannot be traced to a stored source passage. Gaps are shown to the reader rather than smoothed over: the Microsoft source-selection record lists, for example, that no source establishes Azure growth excluding OpenAI, that no dedicated research compares Claude Code with GitHub Copilot, and that counterparty commitments (minimum purchases, cancellation terms) remain unverified.

## 2. How it works

A company name triggers search discovery and focused gap searches; URLs come from search annotations rather than a hand-picked list. A fetcher stores accessible public HTML or plain text as immutable, hash-addressed snapshots in versioned SQLite. Structured extraction attaches an exact quotation, unit, period and scope to each claim, and mechanical checks verify the quotation and numeric tokens. Three rules then decide what reaches the reader:

- **Trust:** opinion is `interpretation`; a direct primary fact is `primary-evidence`; a direct expert fact is `expert-evidence`; everything else `needs-corroboration`. Tiers are not probabilities, and the authority and directness annotations are model-produced.
- **Disagreement:** compare only claims with matching metric, period, unit and scope. Never average. A unique primary claim is provisionally preferred; otherwise the conflict stays unresolved.
- **Relevance:** include high-impact claims, or medium-impact claims that are durable or relevant to a required question. Synthesis is capped at 110 claims chosen round-robin across domains.

An analyst model writes only from stored claim IDs. A local gate checks company identity, references, supersession, quarantine and numeric support; a separate reviewer request checks semantic support and counter-evidence. Failure preserves the last accepted report. Accepted reports go to a private state artifact and, as sanitized HTML, to a public report-only repository through a deploy key scoped to that repository. Refreshes run on GitHub Actions every six hours when `LIVE_ENABLED=true`, with an hourly watchdog that checks the actual Refresh step; failures and degraded coverage open private issues.

## 3. Where it was wrong

- **Numeric claims rejected.** The quarantine log shows claims rejected with the reason "Numeric claim is not supported by its passage," for example a Microsoft Azure blog headline ("Azure Cobalt 200 VMs now available…", dated November 17) and a quarterly results press-release statement. The gate was doing its job, but it is conservative: it checks numeric tokens, not accounting meaning. Earlier it also mistook bracketed citation IDs for figures; a regression test now validates reference IDs separately.
- **Rejected drafts and revisions.** Both an initial Microsoft draft and a reviewer revision were rejected and retained (`rejected-draft.json`, `rejected-revision.json`) rather than published. Both contained the headline claim of $625 billion in commercial backlog with secondary reporting attributing 45% to OpenAI, the kind of figure the gate and reviewer must scrutinise.
- **Failed cloud run 50336446197.** It opened alert issue #2 and was superseded by successful run 50336932223 minutes later. I kept the issue's history rather than deleting it, then closed it. **[TO COMPLETE: root cause from `gh run view 50336446197 --log-failed` and the change I made.]**
- **Degraded coverage.** The successful run reported research status `degraded`, raised a coverage alert, and quarantined claim 2. The report still published, with the gap disclosed. Passing the audit (338 claims, no mechanical failures, 12 domains with claims) shows the report is well formed, not that it is correct.
- **Foreground requests** disconnected after about a minute, which is why all live calls use background execution with persisted response IDs.

## 4. Models and alternatives

Live research uses GPT-6.3 Astra with high reasoning effort. Earlier GPT-5.4 mini runs remain in the usage and failure history. The larger model improved extraction and review, but issuer-heavy evidence still could not answer counterparty and competitor questions. Rather than only increasing model size, I added targeted gap searches, a model-selected reading list that seeks independent, competitor, newsletter, interview and engineering sources, and explicit gap reporting. A stronger model is not proof of correctness: model review is not independent human verification, and exact-quote checks do not establish semantic entailment.

## 5. Costs and operations

The audit of successful run 50336932223 records estimated spend of **$39.75**, **$18.00** of unresolved budget reservations, and **$57.75** accounted overall across **104 API attempts**. These are estimates and conservative reservations, not provider billing. They also exceed the "$20 reserve" wording in the README, which describes a guard against the $100 project budget, not a spending target. The API key later reached its configured spend limit. **[TO COMPLETE: actual figure from the OpenAI billing dashboard.]**

Operational evidence:
- Run 50336932223 completed every step: tests, state restore, live-configuration validation, refresh, publication audit, restore verification, state and report retention, and publication.
- The panel synchronized artifact 17245856168 and verified snapshot checksums.
- The public site lists the Adobe and Microsoft primers.
- Scheduling is deliberately off (`LIVE_ENABLED=false`); **no unattended scheduled run has been observed**, so I make no claim of unattended operation. The bootstrap release variable was removed after the first retained state artifact, and the two alert issues were reviewed and closed.

## 6. A judgment I made

**[TO COMPLETE]** Choose one real claim from the evidence ledger (for example the OpenAI share of commercial backlog). Quote the source passage, state my own trust label and reasoning before looking at the system's label, then explain where I agreed or disagreed with it.

## 7. Evaluation

**[TO COMPLETE]** Report my blind trust/relevance and disagreement labels, the scores, and the actual errors. The synthetic cases in the repository are AI-authored smoke tests, not independently worked reference answers, and model audits are not human ground truth.

## 8. What I would build next

Prioritised by limits I encountered: (1) PDF and transcript retrieval, since podcast descriptions are not interviews and filings are often PDFs; (2) semantic verification beyond a single model reviewer; (3) a source-lineage graph, because domain diversity does not prove independent origin; (4) an external heartbeat to detect missed scheduled runs outside GitHub; (5) a provider-side hard spend cap instead of an in-code guard.
