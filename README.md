# AI Agent Skills

Claude Code skills that plan, build, review, and ship code.

## Orchestrator

[Orchestrator](orchestrator/SKILL.md) takes a GitHub issue to a pull request that's ready for review. It hands each step to a separate agent.

Used to build [Cardcase](https://github.com/tyler-mcdonald/cardcase).

```mermaid
flowchart TD
    A([GitHub issue]) --> B["`**Dev agent**
Implements the issue`"]
    B --> E["`**QA**
UI changes only`"]
    E --> C["`**Refine**
Runs checks on the diff, like duplication`"]
    C --> D{"`**Review + fix loop**`"}
    D -.->|fails| X([Draft PR + notify user])
    D -->|scores at least 4/5| S["`**Split**
Moves refactors into stacked PRs`"]
    S --> F["`**External AI review**
e.g. CodeRabbit`"]
    F --> G["`**Review handler**
Fixes issues flagged by external AI reviewer`"]
    G --> H([Ready for human review])
```

- Runs on its own from issue to PR, and stops only when it needs human input.
- Never merges or force-pushes. A human approves every merge.
- Limits review rounds and wait times so cost and runtime stay predictable.

## Other skills

- [router](router/SKILL.md): sends a new chat's first request to the right workflow
- [code-review-cycle](code-review-cycle/SKILL.md): reviews a branch and fixes findings until it's ready to merge
- [handle-pr-review](handle-pr-review/SKILL.md): addresses and replies to PR review comments
- [bot-review](bot-review/SKILL.md): gets a PR reviewed by the repo's review bot and handles its threads

## Related

Automated bot review in CI uses [agent-workflows](https://github.com/tyler-mcdonald/agent-workflows).
