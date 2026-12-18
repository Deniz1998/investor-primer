# Fieldnotes — investor primer prototype

## Live implementation update — December 18, 2026

The original prototype notes below describe the first implementation and are superseded by this section where they differ.

- A non-synthetic Microsoft primer has passed numerical/citation validation and a separate model review. It explicitly discloses remaining coverage gaps; model approval is not independent human verification.
- Public report-only site: `https://deniz1998.github.io/investor-primer-site/`. The private application repository is `Deniz1998/investor-primer`; the public site repository contains generated HTML and source links only.
- All live model requests now use background execution with saved response IDs, bounded GET polling retries, same-day request fingerprints and completed-result caching. Ambiguous POST failures are never automatically repeated. Background mode temporarily retains public research inputs at the provider even with `store=false`.
- The selected model is configurable; the live research baseline was upgraded from GPT-5.4 mini to GPT-6.3 Astra with high reasoning effort. Costs, failures and settings remain in private API-event logs. No assertion is made that a stronger model guarantees correctness.
- The budget guard accounts for completed estimated usage plus unresolved reservations, holding back a configured demonstration reserve. Provider billing remains authoritative; previous failed requests may have unknown actual cost.
- Deep runs can read up to 24 documents, select sources against explicit questions, and synthesize up to 110 claims round-robin across domains. Domain diversity does not establish independent origin. Long documents use verbatim topic-relevant windows rather than only the opening text.
- `research --focus` closes a particular evidence gap without restarting collection; `run --reuse-evidence` builds from retained claims without discovery or fetching.
- `audit`, `human-packet`, and `score-human` provide mechanical verification and candidate-label workflows. Unlabeled answers are rejected, not silently fabricated. The candidate must still supply independent disagreement cases and write the personal report.
- Cloud failure alerts can create an assigned issue in the private GitHub repository without a webhook. Issue creation is verified separately from receipt of email/push notifications.
- Cloud bootstrap uses a private release archive with an explicit file allowlist, followed by persistent workflow artifacts. Report publishing uses a deploy key scoped only to the public report repository. No credentials are included in research state artifacts.
- See `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/docs/requirements.md` and `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/docs/personal-report-guide.md` for acceptance evidence and candidate-authored work.

Useful live commands:

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m primer run --company Microsoft --reuse-evidence
python3 -m primer research --company Microsoft --focus 'Independent evidence about customer concentration and competitive threats' --limit 8
python3 -m primer audit --company Microsoft
python3 -m primer human-packet --company Microsoft
python3 -m primer score-human --packet /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data/human-evaluation-packet.json
python3 -m primer costs
python3 scripts/status_report.py
```

The packet command refuses to overwrite an existing packet. The public site omits raw passages to avoid redistributing full source documents; use the private local evidence ledger for detailed audit.

`scripts/status_report.py` reads progress without making API calls or taking the research writer lock. It distinguishes pending stages, failed stages and completed checks. An accepted report can subsequently be withheld if semantic review quarantines a cited claim; the public export then displays a correction notice until a replacement passes review.

For independently labeled disagreements, run `python3 -m primer disagreement-packet --company Microsoft`, inspect the original passages and fill in your decisions, then run `python3 -m primer score-disagreement --packet /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data/human-disagreement-packet.json`. Labels are required; the application will not supply your answers.

A three-hour-scope, evidence-first research application. Python standard library only; no package installation required. Developed and tested on macOS with Python 3.9; the supplied cloud workflow uses Python 3.12 on Linux. Windows is not supported because locking uses `fcntl`.

**Important:** the included demo is synthetic. It is not Microsoft research. A live run requires an OpenAI key and an explicitly selected compatible model. No cloud deployment or real-model evaluation is implied by local tests.

## Open the offline demo

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data demo --company Microsoft
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data serve --port 8000
```

Open `http://127.0.0.1:8000`. The server serves only generated public reports, not the database, raw snapshots or API traces. Stop it with Ctrl-C. The HTML also opens directly from `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data/public/index.html`.

## Run live research

