# Volunteer Compute — Verification & Cost Guardrail Design

> Snapshot of the [Google Doc](https://docs.google.com/document/d/1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA/edit) as of Dec 12, 2026. The Google Doc is the live version that JPL reviews and comments on, so edit it there and refresh this copy with the Sync design docs workflow.

Dec 1, 2026 

This service decides which jobs may run on volunteer workers, checks every result that comes back, and credits contributors only for verified work. Two rules drive it: dispatch a job only when its estimated net savings stay positive after replication and transfer costs, and accept a result only when independent workers agree within a JPL-approved tolerance.

**Workstream:** backend verification and cost checks (PSU–JPL HySDS capstone). **Owner:** Jeremiah Allu. **Status:** working draft for the first-week-of-January design review with JPL; comments welcome anywhere in the doc.

## Purpose and scope
This workstream owns everything between "a job was submitted" and "a verified output is cataloged and credited", except running the job itself.

| In scope (this doc) | Owned elsewhere |
| :---- | :---- |
| Suitability and cost decision: may this job go to volunteers, and with how many replicas? | Worker install, registration and runtime (Ayden, Vraj) |
| Replica assignment and canary injection | Contributor dashboard UI (Vraj, after worker milestone) |
| Result comparison, quorum decision, worker trust scoring | Science algorithms and container images (JPL) |
| Validation record stored with the job | Golden test datasets and tolerances (JPL) |
| Credit ledger and metrics feed for the dashboard | Production deployment (out of capstone scope) |

**Design goal:** keep the service generic. HySDS is the first integration target, but the cost model, verifier and ledger talk to the job system through a thin adapter so another processing system could plug in later (Sujen, Nov 9).

## System context
The service sits between HySDS and the volunteers. HySDS never talks to a volunteer machine directly, and volunteer outputs reach the science catalog only after the validator picks a canonical result.

![system context · HySDS, this service, volunteer side](images/verification-system-context.png)

system context · HySDS, this service, volunteer side

Jobs enter from a HySDS volunteer queue; anything rejected or unverifiable goes back to it, and only the validated result is published through normal dataset ingest.

## Requirements
Each requirement maps to at least one acceptance test in the test plan below. Thresholds marked *config* are set per deployment, not hard-coded.

**Functional**

| ID | Requirement | Test |
| :---- | :---- | :---- |
| FR-1 | Evaluate every candidate job before dispatch and record a decision (volunteer or AWS) with its reason. | T-1, T-2 |
| FR-2 | Estimate the AWS baseline cost of a job from JPL's per-job cost records (hysds-job-cost-attribution), falling back to its historical run time and instance type plus a price table. | T-1 |
| FR-3 | Estimate the volunteer-path cost, including one input transfer per replica, and reject the job unless net savings exceed a safety margin (*config*). | T-1, T-2 |
| FR-4 | Reject jobs marked time-critical, or whose deadline is shorter than the volunteer turnaround limit (*config*). | T-3 |
| FR-5 | Send each approved job to N replicas (*config*) on workers with different owners. | T-4 |
| FR-6 | Mix canary jobs with known answers into worker assignments at a configurable rate; workers cannot tell them apart from real jobs. | T-5 |
| FR-7 | Compare replica outputs: checksum match first, then a product-aware comparison with JPL-approved tolerances. | T-6 |
| FR-8 | Accept a job when a quorum of replicas agree; add a replica on disagreement up to a cap; otherwise fall back to AWS. | T-7, T-8 |
| FR-9 | Store a validation record with the job: replicas run, replicas that agreed, comparator used, tolerances, canonical result. | T-9 |
| FR-10 | Publish only the canonical result to the catalog; delete or quarantine all other staged outputs. | T-10 |
| FR-11 | Keep a trust score per worker; quarantine workers that fail a canary or repeatedly disagree with the quorum. | T-5, T-13 |
| FR-12 | Grant credit only for validated results, at most once per job per worker; reverse unsettled credit from quarantined workers. | T-12, T-13 |
| FR-13 | Publish dashboard metrics: verified compute hours, validated jobs and estimated net savings, per worker, contributor and team. | T-14 |
| FR-14 | Reissue a replica when its deadline passes without a result. | T-11 |
| FR-15 | Route candidate jobs without losing them or showing them complete: hold each message unacknowledged until a decision, publish it to its next queue with publisher confirms before acknowledging, and report job-completed only after validation and publish. | T-16, T-17 |

**Non-functional**

| ID | Requirement | Test |
| :---- | :---- | :---- |
| NFR-1 | Generic core: all HySDS-specific calls live in one adapter, so another job system can plug in. | T-15 |
| NFR-2 | Auditable: every decision logs its inputs, prices used and cost-model version. | T-1, T-9 |
| NFR-3 | Configurable: quorum, tolerances, canary rate, margin and prices change without a code change. | T-6 |
| NFR-4 | Idempotent: a repeated result submission never changes state or credit. | T-12 |
| NFR-5 | Least privilege: a worker can write only to its own staging path and cannot read other replicas' outputs. | T-10 |
| NFR-6 | Open source in Python, matching the HySDS integration layer, with unit tests and SonarQube reports. | CI |

## Components
The service is nine small components behind one API. Only the adapter knows about HySDS; everything else works on generic job, worker and result records.

| Component | Responsibility | Reads | Writes |
| :---- | :---- | :---- | :---- |
| Job-system adapter | Pulls candidate jobs and job history from HySDS; sends rejected or failed jobs back to the normal AWS queue; publishes the canonical result through HySDS dataset ingest. | Mozart job records, job\_status-current index | AWS fallback jobs, catalog ingest requests |
| Suitability and cost evaluator | Decides volunteer or AWS and how many replicas, using the cost model below. | Job metadata, run-time history, price table, worker pool size | Evaluation record |
| Replication planner | Picks an owner for each replica (different owners, compatible platform class, healthy trust score), publishes the replica to that owner's queue and sets its deadline. | Worker registry, trust scores | Replica messages on owner queues |
| Canary manager | Keeps a pool of known-answer jobs built from JPL golden datasets and schedules them into assignments. | Golden inputs and reference outputs | Canary assignments, expected results |
| Result comparator | Decides whether two outputs match: checksum fast path, then per-product tolerance comparison. Pluggable per product type. | Result manifests, staged output files | Pairwise match results |
| Validator | Groups matching replicas, applies the quorum rule, picks the canonical result or asks for another replica. | Match results, quorum settings | Validation record |
| Trust manager | Scores each worker; lowers replication for proven workers; quarantines failures. | Validation and canary outcomes | Trust scores, quarantine list |
| Credit ledger | Append-only record of verified work. One entry per job per worker, only after validation. | Validation records | Ledger entries |
| Metrics publisher | Turns ledger and evaluation records into the dashboard feed. | Ledger, evaluation records | Dashboard metrics index |

**Proposed stack (pending team and JPL review):** Python 3.12 to match HySDS, the volunteer RabbitMQ and Redis channels from the worker doc for workers, a small read-only API for the dashboard, and PostgreSQL for service state so ledger and validation writes are transactional. Dashboard metrics are also pushed to OpenSearch, which HySDS dashboards already read.

## Job lifecycle
Every job ends in one of two places: validated and published, or back on its normal AWS queue. The only loop is adding a replica, and the replica cap bounds it.

![job lifecycle · 5 states, 1 retry loop](images/verification-job-lifecycle.png)

job lifecycle · 5 states, 1 retry loop

Proposed mapping to HySDS states: the job shows job-started while it is anywhere in the volunteer path, job-completed once valid, and is resubmitted as a fresh job-queued on its AWS queue if it falls back.

## Cost guardrail model
A job goes to volunteers only if the AWS compute it avoids is worth more than the data it pulls out of AWS, multiplied by the number of replicas. Replication is the term the original proposal's formula leaves out: two replicas pay egress twice but save only one AWS run.

**Savings \= T × P\_inst − (N × D\_in × P\_egress \+ C\_overhead \+ p\_fallback × C\_AWS), where C\_AWS \= T × P\_inst**  
Dispatch to volunteers when Savings \> margin; otherwise the job stays on its normal AWS queue and the reason is logged.

| Term | Meaning | Where the value comes from |
| :---- | :---- | :---- |
| T | Expected run time (hours) | Median job\_info.duration for this job type in the HySDS job status index, plus output upload time up to the last products\_staged entry, which duration does not include |
| P\_inst | AWS price per instance-hour | Per-job AWS cost from JPL's hysds-job-cost-attribution tool (instance type and hourly rate for each job, in the job-cost-attribution-\* index), with a price table only as a fallback; spot prices, as Hook confirmed on Dec 6 |
| N | Replicas per job | Quorum setting; drops toward 1 for trusted workers (see Verification) |
| D\_in | Input data pulled per replica (GB) | Sum of job\_info.metrics.inputs\_localized\[\].disk\_usage (bytes) in past runs |
| P\_egress | AWS data transfer out to the internet, per GB | \$0.09/GB for the first 10 TB a month after 100 GB free, lower at volume, US East ([Upstash, Oct 2026](https://upstash.com/blog/aws-s3-pricing-explained-2026)); JPL to confirm the region and the account's tier |
| C\_overhead | Orchestration and comparison compute | Measured during the January baseline runs |
| p\_fallback | Share of volunteer jobs that end up rerun on AWS | Starts at a conservative assumption; replaced with the observed rate |

**What costs nothing.** Volunteers uploading results to S3 is free, and so is AWS moving data from S3 to EC2 in the same region ([AWS](https://aws.amazon.com/s3/pricing/)). So the AWS baseline pays no transfer at all, and only the volunteer path carries an egress term.

**Break-even rule of thumb.** With N \= 2 and \$0.09/GB, a job must use more than 0.18 ÷ P\_inst instance-hours per GB of input. Data-heavy, compute-light jobs will be rejected; iterative, compute-heavy steps are the candidates. The first workload JPL suggested is a small one, such as AIRS on MAAP, with jobs of 5 to 10 minutes (Dec 7): it proves the pipeline end to end, but the guardrail will likely keep jobs that small on AWS, so the savings demo needs a compute-heavy job, ideally on GPUs.

**Worked example (illustrative prices, not quotes; N \= 2, P\_inst \= \$0.50/hr, overhead \$0.05, p\_fallback \= 10%):**

| Case | Input | Run time | C\_AWS | Egress, 2 replicas | Savings | Decision |
| :---- | :---- | :---- | :---- | :---- | :---- | :---- |
| Compute-heavy | 4 GB | 3 h | \$1.50 | \$0.72 | \$0.58 | Volunteer |
| Data-heavy | 20 GB | 1 h | \$0.50 | \$3.60 | −\$3.20 | AWS |

**Two ways to widen the window.** Route repeat inputs (static ancillary files, shared reference data) to workers that already cached them, which takes their transfer cost to zero; HySDS workers already keep a localize cache. And let adaptive replication bring N toward 1 for proven workers.

**Estimated vs measured.** The decision uses estimates. After each job, the service records actual bytes pulled, actual run time and the resulting measured savings, and the dashboard labels the two separately.

## Verification design
No volunteer result is trusted on its own. A result is accepted only when replicas on unrelated workers agree, and canary jobs with known answers catch workers that agree with each other on a wrong answer. This follows BOINC's approach: run each job on two unrelated computers and create a third instance if they disagree ([BOINC paper, §3.4](https://arxiv.org/pdf/1903.01699)).

**Replication and quorum**

* Default: 2 replicas, quorum of 2 matching results, cap of 4 replicas (*config*). Past the cap with no quorum, the job goes back to AWS.  
* Replicas go to workers with different owners, mirroring Einstein@Home's rule that matching results must come from hosts owned by at least two different volunteers ([Einstein@Home, §2.6.3](https://arxiv.org/pdf/1303.0028)).  
* All replicas run the same container, pinned by image digest, so differences come only from hardware, not code. HySDS skips a job whose payload matches an earlier one (enable\_dedup is on by default and compares an MD5 hash of the payload), so replicas are submitted with dedup turned off or with a replica number in the payload; each replica then gets its own payload\_id and job status record.

**Adaptive replication.** Replication doubles compute and, in this project, doubles egress. Once a worker has a run of consecutive validated results for a given container image, most of its jobs run as a single replica, with random spot-checks that never drop to zero. BOINC tracks this per host and app version because a host can be reliable on CPU jobs but not GPU jobs ([BOINC paper, §3.4](https://arxiv.org/pdf/1903.01699)); this design tracks it per worker, container image and platform. The streak length and spot-check rate are open questions for JPL.

**Canary jobs.** Canaries are built from the golden datasets JPL offered: real inputs with reference outputs. They use the same container, job type and input sources as real work, so a worker cannot tell them apart. New workers get a higher canary share during probation. The canary pool is rotated so its inputs cannot be memorized by hash.

**Comparing outputs.** Different CPUs, GPUs and math libraries can produce slightly different but equally valid floating-point results ([BOINC paper, §3.4](https://arxiv.org/pdf/1903.01699)). The comparator therefore checks in three steps and stops at the first that passes:

| Step | Check | When it is enough |
| :---- | :---- | :---- |
| 1\. Exact | SHA-256 of every output file matches | Same platform class, deterministic algorithm |
| 2\. Normalized | Files match after removing fields expected to differ (timestamps, hostnames, job IDs, provenance) | Same science values, different metadata |
| 3\. Numeric tolerance | Per variable: no-data masks identical, and each value within an absolute plus relative tolerance; the share of values outside tolerance stays under a per-product limit | Different hardware, valid float differences |

Tolerances, ignored fields and the out-of-tolerance limit are set per product type by JPL, and Hook suggests reusing JPL's existing tools that check products match within numerical tolerances (Dec 6). Product readers (HDF5, NetCDF, GeoTIFF) plug in behind one comparator interface. Where possible the planner sends replicas to the same platform class so step 1 succeeds, the same idea as BOINC's homogeneous redundancy ([BOINC paper, §3.4](https://arxiv.org/pdf/1903.01699)).

**Validation outcomes**

| Outcome | Rule | Next step |
| :---- | :---- | :---- |
| Valid | A group of matching results reaches quorum | Publish the canonical result; credit every worker in the group |
| Inconclusive | Results returned but no group has reached quorum | Issue one more replica, up to the cap |
| Invalid | Cap reached with no quorum, or every result failed integrity checks | Return the job to AWS; no credit |

**Worker trust**

| Event | Effect |
| :---- | :---- |
| Result agrees with the quorum | Streak \+1; may unlock single-replica jobs |
| Result disagrees with the quorum | Streak reset; repeated disagreement in a window leads to quarantine |
| Canary fails | Immediate quarantine; unsettled credit reversed; recent single-replica results from that worker rerun |
| Upload hash differs from manifest | Result rejected; counted as a failure |
| Deadline missed | Reliability score down; integrity score unchanged |

## Data model
Six records hold the service's state. The validation record is also copied onto the job's own record in HySDS, so anyone viewing a job can see how its output was verified, as Sujen requested on Nov 30\.

| Record | Key fields | Notes |
| :---- | :---- | :---- |
| Evaluation | job\_id, decision, reason, estimated run time and input size, prices used, N, estimated savings, margin, cost-model version | One per job; never edited, a re-evaluation adds a new row |
| Assignment | assignment\_id, job\_id, worker\_id, is\_canary, container digest, issued\_at, deadline, status, staging path | One per replica; status: issued, returned, timed out, rejected |
| Result manifest | assignment\_id, exit code, run seconds, bytes pulled, outputs (path, size, SHA-256), platform (OS, CPU, GPU) | Sent by the worker; hashes re-checked against the uploaded files |
| Validation | job\_id, outcome, replicas issued and returned, agreeing group size, comparator step, tolerance profile, canonical assignment, dissenting workers | Copied onto the HySDS job record |
| Worker | worker\_id, owner, team, platform class, trust counters, status | Status: probation, active, quarantined |
| Credit entry | job\_id, worker\_id, compute hours, savings share, status | Unique on (job\_id, worker\_id); status: pending, settled, reversed |

Example validation record attached to a job (field names proposed):

{  
  "job\_id": "job-example-0001",  
  "outcome": "valid",  
  "replicas\_issued": 3,  
  "replicas\_returned": 3,  
  "agreeing": 2,  
  "comparator\_step": "numeric\_tolerance",  
  "tolerance\_profile": "example-product-v1",  
  "canonical\_assignment": "asg-0002",  
  "dissenting\_workers": \["wrk-0017"\],  
  "validated\_at": "2027-02-15T18:04:11Z"  
}

## Interfaces
Three contracts need sign-off: one with the worker team, one with the dashboard, one with JPL for HySDS. Names below are proposals.

**Worker contract (agree with Ayden and Vraj).** Per Hook (Dec 6), volunteers run a modified Verdi worker that calls home over outbound connections only, so the service never reaches into a volunteer's network. The worker doc's Interface with the backend section has the details.

| Channel | Direction | Payload |
| :---- | :---- | :---- |
| Replica message on the owner's queue (volunteer RabbitMQ) | Service → worker | HySDS job JSON plus assignment ID, container digest, input URLs, an upload policy scoped to the assignment's staging path, deadline |
| Heartbeats and job status (RabbitMQ events, volunteer Redis) | Worker → service | Liveness every 60 seconds and job states, relayed to Mozart so existing job views stay accurate |
| Final job status | Worker → service | Result manifest: exit code, run seconds, bytes pulled, each output's path, size and SHA-256, platform details |

**Dashboard contract (agree with Vraj).** The service writes one metrics document per worker per day and one validation summary per job. Fields: verified jobs, verified compute hours, estimated savings, measured savings, canary pass rate, team. Only settled credit counts toward rankings.

**HySDS integration (confirm in Gerald's architecture walkthrough).** All five touch points live in the adapter:

1. **Intake.** Jobs marked volunteer-eligible go to a candidate queue that only the adapter reads, so they reach the evaluator before any HySDS worker can pick them up (see Queue handling below). In MAAP terms, this is the volunteer option a user picks when submitting a job.  
2. **History.** Run time, instance type and input sizes come from past job records in the job\_status-current index (job\_info.duration, ec2\_instance\_type, job\_info.metrics.inputs\_localized). Per-job AWS cost comes from the job-cost-attribution-\* index that JPL's hysds-job-cost-attribution tool writes. Volunteer machines record no ec2\_instance\_type, so their platform comes from the result manifest.  
3. **Status.** The adapter writes standard HySDS job states (job-queued, job-started, job-completed, job-failed) so existing job views stay accurate. A job moved between queues stays job-queued; it shows job-completed only after its result is validated and published.  
4. **Publish.** Only the canonical result goes through normal HySDS dataset ingest to S3 and the catalog.  
5. **Fallback.** Rejected or invalid jobs are resubmitted to their original AWS queue.

**Queue handling (Hook, Dec 7).** Routing a job to volunteers must never make it look complete, and a job that is not sent to volunteers must not lose its place for AWS or on-premises workers. RabbitMQ already provides the pieces: a consumer can hold a message without acknowledging it, and an unacknowledged message goes back to its queue if the consumer disconnects. The adapter uses them as follows:

1. Jobs marked volunteer-eligible are submitted to a candidate queue per job type (for example \<queue\>-volunteer) instead of the normal queue. Only the adapter consumes it.  
2. The adapter takes each message with manual acknowledgement and a small prefetch. The message is held, not removed, while the cost check runs; if the adapter crashes, RabbitMQ returns it to the candidate queue.  
3. Eligible: the adapter records the decision by job ID, publishes the replicas to owner queues with publisher confirms, and only then acknowledges the original message.  
4. Not eligible: the adapter republishes the original message, unchanged, to the job type's normal queue with publisher confirms, records the decision, then acknowledges it. The job keeps its job-queued status and runs on a normal worker.  
5. Volunteer path fails (no quorum by the replica cap, or the job's deadline passes): the adapter republishes the original message to the normal queue the same way.

**Why not a dead-letter exchange.** Rejecting the message into a dead-letter exchange would move it in one step, but on classic queues dead-lettering is at-most-once: the message leaves the source queue before it is safely republished, so it can be lost if the target is unavailable. Publish with confirm, then acknowledge, is at-least-once, and the decision recorded by job ID makes a redelivered message harmless: the adapter finds its earlier decision and only acknowledges. If JPL runs quorum queues, their at-least-once dead-lettering is a simpler alternative.

**What operators see.** The job record names the queue the job is waiting on (candidate, volunteer or normal). Its status stays job-queued while it waits, becomes job-started when a replica starts, and becomes job-completed only after validation and publish. Volunteer replicas carry their parent job ID, so they are not mistaken for separate jobs.

## Security risks
The main risk is a bad output reaching the science catalog. The design blocks that structurally: volunteer outputs land only in per-assignment staging paths, and only the adapter can publish, and only the canonical result. The table covers risks in this workstream; container signing and worker sandboxing sit with the worker team.

| Threat | How it shows up | Mitigation in this design |
| :---- | :---- | :---- |
| Fabricated result | Worker returns output without running the job | Replication with quorum; canaries; trust penalties |
| Collusion | One person runs several workers and returns matching fake outputs | Replicas go to different owners; owner identity checked at registration; canaries catch agreeing-but-wrong results |
| Credit farming | Many throwaway workers chase leaderboard credit | Probation with extra canaries; credit only after validation; one credit per job per worker |
| Inflated work claims | Worker reports a longer run time than it used | Credit uses the service's own estimate and timing, not the worker's self-report |
| Tampered upload | Files swapped after hashing, or written outside the staging path | Service recomputes SHA-256 on uploaded objects; upload URLs scoped to one assignment's path |
| Catalog poisoning | Bad output published as a science product | Volunteers never write to production storage; publish happens only after a valid outcome |
| Replay or duplicate | Same manifest sent twice, or after the deadline | Manifests idempotent per assignment; late results recorded but not credited once the job is decided |
| Stolen worker token | Attacker submits results as someone else | Tokens scoped to one worker, revocable, rotated; quarantine revokes immediately |
| Canary detection | Worker learns which inputs are canaries and answers only those honestly | Rotating canary pool; canaries use the same container, job type and archive inputs as real jobs |
| Data exposure | Volunteers see job inputs | Open data only, as agreed with JPL on Nov 23; no credentials in assignments beyond scoped URLs |

## Failure handling
Every failure path ends in one of two places: another replica, or the job's normal AWS queue. No job is lost, and the volunteer path can only add delay, never drop work. Each replica has a deadline, as in BOINC, where an instance not reported by its deadline is treated as lost and replaced ([BOINC paper, §4](https://arxiv.org/pdf/1903.01699)).

| Failure | Detected by | Response |
| :---- | :---- | :---- |
| Worker goes offline mid-job | Missed heartbeats or passed deadline | The broker returns the replica to the owner's queue; if no machine takes it before the deadline, the planner re-plans it to another owner |
| Job crashes on the worker | Non-zero exit code in the manifest | Count as an error; reissue until the error cap, then fall back to AWS |
| Replicas disagree | Validator outcome: inconclusive | Issue one more replica, up to the replica cap |
| No quorum at the cap | Validator outcome: invalid | Return the job to AWS; record the dissent for trust scoring |
| Job's own time budget runs out | Job-level deadline set at evaluation | Cancel open replicas; fall back to AWS |
| Too few eligible workers | Evaluator sees fewer than N distinct owners available | Do not approve; the job stays on AWS |
| Price data stale | Price table older than its allowed age | Refuse volunteer dispatch until prices are refreshed |
| Publish to HySDS fails | Adapter error | Keep the canonical result in staging; retry with backoff |
| Service restarts | Startup check | Reload open assignments from the database and resume; all writes are idempotent |

## Test plan
Tests run at three levels: unit tests with fixed price and output fixtures; integration tests against a mock job system and simulated workers, including deliberately faulty ones; and end-to-end runs on JPL golden datasets across controlled workers. The bad-actor workers are test fixtures: one perturbs outputs, one fakes run time, and a pair returns the same wrong answer.

| ID | Scenario | Pass condition | Covers |
| :---- | :---- | :---- | :---- |
| T-1 | Compute-heavy job evaluated | Approved for volunteers; decision logs prices and model version | FR-1–3, NFR-2 |
| T-2 | Data-heavy job evaluated | Rejected with reason "egress exceeds savings"; stays on AWS | FR-1, FR-3 |
| T-3 | Time-critical job submitted | Rejected before any cost math | FR-4 |
| T-4 | Replicas planned | No two replicas share an owner | FR-5 |
| T-5 | Worker returns wrong canary output | Worker quarantined; its unsettled credit reversed | FR-6, FR-11 |
| T-6 | Two outputs differ only by float noise within tolerance | Accepted at step 3; changing the tolerance profile changes the outcome with no code change | FR-7, NFR-3 |
| T-7 | One replica returns a perturbed output | Flagged; third replica issued; majority result becomes canonical | FR-8 |
| T-8 | Replicas never reach quorum | Job returned to AWS at the cap; no credit granted | FR-8 |
| T-9 | Valid job inspected | Validation record readable from the job, showing replicas issued and agreeing | FR-9, NFR-2 |
| T-10 | Job validated | Only the canonical output reaches the catalog; a worker cannot write outside its staging path | FR-10, NFR-5 |
| T-11 | Worker stops mid-job | Replacement replica issued after the deadline | FR-14 |
| T-12 | Same manifest sent twice | State and credit unchanged by the second call | FR-12, NFR-4 |
| T-13 | Colluding pair agrees on a wrong answer | Caught by a canary during probation; both quarantined; jobs they validated together are rerun | FR-11, FR-12 |
| T-14 | Dashboard feed compared with the ledger | Totals match exactly; only settled credit ranks | FR-13 |
| T-15 | Core run against the mock job system | Passes with no HySDS code imported outside the adapter | NFR-1 |
| T-16 | Job the evaluator rejects, on the candidate queue | Moved to the normal queue, runs on a normal worker, and never shown as completed by the adapter | FR-15 |
| T-17 | Adapter killed mid-decision, then restarted | The held message returns to the candidate queue and is routed exactly once; no job is lost or duplicated | FR-15, NFR-4 |

## Implementation plan
The workstream builds a thin end-to-end path in January and February, then hardens it in March, at 10–15 hours a week. Dates follow the Nov 23 team plan; the mid-April handoff moves to match the confirmed PSU deadline.

![spring 2027 plan · 4 phases, 2 milestones](images/verification-spring-plan.png)

spring 2027 plan · 4 phases, 2 milestones

| Phase | Deliverables | Exit evidence | Needs from others |
| :---- | :---- | :---- | :---- |
| January | Repo and adapter skeleton; cost evaluator with fixed test prices; exact and normalized comparator; one golden job measured end to end | Repeatable measured run; T-1 to T-3 pass | A small AIRS job with reference outputs (Hook); a test backend (a W210A lab machine or JPL's dev cluster); a worker that runs one job (Ayden) |
| February | Replica planner, validator and quorum, credit ledger, metrics feed, validation record on the job | A job goes dispatch, verify, credit; an uneconomic job is held back; a wrong result is flagged | Result manifest (Ayden, Vraj); dashboard contract (Vraj) |
| March | Canaries, trust and quarantine, tolerance comparator, adaptive replication, fault tests, cost assessment | All tests in the plan pass; measured vs estimated savings report | JPL tolerances; a second golden dataset for canary rotation |
| April | Fixes, documentation, demo script, test evidence, infusion plan with infrastructure as code | A teammate reproduces the demo from the docs | Confirmed PSU deadline |

## Open questions for JPL
Hook answered parts of the first four on Dec 6; what remains of them still blocks the cost model and comparator. The rest can be settled during January.

* ☐ **Cost baseline.** Answered by Hook (Dec 6): spot prices are the baseline to beat. Still open: which instance types, and what egress tier or negotiated rate applies to the mission account?  
* ☐ **First workload.** Hook (Dec 7): start with smaller workloads, for example AIRS on MAAP, whose jobs typically run 5 to 10 minutes. An open-source job with existing evaluators, possibly reusing NISAR's setup for a Google AlphaEvolve effort, could follow (Dec 6). Still open: which AIRS job, and its typical input size.  
* ☐ **Tolerances.** Hook (Dec 6): reuse JPL's existing tools that check products match within numerical tolerances. Still open: access to those tools and their settings for the first product.  
* ☐ **Input source.** Answered by Hook (Dec 6): inputs come from remote sources, mostly S3, so the egress term applies. Still open: which account pays it, and whether inputs need Earthdata Login. Volunteers can't hold those credentials, so the service would hand out pre-signed URLs instead.  
* ☐ **Replication policy.** Is a quorum of 2 from different owners acceptable? What streak length and minimum spot-check rate should adaptive replication use?  
* ☐ **Intake hook.** A candidate queue per job type, as proposed under Queue handling, or a flag on existing job types? Do HySDS deployments use classic or quorum queues? How would MAAP expose the volunteer option?  
* ☐ **Validation record.** Where on the HySDS job record should it live: new fields on the job status document, or a separate index?  
* ☐ **Publishing.** Should the adapter call dataset ingest directly, or submit a small HySDS publish job for the canonical result?  
* ☐ **Owner identity.** What check at worker registration is enough to treat two workers as different owners?  
* ☐ **Environment.** Workers run on the Penn State Harrisburg Linux lab (37 workstations each with a Quadro RTX 6000 GPU, pending PSU IT approval) and the team's own computers. The backend only has to be reachable from every worker, not from the whole internet. Options, in order of preference: one W210A lab machine, which lab workers reach over the campus network and team laptops reach on campus or through the PSU VPN (pending PSU IT approval); Sujen's dev cluster; or AWS as a paid fallback. Whichever host runs it, the backend is defined as code in the team repository (Docker Compose files), so JPL can redeploy it (Hook, Dec 7). Is Sujen's dev cluster available for spring testing?

## Sources
* [Penn State Capstone Project Meeting Notes](https://docs.google.com/document/d/12-ZkZKl-rN0Jg58WucUEG9DlWuZ8DC87nXyNRL3RSb8/edit): original proposal and the Oct 19 to Nov 30 tag-ups (PSU–JPL shared drive)  
* [PSU–JPL HySDS Capstone Implementation Plan, Nov 23](https://docs.google.com/document/d/11ztWhdSGkhdaUhAnUPaGXRDCqXrFAeEtS1aKDgppFJ8/edit)  
* [HySDS core source code](https://github.com/hysds/hysds): job\_worker.py (job states, per-job metrics, instance facts), dataset\_ingest.py (publish), event\_processors.py (job\_status-current index)  
* [HySDS documentation](https://hysds.github.io/docs/)  
* [Anderson, "BOINC: A Platform for Volunteer Computing" (2019)](https://arxiv.org/pdf/1903.01699): §3.4 validation, replication, adaptive replication, homogeneous redundancy; §4 deadlines  
* [Allen et al., "The Einstein@Home search for radio pulsars" (2013)](https://arxiv.org/pdf/1303.0028): §2.6.3 quorum from different volunteers  
* [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/): free uploads, free same-region S3 to EC2, 100 GB monthly free transfer out  
* [Upstash, "AWS S3 Pricing Explained (2026)"](https://upstash.com/blog/aws-s3-pricing-explained-2026), Oct 9, 2026: transfer-out tiers, US East

* [HySDS Codebase Walkthrough (AI agent context)](https://docs.google.com/document/d/18vblDHPLIngJ9AILUQIzgSrR6cD8L73cEpakDj7apIo/edit): code-level notes behind the HySDS details in this doc (PSU–JPL shared drive)

* [hysds-job-cost-attribution](https://github.com/hysds/hysds-job-cost-attribution): JPL's tool that assigns AWS cost to individual HySDS jobs
