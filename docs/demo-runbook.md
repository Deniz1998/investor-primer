# Demonstration runbook

## Preparation

Use the public report for the investor experience and the private local evidence ledger for engineering details. Confirm the displayed publication timestamp, last cloud run, budget guard and any quarantine notices before the meeting.

Project location: `/Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer`.

## Suggested 60-minute session

1. **Customer experience (10 minutes).** Open the Microsoft primer. Explain the business economics, the three required questions, strongest opposing evidence, unresolved uncertainty and what changed. Distinguish company assertions from independent evidence.
2. **Evidence and decisions (15 minutes).** Follow a citation to the original source, show its passage/period/scope, and explain the claim-specific trust label. Show a disagreement without averaging incompatible figures. Explain one exclusion from the primer.
3. **Operations (10 minutes).** Show actual cloud run logs, durable state artifacts, cost estimates and an alert issue. Demonstrate the restore check. A workflow configuration alone is not proof of unattended execution.
4. **Live change and source removal (10 minutes).** Make the requested bounded code change, run the focused test, disable a cited source and refresh. Show degraded state, historical evidence retention and replacement discovery. Re-enable only after inspecting the result.
5. **Company switch (5 minutes).** Start from another company name without editing a source list. Explain the generic questions and company-scoped evidence isolation. Disclose if a live request is still pending.
6. **No-AI defense (10 minutes).** Defend a decision you independently labeled, its implementation and what breaks if the requirement changes.

## Commands

```sh
cd /Users/denizhallacoglu/.cline/data/workspaces/chat/investor-primer
python3 -m unittest discover -s tests -v
python3 -m primer status --company Microsoft
python3 -m primer audit --company Microsoft
python3 -m primer restore-check
python3 -m primer costs
python3 -m primer serve --port 8001
```

For source disabling, first identify a real ID using `status`; do not blindly disable a source copied from a guide. After cloud handoff, do not run paid local research against a divergent state directory: synchronize the latest cloud artifact or use the cloud workflow so the budget ledger remains authoritative.

## Honest success criteria

- At least one real, accepted and accessible primer with explicit gaps.
- An actually completed cloud research refresh, not just a test workflow.
- Live source-removal and company-switch results shown with any failures.
- Human-authored reference labels with scores and actual errors.
- One prompt-injection fixture is a smoke test, not a security guarantee.
- Candidate's own report and defense; no claims of independent authorship for AI-generated material.