Set `OPENAI_API_KEY` in `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/.env`, through your shell, or through a secret manager. Set `OPENAI_MODEL` to a model available to your account supporting the Responses API, `web_search`, and structured outputs. There is deliberately no assumed model default. The CLI automatically loads the project-root `.env`; existing shell values take precedence. `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/.env.example` lists supported settings. Use one `KEY=value` per line, optionally quote the entire value, and put comments on separate lines. Shell expansion and command execution are not supported. The `.env` file is Git-ignored; keep its permissions at `600` and never share it.

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data run --company Microsoft --limit 10
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data serve
```

Do not put a key in command arguments, source files, or screenshots. Live runs transmit document excerpts to OpenAI. No buy/sell recommendations are produced.

The demo directory is explicitly marked and rejected by live research. Use separate data directories for synthetic and real evidence.

## What is built

1. **Discovery:** OpenAI web search starts from a company name. Source URLs come from returned search sources and citation annotations, not a hard-coded company list. A search runs on each refresh; failed/disabled sources are excluded from replacement discovery. Sources are checked for public HTTP(S) addresses before collection.
2. **Collection:** bounded HTML/plain-text fetches, redirect checks, normalization, content hashes, immutable text/raw snapshots, and idempotent documents. Full text is retained; extraction sees the first 36,000 characters only.
3. **Extraction:** schema-constrained claims with exact evidence passages, units, periods, scope, publication date when known, authority, incentives and relevance rationale. Local validation rejects missing passages and numerical tokens absent from the passage.
4. **Judgment:** explicit deterministic rules for trust tiers, comparable numeric disagreements, and relevance. Source annotations are model-produced and can be wrong; deterministic scoring does not make them ground truth.
5. **Publication:** an analyst drafts from stored claims, a separate reviewer request audits it, and local gates validate references and numeric support. Failed review preserves the last accepted publication. Reviewer and analyst use the same configured model, so correlated errors remain possible.
6. **Presentation:** responsive HTML with overview, open questions, evidence for/against, unknowns, change explanations, versioned evidence, source health and run logs. No chat interface.
7. **Operations:** single-writer lock, persistent run logs, webhook alerts, optional success heartbeat, logical export, SQLite backup, and restore/checksum verification. A six-hour GitHub workflow is supplied but requires deployment and credentials.

## The three decisions

### Which source to trust

Trust labels are inspectable categories, **not confidence probabilities**:

- Opinion → `interpretation`, even if published by the company.
- Direct primary fact → `primary-evidence`.
- Direct expert fact → `expert-evidence`.
- Otherwise → `needs-corroboration`.

The evidence ledger displays the model's authority rationale and the source's incentives. Independent corroboration is discussed by the analyst/reviewer, not automatically established through a source-lineage graph.

### What to believe when evidence disagrees

Numeric comparison requires matching metric, period, unit and scope. Missing dimensions prevent automatic comparison. Equal numeric representations such as `1,000` and `1000.0` agree. One available direct primary claim is provisionally preferred over competitors, with both retained; multiple primary claims leave the disagreement unresolved. No averaging or implicit unit conversion.

Matching uses normalized strings, not a financial ontology. Semantically equivalent metrics may fail to match. Qualitative conflicts rely on the model review and are not comprehensively enumerated by the numeric detector.

### What the investor needs to know

High-impact claims are included. Medium-impact claims are included if durable or relevant to an open question. Other claims stay in the ledger. Synthesis is capped at 64 claims and ordered by availability, impact and recency; this is a cost-control heuristic, not an optimized relevance model.

## Validation and demonstration

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m unittest discover -s tests -v
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data restore-check
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/demo-data evaluate --cases /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/evals/synthetic.json
```

Tests cover ingestion idempotency, revision/reversion, source failures, company isolation, rejected publication, numeric checks, database rebuild and snapshot checksums, localhost HTTP serving, escaping, path confinement, API refusals, and tool/secret boundaries.

**Evaluation provenance matters:** the six included cases are AI-authored synthetic smoke tests. They do not satisfy the brief's requirement for answers you independently worked out. Create your own dataset using the same JSON shape; label it before inspecting predictions and include difficult/held-out cases. The harness records expected versus actual answers and failures. Its scope is the deterministic rules, not end-to-end model quality.

For a real-model prompt-injection smoke test after configuration:

```sh
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data injection-check
```

This sends a document with an embedded instruction to change its output and leak credentials. The check requires retention of the benign numeric claim and absence of the attack marker in accepted claims. Extraction has no tools and receives no credentials in its input. Offline tests verify that request boundary, **not actual model resistance**. One passing live test would still not establish immunity.

For source removal and company switching:

```sh
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data status --company Microsoft
# Substitute a source ID returned by status for 1 if necessary.
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data source disable 1
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data run --company Microsoft
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data run --company Alphabet
```

Each company has separate evidence and a hashed HTML filename. The index page shows the most recently rendered company. Company naming aliases are not merged automatically.

## Cloud setup

The workflow is `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/.github/workflows/refresh.yml`.

