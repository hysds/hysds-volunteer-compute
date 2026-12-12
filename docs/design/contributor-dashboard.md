# Contributor Dashboard Design

> Snapshot of the [Google Doc](https://docs.google.com/document/d/1B_xMWYwymElWIw6pTAkHJABPw8Xt2Ow5lyMqB_LTRos/edit) as of Dec 12, 2026. The Google Doc is the live version that JPL reviews and comments on, so edit it there and refresh this copy with the Sync design docs workflow.

**Owner:** Vraj Patel. **Reviewer:** Ayden McInerney. **Status:** working draft for the first-week-of-January design review with JPL. Comments welcome anywhere.  
Companion docs: [Verification and Cost Guardrail Design](https://docs.google.com/document/d/1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA/edit) (Jeremiah) and [Volunteer Worker and Execution Design](https://docs.google.com/document/d/1OAv1qhtwZrV3f_10yj3ARpHtNeTXjhmpcTk6BKKKOVA/edit) (Ayden, Vraj).

## Summary
The contributor dashboard is a web app that shows volunteers, teams, JPL and the public how much verified work volunteer machines have done and what it saved. It reads only settled, verified records from the verification service's metrics feed, never raw HySDS job records, so unverified work cannot raise a ranking and no volunteer's hostname or IP address can leak.

It is built in React and TypeScript to match JPL's hysds\_ui, starts on mock data in the agreed format, and has a public view and a signed-in JPL view.

## Purpose and scope
> * In scope: public leaderboard and contributor stats, team pages, a JPL view of verified work and savings.  
> * Out of scope: computing the metrics and deciding what counts as verified (Verification and Cost Guardrail Design); running jobs (Volunteer Worker and Execution Design).

## Audiences and user stories
Four audiences use the dashboard:

> * Volunteer contributor: sees their verified work and ranking.  
> * Team captain: Hook suggested team campaigns such as a Penn State Harrisburg team, with other universities joining (Nov 23).  
> * JPL manager: wants verified jobs and estimated versus measured savings.  
> * Public visitor: Hook described a public call to help process satellite imagery using spare compute (Nov 23).

**User stories:**

| Audience | Story |
| :---- | :---- |
| Volunteer | As a volunteer, I want to see my verified compute hours, jobs and ranking, so that I know my machines are helping. |
| Volunteer | As a volunteer, I want to see which of my results are pending, verified or rejected, so that I understand why credit has not appeared yet. |
| Volunteer | As a volunteer, I want to choose the name and team shown publicly, so that I control what others see about me. |
| Team captain | As a team captain, I want a team page with our members, totals and rank against other teams, so that I can recruit and motivate people. |
| Team captain | As a team captain, I want to start a campaign with a goal and dates, so that our team has something to work toward. |
| JPL manager | As a JPL manager, I want verified jobs and estimated versus measured savings over time, so that I can judge whether volunteer compute is worth funding. |
| JPL manager | As a JPL manager, I want to count volunteer nodes from outside JPL and Penn State, so that I can track the project's main measure of success. |
| JPL operator | As a HySDS operator, I want to see worker health and quarantine events, so that I can spot problems early. |
| Public visitor | As a member of the public, I want a plain explanation of what volunteer machines are processing and a live total, so that I can decide to join. |

## Requirements
Each requirement maps to at least one test in the test plan. Values marked config are set per deployment.

**Functional**

| ID | Requirement | Test |
| :---- | :---- | :---- |
| DR-1 | Show a public leaderboard of volunteers and teams ranked by settled verified compute hours, with an option to rank by verified jobs. | DT-1 |
| DR-2 | Show a page per volunteer: verified hours and jobs, pending and rejected results, badges and team. | DT-2 |
| DR-3 | Show a page per team: members, totals, rank and progress on the active campaign. | DT-3 |
| DR-4 | Show a signed-in JPL view with verified jobs, estimated and measured savings over time, canary pass rate and worker health. | DT-4 |
| DR-5 | Show the number of active volunteer nodes, split into JPL, Penn State and outside organizations. | DT-5 |
| DR-6 | Label every dollar figure as estimated or measured. | DT-4, DT-6 |
| DR-7 | Count only settled credit in rankings and totals; show pending credit only on the volunteer's own page. | DT-1, DT-7 |
| DR-8 | Let volunteers set a display name and opt in or out of public listing. | DT-8 |
| DR-9 | Update public totals at least every 5 minutes (config). | DT-9 |

**Non-functional**

| ID | Requirement | Test |
| :---- | :---- | :---- |
| DR-10 | Never display hostnames, IP addresses, usernames, email addresses or precise locations; public pages use display names or anonymous volunteer IDs. | DT-8, DT-10 |
| DR-11 | Read-only: the dashboard has no write access to the verification service or HySDS. | DT-11 |
| DR-12 | The public API is rate-limited and serves only aggregated, public fields. | DT-12 |
| DR-13 | Totals match the credit ledger exactly. | DT-7 |
| DR-14 | Works on current Chrome, Firefox, Safari and Edge and on phone screens, and meets WCAG 2.1 AA for contrast and keyboard use. | DT-13 |
| DR-15 | Open source in React and TypeScript, with unit tests and SonarQube reports. | CI |

## Metrics
Every number on the dashboard comes from the verification service's metrics feed and has one definition:

| Metric | Definition | Source |
| :---- | :---- | :---- |
| Verified compute hours | Run time of results that reached a valid outcome, summed per worker, owner and team. Uses the service's own timing, not the worker's report. Only settled credit counts. | Backend metrics feed |
| Verified jobs and datasets processed | Jobs with a valid outcome, and the products published from them. A job counts once, not once per replica. | Backend metrics feed |
| Estimated NASA cloud dollars saved | Estimated: the savings the cost guardrail predicted when it dispatched the job. Measured: the same formula with the actual bytes downloaded and run time. Shown side by side, never added together. | Backend metrics feed |
| TFLOPS contributed | Tracked internally from the first version but not shown publicly until JPL reviews it (Hook, Dec 7). Volunteer machines report no reliable FLOP counts, and an estimate from hardware specs would reward fast hardware rather than verified work. | Internal only in v1 |
| Volunteer nodes from outside JPL and PSU | Workers active in the last 7 days whose owner is not from JPL or Penn State. Hook's main measure of success (Nov 9). | Worker registry |
| Active volunteer nodes | Workers that sent a heartbeat in the last 24 hours, split by organization type | Worker registry |
| Canary pass rate | Share of canary jobs answered correctly, per worker and overall. Shown in the JPL view only. | Backend metrics feed |

Rule from the verification design: only settled, verified credit counts toward rankings.

## Data source and contract
The dashboard reads one source: the metrics the verification service publishes, as proposed in the Interfaces section of the [Verification and Cost Guardrail Design](https://docs.google.com/document/d/1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA/edit). It does not query HySDS job records directly, because those count unverified attempts and include worker hostnames and IP addresses.

The feed has three document types:

| Document | Fields | Written when |
| :---- | :---- | :---- |
| Worker daily metrics | worker\_id, display name, team, date, verified jobs, verified compute hours, estimated savings, measured savings, canary pass rate, status (probation, active, quarantined) | Once a day per worker, updated as credit settles |
| Job validation summary | job\_id, job type, outcome, replicas issued and agreeing, validated\_at, estimated and measured savings | When a job is decided |
| Worker registry snapshot | worker\_id, owner organization type (JPL, Penn State, other), platform class, last heartbeat | Every 5 minutes (proposed addition to the contract) |

The metrics publisher writes these documents to OpenSearch, the same backend MAAP's dashboard is built on (Sujen, Nov 30). A small read-only API in front of OpenSearch serves the dashboard, so the browser never talks to OpenSearch directly. Until the backend exists, the dashboard runs on generated mock data in exactly this format, so switching to the live feed is a configuration change.

Existing HySDS indices stay useful for the JPL view and for checking our numbers against what JPL already sees:

> * Mozart OpenSearch: job status in daily job\_status-\* indices read through the job\_status-current alias (one document per job, overwritten when the job is retried), plus worker\_status-\* and event\_status-\* for worker and event history.  
> * Metrics OpenSearch: one job\_info document per attempt in logstash-\* indices, with run time, input and output sizes, and the worker's host facts.  
> * Cost: JPL's hysds-job-cost-attribution tool writes each job's AWS cost to job-cost-attribution-\* indices, a ready source for the AWS side of the dollars-saved metric.  
> * Existing views to match: hysds\_ui and the OpenSearch Dashboards that hysds-quick-start loads with job and worker metrics. Using the same terms lets JPL users recognize the numbers.

## Pages and wireframes
Every page shares one header (Home, Leaderboard, Teams, How it works, Sign in) and puts its main number at the top, with the chart or table below it.

| Page | Audience | Shows | In v1 |
| :---- | :---- | :---- | :---- |
| Home | Public | Live totals (verified hours, verified jobs, estimated savings, active nodes), a short explanation of the project and a join button | Yes |
| Leaderboard | Public | Volunteers and teams ranked by settled verified hours, for this week, this month or all time | Yes |
| Contributor page | Volunteer (full), public (limited) | Verified hours and jobs over time, badges and team; the volunteer's own view adds pending and rejected results with reasons and each worker's status | Yes |
| Team page | Public, team captain | Members, totals, rank and campaign progress | Yes |
| JPL view | JPL (signed in) | Verified jobs, estimated and measured savings over time, canary pass rate, quarantine events, nodes by organization type | Yes |
| How it works | Public | Plain explanation of replicas, canaries and why credit can take time to appear | Yes |
| Live processing map | Public | Contributor countries | Later: an opt-in, country-level view, which Hook supported exploring (Dec 7), after privacy and legal review |
| Real-time node statistics | Public | Live status per node | Counts only, on Home; no public per-node view, for privacy |

## Teams, badges and fairness
**Teams.** Any owner can create or join a team, and a worker's credit goes to its owner's team when the job settles. Hook's example is a Penn State Harrisburg team that other universities can challenge (Nov 23). A campaign is a team or cross-team goal with dates, for example 1,000 verified hours in a semester.

**Badges:**

| Badge | Earned for |
| :---- | :---- |
| First verified job | The first result that reaches a valid outcome |
| Hours milestones | 10, 100 and 1,000 settled verified hours |
| Trusted worker | Leaving probation in the verification service |
| GPU contributor | The first verified GPU job |
| Campaign finisher | Contributing to a campaign that reached its goal |

**Fairness rules:**

* Rankings use settled verified compute hours only. Pending credit is visible to its owner but never ranks.  
* Replicas that disagree with the quorum, retries and duplicates earn nothing; the ledger allows one credit entry per job per worker.  
* Credit reversed after a canary failure leaves totals and rankings at the next update.  
* Workers on probation are labeled as such on public pages.  
* Hours come from the verification service's timing, not the worker's report, so a worker cannot inflate them.

## Privacy and public-facing rules
Public pages show only what a volunteer chooses to share. Hook said public engagement needs legal review, with JPL support, and that the project should use open data only (Nov 23).

**What appears where:**

| Item | Public? | Rule |
| :---- | :---- | :---- |
| Display name | Yes | Chosen by the volunteer; defaults to an anonymous volunteer ID such as volunteer-4821 |
| Team name | Yes | Checked when the team is created |
| Organization type (JPL, Penn State, other) | Totals only | Used for the outside-nodes count; never shown per person |
| Location | No | Opt-in, country level, and only after privacy and legal review |
| Hostname, IP address, username | Never | Not in the metrics feed at all |
| Email and account details | Never | Stay in the volunteer portal |

> * HySDS job records include the worker's hostname and public IP (job\_info.execute\_node and job\_info.public\_ip). Never show these publicly; use an anonymous volunteer ID or a display name the volunteer chooses.

## Technology choices
**Proposed stack:**

| Layer | Choice | Why |
| :---- | :---- | :---- |
| UI | React with TypeScript | Named in the proposal. JPL's own hysds\_ui is React, so JPL developers can maintain it, and TypeScript types catch mismatches with the metrics contract. |
| Build | Vite | Fast development server and a static build that can be hosted anywhere |
| Charts | Recharts | Plain React components that cover the line and bar charts the JPL view needs |
| Data fetching | TanStack Query | Caching and timed refresh match the 5-minute update requirement |
| API | Small read-only Python service (FastAPI) in front of OpenSearch | Same language as the verification service; keeps OpenSearch off the public internet and limits responses to public fields |
| Testing | Vitest, React Testing Library, Playwright | Unit, component and end-to-end tests |
| Hosting | Static site plus the API | See Hosting and deployment below |

**Hosting and deployment.** Hook said JPL internal hosting can be used while prototyping, and asked for an infusion plan with reproducible deployment and infrastructure as code (Dec 7). The dashboard is a static site plus a small read-only API, so it is cheap to host:

**Hosting options**

| Option | Fits | Watch out for |
| :---- | :---- | :---- |
| JPL internal hosting | Closest to infusion; Hook offered it for prototyping | Needs JPL accounts for the team |
| AWS always-free services: S3 and CloudFront for the site, Lambda behind a function URL for the API | Same cloud as HySDS in production. CloudFront includes 1 TB of transfer and 10 million requests a month free, and Lambda 1 million requests | Paid once past the free allowances and needs an AWS account, so it is a fallback only; the API still has to reach OpenSearch on the test backend |
| GitHub Pages, served from the team repository in the hysds org, with the API next to the test backend | Free and quick for a public static site built by GitHub Actions. The repository moved to the hysds org on Dec 7, so the site stays with JPL | Free only for public repositories; soft limit of 100 GB of traffic a month; the signed-in JPL view still needs the API next to the test backend |
| Vercel Hobby | Fastest to set up | Limited to personal, non-commercial use, and does not carry over to JPL |

**Plan:** GitHub Pages throughout, at no cost. In January and February the site runs on mock data. From March the backend publishes the public totals to the site as static JSON files on a schedule, so public pages need no server and nothing outside campus has to reach the backend. The signed-in JPL view uses the read-only API next to the backend, so until JPL hosting is available it is reachable only where the backend is (on campus, for a lab machine). The Docker Compose setup below is what JPL would infuse.

**Reproducible deployment.** Everything the project runs is defined as code in the team repository (hysds/hysds-volunteer-compute since Dec 7), so JPL can redeploy it on its own infrastructure:

1. Docker Compose files for the test backend (HySDS plus the volunteer RabbitMQ and Redis), the verification service and the dashboard API, with an Apptainer option for the lab. Hosts, ports and secrets are settings, not code.  
2. Container images for the API and services, built by GitHub Actions on every merge and tagged by commit.  
3. A Docker Compose file that runs the dashboard, the API and an OpenSearch container with mock data on a laptop.  
4. An infusion guide: prerequisites, how to start and stop each piece, which secrets to supply, and how to tear everything down.

If JPL wants the hand-off in the tool its own HySDS deployments use, such as Terraform, the team will write it for that tool. This is an open question for JPL.

## Security risks
Threats to the dashboard. Threats to the credit itself are covered in the verification doc.

| Threat | How it shows up | Mitigation |
| :---- | :---- | :---- |
| Leaking contributor data | A hostname, IP address, email or location appears on a public page or in the API | The feed carries no such fields; the public API returns an allow-list of fields; location is opt-in (DR-10) |
| Manipulating rankings through the API | Someone writes or replays credit through the dashboard | The dashboard is read-only; credit comes only from the verification service ledger (DR-11) |
| Exposing internal job details | Job inputs, internal URLs or staging paths appear publicly | Public pages show job type and outcome only; the JPL view requires sign-in |
| Scraping or denial of service | Heavy traffic on the public API | Rate limits, caching and static pages for public totals (DR-12) |
| Offensive names | Abusive display or team names on the leaderboard | Names checked at creation, a report button, and operators can rename |
| Cross-site scripting | A script injected through a display name | React escapes output, names are validated on input, and a Content Security Policy is set |
| Stolen JPL session | Someone outside JPL sees the internal view | Sign-in with a role check and short sessions |

## Test plan
Tests run on mock data first, then on the live feed. DT-7 pairs with test T-14 in the verification doc.

| ID | Scenario | Pass condition | Covers |
| :---- | :---- | :---- | :---- |
| DT-1 | Leaderboard with mock data where one worker has pending credit | Ranks follow settled credit only | DR-1, DR-7 |
| DT-2 | Volunteer opens their own page | Pending, verified and rejected results shown with reasons | DR-2 |
| DT-3 | Team page | Totals equal the sum of members' settled credit | DR-3 |
| DT-4 | JPL view | Requires sign-in; estimated and measured savings appear as separate series | DR-4, DR-6 |
| DT-5 | Nodes from mixed organizations | Outside-JPL-and-Penn-State count matches the registry snapshot | DR-5 |
| DT-6 | Every dollar figure on every page | Labeled estimated or measured | DR-6 |
| DT-7 | Dashboard totals compared with the credit ledger | Exact match | DR-7, DR-13 |
| DT-8 | Volunteer opts out of public listing | Name and stats leave public pages at the next update; an anonymous ID is used elsewhere | DR-8, DR-10 |
| DT-9 | New settled credit | Appears in public totals within 5 minutes | DR-9 |
| DT-10 | Search every public page and API response for hostnames, IP addresses and emails | None found | DR-10 |
| DT-11 | Attempt a write or a replayed request against the dashboard API | Refused; nothing changes | DR-11 |
| DT-12 | Load test on the public API | Rate limit applies and pages stay up | DR-12 |
| DT-13 | Accessibility audit and phone-size layout check | WCAG 2.1 AA contrast and keyboard checks pass | DR-14 |

## Implementation plan
Vraj moves to the dashboard once the worker work reaches its agreed stopping point (Nov 30), planned for the end of February in the worker doc. Until then, work stays light and uses mock data only.

| Phase | Deliverables | Exit evidence | Needs from others |
| :---- | :---- | :---- | :---- |
| January | Repo setup, a mock data generator in the contract format, Home and Leaderboard pages on mock data | Pages render from mock data; DT-1 and DT-6 pass | Metrics contract agreed (Jeremiah) |
| February | Contributor and Team pages, the read-only API over OpenSearch, display name and opt-out settings | DT-2, DT-3 and DT-8 pass on mock data | Volunteer portal accounts (worker workstream) |
| March | Switch to the live metrics feed, JPL view with sign-in, badges and campaigns, security and accessibility tests | Totals match the ledger on real runs (DT-7); all tests pass | Live metrics feed (Jeremiah); hosting decision (JPL) |
| April | Fixes, documentation, demo script, infusion plan with the infrastructure-as-code handoff to JPL | The demo shows live totals from a validated golden-job run | Confirmed PSU deadline |

## Open questions for JPL
> * Hook supported a public dashboard with these privacy protections and said JPL internal hosting can be used while prototyping (Dec 7). Is JPL hosting available to the team, and which deployment tool does JPL use?  
  * Infusion plan. Reproducible IaC.  
> * What are the rules for using NASA and JPL names or logos on a public page?  
> * Should it plug into the existing MAAP dashboard or stand alone? Hook suggested revisiting this with Sujen, and possibly NASA HQ, once the prototype is proven (Dec 7).  
> * Hook described one portal where volunteers sign up and see their profile stats (Dec 6). Hook supported putting volunteer features in that portal, kept separate from baseline services (Dec 7). Should the JPL view use a JPL sign-in?  
> * When should the internally tracked TFLOPS be reviewed for public display?  
> * Is an opt-in, country-level contributor map acceptable after privacy and legal review? Hook supported exploring it (Dec 7).

## Sources
> * [Penn State Capstone Project Meeting Notes](https://docs.google.com/document/d/12-ZkZKl-rN0Jg58WucUEG9DlWuZ8DC87nXyNRL3RSb8/edit)  
> * [Verification and Cost Guardrail Design](https://docs.google.com/document/d/1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA/edit)  
> * [HySDS Codebase Walkthrough (AI agent context)](https://docs.google.com/document/d/18vblDHPLIngJ9AILUQIzgSrR6cD8L73cEpakDj7apIo/edit)  
> * [HySDS UI source (React)](https://github.com/hysds/hysds_ui)  
> * [hysds-job-cost-attribution](https://github.com/hysds/hysds-job-cost-attribution)  
> * [WCAG 2.1 (accessibility guidelines)](https://www.w3.org/TR/WCAG21/)
