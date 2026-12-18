# Fieldnotes — evidence-first investor research

A company-name-to-primer research system with a private control panel, a public report-only website, versioned evidence, explicit judgment rules, model review, and scheduled cloud workflows.

**Public reports:** `https://deniz1998.github.io/investor-primer-site/`

**Private application repository:** `Deniz1998/investor-primer`

**Public HTML-only repository:** `Deniz1998/investor-primer-site`

The application uses the **Python standard library only**. Development is on macOS/Python 3.9; cloud tests run on Linux/Python 3.12. Windows is not supported because writer locking uses `fcntl`. GitHub CLI authentication is required for cloud controls. No Node package installation is required; Node and Chrome are only used by the optional browser smoke test.

> This is AI-assisted research, not a buy/sell recommendation. Model approval and exact-quotation checks do not establish independent factual correctness. Coverage gaps, failed runs and quarantined claims are retained rather than concealed.

## 1. Open the private control panel

Double-click:

```text
/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/launch-panel.command
```

Or run:

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m primer panel --open
```

The panel binds to **127.0.0.1:8002 only**. The command opens a local session URL containing a random token in the URL fragment. The browser removes the fragment and retains the token in session storage. Do not share the launch URL or expose this server through a tunnel. If a server already occupies the port, stop the earlier panel with Ctrl-C or choose `--port 8003`.

### Panel screens

| Screen | What it does |
|---|---|
| **Overview** | Latest company primer, evidence counts, coverage gaps, changes and citation drill-down |
| **Research** | Start from a company name, refresh research, rebuild from saved evidence, sync cloud state |
| **Sources** | Search discovered URLs, inspect health/discovery rationale, disable or enable a source in cloud state |
| **Evidence ledger** | Search claims and exact passages; inspect units, periods, scope, trust, incentives, revisions and quarantine |
| **Decisions** | Inspect trust/relevance rules, comparable numerical disagreements and publication history |
| **Runs & costs** | Read research outcomes, panel jobs, usage estimates and unresolved reservations |
| **Your evaluation** | Enter independent trust/relevance and disagreement labels, save locally, score only when completed |
| **Cloud & operations** | Check schedule/run status, inspect alerts, synchronize state, run local audits/restoration checks or cloud injection tests |

Paid research actions require explicit browser confirmation. Every action has visible status; cloud jobs expose their current workflow step and a run link. A dispatched job continues even if the browser or local panel closes. Check Cloud before retrying an interrupted panel job.

### Important: one research authority

**After cloud handoff, GitHub Actions owns the research database and budget ledger.** The panel downloads a verified private snapshot for inspection; it does not make paid local research calls against a divergent database.

- Cloud refresh/rebuild/source actions share one workflow concurrency group.
- The panel prevents a second local action while one is running and rejects dispatch when it sees an active cloud run.
- Snapshot downloads are checked for unsafe archive paths, symlinks, database integrity and document checksums before switching the active snapshot.
- Human labels live separately from snapshots and survive synchronization.
- Costs shown in the panel reflect its last synchronized artifact, not live provider billing.

Local inspection state is stored under:

```text
/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/panel-state/
```

That directory is Git-ignored. It contains snapshot generations, panel jobs and your evaluation labels. Keep it private and backed up. Old snapshot generations are retained; remove unneeded generations manually only after verifying the active pointer and retaining any required audit history.

## 2. Public website versus private system

The public website is **static investor-facing output**: overview, questions, assessments, supporting/opposing references, unknowns, watch items, changes and original-source links.

It contains **no API keys, source snapshots, private logs, evaluation labels or confidential assignment text**. The private application produces this HTML and pushes it through a deploy key scoped to the separate report repository.

A later semantic audit can quarantine evidence used by a published report. In that case, the public exporter replaces the report with a correction notice until a new report passes validation/review. Prior records remain in the private evidence history.

## 3. Architecture

```text
Company name
  → search discovery / focused gap searches
  → source selection and health tracking
  → bounded public-document fetch
  → immutable snapshots and versioned SQLite records
  → structured claim extraction + exact-passage/numeric checks
  → trust / disagreement / relevance rules
  → analyst draft → local validation → reviewer → bounded correction
  → accepted primer + changes + source references
  → private state artifact + public HTML-only website
