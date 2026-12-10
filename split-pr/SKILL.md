---
name: split-pr
description: Split a PR's behavior-preserving refactors and unrelated changes into stacked PRs, without changing its code. Use when asked to split a PR.
---

`<ops>` is `~/.claude/skills/shared/github_ops.py`, which runs every GitHub command.

The goal is to let the human who gives the final review read the prep work first and the feature last, each as a smaller diff, without the PR's code changing.

## Steps

1. Pick splits
   - On the PR's branch, read `git diff $(git merge-base origin/<base branch> HEAD)...HEAD`.
   - Start from the PR's leading `refactor:` commits, if it has any.
   - Pick pieces that change no behavior or are unrelated to the PR's goal, and can stand alone using only lines from the base or the PR.
   - If none is worth splitting, stop and say so.

2. Open the splits
   - For each, branch from the previous split (or the merge base), apply only its changes, push, and open it with `open-pr` stacked on the previous one (the first on the PR's base).

3. Restack the PR
   1. Check out the PR's branch, `git merge -s ours --no-edit <last split branch>`, then `git push`.
   2. `<ops> edit-pr <pr> --base <last split branch>`.
   3. Reply with the stack's PR URLs in review order.
