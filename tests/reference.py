"""Small synthetic oracles. No I/O adapters, authentication or real science."""

from decimal import Decimal, DecimalException, Inexact, localcontext


def eligible(hours, gb, margin, urgent=False):
    """Draft illustrative assumptions only. Decimal values use hours, GB and USD."""
    if urgent:
        return False
    if any(v is None for v in (hours, gb, margin)):
        return False
    try:
        with localcontext() as ctx:
            ctx.traps[Inexact] = True
            t, size, floor = (Decimal(str(v)) for v in (hours, gb, margin))
            if not all(v.is_finite() and v >= 0 for v in (t, size, floor)):
                return False
            savings = (
                t * Decimal("0.45") - 2 * size * Decimal("0.09") - Decimal("0.05")
            )
            return savings > floor
    except DecimalException:
        return False


def pending(destinations, confirmed):
    """Decision alone never proves delivery. This only models known receipts."""
    return set(destinations) - set(confirmed)


def project(job, staged):
    """Replay a single synthetic parent with two preassigned independent owners."""
    assignments = job["assignments"]
    by_id = {a["assignment_id"]: a for a in assignments}
    if job["schema"] != "example-1" or len(assignments) != 2:
        raise ValueError("unsupported example")
    for field in ("assignment_id", "owner_alias", "worker_id"):
        if len({a[field] for a in assignments if a[field]}) != 2:
            raise ValueError("assignments must be independent")
    for assignment in assignments:
        expected = f"stage/{job['parent_job_id']}/{assignment['assignment_id']}/"
        if assignment["stage"] != expected:
            raise ValueError("incorrect staging prefix")
    if not job["signature_ref"] or not job["input_sha256"]:
        raise ValueError("missing evidence")
    manifests = {}
    settled = {}
    validated = False
    receipt = None
    for event in job["events"]:
        kind = event["kind"]
        key = event.get("assignment_id")
        if kind == "manifest":
            a = by_id.get(key)
            if not a or any(event[f] != a[f] for f in ("worker_id", "attempt_id")):
                raise ValueError("unassigned result")
            output = event["output"]
            numbers = (
                event["elapsed_seconds"],
                event["bytes_pulled"],
                event["exit_code"],
                output["size"],
            )
            if any(type(v) is not int or v < 0 for v in numbers):
                raise ValueError("expected nonnegative integer counters")
            if (
                event["exit_code"] != 0
                or output["path"] != a["stage"] + "result"
                or staged.get(output["path"]) != (output["size"], output["sha256"])
            ):
                raise ValueError("bad staged result")
            if manifests.setdefault(key, event) != event:
                raise ValueError("conflicting replay")
        elif kind == "validated":
            if (
                event["profile"] != "fixture-exact"
                or len(manifests) != 2
                or len({m["output"]["sha256"] for m in manifests.values()}) != 1
            ):
                raise ValueError("missing agreement")
            validated = True
        elif kind == "published":
            if not validated or not event["receipt"]:
                raise ValueError("premature publication")
            if receipt and receipt != event["receipt"]:
                raise ValueError("multiple publications")
            receipt = event["receipt"]
        elif kind == "settled":
            if not receipt or key not in manifests:
                raise ValueError("premature credit")
            settled[by_id[key]["worker_id"]] = manifests[key]["elapsed_seconds"]
        else:
            raise ValueError("unknown event")
    return {
        "verified_jobs": int(bool(receipt)),
        "settled_seconds": sum(settled.values()),
    }
