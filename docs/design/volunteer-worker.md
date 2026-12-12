# Volunteer Worker and Execution Design

> Snapshot of the [Google Doc](https://docs.google.com/document/d/1OAv1qhtwZrV3f_10yj3ARpHtNeTXjhmpcTk6BKKKOVA/edit) as of Dec 12, 2026. The Google Doc is the live version that JPL reviews and comments on, so edit it there and refresh this copy with the Sync design docs workflow.

**Owners:** Ayden McInerney, Vraj Patel. **Reviewer:** Jeremiah Allu. **Status:** working draft for the first-week-of-January design review with JPL. Comments welcome anywhere.  
Companion docs: [Verification and Cost Guardrail Design](https://docs.google.com/document/d/1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA/edit) (Jeremiah) and [Contributor Dashboard Design](https://docs.google.com/document/d/1B_xMWYwymElWIw6pTAkHJABPw8Xt2Ow5lyMqB_LTRos/edit) (Vraj).

## Summary
The volunteer worker is a modified HySDS Verdi worker. A compute owner installs it on a Linux machine and registers it through the volunteer portal, which also shows the owner's profile and stats. As Hook asked on Dec 6, it makes outbound connections only, so it works behind home routers and campus firewalls.

It takes jobs from its owner's queue on a volunteer-facing RabbitMQ, sends heartbeats, job status and metrics back over RabbitMQ and Redis so Mozart tracks it like any other Verdi worker, pulls the approved container and inputs (mostly from S3), runs the job at the lowest priority, and uploads outputs to a staging area for verification.

It never connects to the operational Mozart RabbitMQ, Redis, GRQ or OpenSearch, holds no JPL production credentials, never reports the host's name or IP address, and gives the machine back as soon as its owner needs it. Jobs run in the same HySDS containers as on AWS, through rootless Podman, Docker or Apptainer, so algorithm developers keep one version.

## Purpose and scope
This workstream covers everything that happens on the volunteer's machine, plus the volunteer-facing queue and telemetry endpoints the worker connects to.

* In scope: changes to Verdi for volunteer use, install and registration, receiving jobs, downloading inputs, running the approved container, uploading outputs, status and telemetry, and handling interruptions.  
* Out of scope: choosing which jobs go to volunteers, replicating them and checking results (Verification and Cost Guardrail Design); contributor stats and the leaderboard (Contributor Dashboard Design); memory offloading, which Hook flagged as a later topic (Dec 6).

## Starting point: the existing HySDS worker
From reading the HySDS code (details and file paths are in the HySDS Codebase Walkthrough in this drive):

* Verdi is a Celery worker. It consumes job messages from RabbitMQ queues on Mozart and runs hysds/job\_worker.py, which downloads inputs (hysds/localize.py), runs the job container through the Docker or Podman layer (hysds/containers/) and publishes outputs as one directory per product holding \<id\>.dataset.json and \<id\>.met.json.  
* While a job runs, Verdi reports status and metrics over its RabbitMQ and Redis connections, and Mozart uses them to track which workers are alive (Hook, Dec 6). Workers send a heartbeat every 60 seconds, and jobs on a worker that stops become job-offline.  
* Its connections are already outbound. Stock Verdi reaches the operational RabbitMQ, the Mozart and metrics Redis servers, GRQ and OpenSearch on JPL private addresses, with object-store credentials in celeryconfig.py.

**Approach.** Following Hook's Dec 6 answer, volunteers run a modified Verdi rather than a new agent. The changes are kept small so upstream HySDS updates still merge:

* Connection targets: Verdi points at a volunteer-facing RabbitMQ and Redis, separate from operations, with per-worker credentials (see Interface with the backend).  
* Privacy: the hostname and public IP Verdi records in every job record are replaced with the worker ID and a coarse platform class, and the WebDAV job directory server is turned off. It could not be reached behind NAT anyway.  
* Publishing: outputs go to a staging prefix instead of GRQ and production storage. The verification service publishes them once the results agree.  
* Container engine: Apptainer next to Docker and Podman for machines that have neither, taken from JPL's HC-642 work for SWOT.  
* Host control: owner limits, an idle check and the lowest CPU and I/O priority.

Test cluster: hysds-quick-start runs all of HySDS on one Linux host with rootless Podman (4+ vCPU, 16 GB RAM, about 30 GB disk) and includes a hello-world job to copy for the first golden job.

## User stories
Sujen asked for user stories from two sides (Nov 9): the volunteer who provides compute, and the developer or science user who submits work.

**Volunteers and compute owners**

* As a university lab administrator, I want to install a worker on idle lab machines that runs at the lowest priority, so that students never notice it.  
* As a lab user without root access, I want the worker to run under my normal account with a rootless container runtime, so that I can donate machines I do not administer.  
* As a volunteer, I want to sign up and register a machine with a single token from the volunteer portal, so that setup takes minutes and needs no help from JPL.  
* As a volunteer behind a home router or campus firewall, I want the worker to need no inbound ports or firewall changes, so that it works on the network I already have (Hook, Dec 6).  
* As a volunteer, I want to cap the CPU, memory, disk and GPU the worker may use and set the hours it may run, so that it never gets in the way of my own work.  
* As a volunteer, I want to know that a job can only read its own work folder and cannot reach my files or my local network, so that donating compute does not put my machine at risk.  
* As a volunteer, I want to see in the portal what my machines are running and what they have finished, so that I can trust what is happening on them.  
* As a volunteer, I want to stop or uninstall the worker at any time without losing credit for work already verified, so that I stay in control of my machine.  
* As a team captain, I want to register many machines under one owner account and team, so that our contribution adds up in one place.

**Developers, science users and operators**

* As a MAAP science user, I want to choose a volunteer queue when I submit a non-urgent job, so that it runs at lower cost (Hook, Nov 9; Sujen, Nov 30).  
* As an algorithm developer, I want my existing HySDS container and job spec to run on volunteer workers without changes, so that I do not maintain a second version.  
* As a science user, I want the job page to show where and how my result was verified, so that I can trust volunteer output as much as AWS output (Sujen, Nov 30).  
* As a HySDS operator, I want volunteer workers to appear in Mozart with live status and heartbeats like any other Verdi worker, so that I can monitor them with the tools I already use (Hook, Dec 6).  
* As a HySDS operator at JPL, I want volunteer workers to hold no production credentials and reach only the volunteer queue and telemetry endpoints, so that adding volunteers does not widen our attack surface.  
* As a HySDS operator, I want a job that a volunteer abandons to be reissued or sent back to AWS automatically, so that no work is lost.  
* As a HySDS operator, I want to revoke one worker or all of an owner's workers at once, so that I can stop a misbehaving machine from getting work.  
* As a mission lead, I want GPU jobs to run on volunteer GPUs, so that we can show savings on the most expensive cloud instances (Hook, Dec 6).

## Requirements
Each requirement maps to at least one test in the test plan. Values marked config are set per deployment, not hard-coded.

**Functional**

| ID | Requirement | Test |
| :---- | :---- | :---- |
| WR-1 | Register with a one-time token from the owner's portal account and receive per-worker RabbitMQ and Redis credentials, limited to the owner's queue and the worker's own telemetry keys. The token cannot be reused. | WT-1 |
| WR-2 | Open outbound connections only: AMQP over TLS (5671) to the volunteer RabbitMQ, TLS to the volunteer Redis (6379), and HTTPS (443) to the portal, the image registry and the URLs in a job. Open no listening ports and turn off the WebDAV job server. | WT-2 |
| WR-3 | Take jobs only while the machine is within its owner's limits (schedule, idle check, free disk), one job at a time. | WT-3 |
| WR-4 | Download every input listed in the job before the run, using HySDS localize, and check its SHA-256 when the job gives one. | WT-4 |
| WR-5 | Pull the container by image digest and refuse to run an image whose digest or signature does not match. | WT-5 |
| WR-6 | Run the job in a rootless container at the lowest CPU and I/O priority (nice 19, idle I/O class, and the lowest cgroup CPU weight where the system allows it), within the CPU, memory, GPU and time limits from the job or the owner's config, whichever is lower. | WT-6 |
| WR-7 | Give the container its job directory only, with networking off unless the job type is marked as needing it. | WT-7 |
| WR-8 | Send Verdi's heartbeat every 60 seconds (config) and job status updates (started, completed, failed, released) with run metrics, so Mozart tracks volunteer workers like any other Verdi worker. | WT-8 |
| WR-9 | Upload outputs only under the job's staging prefix with the scoped upload policy in the job, then report a result manifest with each output's path, size and SHA-256, plus exit code, run time, bytes downloaded and platform class. | WT-9 |
| WR-10 | When the owner pauses or stops the worker mid-job, or the job passes its time limit: stop the container, delete partial outputs, return the job message to the queue and report the job as released. | WT-10 |
| WR-11 | Delete the job directory once the result is reported or the job is released, and keep the input cache under its size limit. | WT-11 |
| WR-12 | Stop taking jobs when the broker refuses the worker's credentials or the portal reports the worker as quarantined or revoked. | WT-12 |
| WR-13 | Pass a GPU to a job only when the owner has opted in and the job spec requests one. | WT-13 |
| WR-22 | Cap each job's memory, make the job the kernel's first choice if memory runs out, and release the job when the owner's programs come under memory pressure. | WT-21 |

**Non-functional**

| ID | Requirement | Test |
| :---- | :---- | :---- |
| WR-14 | Never send the host's hostname, IP address, username or any path outside the job directory in job records, telemetry or logs. | WT-14 |
| WR-15 | Run without root on Linux x86\_64 with rootless Podman, Docker or Apptainer. | WT-15 |
| WR-16 | Install with one command and register in under 10 minutes on a supported OS. | WT-16 |
| WR-17 | Recover from a reboot, crash or network loss: an unfinished job returns to the queue when the connection drops, and on restart the worker deletes the partial job directory and returns to idle. | WT-17 |
| WR-18 | Store the worker credentials in a file readable only by the worker's user account. | WT-1 |
| WR-19 | Build as a small, documented change set on HySDS Verdi in Python, so upstream updates still merge, with unit tests and SonarQube reports. | CI |
| WR-20 | Work with no inbound network access: behind NAT, home routers and campus firewalls. | WT-20 |
| WR-21 | Let a worker's credentials reach only its owner's queue and its own telemetry keys, never another owner's queue or the operational Mozart services. | WT-19 |

## Worker lifecycle
![worker lifecycle](images/worker-lifecycle.png)

The worker is always in one of the states below. Each worker runs one job at a time in the first version.

**States**

| State | What the worker is doing |
| :---- | :---- |
| Unregistered | Installed but holds no worker credentials. |
| Idle | Connected to the volunteer RabbitMQ and waiting for a job on its owner's queue. Sends heartbeats. |
| Paused | The owner's limits are not met (outside the schedule, someone using the machine, low disk) or the owner paused it. Takes no jobs but keeps sending heartbeats. |
| Downloading inputs | Fetching the container image and inputs and checking digests and checksums. |
| Running | Container running at the lowest priority. Heartbeats and status updates continue. |
| Uploading outputs | Writing outputs and logs under the job's staging prefix. |
| Reporting | Sending the final status with the result manifest, then acknowledging the job message. |
| Released | Gave the job back (owner reclaimed the machine, time limit, error). Partial outputs deleted and the message returned to the queue. |
| Quarantined | An operator removed its permission to take jobs after a failed canary or repeated disagreement. Stays installed and sends status only. |
| Revoked | Credentials deleted. The worker exits until it is registered again. |

**Transitions**

| From | Event | To |
| :---- | :---- | :---- |
| Unregistered | Owner runs register with a valid token | Idle |
| Idle | Owner's limits stop being met, or owner pauses | Paused |
| Paused | Limits met again, or owner resumes | Idle |
| Idle | Job message delivered from the owner's queue | Downloading inputs |
| Downloading inputs | All inputs and the image verified | Running |
| Downloading inputs | Digest or checksum mismatch, or download fails after retries | Released (error reported) |
| Running | Container exits, with any exit code | Uploading outputs |
| Running | Time limit reached | Released (timeout reported) |
| Running | Owner reclaims the machine or pauses | Released, then Paused |
| Running | Machine shuts down or loses the network; the broker returns the job to the queue | Released at next start |
| Uploading outputs | All uploads done | Reporting |
| Reporting | Final status sent and job message acknowledged | Idle |
| Released | Job message returned to the queue | Idle or Paused |
| Any registered state | Operator quarantines the worker | Quarantined |
| Quarantined | Operator lifts the quarantine | Idle |
| Any registered state | Credentials rejected | Revoked |

**Heartbeats and lost workers.** The worker keeps Verdi's 60-second heartbeat, and AMQP connection heartbeats let the broker notice a dead connection. The job message is acknowledged only after the result is reported, so if the worker disappears the broker puts the job back on the queue and Mozart marks the job offline. The verification service then waits for another of the owner's machines, re-plans the replica to a different owner or sends the job back to AWS. A result that arrives after the job is decided is recorded but earns no credit.

**Shutdown mid-job.** Nothing is resumed. On the next start the worker finds the unfinished job in its local state file, deletes the partial job directory and reports it as released.

**Long jobs.** RabbitMQ returns a message to the queue when its acknowledgement takes longer than the delivery timeout (30 minutes by default), so the volunteer queues set that timeout above the longest job time limit.

## Registration and identity
Registration follows the self-service model Sujen described on Nov 30, like registering a GitLab CI/CD runner, and runs through the volunteer portal Hook described on Dec 6\. The worker connects out; nothing connects into the volunteer's network.

1. The owner signs up in the volunteer portal with a verified account and can join a team. The same portal shows their machines and stats (Contributor Dashboard Design).  
2. The portal shows install steps for the owner's OS and generates a registration token.  
3. On the machine, the owner runs the installer and then vc-verdi register \--token \<token\>. The worker sends the token and its platform class over HTTPS and receives a worker ID plus its own RabbitMQ and Redis credentials.  
4. The worker stores the credentials in a file readable only by its own user account, connects to the volunteer RabbitMQ and starts taking jobs from its owner's queue.

**Decisions**

| Item | Decision |
| :---- | :---- |
| Registration token | Single use, expires after 24 hours (config), tied to one owner account, creates one worker. |
| Worker credentials | One RabbitMQ user and one Redis user per worker, created at registration and rotated every 30 days (config) through the portal. The RabbitMQ user may only read its owner's queue and publish its own events. The Redis user may only append to its own status and metrics keys. |
| Owner queue | One queue per owner, shared by all of that owner's machines. The verification service sends each replica of a job to a different owner's queue, which keeps replicas on independent owners. |
| Revocation | The owner or a JPL operator can revoke one worker or all of an owner's workers in the portal. Their RabbitMQ and Redis users are deleted, so the next connection fails and the worker moves to Revoked. |
| Quarantine | An operator removes the worker's read permission on its owner queue. The worker stays connected, sends status only and checks the portal for its state. |
| Owner identity | One verified account per person or organization. The verification design sends replicas only to different owners, so the portal confirms the email address and, for organizations, an institutional domain. Whether JPL needs a stronger check is an open question. |
| Platform class | OS, CPU architecture, CPU family, GPU model and container runtime, reported at registration and in every manifest. No hostname or IP. The replication planner uses it to group workers that should produce identical outputs. |

## Container execution
HySDS core runs jobs through Docker or Podman (hysds/containers/factory.py). Hook notes that JPL has also run HySDS jobs on Singularity, and Michael Cayanan confirmed that Verdi support for Apptainer is planned for SWOT, starting around mid-January 2027 (HySDS core ticket HC-642, Dec 7). The worker will use that work rather than a separate engine. The worker supports three runtimes behind one interface, chosen at install time:

**Runtimes**

| Runtime | Where it fits | Notes |
| :---- | :---- | :---- |
| Podman (rootless) | Default on Linux | Same engine hysds-quick-start uses and the alternative engine JPL recorded in the HySDS wiki (ADR-002). Reuses the HySDS Podman code. Needs no root daemon. |
| Docker | Machines where the owner already runs Docker | Reuses the HySDS Docker code. Rootless mode recommended. |
| Apptainer | Campus labs and clusters without admin rights or Docker | Comes from JPL's HC-642 work for SWOT. Pulls the same OCI image by digest and converts it to a SIF file. On Dec 2 we installed it unprivileged on a Penn State Harrisburg lab machine and ran a CUDA container on its GPU. We will test HC-642 builds on the lab as they land. PSU IT prefers Apptainer to Docker on the lab, because Docker needs root-level access, and may install it on every lab machine (Dec 7). |

**Same code on every replica.** Every replica pulls the same image by digest from the approved registry, and the worker checks the digest before it runs anything. Signature checks are added once JPL picks a signing scheme.

**Lowest priority.** Hook suggested starting Verdi under nice (nice job\_worker.py), so the kernel lowers volunteer work whenever the owner's own processes need the machine. That lowers CPU priority but does not free memory (Dec 6, Dec 7), so the worker layers four controls:

* CPU: nice 19 and, where an administrator has delegated the CPU controller, the lowest CPU weight, so the job only uses cycles nothing else wants. By default systemd delegates only the memory and pids controllers to normal users.  
* Disk: the idle I/O class, so the owner's file access goes first.  
* Memory: a hard cap per job, the job first in line if memory runs out, and a watchdog that hands the machine back under memory pressure (see Memory below).  
* Machine in use: GPU time does not yield by priority, so the idle check pauses the worker and releases the job when someone is logged in at the console, another user's process is on the GPU, or load from other users passes a threshold. Lab users also log in over SSH, so the console check alone is not enough (PSU IT, Dec 7).

**Memory.** nice does nothing for memory, so a job that grows can still push the owner's programs into swap or out of memory (Hook, Dec 7). The worker uses four layers, cheapest first:

**Memory controls**

| Layer | How it works | Without admin rights? |
| :---- | :---- | :---- |
| Admission | Take a job only if its expected peak memory (from past runs of the job type, or the job spec) fits under the owner's cap and under the memory available right now. | Yes |
| Hard cap | The runtime's \--memory flag puts the container under a cgroup v2 memory limit, with swap off for the job. A soft limit (--memory-reservation) sits a little lower, so the kernel reclaims the job's memory before anything is killed. A job that hits the hard cap is stopped and released. | Yes on Ubuntu 22.04 and similar systems: systemd delegates the memory controller to normal users by default, and Apptainer, Podman and Docker all support the flag rootless there |
| Killed first | The job's processes get the highest out-of-memory score (oom\_score\_adj 1000), so if the machine runs out of memory the kernel kills the volunteer job before any of the owner's programs. This is the memory counterpart to nice. | Yes: any process may raise its own score |
| Pressure watchdog | Every few seconds the worker reads the kernel's memory pressure (/proc/pressure/memory) and available memory. If the owner's programs start stalling on memory, it stops the job and releases it before the kernel has to step in. Losing partial work is acceptable (Hook, Dec 7). | Yes: pressure tracking is on by default in Ubuntu kernels |

**Fallback and checks.** Where a machine has no cgroup v2 memory delegation, the watchdog enforces the owner's cap by measuring the job's memory use instead. The worker does not use ulimit \-v, because GPU programs reserve far more virtual memory than they use. Before the lab trial we will confirm the setup on one lab machine: cat /sys/fs/cgroup/user.slice/user-\$(id \-u).slice/user@\$(id \-u).service/cgroup.controllers should list memory, and /proc/pressure/memory should exist.

**Limits**

| Limit | Default | Source |
| :---- | :---- | :---- |
| CPU | All cores at the lowest priority | Owner can cap the core count |
| Memory | The job's expected peak plus headroom, never more than half of RAM (config) | Owner config; enforced as described under Memory |
| Disk | The job spec disk\_usage must fit with 10 GB to spare (config) | Job spec and owner config |
| GPU | Off until the owner opts in | Passed only when the job spec sets runtime\_options.gpus, matching how HySDS uses HYSDS\_GPU\_AVAILABLE |
| Time | soft\_time\_limit and time\_limit from the job spec | The worker stops the container at time\_limit and releases the job |

**Isolation.** The container sees its job directory (read-write) and its inputs (read-only), nothing else from the host. It runs as an unprivileged user with no added capabilities. Networking is off by default because inputs are downloaded before the run; a job type that needs the network during its run is marked as such.

**Reused from HySDS:** the Celery consumer, job\_worker.py, localize.py for downloads and their metrics, the Docker and Podman engines, the job directory layout with \_job.json and \_context.json, the dataset directory format (\<id\>.dataset.json, \<id\>.met.json), and status and heartbeat reporting. Changed: connection targets, host facts (hostname and public IP), the WebDAV job server (off) and publishing, which goes to staging and is completed by the verification service.

## Data handling
Inputs and outputs move as follows. The worker never writes to production storage.

| Step | How it works |
| :---- | :---- |
| Inputs | Downloaded before the container starts from the sources in the job, mostly S3 (Hook, Dec 6), through pre-signed URLs or public buckets, and checked against SHA-256 when given. Size, time and transfer rate are recorded per input, as HySDS localize does. |
| Input cache | Files are cached by SHA-256 up to a size the owner sets (default 20 GB), oldest unused first out. The worker reports its cached hashes in its status, so the verification service can send replicas to owners whose machines already hold an input. That cuts S3 egress, the main cost in the guardrail model. |
| Outputs | Uploaded under the job's own staging prefix with a pre-signed S3 upload policy that is limited to that prefix and expires at the deadline. |
| Result manifest | Sent in the final job status: path, size and SHA-256 of every output file, plus exit code, run seconds, bytes downloaded and platform class. The verification service re-checks the hashes against the uploaded files. |
| Telemetry | Heartbeats, job status and metrics go over the volunteer RabbitMQ and Redis, the same channels Verdi uses today. A relay forwards them to Mozart and the metrics index after checking which worker sent them. |
| Logs | Container output (stdout and stderr, capped at 10 MB) is uploaded with the outputs so failures can be triaged. |
| Cleanup | The job directory is deleted once the result is reported or the job is released. Lab accounts have limited storage (Dhruv, Dec 1), so the worker also refuses work when free disk is below its reserve. |
| Data scope | Open data only, as agreed with JPL on Nov 23\. Jobs carry no credentials beyond the scoped URLs. |

## Interface with the backend
Every connection starts from the worker. The worker never reaches the operational Mozart RabbitMQ, Redis, GRQ or OpenSearch. It talks to a volunteer edge that the verification service bridges to HySDS. All of this is proposed until JPL and the verification workstream sign off.

| Channel | Port | What flows |
| :---- | :---- | :---- |
| Volunteer RabbitMQ (own virtual host or instance) | 5671 (AMQP over TLS) | Job messages on the owner's queue: the HySDS job JSON plus container digest, input URLs, staging upload policy, replica ID and deadline. The worker acknowledges a message only after the result is reported. Heartbeats and Celery task events go back on the same connection. |
| Volunteer Redis | 6379 (TLS) | Job status updates and run metrics, appended to keys named after the worker (for example vc:status:\<worker\_id\>), so the relay knows which worker sent each entry. |
| Volunteer portal API | 443 (HTTPS) | POST /workers/register exchanges a token for a worker ID and credentials. POST /workers/{id}/rotate issues new credentials before they expire. GET /workers/{id}/state returns active, quarantined or revoked. |
| Object storage and image registry | 443 (HTTPS) | Input downloads, output uploads to the staging prefix, image pulls by digest. |

On the HySDS side, the verification service publishes replicas into owner queues, and a relay passes status and metrics from the volunteer edge to Mozart and OpenSearch, so volunteer workers and their jobs show up in Mozart. A message left unclaimed in an owner's queue past its time to live is dead-lettered back to the verification service, which re-plans it to another owner. These channels replace the REST calls for assignments, heartbeats and results in the earlier draft.

## Supported platforms and test environment
First version: Linux on x86\_64 (Ubuntu 22.04 and 24.04, RHEL 8 and 9 compatible). HySDS job containers are Linux images, and the capacity we can reach first, campus labs and clusters, runs Linux. macOS and Windows would need a Linux VM (Podman machine or Docker Desktop) and are deferred. ARM64 can follow later, since HySDS already supports architecture-specific image URLs.

**Test machines**

| Machine | What it gives us | Status |
| :---- | :---- | :---- |
| Penn State Harrisburg Linux lab (Sun Lab), rooms W210 and W210A | 37 Dell Precision 5820 workstations: Xeon W-2245 (16 threads), 125 GB RAM, Quadro RTX 6000 (24 GB), Ubuntu 22.04 LTS, 2 TB local SSD with about 1.5 TB free. No root, but unprivileged Apptainer works with GPU access. Outbound connections are unrestricted, at the machine and university firewalls (PSU IT, Dec 7). The GPUs suit the GPU demo Hook asked for (Dec 6). | PSU IT (Kevin Myer) is testing the design on development machines before we start (Dec 7\) |
| Prof. Reza's NVIDIA Blackwell workstation | Research GPU machine, but the GPU code in the job containers has not been adapted for its Blackwell GPUs yet | Not used for now |
| Team laptops | Workers under a second owner for result comparison, a development backend (the HySDS quick-start in a Linux VM with 16 GB of RAM and 4+ CPUs), and a worker behind a home router to test NAT. The team's MacBooks are Apple Silicon (ARM64), so x86\_64 job images run under emulation in the VM; which architectures the AIRS image is built for is still open | Available |
| AWS instances | Extra workers under a separate owner; Sujen confirmed AWS machines are fine for testing (Nov 30\) | Paid fallback only, if neither the lab nor JPL's dev cluster can host the tests. The team laptops already give a second owner |

The demo needs at least two workers with different owners for result comparison: for example lab machines under one owner and a laptop worker under another.

**Running on the lab (PSU IT, Dec 7).** What PSU IT told us, and how the worker fits it:

* Machines: workers run on the W210A machines (the alpha lab), where PSU IT keeps research jobs. The team gives PSU IT the list of machines in use, so patch reboots can be planned around running jobs.  
* Storage: home directories are NFS mounts from University Park, so the worker, its Apptainer image cache and job directories go on the local SSD instead.  
* Reboots: a few critical patches need an immediate reboot. The running job is lost but returns to its queue, because the worker never acknowledged it. How the worker restarts after a reboot is still to settle with PSU IT: a systemd user service with lingering (an administrator enables it), a cron @reboot entry, or a tmux session started by hand, which does not survive a reboot.  
* Sharing machines: students usually train on a single machine. If other users' work keeps pausing a worker, it is moved to a free machine.  
* Backend: if PSU IT agrees, the volunteer RabbitMQ, Redis and portal run on one W210A machine, and lab workers reach it over the campus network. Team laptops reach it on campus or through the PSU VPN. A patch reboot of that machine stops the backend for a few minutes; workers reconnect and unfinished jobs return to their queues.

## Security risks
Threats on the worker side. Threats to results (fabricated outputs, collusion, credit farming) are covered in the verification doc.

| Threat | How it shows up | Mitigation |
| :---- | :---- | :---- |
| Tampered container | An image other than the approved one reaches a volunteer's machine | Pull by digest from the approved registry; check the signature once JPL picks a scheme; refuse on mismatch (WR-5) |
| Container escape | Job code tries to reach the host or the owner's files | Rootless runtime, unprivileged user, no added capabilities, only the job directory mounted, networking off by default (WR-6, WR-7) |
| Stolen worker credentials | Someone takes jobs or sends status as another worker | Per-worker users limited to one owner queue and the worker's own keys, readable only by its account, rotated and revocable; results still need a quorum (WR-21) |
| Abuse of the internet-facing RabbitMQ or Redis | Someone tries to read other owners' queues, flood the broker or reach operations | Separate virtual host or instance from the operational Mozart services, TLS only, per-user permissions, connection and rate limits, management interface not exposed (WR-21) |
| Spoofed telemetry | A worker reports status or metrics for another worker | Each worker can append only to its own keys and publish only its own events; the relay checks the sender and the schema before forwarding |
| Attack on the volunteer machine | Someone reaches a service the worker exposes | Nothing to reach: the worker opens no ports and makes outbound connections only (WR-2, WR-20) |
| Volunteer privacy | Job records reveal where a volunteer is | No hostname, IP or username sent (WR-14); platform reported only as a coarse class |
| Fake worker software | A tampered installer or update | Signed releases from the team repo; the installer checks the checksum |
| Host resources exhausted | A job uses all memory or disk and disrupts the owner | Owner caps, disk reserve, time limits and lowest priority |
| Data exposure | A volunteer reads sensitive inputs | Open data only (Nov 23); no credentials in jobs beyond scoped URLs |

## Failure handling
Every failure ends with the job either completed or back in a queue; the verification service decides whether to reissue it to another owner or send it back to AWS.

| Failure | Detected by | Response |
| :---- | :---- | :---- |
| Owner shuts the machine down mid-job | The broker misses AMQP heartbeats and drops the connection; at next start the worker finds the unfinished job in its state file | The broker returns the job to the queue; the worker deletes partial output and reports it as released |
| Maintenance window (Sun Lab: Sunday mornings) | Blackout schedule in the owner config | Stop taking jobs before the window and take only jobs whose time limit ends before it starts |
| Owner needs the machine | Idle check (console user logged in, or CPU load above a threshold) or owner pause | Stop the container, return the job to the queue, report it released, move to Paused |
| Network loss | Connection drops | Reconnect with backoff; the job goes back to the owner's queue for this or another of the owner's machines |
| Volunteer edge unreachable | Connections fail | Back off up to 15 minutes; keep a finished result and report it when the connection returns, which counts if the replica is still open |
| Job waits too long in an owner's queue | Message time to live expires | Dead-lettered to the verification service, which re-plans it to another owner |
| Job outlasts the broker's acknowledgement timeout | RabbitMQ returns the message to the queue | Prevented by setting the volunteer queues' timeout above the longest job time limit |
| Container pull fails | Registry error or digest mismatch | Retry three times, then release the job with an error code |
| Disk full | Free-space check before taking a job and during downloads | Refuse or release the job; trim the cache to its limit |
| Job passes its time limit | Timer against time\_limit | Stop the container and release the job with a timeout code |
| Job crashes | Non-zero exit code | Upload logs and report the exit code; the verification service decides whether to reissue |
| Upload interrupted | Upload error or missing part | Retry the upload, then release the job |
| Job goes over its memory cap | Out-of-memory event in the job's cgroup, or the watchdog | Stop the container and release the job with a memory code |
| Owner's programs need memory | Memory pressure watchdog | Stop the job, release it and move to Paused |

## Test plan
Tests run against a local volunteer edge first (hysds-quick-start with a volunteer virtual host), then against JPL's, on at least two runtimes. WT-18 is the end-to-end run JPL asked for.

| ID | Scenario | Pass condition | Covers |
| :---- | :---- | :---- | :---- |
| WT-1 | Register with a fresh token, then reuse it | First succeeds and stores credentials readable only by its user; second is refused | WR-1, WR-18 |
| WT-2 | Scan the host and capture traffic while a job runs | No listening ports; connections go only to the volunteer RabbitMQ (5671), Redis and HTTPS endpoints | WR-2 |
| WT-3 | Schedule closed, disk below reserve, or console user active | No jobs taken | WR-3 |
| WT-4 | Input with a wrong checksum | Run refused and error reported; nothing executed | WR-4 |
| WT-5 | Job names an image whose digest does not match | Container not run | WR-5 |
| WT-6 | CPU-heavy job while a user runs a benchmark on the same machine | Job runs at nice 19 with idle I/O; the user's benchmark slows by less than 10% (config) | WR-6 |
| WT-7 | Job tries to read a host file and open a network connection | Both fail | WR-7 |
| WT-8 | Watch Mozart while a job runs, then cut the worker's network | Worker and job show live status; after the cut the broker returns the job to the queue and Mozart marks the worker offline | WR-8, WR-17 |
| WT-9 | Normal golden job | Outputs land only under the staging prefix; manifest hashes match the uploaded files | WR-9 |
| WT-10 | Owner pauses mid-run | Container stopped, partial outputs deleted, job back on the queue and reported released | WR-10 |
| WT-11 | Run 20 jobs in a row | Job directories removed; cache stays under its limit | WR-11 |
| WT-12 | Operator quarantines, then revokes the worker | Quarantined: no new jobs, status still sent. Revoked: connection refused and the worker stops | WR-12 |
| WT-13 | GPU job, with and without the owner opting in | Not taken without opt-in; runs with the GPU after opt-in | WR-13 |
| WT-14 | Inspect job records, telemetry and logs | No hostname, IP, username or outside paths | WR-14 |
| WT-15 | Same golden job on Podman, Docker and Apptainer | Identical outputs from all three | WR-15 |
| WT-16 | Fresh install on Ubuntu 22.04 from the docs | Registered and idle within 10 minutes | WR-16 |
| WT-17 | Reboot during a run | Job returns to the queue; on restart the partial job directory is deleted and the worker returns to idle | WR-17 |
| WT-18 | JPL golden dataset on two workers with different owners | Results match and the job validates in the verification service | End to end |
| WT-19 | Use one worker's credentials to read another owner's queue, write another worker's Redis keys and connect to the operational services | All refused | WR-21 |
| WT-20 | Run a job on a laptop behind a home router with no port forwarding | Job completes and reports normally | WR-20 |
| WT-21 | A job allocates past its memory cap; separately, the owner starts a memory-heavy program while a job runs | First: the job is stopped and released at the cap. Second: the job is released before the owner's program is killed or swaps heavily | WR-22 |

## Implementation plan
January to mid-April, at about 10 hours a week per person. The verification workstream needs a worker that runs one golden job end to end in January, so that comes first.

| Phase | Deliverables | Exit evidence | Needs from others |
| :---- | :---- | :---- | :---- |
| January | hysds-quick-start running the hello-world job. Volunteer mode for Verdi: separate RabbitMQ virtual host and Redis user, host facts removed, WebDAV off, outputs to a staging prefix. One owner queue set up by hand. | One golden job runs end to end from an owner queue on one Linux machine; WT-4, WT-5 and WT-9 pass | A small AIRS job with reference outputs (Hook); a test backend (a W210A lab machine or JPL's dev cluster); replica message format (Jeremiah) |
| February | Portal registration and per-worker credentials, owner limits and idle check, telemetry relay into Mozart, two workers with different owners. This is the agreed point for Vraj to move to the dashboard. | A job is replicated to two owners and validated; WT-1 to WT-3, WT-8, WT-10 and WT-19 pass | Replica routing in the verification service (Jeremiah); JPL guidance on the volunteer RabbitMQ and Redis |
| March | Apptainer support from JPL's HC-642 work, a GPU job on the lab's RTX 6000s, failure, NAT and security tests, lab trial if approved | All tests in the plan pass on at least two runtimes | PSU IT approval; a GPU algorithm for the demo (JPL); HC-642 progress (Michael Cayanan) |
| April | Installer, documentation, demo script, test evidence, and infrastructure as code for the volunteer RabbitMQ and Redis so JPL can redeploy them | A teammate installs and registers a worker from the docs alone | Confirmed PSU deadline |

## Open questions for JPL
* Where should the volunteer queues live: a separate RabbitMQ virtual host or instance bridged to Mozart (for example with a shovel), and who runs it for the demo? We propose one queue per owner so the verification service controls which owners get each replica.  
* Is a separate volunteer Redis with per-worker keys and a relay into Mozart acceptable, or should volunteer Verdi write to a Mozart Redis directly through restricted users?  
* Hook's Dec 6 answer covered Verdi's own RabbitMQ and Redis connections. Does the algorithm container itself need network access once its inputs are downloaded, or can it run with networking off?  
* Which container registry will hold the approved images, and how are they signed?  
* Can the team follow HC-642 (Verdi on Apptainer for SWOT, starting mid-January) and test early builds on the Penn State lab machines?  
* Which recent GPU algorithm would make the best demo on the lab's RTX 6000 GPUs?  
* What is the longest job JPL would send to volunteers? MAAP's DPS caps jobs at 24 hours. The answer sets the broker's acknowledgement timeout, and long jobs are more likely to be interrupted on shared machines.  
* Is Linux on x86\_64 enough for the first version, or does JPL want macOS or Windows volunteers in the demo?

## Sources
> * [Penn State Capstone Project Meeting Notes](https://docs.google.com/document/d/12-ZkZKl-rN0Jg58WucUEG9DlWuZ8DC87nXyNRL3RSb8/edit)  
> * [Verification and Cost Guardrail Design](https://docs.google.com/document/d/1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA/edit)  
> * [HySDS core source code](https://github.com/hysds/hysds)  
> * [HySDS Codebase Walkthrough (AI agent context)](https://docs.google.com/document/d/18vblDHPLIngJ9AILUQIzgSrR6cD8L73cEpakDj7apIo/edit)  
> * [HySDS quick-start (single-host test cluster)](https://github.com/hysds/hysds-quick-start)  
> * [HySDS LLM wiki (ADR-002: Podman as the alternative container engine)](https://hysds.github.io/hysds-llm-wiki/)  
> * [Apptainer documentation](https://apptainer.org/docs/)  
> * Hook Hua, replies of Dec 6 to the design questions and the PSU computing email  
> * [RabbitMQ documentation](https://www.rabbitmq.com/docs/access-control): access control, dead lettering and acknowledgement timeouts  
> * [Redis access control lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)  
> * [HySDS core ticket HC-642](https://hysds-core.atlassian.net/browse/HC-642): Verdi on Apptainer for SWOT
