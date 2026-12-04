"""Local handoff schema regression; no model, transport or publication."""

from copy import deepcopy
import hashlib
import json
import unittest

from ai_brief.research_preflight import preflight_research
from ai_brief.storage import BriefError
from tests import test_community_discovery

REQUEST = "morning-20261101-r1"


class ResearchHandoffPreflightTests(unittest.TestCase):
    def setUp(self):
        fixture = test_community_discovery.CommunityDiscoveryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.root
        self.candidate = deepcopy(fixture.candidates["items"][0])
        self.snapshot = {key: deepcopy(fixture.audit[key]) for key in ("sources", "checks", "discovery")}
        self.snapshot["candidates"] = {
            "schema_version": "1.0", "mode": "live", "items": [], "notes": [],
        }
        self.source_rows = [
            {"url": source["url"], "body_sha256": source["content_sha256"], "status": source["status"],
             "elapsed_seconds": source["attempt_records"][-1]["elapsed_seconds"]}
            for source in self.snapshot["sources"]
        ]

    def write(self, name, data):
        p = self.root / name
        p.write_bytes(json.dumps(data).encode())
        return p, hashlib.sha256(p.read_bytes()).hexdigest()

    def test_rejects_old_alias_before_start_and_accepts_bound_continuation_payload(self):
        old, _ = self.write("old.json", {"request_id": REQUEST, "stage": "research", "source_rows": self.source_rows})
        with self.assertRaisesRegex(BriefError, "retain the stage input structure"):
            preflight_research(old)
        payload, digest = self.write("payload.json", {
            "request_id": REQUEST, "stage": "research", "sources": self.source_rows,
        })
        manifest, _ = self.write("manifest.json", {
            "request_id": REQUEST, "stage": "research",
            "schema_version": "model_prepublication_continuation_v1", "payload_sha256": digest,
        })
        self.assertEqual(preflight_research(manifest, payload=payload)["preflight"], "input")
        payload.write_bytes(payload.read_bytes() + b" ")
        with self.assertRaisesRegex(BriefError, "fingerprint mismatch"):
            preflight_research(manifest, payload=payload)

    def verify(self, snapshot, for_editor=False):
        frozen, digest = self.write("frozen.json", {
            "request_id": REQUEST, "stage": "research", "sources": self.source_rows,
        })
        findings, output = self.write("findings.json", dict(snapshot, request_id=REQUEST, input_sha256=digest))
        result, _ = self.write("stage-result.json", {
            "stage": "research", "request_id": REQUEST, "stage_status": "partial",
            "input_sha256": digest, "output_sha256": output,
            "outputs": [{"name": "findings.json", "sha256": output}],
        })
        return preflight_research(frozen, result=result, findings=findings, for_editor=for_editor)

    def test_archive_snapshot_requires_actual_attempt_records_and_discovery(self):
        old = deepcopy(self.snapshot)
        del old["sources"][0]["attempt_records"]
        with self.assertRaisesRegex(BriefError, "attempt_records"):
            self.verify(old)
        old = deepcopy(self.snapshot)
        del old["discovery"]
        with self.assertRaisesRegex(BriefError, "discovery"):
            self.verify(old)
        self.assertEqual(self.verify(self.snapshot)["preflight"], "snapshot")
        old = deepcopy(self.snapshot)
        old["discovery"]["queries"][0]["response_sha256"] = "a" * 64
        with self.assertRaisesRegex(BriefError, "no retained response"):
            self.verify(old)

    def test_research_preflight_reserves_only_claimable_inputs_and_redacts_values(self):
        path, _ = self.write("large.json", {"request_id": REQUEST, "stage": "research", "sources": self.source_rows})
        path.write_bytes(path.read_bytes() + b" " * (512 * 1024))
        with self.assertRaisesRegex(BriefError, "Invalid frozen research input size"):
            preflight_research(path)
        self.snapshot["candidates"]["items"] = {"private": "sensitive-evidence-fixture"}
        with self.assertRaisesRegex(BriefError, "candidates schema") as raised:
            self.verify(self.snapshot)
        self.assertNotIn("sensitive-evidence-fixture", str(raised.exception))

    def test_failed_discovery_binds_attempt_and_empty_failure_is_rejected(self):
        query = self.snapshot["discovery"]["queries"][0]
        source = next(item for item in self.snapshot["sources"] if item["id"] == query["source_id"])
        source.update(status="timeout", content_sha256=None, error="Provider timeout")
        source["attempt_records"][query["attempt"] - 1].update(status="timeout", error="Provider timeout")
        next(row for row in self.source_rows if row["url"] == source["url"]).update(status="timeout", body_sha256=None)
        query.update(response_sha256=None, results=[])
        self.snapshot["checks"][query["family"]].update(status="failed", failure_kind="transport", reason="Provider timeout")
        self.assertEqual(self.verify(self.snapshot, for_editor=True)["preflight"], "snapshot")
        self.snapshot["checks"][query["family"]]["source_ids"] = []
        with self.assertRaisesRegex(BriefError, "failed coverage has no matching executed attempt"):
            self.verify(self.snapshot, for_editor=True)

    def test_first_edition_event_key_matches_reports_archive_contract(self):
        key = "arxiv-2612.06289v1-suga"
        self.snapshot["candidates"]["items"] = [dict(self.candidate, event_key=key)]
        self.assertEqual(self.verify(self.snapshot, for_editor=True)["preflight"], "snapshot")
        for invalid in ("other.thing", "arxiv-2612..06289v1", "arxiv-2612.06289/path",
                        "arxiv-2612.06289%2fpath", "arxiv-2612.06289v0-suga",
                        key + "\n", "arxiv-2612.06289-" + "x" * 80):
            with self.subTest(key=invalid):
                self.snapshot["candidates"]["items"][0]["event_key"] = invalid
                with self.assertRaisesRegex(BriefError, "event_key is incompatible"):
                    self.verify(self.snapshot)

    def test_undispatched_attempt_cannot_support_a_known_aggregate(self):
        source = self.snapshot["sources"][0]
        source["attempts"] += 1
        source["attempt_records"].insert(0, {
            "status": "not_dispatched", "elapsed_seconds": None, "reserved_seconds": 30,
            "error": "Source grant expired", "timing_unavailable_reason": "No source request was dispatched",
            "operation_id": "f536940f-ddde-417a-8dd0-a160e468df88",
            "not_dispatched_evidence_sha256": "a" * 64,
        })
        with self.assertRaisesRegex(BriefError, "Known aggregate duration requires complete per-attempt timing"):
            self.verify(self.snapshot)
        source["elapsed_seconds"] = None
        source["timing_unavailable_reason"] = "One retained reservation has no measured duration"
        self.assertEqual(self.verify(self.snapshot, for_editor=True)["preflight"], "snapshot")

    def test_editor_preflight_does_not_upgrade_unattempted_coverage(self):
        old = deepcopy(self.snapshot)
        old["checks"]["discovery_scheduling"] = {
            "status": "not_checked", "source_ids": [], "reason": "No real search in the declared window",
        }
        self.assertIn("discovery_scheduling", self.verify(old)["unattempted_checks"])
        with self.assertRaisesRegex(BriefError, "unattempted checks: discovery_scheduling"):
            self.verify(old, for_editor=True)
