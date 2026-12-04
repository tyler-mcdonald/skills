# Review score rubric

Score 1–5. 5 means ready to merge.

## 1. Kinds of findings

"Reporting and fixing" says where each kind is reported and whether it's scored and fixed.

- **Scoped to the goal, not the diff.** A changed line isn't enough. A finding is within the goal only if it:
  - puts an acceptance criterion at risk, or
  - is a regression: something that worked on the base branch and now fails or behaves worse, other than changes the goal intends.

  Anything else is **beyond the goal**: give it a one-line follow-up suggestion.
- **Scope creep is a finding.** Code the diff adds that no acceptance criterion needs is one **Minor**, and its fix is to remove that code. Don't score edge cases inside that code separately — they go away with it.
- **Pre-existing.** Issues in code the branch didn't change, and that it doesn't make worse.
- **One root cause, one finding.** Merge findings that share a cause; list each symptom under it. The merged finding takes the most severe symptom's severity.
- **Duplication.** Code the branch adds that duplicates logic, a rule, or a query already elsewhere, or rebuilds something a dependency already provides. It's a Nit unless it has a behavioral effect.
- **Accepted.** A finding whose root cause matches a user decision; give the decision's reason. If the finding shows something the decision didn't cover, score that part as a new finding.
- **Goal gaps.** Each acceptance criterion from the goal that the branch doesn't meet is a finding: unmet → **Major**, partly met → **Minor**. Judge each criterion by the outcome it states, not the strictest reading of its wording. Items the goal lists as nice-to-have or out of scope aren't graded.

## 2. Severity

- **Blocker.** A security hole or data loss in production, or production breaks or shows wrong data in normal use.
- **Major.** Production breaks or shows wrong data only in specific cases, or CI, deploys, or local development break in normal use.
- **Minor.** Someone will realistically hit it, but the impact is small: a misleading message or doc, an extra manual step, or CI, deploys, or local development breaking only in specific cases.
- **Nit.** A small improvement to how the code is written or organized, or a problem no one would realistically hit.

Then:

- If you haven't confirmed the problem by running it, or from the code or its dependencies' docs, rate it one level lower.
- A failure the goal asks for is **Minor** if it's documented and its error names the fix.
- A changed behavior with no test is **Major** if it could cause wrong data, data loss, or a security hole in production, otherwise **Minor**. Style-only changes (colors, spacing, CSS) don't need tests.

## 3. Score

Count only findings that "Reporting and fixing" marks as scored.

1. `score = 5 − Majors − (1 if any Minors else 0)`
2. Blockers: 1 → score is 2; 2 or more → score is 1.
3. Any project check (tests, lint, typecheck, or a CI check) failing → cap at 2.
4. Clamp to 1–5.

The score has roughly ±1 run-to-run variance because the review doesn't find identical issues every time. Always compare scores taken at the same effort level.

## 4. Reporting and fixing

This table is the only policy for what gets reported, scored, and fixed. Use the first row that matches, and set `"fix"` on every finding:

| Finding | Reported in | Scored | `fix` |
|---|---|---|---|
| Accepted | `accepted` | no | `false` |
| Goal gap or scope creep | `findings` | yes | `true` |
| Pre-existing | `pre_existing` | no | `false` |
| Blocker, Major, or Minor within the goal | `findings` | yes | `true` |
| Any other duplication | `findings` | no | `true` |
| Nit in the diff that's valid and worth making | `findings` | no | `true` |
| Any other Nit | `findings` | no | `false` |
| Anything else beyond the goal | `beyond_goal` | no | `false` |

Fixing never changes a finding's severity or the score.

## 5. JSON block

End the report with:

```json
{
  "target": { "base": "main", "head": "<branch>", "head_sha": "<sha>" },
  "effort": "high",
  "goal": {
    "source": "#123",
    "criteria": [{ "criterion": "...", "status": "met" }]
  },
  "score": 4,
  "checks": { "tests": "pass", "lint": "pass", "typecheck": "pass" },
  "counts": { "blocker": 0, "major": 0, "minor": 2, "nit": 1, "pre_existing": 0 },
  "findings": [
    {
      "id": "F1",
      "file": "path/to/file.py",
      "line": 12,
      "summary": "...",
      "root_cause": "...",
      "symptoms": ["..."],
      "severity": "minor",
      "fix": true,
      "judgment_call": null
    }
  ],
  "accepted": [{ "finding_id": "F3", "reason": "..." }],
  "beyond_goal": [{ "summary": "...", "follow_up": "..." }],
  "pre_existing": [],
  "rounds": [],
  "stop_reason": null,
  "escalations": []
}
```

The coordinator fills `rounds` (`{ "round", "score", "commit" }`), `stop_reason`, and `escalations` (copied from the `fix-<n>.json` files).