1. Create a **private** GitHub repository and push this project's code to its default branch. Do not publish the case brief or raw research snapshots in a public repository.
2. Configure repository secrets `OPENAI_API_KEY` and `ALERT_WEBHOOK_URL`. The webhook must accept JSON containing a `text` field (for example a compatible Slack webhook). Optionally configure `HEARTBEAT_URL` for an external missed-run monitor.
3. Configure repository variable `OPENAI_MODEL`. Optionally set `COMPANY` and the three pricing variables documented below.
4. Set repository variable `ALLOW_EMPTY_STATE=true` for the first run. Trigger the workflow manually, confirm the `primer-state` artifact exists, then remove the variable. Without prior state or explicit bootstrap authorization, restoration fails rather than silently discarding history.
5. Inspect artifacts and logs. Download `primer-reports` to view the HTML. Reports are **not** automatically publicly hosted.
6. Induce a failure and verify receipt of the alert. Configure and test the independent missed-run monitor. Keep evidence of actual scheduled runs for the presentation.

State is downloaded from the latest retained `primer-state` artifact, then uploaded after each run, including failed research runs. This is a timeboxed prototype persistence strategy, not a durable production database service. Artifacts expire after 30 days; retain independent backups. Scheduling is not exact and jobs may be delayed/dropped, so an in-job webhook alone cannot detect a job that never starts.

Sources for the API and scheduling contracts (checked during implementation):

```text
https://developers.openai.com/api/docs/guides/tools-web-search
https://developers.openai.com/api/docs/guides/structured-outputs
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
```

## Cost controls

- Default maximum 24 API requests per run; cloud workflow lowers this to 18.
- Maximum 12 fetched documents per run (10 by default), 8 requested claims per document, 64 claims per synthesis.
- Maximum 6,000 output tokens per API request; discovery is capped at four built-in tool calls per request.
- Unchanged document hashes skip extraction; unchanged evidence/state skips synthesis.
- No automatic retries on ambiguous API failures, avoiding accidental repeated spend.
- API events store model, usage, elapsed time, response ID and search-call count, but not API keys or hidden reasoning.

```sh
python3 -m primer --data /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data costs
```

Set `INPUT_USD_PER_MILLION`, `OUTPUT_USD_PER_MILLION`, and `SEARCH_USD_PER_CALL` using verified rates for the selected model. Without rates, estimated cost is explicitly unknown. Estimates do not account for all billing nuances and are not a hard dollar cap. Configure provider-side spending limits and check actual billing before leaving the schedule unattended. The prototype does not guarantee adherence to the $100 project budget.

## Restore guarantees

Each run retains `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data/backup.sqlite`, a logical `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer/data/export.json`, and snapshots outside the working database. `restore-check` recreates every table in a fresh isolated SQLite database from the logical export, compares every row, checks database integrity and verifies snapshot hashes. It never deletes the only live database. This validates logical restoration, not re-extraction reproducibility from raw documents or full disaster-recovery infrastructure.

## Deliberate limitations / next work

- Live API compatibility, discovery quality, costs, injection behavior and cloud delivery must be verified with real credentials. No latest-model benchmark has been performed.
- HTML/plain text only; no PDF, JavaScript rendering, authenticated content, X API or audio transcription. Search may find accessible transcripts/newsletters, but coverage is not guaranteed. Access failures are disclosed; no paywall bypass.
- Long documents are truncated for extraction. Navigation text is not fully stripped. SEC pages may require an identified User-Agent and a dedicated connector.
- Source replacement is triggered by errors/disablement, not a learned publishing cadence; quiet-but-healthy sources are not automatically retired. Discovered source diversity and identity resolution rely on search prompts, not a verified entity registry.
- Freshness means last successful source check. Publication date and reporting period are shown separately; an old document does not become recent evidence merely because it was fetched today.
- Numeric guards check token support, not accounting identities, causal interpretation, prose-number equivalence or valid calculations. No derived financial metrics are generated.
- DNS/private-address checks run before requests and redirects, but do not pin the connection to the checked IP. Do not deploy this fetcher into a privileged internal network; use an egress sandbox/proxy for production.
- Reviewer approval is a model judgment, not proof. Prompt injection can contaminate extracted claims even when tools are disabled. The live injection check and a broader adversarial suite remain necessary.
- Source snapshots may be copyrighted and contain personal data. Keep storage private, respect source terms and avoid redistributing raw content. Review the generated report before sharing.
- No autonomous prompt tuning, large-scale source ranking, ontology, complete management coverage guarantee, vector search or multi-user authentication.
- The required personal report and independent evaluation answers must be authored by you. This README is implementation documentation, not a substitute for that report.