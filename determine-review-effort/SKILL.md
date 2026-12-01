---
name: determine-review-effort
description: Pick a code review effort level (`low`, `medium`, or `high`) from the size of a branch's diff. Use only when a skill's step tells you to invoke it.
argument-hint: <base>
---

Run `<skill dir>/determine_review_effort.py <base>` in the repo, where `<skill dir>` is this skill's base directory, and reply with what it prints. If it fails, reply with its error.
