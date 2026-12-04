"""Local handoff schema regression; no model, transport or publication."""

from copy import deepcopy
import hashlib
import json
import unittest

from ai_brief.research_preflight import preflight_research
from ai_brief.storage import BriefError
from ai_brief.source_identity import source_identity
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
        row = self.source_rows[0]
        operation = "22222222-2222-4222-8222-222222222222"
        raw = dict(request_id=REQUEST, operation_id=operation, input_sha256=source_identity(row["url"])["hash"],
                   url=row["url"], status=row["status"], elapsed_seconds=row["elapsed_seconds"],
                   content_sha256=row["body_sha256"])
        result_hash = self.artifact(raw)
        prior_operation = "11111111-1111-4111-8111-111111111111"
        earlier = {**self.source_rows[1], "operation_id": "33333333-3333-4333-8333-333333333333"}
        prior_input = self.artifact(dict(request_id=REQUEST, stage="research", sources=[earlier, *self.source_rows[2:]]))
        checkpoint = self.artifact(dict(request_id=REQUEST, stage="research", operation_id=prior_operation,
                                        stage_status="partial", input_sha256=prior_input))
        binding = dict(previous_operation_id=prior_operation, checkpoint_archive_sha256="a"*64,
                       checkpoint_file_sha256=checkpoint,
                       added_evidence=[dict(operation_id=operation, archive_sha256="c"*64, file_sha256=result_hash)])
        source_settlement = dict(request_id=REQUEST, action="settle",
                                 args=dict(operation_id=operation, outcome="acknowledged", archive_sha256="c"*64,
                                           file_sha256=result_hash, elapsed_seconds=row["elapsed_seconds"]))
        self.write(operation + ".settle.json", source_settlement)
        compact = dict(operation_id=operation, result_sha256=result_hash, body_sha256=row["body_sha256"])
        original = dict(request_id=REQUEST, stage="research", sources=[compact], continuation=binding)
        payload, digest = self.write("payload.json", original)
        manifest = dict(request_id=REQUEST, stage="research", schema_version="model_prepublication_continuation_v1",
                        payload_sha256=digest, **binding)
        path, _ = self.write("manifest.json", manifest)
        self.assertEqual(preflight_research(path, payload=payload, source_artifacts=self.root)["preflight"], "input")
        findings, result = self.result_files(self.snapshot, hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(preflight_research(path, payload=payload, source_artifacts=self.root,
                                            findings=findings, result=result)["preflight"], "snapshot")
        changed_prior, changed_sha = self.write("changed-prior.json", {**original, "sources": [
            compact, {**earlier, "url": "https://example.org/changed-source"},
        ]})
        changed_manifest, _ = self.write("changed-prior-manifest.json", {**manifest, "payload_sha256": changed_sha})
        with self.assertRaisesRegex(BriefError, "changed a retained source operation"):
            preflight_research(changed_manifest, payload=changed_prior, source_artifacts=self.root)
        for invalid_elapsed in (True, 10**309):
            changed_prior, changed_sha = self.write("changed-prior.json", {**original, "sources": [
                compact, {**earlier, "elapsed_seconds": invalid_elapsed},
            ]})
            changed_manifest, _ = self.write("changed-prior-manifest.json", {**manifest, "payload_sha256": changed_sha})
            with self.assertRaisesRegex(BriefError, "Frozen source timing must be a nonnegative number"):
                preflight_research(changed_manifest, payload=changed_prior, source_artifacts=self.root)
        equivalent_url = earlier["url"].replace("arxiv.org/", "arxiv.org:443/")
        self.assertNotEqual(equivalent_url, earlier["url"])
        self.assertEqual(source_identity(equivalent_url)["hash"], source_identity(earlier["url"])["hash"])
        changed_prior, changed_sha = self.write("changed-prior.json", {**original, "sources": [
            compact, {**earlier, "url": equivalent_url},
        ]})
        changed_manifest, _ = self.write("changed-prior-manifest.json", {**manifest, "payload_sha256": changed_sha})
        with self.assertRaisesRegex(BriefError, "changed a retained source operation"):
            preflight_research(changed_manifest, payload=changed_prior, source_artifacts=self.root)
        _, bad_digest = self.write("payload-bad.json", {**original, "continuation": {}})
        wrong, _ = self.write("manifest-bad.json", {**manifest, "payload_sha256": bad_digest})
        with self.assertRaisesRegex(BriefError, "checkpoint and evidence binding"):
            preflight_research(wrong, payload=self.root/"payload-bad.json", source_artifacts=self.root)
        self.write(operation + ".settle.json", {**source_settlement, "args": {
            **source_settlement["args"], "archive_sha256": "d"*64}})
        with self.assertRaisesRegex(BriefError, "archive differs from the original source settlement"):
            preflight_research(path, payload=payload, source_artifacts=self.root)
        manifest = path
        payload.write_bytes(payload.read_bytes() + b" ")
        with self.assertRaisesRegex(BriefError, "fingerprint mismatch"):
            preflight_research(manifest, payload=payload)

    def artifact(self, value):
        raw = json.dumps(value).encode()
        digest = hashlib.sha256(raw).hexdigest()
        (self.root / (digest + ".json")).write_bytes(raw)
        return digest

    def test_body_only_rejected_before_reserve_and_compact_status_and_url_projection(self):
        prior, _ = self.write("body-only.json", dict(request_id=REQUEST, stage="research",
                                sources=[dict(body_sha256="b"*64)]))
        with self.assertRaisesRegex(BriefError, "Frozen source needs URL, status and timing"):
            preflight_research(prior)
        identity = source_identity("https://example.org/source?a=2&b=3")["hash"]
        operation = "22222222-2222-4222-8222-222222222222"
        valid = dict(request_id=REQUEST, operation_id=operation, url="https://example.org:443/source?b=3&a=2",
                     input_sha256=identity, status="ok", elapsed_seconds=1, content_sha256="b"*64)
        for overrides, error in [({}, None), ({"status": []}, "operation and result differ"),
                                 ({"elapsed_seconds": 10**309}, "operation and result differ"),
                                 ({"content_sha256": None}, "retain the stage input structure")]:
            result = {**valid, **overrides}
            row = dict(operation_id=operation, result_sha256=self.artifact(result),
                       url="https://example.org/source?a=2&b=3", body_sha256=result["content_sha256"])
            path, _ = self.write("compact.json", dict(request_id=REQUEST, stage="research", sources=[row]))
            if error:
                with self.assertRaisesRegex(BriefError, error):
                    preflight_research(path, source_artifacts=self.root)
            else:
                self.assertEqual(preflight_research(path, source_artifacts=self.root)["preflight"], "input")
        false_full_row = dict(operation_id=operation, result_sha256=self.artifact(valid),
                              url="https://example.org/other", status="ok", elapsed_seconds=1,
                              input_sha256=identity, body_sha256=valid["content_sha256"])
        path, _ = self.write("false-full.json", dict(request_id=REQUEST, stage="research", sources=[false_full_row]))
        with self.assertRaisesRegex(BriefError, "Frozen source result identity differs"):
            preflight_research(path, source_artifacts=self.root)

    def test_nested_native_inventory_uses_the_original_settlement(self):
        rows = []
        for i, source in enumerate(self.source_rows, 1):
            operation = f"22222222-2222-4222-8222-{i:012d}"
            body = {"sha256": source["body_sha256"], "bytes": 123}
            item = dict(request_id=REQUEST, operation_id=operation, url=source["url"],
                        input_sha256=source_identity(source["url"])["hash"], status=source["status"],
                        elapsed_seconds=source["elapsed_seconds"])
            raw = dict(item, transport="node_https_v1", content_sha256=body["sha256"],
                       artifacts={"response.body.bin": body})
            result_hash = self.artifact(raw)
            original = dict(request_id=REQUEST, command_id=operation, action="settle",
                            args=dict(operation_id=operation, outcome="acknowledged", elapsed_seconds=item["elapsed_seconds"],
                                      file_sha256=result_hash, archive_sha256="c"*64))
            command_hash = self.artifact(original)
            del item["request_id"]
            rows.append(dict(item, raw_result=dict(sha256=result_hash, bytes=len(json.dumps(raw).encode())),
                             artifacts=raw["artifacts"], settlement=dict(result_sha256=result_hash,
                             archive_sha256="c"*64, original_command=dict(sha256=command_hash,
                             bytes=len(json.dumps(original).encode())))))
        frozen, digest = self.write("nested.json", dict(request_id=REQUEST, stage="research", sources=rows))
        findings, result = self.result_files(self.snapshot, digest)
        self.assertEqual(preflight_research(frozen, source_artifacts=self.root, result=result,
                                            findings=findings)["preflight"], "snapshot")
        oversized = deepcopy(rows[0])
        raw = json.loads((self.root / (oversized["raw_result"]["sha256"] + ".json")).read_bytes())
        command_path = self.root / (oversized["settlement"]["original_command"]["sha256"] + ".json")
        command = json.loads(command_path.read_bytes())
        oversized["elapsed_seconds"] = raw["elapsed_seconds"] = command["args"]["elapsed_seconds"] = 10**309
        result_hash = self.artifact(raw)
        command["args"]["file_sha256"] = result_hash
        oversized["raw_result"] = dict(sha256=result_hash, bytes=len(json.dumps(raw).encode()))
        oversized["settlement"].update(result_sha256=result_hash,
                                        original_command=dict(sha256=self.artifact(command), bytes=len(json.dumps(command).encode())))
        bad, _ = self.write("nested-oversized.json", dict(request_id=REQUEST, stage="research", sources=[oversized]))
        with self.assertRaisesRegex(BriefError, "original settled research source differs"):
            preflight_research(bad, source_artifacts=self.root)
        record = self.root / (rows[0]["raw_result"]["sha256"] + ".json")
        record.write_bytes(record.read_bytes() + b" ")
        with self.assertRaisesRegex(BriefError, "artifact fingerprint mismatch"):
            preflight_research(frozen, source_artifacts=self.root)

    def verify(self, snapshot, for_editor=False):
        frozen, digest = self.write("frozen.json", {
            "request_id": REQUEST, "stage": "research", "sources": self.source_rows,
        })
        findings, result = self.result_files(snapshot, digest)
        return preflight_research(frozen, result=result, findings=findings, for_editor=for_editor)

    def result_files(self, snapshot, digest):
        findings, output = self.write("findings.json", dict(snapshot, request_id=REQUEST, input_sha256=digest))
        result, _ = self.write("stage-result.json", {
            "stage": "research", "request_id": REQUEST, "stage_status": "partial",
            "input_sha256": digest, "output_sha256": output,
            "outputs": [{"name": "findings.json", "sha256": output}],
        })
        return findings, result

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
