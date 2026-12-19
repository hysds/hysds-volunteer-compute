# Volunteer edge contract v0.1 · proposed for #8

Review with worker, verification and dashboard owners before implementation.
The synthetic bundle combines separate views for a single test. Never transmit
the whole bundle to a worker or browser. No transport or registry is live.

| Boundary | Producer → consumer | Proposed contract |
| --- | --- | --- |
| Portal HTTPS | Worker ↔ registration service | See portal.openapi.json. Credentials scoped to one worker. No data-plane job calls. |
| RabbitMQ over TLS | Adapter → owner queue | Parent ID, generation, assignment ID, attempt ID, UTC deadline, approved job spec, immutable digest, signer reference, trusted input hashes and scoped stage policy. |
| Volunteer Redis over TLS | Worker → relay | Proposed streams vc:status:<worker_id> and vc:metrics:<worker_id>. Bind identity to credentials. Carry schema, event ID, sequence, parent, assignment, attempt, UTC time, state and metrics. |
| Final report | Worker → relay | Status event with manifest, exit code, elapsed seconds, bytes pulled, platform, staged relative paths, sizes and SHA-256. Acknowledge the broker delivery only after agreed durable receipt. |
| Trusted service | Relay → verification and HySDS | Recompute hashes, check independent owners, apply approved comparator, record decision and publish one canonical product. Relay sanitized telemetry only. Confirm Mozart and GRQ REST calls separately. |
| Public totals | Trusted aggregate → browser | Allow only verified_jobs, settled_seconds and as_of in this example. No execution identifiers. Extend by separate review. |

Assignment ID is the worker draft's replica ID. Preserve it on redelivery.
An authorized retry changes attempt ID. Reassignment to another owner gets
a fresh assignment, superseding the old one. A changed routing plan receives
a new generation. Retransmission never creates a new logical plan. Enforce
current generation and active attempt on the trusted side. Never accept an
owner alias supplied by a worker as proof of independence.

## Example semantics

The offline example contains two assignments from different owners, one output
per assignment and exact fixture agreement. Input and output hashes represent
the UTF-8 strings input and result, without a newline. Digest and signature
references are placeholders. The verifier fixture supplies trusted staged
metadata separately. Over the wire use arrays for multiple files. Times are
UTC, sizes in bytes and durations in seconds. No raw URL or credential belongs
in a persistent event. Group the fixture events under its parent and generation.
The example uses nonnegative integer counters and separate staging prefixes.
Two successful 300-second assignments produce one published job and 600
settled seconds. Pricing and scientific tolerance are separate decisions.

Reject incompatible major schemas. Ignore an identical replay after checking
identity. Flag conflicting duplicates for review. Record late results without
credit. A terminal error, unverified receipt or missing evidence must not create
settlement. Agree the receipt mechanism, replay window, retention and version
negotiation before enabling integration. Test stale attempts, worker interruption,
malformed data and shared-owner cases against real adapters when available.

The fixture omits transport headers, credentials, real signatures, live job
specs, deadlines in motion and production error handling. The control plane
must still decide stream persistence, how the worker sees receipt confirmation,
and how an expired owner assignment is reconciled if dead lettering fails.
