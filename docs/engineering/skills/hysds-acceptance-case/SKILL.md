---
name: hysds-acceptance-case
description: Use for one approved volunteer compute behavior change or acceptance test plan.
---

Read the issue, relevant contract and verified design section. Name the SRS
and workstream IDs separately. Identify the observable outcome and decision
owner. If a policy is unresolved, provide conditional cases and do not invent
a threshold. Work from synthetic inputs or specifically approved data.

Derive expected results without consulting the implementation. Include a
success, a boundary and a failure. For cost work include equality at the
margin. For comparisons preserve raw results and use only approved exclusions.
If edits are authorized, run a failing check, implement the narrowest change
and run focused and regression checks. Preserve the independent oracle.

Return a short evidence table with case, expected, observed, command and
remaining gaps. Distinguish planned cases from executed ones. Ask a different
student to reproduce the result. Never publish or approve your own change.
