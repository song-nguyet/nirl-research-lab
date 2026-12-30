# Review policy (NIRL v3.1)

1. Each research domain (`nirl.domains`) names its **required reviewers**;
   a verdict needs sign-off from every required reviewer role for the
   claim's domain (e.g. cryptography claims: cryptography + privacy).
2. Reviewer records live **with the claim** (`reviewer_records`): reviewer,
   verdict, date, and what evidence was inspected. A verdict without an
   evidence record is invalid.
3. **Conflicts of interest are declared** in the reviewer record; the claim
   author's own run can support at most E3, never E4.
4. Reviewers check, in order: exact claim text vs what was tested,
   pre-registered criteria vs reported outcome, evidence level honesty,
   baselines/statistics, and limitations. Scope-narrowing is recorded, not
   silently applied to the claim text.
5. Disagreement is preserved: dissenting reviewer records stay attached and
   the status becomes `INCONCLUSIVE` until resolved by new evidence.
6. Retraction (`RETRACTED`) is terminal and public in the registry; the
   record is kept, never deleted.
