# Independent review — NIRL v3

Implementation: `core/claim_intelligence/review.py` (+ `schema.py`,
`preregistration.py`, `graph.py`). This document is the policy the code
enforces; `docs/CONFLICT-OF-INTEREST.md` and `docs/REVIEW-TEMPLATE.md`
remain the V2 policy/template and are not superseded on substance.

## Reviewer registration

- A reviewer must register before submitting any review or adjudicating a
  dispute: `ReviewRegistry.register_reviewer(Reviewer(...))`.
- A conflict-of-interest declaration is mandatory. `"none"` is a valid
  declaration; an empty declaration is rejected (silence is not a
  declaration). Declare: repositories authored/contributed to, funding,
  token/equity holdings, personal relationships with authors, prior public
  advocacy.
- Re-registering the same `reviewer_id` is rejected: a COI change must be a
  new, visible declaration, never a silent replacement.

## Author-run vs independent verdicts

- Run type is **derived, not self-declared**: if the reviewer authored the
  repository or is the claim author, the record is `run_type="author"` even
  if independence is claimed.
- Evidence caps are applied when the record is created and stored with it:
  author-run and conflicted reviews cap at **E3**; only an independent,
  conflict-free reproduction may claim **E4**.
- `verdict_summary(claim_id)` always reports author verdicts and independent
  verdicts separately. `independent_consensus` is `None` until at least one
  independent review exists — an author verdict never becomes the consensus
  by default. Disagreeing independent verdicts report `DISPUTED`.

## Disputes

- Anyone may open a dispute with a reason (`open_dispute`); it stays `OPEN`
  and is surfaced in the claim's verdict summary.
- Adjudication (`adjudicate`, outcome `UPHELD` / `OVERTURNED` / `WITHDRAWN`)
  requires a registered adjudicator who is **not a party**: not the dispute
  opener, not the claim author, not any reviewer of that claim. Maintainers
  recuse themselves from disputes about their own claims.
- Resolution by second independent reproduction is preferred over argument:
  attach the reproduction's ledger record to the resolution text.

## Current state (honest, 2026-12-30)

- All 22 claims in `evidence/claims.json` and all 16 ledger records carry
  `reviewer = "nirl-lab"`. There are **no registered independent reviewers,
  no COI declarations on file, and no disputes** — the dashboard Reviewer
  Portal therefore reports `NOT_RUN`, and no claim currently has an
  independent consensus or E4 evidence.
- Negative and inconclusive results are published with the same prominence
  as confirmations; failed runs are never deleted from evidence.
