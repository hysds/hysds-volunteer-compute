import hashlib
import json
import unittest
from copy import deepcopy
from pathlib import Path

from tests.reference import eligible, pending, project

FIXTURE = Path(__file__).parent / "fixtures" / "job.json"


class Contract(unittest.TestCase):
    def setUp(self):
        self.job = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.events = self.job["events"]
        self.staged = {
            f"stage/P1/R{i}/result": (6, hashlib.sha256(b"result").hexdigest())
            for i in (1, 2)
        }

    def check_rejected(self):
        with self.assertRaises(ValueError):
            project(self.job, self.staged)

    def test_public_projection(self):
        totals = project(self.job, self.staged)
        self.assertEqual(totals, {"verified_jobs": 1, "settled_seconds": 600})
        self.assertEqual(
            self.job["public"], dict(totals, as_of="2027-01-10T12:15:00Z")
        )

    def test_replayed_manifest_and_credit(self):
        self.events.extend(deepcopy(self.events))
        self.assertEqual(project(self.job, self.staged)["settled_seconds"], 600)

    def test_conflicting_replay(self):
        self.events.append(dict(self.events[0], elapsed_seconds=900))
        self.check_rejected()

    def test_shared_staging_path(self):
        first, second = self.job["assignments"]
        second["stage"] = first["stage"]
        self.events[1]["output"] = self.events[0]["output"]
        self.check_rejected()

    def test_invalid_manifest_numbers(self):
        for field, value in (
            ("elapsed_seconds", float("nan")),
            ("elapsed_seconds", True),
            ("bytes_pulled", -1),
            ("exit_code", False),
        ):
            with self.subTest(field=field):
                original = self.events[0][field]
                self.events[0][field] = value
                self.check_rejected()
                self.events[0][field] = original

    def test_same_owner(self):
        self.job["assignments"][1]["owner_alias"] = "O1"
        self.check_rejected()

    def test_stale_attempt(self):
        self.events[0]["attempt_id"] = "obsolete"
        self.check_rejected()

    def test_staged_digest_mismatch(self):
        self.events[1]["output"]["sha256"] = "0" * 64
        self.check_rejected()

    def test_disagreement_even_when_staged_hashes_are_correct(self):
        other = hashlib.sha256(b"change").hexdigest()
        self.staged["stage/P1/R2/result"] = (6, other)
        self.events[1]["output"]["sha256"] = other
        self.check_rejected()

    def test_failed_execution(self):
        self.events[0]["exit_code"] = 1
        self.check_rejected()

    def test_missing_evidence(self):
        for field in ("signature_ref", "input_sha256"):
            with self.subTest(field=field):
                original = self.job[field]
                self.job[field] = ""
                self.check_rejected()
                self.job[field] = original

    def test_worker_success_is_not_parent_completion(self):
        del self.events[2:]
        self.assertEqual(project(self.job, self.staged)["verified_jobs"], 0)

    def test_missing_replica(self):
        self.events.pop(1)
        self.check_rejected()

    def test_publish_before_validation(self):
        self.events.pop(2)
        self.check_rejected()

    def test_duplicate_publication(self):
        self.events.append(dict(self.events[3], receipt="other"))
        self.check_rejected()

    def test_premature_credit(self):
        self.events.pop(3)
        self.check_rejected()

    def test_unsettled_credit_excluded(self):
        self.events.pop()
        self.assertEqual(project(self.job, self.staged)["settled_seconds"], 300)

    def test_unknown_event(self):
        self.events.append({"kind": "unknown"})
        self.check_rejected()


class Guardrail(unittest.TestCase):
    def test_illustrative_cases(self):
        self.assertTrue(eligible(3, 4, 0))
        self.assertFalse(eligible(1, 20, 0))

    def test_strict_margin(self):
        # Independent hand calculation in cents: 50 - 5 - 36 - 5 = 4.
        self.assertTrue(eligible(1, 2, "0.03"))
        self.assertFalse(eligible(1, 2, "0.04"))
        self.assertFalse(eligible(1, 2, "0.05"))

    def test_urgent_bypass(self):
        self.assertFalse(eligible("unused", "unused", "unused", urgent=True))

    def test_unknown_or_invalid_estimate(self):
        for value in (None, "-1", "NaN", "Infinity"):
            self.assertFalse(eligible(3, value, 0))

    def test_malformed_estimates(self):
        for value in ("", "unknown", True, "1e1000000"):
            with self.subTest(value=value):
                self.assertFalse(eligible(value, 0, 0))

    def test_crash_after_decision(self):
        self.assertEqual(pending(["R1", "R2"], []), {"R1", "R2"})

    def test_partial_fanout(self):
        self.assertEqual(pending(["R1", "R2"], ["R2"]), {"R1"})

    def test_confirmed_redelivery(self):
        self.assertEqual(pending(["normal"], ["normal"]), set())