```

### Discovery and collection

- URLs come from search tool source annotations, not a hand-picked company list.
- Deep research uses question-specific searches and a model-selected reading list that seeks independent, competitor, newsletter, interview and engineering evidence.
- Retrieval supports accessible HTML/plain text, not authenticated sources, PDF parsing, audio transcription or JavaScript browser rendering.
- Documents retain normalized text and original markup. Content hashes prevent duplicate ingestion and preserve original snapshots.
- Long documents use relevant verbatim windows, bounded to 60,000 characters; extraction does not see the entire document in every case.
- Source failures, disablement and a conservative quiet-feed heuristic trigger alternative discovery. Static historical filings are not retired simply for remaining unchanged.

### The three judgment decisions

**Trust:** opinion is `interpretation`; a direct primary fact is `primary-evidence`; a direct expert fact is `expert-evidence`; otherwise it `needs-corroboration`. Tiers are not probabilities. Authority/directness annotations are model-produced and need evaluation.

**Disagreement:** compare matching metric, period, unit and scope. Equivalent numeric formats agree. A unique available primary claim is provisionally preferred; otherwise the conflict stays unresolved. No averaging, silent conversions or claim that string matching is a financial ontology.

**Relevance:** include high-impact claims, or medium-impact claims that are durable or question-relevant. Keep omitted claims in the ledger. Synthesis is bounded to 110 claims selected round-robin across domains; domain diversity alone does not prove independent origin.

### Publication and corrections

The analyst writes only from stored evidence. A separate reviewer request checks semantic support, uncertainty, required questions and competing evidence. The local gate independently checks company identity, claim references, supersession, quarantine and numeric-token support. Initial drafts and reviewer revisions have bounded repair attempts; failure preserves the last accepted report.

Semantic spot checks are recorded separately. Rejected claims are quarantined, not deleted. Historical failure records are part of the demonstration: passing a later regression does not erase an earlier failed live test.

## 4. Long-request reliability and spending

The configured live research model is GPT-6.3 Astra with high reasoning effort. Earlier GPT-5.4 mini runs remain in the usage and failure history. Model selection is configurable; verify availability/rates before changing it.

- All live requests use background Responses API execution.
- Response IDs are persisted before polling; transient GET polling errors are retried with limits.
- Same-day request fingerprints support resume and completed-result caching.
- Ambiguous POST failures are not automatically repeated; their budget reservations remain unresolved.
- Background mode has provider retention implications even with `store=false`; only public research inputs should use this path.
- Cached results retain final structured outputs/search annotations, not hidden reasoning.

Default project controls reserve **$20 of the $100 project budget**. The guard accounts for estimated completed usage plus unresolved reservations and refuses another request when its reservation would cross the spend ceiling. Per-run call/output/search limits also apply.

**This is not a provider-enforced invoice cap.** Check actual billing and set provider-side limits. Costs from an ambiguous failed request may be unknown. Reservations are not confirmed charges. Do not run competing local/cloud research ledgers after handoff.

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m primer costs
python3 scripts/status_report.py
```

These commands describe local state; after cloud handoff, use the synchronized panel for current cloud results.

## 5. Cloud operations

The refresh workflow is:

```text
/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/.github/workflows/refresh.yml
```

It runs every six hours at minute 17 UTC **only when repository variable `LIVE_ENABLED=true`**. Verify the actual variable and recent runs; configuration alone is not evidence of unattended operation.

Each refresh:

1. Checks out code and runs tests.
2. Restores the latest retained `primer-state` artifact, or the explicit private bootstrap release on first handoff.
3. Performs real research with the cloud credentials and persistent budget ledger.
4. Audits the publication and verifies database restoration.
5. Retains state/snapshots and report artifacts, including diagnostics after failed research when safe.
6. Pushes sanitized HTML to the report repository.
7. Creates an assigned private issue for failures or degraded source coverage; an optional webhook can also deliver alerts.

Degraded coverage is different from failed publication. A valid report with inaccessible sources can complete the workflow **only after emitting a coverage alert**. An older publication cannot mask a failed new research run.

The hourly watchdog checks the actual `Refresh` step, not merely a green test/alert workflow. It shares GitHub infrastructure; an external heartbeat endpoint remains preferable for independently detecting platform-wide missed runs.

### Manual cloud operations

Use the panel or GitHub Actions. Available modes:

- `refresh`: discovery, collection, synthesis/review and publication.
- `rebuild`: synthesis/review from saved evidence.
- `source-disable` / `source-enable`: persistent source control, scoped to the selected company and source ID; refresh afterward.
- `injection-check`: bounded paid adversarial smoke test.
- `validate`: audit and restore verification without research.
- `publish`: republish accepted reports without research.
- `alert-test`: create a private test alert issue.

State artifacts expire after 30 days. Keep independent backups. Once the first state artifact exists, remove `BOOTSTRAP_RELEASE_TAG` so artifact expiry cannot silently revert the live budget/evidence history to the initial bootstrap.

