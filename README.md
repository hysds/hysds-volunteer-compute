# hysds-volunteer-compute

PSU–JPL capstone: a volunteer compute proof of concept for [HySDS](https://github.com/hysds). Selected, non-time-critical HySDS jobs run on donated computers instead of paid AWS instances, with cost guardrails, result verification and a contributor dashboard.

## Design docs

| Doc | Workstream | Owner |
|---|---|---|
| [Verification and Cost Guardrail Design](docs/design/verification-and-cost-guardrails.md) | Which jobs go to volunteers, replication, result checks, credit | Jeremiah Allu |
| [Volunteer Worker and Execution Design](docs/design/volunteer-worker.md) | The modified Verdi worker that runs on volunteer machines | Ayden McInerney, Vraj Patel |
| [Contributor Dashboard Design](docs/design/contributor-dashboard.md) | Public and JPL views of contributions and savings | Vraj Patel |

These are snapshots of the live Google Docs in the PSU–JPL shared drive, where JPL reviews and comments; each snapshot links to its Google Doc. To refresh them after the Google Docs change, run the **Sync design docs** workflow from the Actions tab.

## Tracking

- Work is tracked as [issues](https://github.com/hysds/hysds-volunteer-compute/issues) with milestones for the January design review and four monthly sprints (January to April 2027).
- Board: [HySDS Volunteer Compute Capstone](https://github.com/users/JTrust-Process/projects/1).

## For AI agents

[AGENTS.md](AGENTS.md) gives coding agents the project context: JPL's decisions so far, the test environment, how HySDS works, and the rules for contributing to HySDS core.

## License

Apache 2.0, matching the HySDS repos. See [LICENSE](LICENSE).
