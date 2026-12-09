---
name: manage-issue
description: Write, edit, and post a GitHub issue's title and body, with the user's approval. Use to create or update an issue's text; to plan, split, or record an agreed plan, use `plan-issue`.
---

Write it for the agent that implements it, in plain language a person can read. Keep it short.

## Title

- Use a plain title, such as "Add dark mode".

## Body

Use these parts, in this order, separated by a blank line:

1. Overview: one or two sentences that show at a glance what the issue is for. Start with why, the problem or goal, then optionally what changes. Don't repeat a requirement.
2. `Requirements:` bullets for the behavioral requirements. Each bullet is one short requirement that can be checked pass or fail; split a bullet that holds two. Say what, not how. No code, API names, or file paths unless the user chose them.
3. `Out of scope:` usually left out. Add it only for exclusions the user chose, or things an agent would very likely do otherwise.
4. `Notes:` usually left out. Add only what the implementer wouldn't otherwise find, such as a mocks link, screenshots, or docs or tests to update. Keep them high-level, with no requirements or implementation details.

Leave out a section with nothing in it. Use only these plain-text labels, no headings. Leave out background, alternatives considered, file-by-file plans, and filler.

To-dos outside the code, such as rollout steps or setting a secret, always go in their own issue for the user to do.

For a parent issue, the body is one sentence describing its highest-level behavior, with no implementation or sub-issue details.

## Steps

1. Review the draft
   - Spawn a fresh Haiku subagent with the draft.
   - Ask it to flag each problem with a suggested fix, treating details the user chose as requirements:
     - The first sentence gives the why and doesn't repeat a requirement.
     - Each requirement is one behavior that can be checked pass or fail.
     - Requirements hold only behavior, with no chores, context, or implementation details the user didn't choose.
     - Out of scope holds only real boundaries, and keeps every exclusion the user chose.
     - Notes are few and high-level, with no requirements or implementation details.
     - No vague words, such as "fast" or "clean", without a measure.
     - No empty sections, and no other headings or sections.
   - Apply them.

2. Get approval
   - Write each issue's body to its own Markdown file, starting from the current issue text for an existing issue.
   - Ask for approval with each title and file path in the same message, not with the `AskUserQuestion` tool.
   - Make each revision with Edit on the file, so only the changes show, and ask again.

3. Post it
   - For an existing issue, use `gh api -X PATCH repos/<owner>/<repo>/issues/<n> -F body=@<file>`.
   - Otherwise, `gh api repos/<owner>/<repo>/issues -f title="<title>" -F body=@<file>`.
   - With no repo given, `<owner>/<repo>` is `{owner}/{repo}`.
   - Record blockers as `blocked by` relationships, not in Notes: `gh api -X POST repos/<owner>/<repo>/issues/<blocked n>/dependencies/blocked_by -F issue_id=$(gh api repos/<owner>/<repo>/issues/<blocker n> --jq .id)`.

## Example

```markdown
The bright UI is hard on the eyes at night. Add a dark mode using Mantine's built-in color schemes.

Requirements:
- Default to the system setting.
- A sun/moon icon button in the header, next to Log out, switches between light and dark.
- The choice is remembered in the browser.
- The page doesn't flash light on load.
- The login subtitle meets WCAG AA contrast on dark.

Out of scope:
- A custom theme.
- An icon library.

Notes:
- Mocks: <link>
```
