# Engineering decision record

This is AI-assisted implementation documentation, not the candidate's personal report.

## 1. Evidence before prose

The model never publishes a report directly from web-search summaries. Search supplies candidate URLs; the fetcher stores original documents; extraction attaches exact passages; synthesis receives stored claim IDs. This supports provenance and repeatable audits, at the cost of losing sources that cannot be fetched directly.

## 2. Fail closed, retain useful history

Missing passages, unsupported numerical tokens, references to superseded/quarantined claims, and failed review prevent a new publication. Prior documents and claims are not deleted. A post-publication semantic failure can quarantine a claim and replace the public report with a correction notice until rebuilt.

Known trade-off: a mechanical numeric-token gate is conservative but not a financial proof. It initially mistook bracketed citation IDs for figures. A regression test now validates the reference IDs separately before checking numbers.

## 3. Long requests are jobs, not long-held connections

Observed foreground requests disconnected around one minute. Background submission returns an ID, which is persisted before polling. Only safe GET polling is retried; ambiguous POST requests retain a budget reservation. Pending requests can be resumed using the same request fingerprint rather than paying for a duplicate.

Same-day `as_of` normalization enables resume while forcing a fresh search on a new day. Completed response caches contain structured outputs or final search messages/source annotations, not hidden model reasoning. Background processing has provider retention implications, documented in the README.

## 4. Model strength does not replace coverage

The small model's drafts and the flagship run both exposed limitations. The larger model improved extraction and review, but issuer-heavy evidence still could not answer counterparty and competitor questions. Targeted gap searches, diverse reading-list selection and independent analysis were added rather than merely increasing model size.

## 5. Bound autonomy and spending

Source documents are untrusted data. Extraction receives neither tools nor secrets. The fetcher accepts public HTTP(S) URLs, checks redirect destinations and limits content size. It does not defeat DNS rebinding; production deployment should use an egress sandbox.

The budget ledger preserves completed estimates and unresolved reservations across runs. A configured reserve protects the demonstration budget. It is not provider billing and cannot guarantee a hard invoice limit. Cloud/local state must not fork after handoff.

## 6. Separate public presentation from private research state

The private application repository and state artifacts retain evidence, operational logs and evaluation materials. The public report-only repository receives generated HTML and source links through a deploy key scoped to that repository. State packaging uses an allowlist and excludes local credentials, SSH keys and process files.

## 7. Tests have explicit scopes

- Unit/fixture tests establish implementation behavior under controlled inputs.
- Live smoke tests establish that a particular API run and adversarial fixture behaved as observed.
- AI-assisted semantic audit can find extraction mistakes but is not independent ground truth.
- Candidate-labeled evaluation measures agreement with independently worked answers and must show errors.
- A successful cloud test workflow is not a successful research refresh; the watchdog inspects the actual refresh step.

## 8. Degraded coverage is not hidden

A refresh can produce a valid report while a source is unavailable. It records a degraded status and emits an alert. A failed publication is different and cannot be masked by the presence of an older report. Scheduled operation is enabled only after the cloud refresh and publication path complete successfully.