### Secrets and variables

Private repository secrets: `OPENAI_API_KEY`, `REPORT_DEPLOY_KEY`; optional `ALERT_WEBHOOK_URL`, `HEARTBEAT_URL`.

Variables: `OPENAI_MODEL`, pricing rates, `REPORT_REPOSITORY`, `LIVE_ENABLED`; optional `COMPANY`. Bootstrap variables should be temporary.

For local development, the CLI loads the Git-ignored project-root `.env`; existing shell values win. File location:

```text
/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/.env
```

Use one `KEY=value` per line, optional whole-value quotes, separate-line comments, and permissions `600`. No shell expansion or command execution is supported. Never paste credentials into chat, screenshots or source control. The panel does not need access to the API key; it uses authenticated `gh` operations.

## 6. Evaluation and demonstration

### Automated tests

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m unittest discover -s tests -v
python3 -m compileall -q primer scripts tests
node --check /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/primer/panel_assets/app.js
```

Tests cover ingestion/revision/reversion, exact passages, numeric citations, semantic quarantine, background polling/resume, budget reservations, safe state transfer, source failures, company isolation, publication review, cloud alerts/watchdog, panel token/origin/host checks, paid confirmation, snapshot validation and independent-label persistence.

The optional dependency-free Chrome smoke test checks all panel tabs, filtering, citation drill-down, mobile width and JavaScript exceptions. It triggers **no paid research actions**. It expects a running panel whose launch output is retained privately in the panel-state server log:

```sh
node /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/scripts/browser_smoke.mjs
```

### Human evaluation

The panel provides blind packets for **trust/relevance** and **disagreement** judgments. Read original passages, enter your own labels/rationales, then request scoring. The scorer rejects incomplete labels and displays actual errors.

The included synthetic evaluation cases are AI-authored implementation smoke tests, **not independently worked reference answers**. Live model audits are also not human ground truth. Your personal report and no-AI defense must remain yours.

### Demonstration materials

- `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/docs/demo-runbook.md`
- `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/docs/requirements.md`
- `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/docs/engineering-decisions.md`
- `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/docs/personal-report-guide.md`

Show the public primer first, then the private panel. Demonstrate citation provenance, an unresolved question, source disablement, a company switch, a real cloud run, an alert and restoration. Long jobs can take minutes; show their actual progress and distinguish completed history from the current run.

## 7. Local development and offline demo

Do not run paid local research against stale state after cloud handoff. The following commands are for development or a deliberate isolated environment with its own budget accounting.

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data demo --company Microsoft
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data serve --port 8000
```

The offline demo is explicitly synthetic and rejected by live research. It is not the public research website.

Useful developer commands include `run --deep`, `research --focus`, `run --reuse-evidence`, `audit`, `restore-check`, `injection-check`, `status`, `source`, `costs`, `human-packet`, `disagreement-packet`, and their scorers. Run `python3 -m primer --help` for the full interface.

## 8. Security and limitations

- Panel access: loopback only, random session token, Host/Origin checks, JSON-only bounded mutations, no arbitrary shell endpoint, escaped rendering and restrictive CSP. No remote multi-user authentication is provided. Do not expose this development server publicly.
- Secrets remain server-side or in GitHub secrets. State/report packaging excludes `.env`, SSH keys and process files. Human labels stay outside synchronized cloud snapshots.
- Retrieval checks public addresses and redirects, but does not pin connections to resolved IPs. Use a sandboxed egress proxy for a privileged production deployment.
- No paywall bypass, authenticated X connector, audio transcription, PDF extraction or JavaScript browser fetcher. Podcast descriptions are not full transcripts.
- Model review can be wrong; numerical-token support is not accounting validation. No exhaustive financial ontology, source-lineage graph or qualitative contradiction engine exists.
- Source diversity is sought dynamically but not guaranteed. Publication dates and reporting periods are distinct from retrieval freshness.
- Source snapshots may be copyrighted or contain personal data; keep them private and respect source terms. The public exporter publishes derived report text and links, not raw documents.
- No autonomous prompt tuning or agent self-modification. Improvements are code-reviewed changes with retained regression tests.

## 9. Primary documentation consulted

```text
https://developers.openai.com/api/docs/guides/background
https://developers.openai.com/api/docs/guides/tools-web-search
https://developers.openai.com/api/docs/guides/structured-outputs
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages
https://docs.python.org/3/library/http.server.html
```

The comprehensive final report should be written after the final cloud/panel acceptance checks, using actual run IDs, costs, failures and design trade-offs rather than assumed outcomes.