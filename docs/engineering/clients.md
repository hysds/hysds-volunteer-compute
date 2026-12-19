# Shared development instructions

Use only approved clients and source material. Keep private mail, sponsor
attachments, student records, real traces, signed URLs and secrets outside
external assistants. Client configuration never substitutes for permissions.

For Codex, start in the repository and explicitly request the relevant guide.
For Claude Code, point the session at AGENTS.md or use a local CLAUDE.md
pointer after approval. For Cursor, attach AGENTS.md and the task guide to
the current chat. For ChatGPT or Claude chat, paste only approved extracts.
These are manual routes and assume no native skill discovery.

Use this instruction in an authorized workspace.

> Read the repository rules, issue and one relevant design section. Apply the
> selected guide only for this task. Name the source revision, requirement,
> uncertainties and observable check. Work only inside the authorized scope.
> Give evidence with limitations. Leave review and publication to a human.

For a new behavior select hysds-acceptance-case. For an incident select
hysds-replay-review. Use the file at docs/engineering/skills/<name>/SKILL.md.
If the client cannot see it, supply the approved text explicitly.

## Peer review template

- Issue, SRS ID, workstream ID, source revision and agreed behavior
- Before and after results, synthetic input, exact command and environment
- Changed contract, privacy boundary, failure path and rollback
- AI assistance used, unsupported assumptions and outstanding approvals
- Independent reviewer, rerun result and disposition
