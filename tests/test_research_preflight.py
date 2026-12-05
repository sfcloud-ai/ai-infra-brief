"""合成的研究交接校验回归，使用本地证据。"""

from base64 import b64encode
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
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
        findings, result = self.result_files(self.snapshot, hashlib.sha256(path.read_bytes()).hexdigest(),
                                             [compact | {"input_sha256": raw["input_sha256"]}])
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
        findings, result = self.result_files(self.snapshot, digest, rows)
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

    def native_rows(self):
        rows = []
        for index, row in enumerate(self.source_rows, 1):
            operation = f"11111111-4242-4242-8242-{index:012d}"
            bound = dict(row, operation_id=operation, input_sha256=source_identity(row["url"])["hash"])
            raw = dict(bound, request_id=REQUEST, content_sha256=row["body_sha256"])
            rows.append(dict(bound, result_sha256=self.artifact(raw)))
        return rows

    def verify(self, snapshot, for_editor=False, *, with_receipt=True, exact_inventory=True, legacy_result=False,
               research_seconds=1):
        if not for_editor:
            frozen, digest = self.write("frozen.json", {"request_id": REQUEST, "stage": "research", "sources": self.source_rows})
            findings, result = self.result_files(snapshot, digest)
            return preflight_research(frozen, result=result, findings=findings)
        rows = self.native_rows()
        plan = json.dumps({"request_id": REQUEST}).encode()
        ledger = dict(request_id=REQUEST, plan_hash=hashlib.sha256(plan).hexdigest(),
                      inputs_hash="a" * 64, owner_id="fixture", epoch=1, revision=10)
        frozen, digest = self.write("frozen.json", dict(request_id=REQUEST, stage="research", sources=rows,
                                    plan_sha256=ledger["plan_hash"], inputs_sha256=ledger["inputs_hash"]))
        findings, result = self.result_files(snapshot, digest, rows if exact_inventory else ())
        native = json.loads(result.read_bytes()) | {"elapsed_seconds": research_seconds}
        if not legacy_result:
            native.update(grant_transport="t4_direct_control_v1", reserved_seconds=60)
        result, stage_hash = self.write(result.name, native)
        op = dict(request_id=REQUEST, operation_id=native["operation_id"], kind="model", operation_key="research",
                  result_file=stage_hash, input_hash=digest, elapsed_seconds=research_seconds, reserved_seconds=60,
                  phase="acknowledged", result_archive="f" * 64)
        with TemporaryDirectory() as directory:
            proof = Path(directory) / "status.json"
            proof.write_text(json.dumps(dict(type="control_observed", result=dict(
                status="observed", command_transport="t4_direct_control_v1", request_id=REQUEST, run=ledger,
                plan_base64=b64encode(plan).decode(), operations=[op]))), encoding="utf-8")
            return preflight_research(frozen, result=result, findings=findings, for_editor=True,
                                      source_artifacts=self.root, retained_timing_status=(proof,) if with_receipt else ())

    def test_editor_rejects_missing_t4_settlement_and_source_inventory(self):
        with self.assertRaisesRegex(BriefError, "original settled Research result"):
            self.verify(self.snapshot, for_editor=True, with_receipt=False)
        with self.assertRaisesRegex(BriefError, "findings source inventory differs"):
            self.verify(self.snapshot, for_editor=True, exact_inventory=False)
        self.assertEqual(self.verify(self.snapshot, for_editor=True, legacy_result=True)["preflight"], "snapshot")
        self.assertEqual(self.verify(self.snapshot, for_editor=True, research_seconds=61)["preflight"], "snapshot")

    def test_editor_preflight_binds_discovery_to_the_actual_request(self):
        query = self.snapshot["discovery"]["queries"][0]
        query["query"] = "A different search intent"
        with self.assertRaisesRegex(BriefError, "actual request parameters"):
            self.verify(self.snapshot, for_editor=True)

    def test_successful_retry_does_not_replace_the_queried_failed_attempt(self):
        query = self.snapshot["discovery"]["queries"][0]
        source = next(item for item in self.snapshot["sources"] if item["id"] == query["source_id"])
        row = next(item for item in self.source_rows if item["url"] == source["url"])
        self.source_rows.insert(self.source_rows.index(row), dict(row, status="timeout", body_sha256=None))
        source["attempt_records"].insert(0, dict(source["attempt_records"][0], status="timeout", error="provider timeout"))
        source["attempts"] = 2
        source["elapsed_seconds"] *= 2
        query.update(response_sha256=None, results=[])
        with self.assertRaisesRegex(BriefError, "coverage has no matching successful evidence"):
            self.verify(self.snapshot, for_editor=True)

    def result_files(self, snapshot, digest, rows=()):
        operation = "99999999-9999-4999-8999-999999999999"
        sources = {row["operation_id"]: dict(operation_id=row["operation_id"], input_sha256=row["input_sha256"],
                   status=row.get("status"),
                   result_sha256=row.get("result_sha256", row.get("raw_result", {}).get("sha256")),
                   body_sha256=row.get("body_sha256", row.get("artifacts", {}).get("response.body.bin", {}).get("sha256")))
                   for row in rows}
        findings, output = self.write("findings.json", dict(snapshot, request_id=REQUEST, input_sha256=digest,
                                                    stage="research", operation_id=operation, source_records=sources))
        result, _ = self.write("stage-result.json", {
            "stage": "research", "request_id": REQUEST, "stage_status": "partial",
            "operation_id": operation, "elapsed_seconds": 1, "input_sha256": digest, "output_sha256": output,
            "outputs": [{"name": "findings.json", "sha256": output, "bytes": findings.stat().st_size,
                         "path": f"research/{operation}/findings.json"}],
        })
        return findings, result

    def test_native_output_descriptors_are_verified_before_handoff(self):
        frozen, digest = self.write("native.json", {"request_id": REQUEST, "stage": "research", "sources": self.source_rows})
        findings, result = self.result_files(self.snapshot, digest)
        original = json.loads(result.read_bytes())
        native = original["outputs"][0]
        extra, output = self.write("candidates.json", {"items": []})
        extra_descriptor = {"name": extra.name, "path": native["path"].replace("findings.json", extra.name),
                            "bytes": extra.stat().st_size, "sha256": output}
        for change, reason in (
            ({"operation_id": None}, "native Research operation"),
            ({"outputs": [{**native, "path": "../findings.json"}]}, "output descriptor"),
            ({"outputs": [{**native, "bytes": True}]}, "output descriptor"),
            ({"outputs": [native, {**extra_descriptor, "sha256": "0" * 64}]}, "descriptor fingerprint"),
        ):
            _, _ = self.write(result.name, {**original, **change})
            with self.assertRaisesRegex(BriefError, reason):
                preflight_research(frozen, result=result, findings=findings)
        self.write(result.name, {**original, "outputs": [native, extra_descriptor]})
        self.assertEqual(preflight_research(frozen, result=result, findings=findings)["preflight"], "snapshot")

    def test_native_wire_limit_counts_base64_and_archive_framing(self):
        frozen, input_sha = self.write("native.json", {"request_id": REQUEST, "stage": "research", "sources": self.source_rows})
        findings, result = self.result_files(self.snapshot, input_sha)
        stage = json.loads(result.read_bytes())
        stage["outputs"].extend({"name": name, "path": f"research/{stage['operation_id']}/{name}",
                                 "bytes": 6_000_000, "sha256": "0" * 64}
                                for name in ("candidates.json", "editor-handoff.md"))
        def fill(slack):
            size = 12 * 1024 * 1024 - (6_000_000 + findings.stat().st_size + len(json.dumps(stage).encode())) - slack
            for entry, raw in zip(stage["outputs"][1:], (b"x" * 6_000_000, b"y" * size), strict=True):
                (self.root / entry["name"]).write_bytes(raw)
                entry.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            self.write(result.name, stage)

        fill(0)
        self.assertEqual(result.stat().st_size + sum(entry["bytes"] for entry in stage["outputs"]), 12 * 1024 * 1024)
        with self.assertRaisesRegex(BriefError, "wire limit"):
            preflight_research(frozen, result=result, findings=findings)
        fill(4096)
        self.assertEqual(preflight_research(frozen, result=result, findings=findings)["preflight"], "snapshot")

    def test_retry_and_discovery_cannot_borrow_another_response(self):
        query = self.snapshot["discovery"]["queries"][0]
        source = next(item for item in self.snapshot["sources"] if item["id"] == query["source_id"])
        prior = source["content_sha256"]
        new_hash = "e" * 64
        frozen = next(row for row in self.source_rows if row["url"] == source["url"])
        seconds = frozen["elapsed_seconds"] + 1
        self.source_rows.append({**frozen, "body_sha256": new_hash, "elapsed_seconds": seconds})
        source["attempt_records"].append({**source["attempt_records"][-1], "elapsed_seconds": seconds})
        source["attempts"] += 1
        source["elapsed_seconds"] = frozen["elapsed_seconds"] + seconds
        with self.assertRaisesRegex(BriefError, "final response differs"):
            self.verify(self.snapshot)
        source["content_sha256"] = new_hash
        self.assertEqual(self.verify(self.snapshot)["preflight"], "snapshot")
        query.update(attempt=2, response_sha256=prior)
        with self.assertRaisesRegex(BriefError, "no retained response"):
            self.verify(self.snapshot)
        query["response_sha256"] = new_hash
        self.assertEqual(self.verify(self.snapshot)["preflight"], "snapshot")

    def test_missing_evidence_diagnostic_does_not_echo_paths(self):
        private = self.root / "private-input-identity"
        with self.assertRaisesRegex(BriefError, "^Cannot read private Research preflight evidence$"):
            preflight_research(private)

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
        with self.assertRaisesRegex(BriefError, "Failed coverage requires an attempted matching source"):
            self.verify(self.snapshot, for_editor=True)

    def test_successful_source_cannot_support_access_denied(self):
        query = self.snapshot["discovery"]["queries"][0]
        self.snapshot["checks"][query["family"]].update(status="failed", failure_kind="access_denied",
                                                       reason="No evidence of access denial")
        with self.assertRaisesRegex(BriefError, "Access failure needs a failed source record"):
            self.verify(self.snapshot, for_editor=True)

    def test_first_edition_event_key_matches_reports_archive_contract(self):
        key = "arxiv-2612.06289v1-suga"
        self.snapshot["candidates"]["items"] = [dict(self.candidate, event_key=key)]
        receipt = self.verify(self.snapshot, for_editor=True)
        self.assertEqual(receipt["preflight"], "snapshot")
        self.assertEqual(receipt["publication_ineligible_event_keys"], [key])
        self.assertEqual(self.snapshot["candidates"]["items"][0]["event_key"], key)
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
        with self.assertRaisesRegex(BriefError, "frozen subtotal evidence"):
            self.verify(self.snapshot)
        source["elapsed_seconds"] = None
        source["timing_unavailable_reason"] = "One retained reservation has no measured duration"
        with self.assertRaisesRegex(BriefError, "cancellation differs from the frozen input"):
            self.verify(self.snapshot, for_editor=True)

    def test_historical_subtotal_needs_both_original_t4_observations(self):
        source = self.snapshot["sources"][0]
        op = "f536940f-ddde-417a-8dd0-a160e468df88"
        grant_id = "17775c9d-7c4d-4e44-83bf-dadc928fd185"
        input_hash = source_identity(source["url"])["hash"]
        plan = json.dumps({"request_id": REQUEST}).encode()
        ledger = dict(request_id=REQUEST, plan_hash=hashlib.sha256(plan).hexdigest(),
                      inputs_hash="a" * 64, owner_id="fixed-owner", epoch=1, revision=5)
        grant = dict(request_id=REQUEST, command_id=grant_id, command_sha256="b" * 64, dispatch_granted=True,
                     run={**ledger, "lease_until": 1790000060000},
                     operations=[dict(operation_id=op, input_sha256=input_hash)],
                     direct_grant=dict(transport="t4_direct_control_v1", issued_at="1790000000.000000",
                                       dispatch_deadline_ms=1790000060000))
        def envelope(result):
            return {"type": "control_observed", "result": result}

        raw_grant = (json.dumps(envelope(grant), separators=(",", ":")) + "\n").encode()
        grant_hash = hashlib.sha256(raw_grant).hexdigest()
        (self.root / (grant_hash + ".json")).write_bytes(raw_grant)
        observation = self.artifact(dict(artifact_kind="local_dispatch_observation_not_settlement",
                                         status="not_dispatched_grant_expired", request_id=REQUEST, operation_ids=[op],
                                         dispatch_started=False, source_requests=0, command_id=grant_id,
                                         receipt_ts="1790000000.000000", observed_at="2026-09-21T15:00:00+00:00"))
        digest = self.artifact(dict(schema_version="source_not_dispatched_v1", request_id=REQUEST,
                                    operation_id=op, url=source["url"], input_sha256=input_hash,
                                    status="not_dispatched", dispatch_started=False, source_requests=0,
                                    elapsed_seconds=None, reserved_seconds=30, observation_sha256=observation,
                                    grant_command_id=grant_id, grant_receipt_ts="1790000000.000000",
                                    grant_transport="t4_direct_control_v1", grant_receipt_sha256=grant_hash))
        source["attempts"] += 1
        source["attempt_records"].insert(0, dict(status="not_dispatched", elapsed_seconds=None, reserved_seconds=30,
                                                 error="Timed out before dispatch", timing_unavailable_reason="Retained",
                                                 operation_id=op, not_dispatched_evidence_sha256=digest))
        cancellation = dict(operation_id=op, not_dispatched_evidence_sha256=digest,
                            settlement={"args": {"archive_sha256": "e" * 64}})
        rows = self.native_rows()
        frozen, frozen_hash = self.write("frozen.json", dict(request_id=REQUEST, stage="research", sources=rows,
                                   plan_sha256=ledger["plan_hash"], inputs_sha256=ledger["inputs_hash"],
                                   source_cancellations=[cancellation]))
        findings, stage = self.result_files(self.snapshot, frozen_hash, rows)
        output = json.loads(stage.read_bytes()) | dict(grant_transport="t4_direct_control_v1",
                                                       finished_at="2026-11-01T00:00:00Z", reserved_seconds=60)
        stage, stage_hash = self.write(stage.name, output)
        zero_op = dict(operation_id=op, request_id=REQUEST, kind="source", input_hash=input_hash,
                       phase="acknowledged", elapsed_seconds=None, reserved_seconds=30,
                       result_archive="e" * 64, result_file=digest)
        research_op = dict(operation_id=output["operation_id"], request_id=REQUEST, kind="model", operation_key="research",
                           input_hash=frozen_hash, phase="acknowledged", result_file=stage_hash,
                           elapsed_seconds=1, reserved_seconds=60, result_archive="f" * 64)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            grant_path = root / "readback.json"
            status = root / "source.json"
            research = root / "research.json"
            witness = dict(request_id=REQUEST, status="observed", original_command_id=grant_id,
                           original_hash=grant["command_sha256"], original_grant_receipt_sha256=grant_hash,
                           original_result={**grant, "dispatch_granted": False})
            grant_path.write_text(json.dumps(envelope(witness)), encoding="utf-8")

            def write_status(path, row):
                path.write_text(json.dumps(envelope(dict(status="observed", command_transport="t4_direct_control_v1",
                    request_id=REQUEST, run=ledger, plan_base64=b64encode(plan).decode(), operations=[row]))), encoding="utf-8")

            def verify(pages, editor=True, include_grant=True):
                return preflight_research(frozen, result=stage, findings=findings, source_artifacts=self.root,
                                          grant_receipts=(grant_path,) if include_grant else (),
                                          retained_timing_status=pages, for_editor=editor)

            write_status(status, zero_op)
            write_status(research, research_op)
            self.assertEqual(verify((status,), editor=False)["preflight"], "snapshot")
            self.assertFalse(verify((status, research))["delivery_allowed"])
            with self.assertRaisesRegex(BriefError, "original settled Research result"):
                verify((status,))
            for field, replacement in (("reserved_seconds", 29), ("result_archive", "0" * 64), ("elapsed_seconds", 0)):
                write_status(status, zero_op | {field: replacement})
                with self.assertRaisesRegex(BriefError, "cancellation settlement|original independently read"):
                    verify((status, research))
            write_status(status, zero_op)
            write_status(research, research_op | {"result_file": "0" * 64})
            with self.assertRaisesRegex(BriefError, "original settled Research result"):
                verify((status, research))
            source.update(elapsed_seconds=None, timing_unavailable_reason="Retained full reservation")
            findings, stage = self.result_files(self.snapshot, frozen_hash, rows)
            self.assertEqual(verify((), editor=False, include_grant=False)["preflight"], "snapshot")
            source["attempt_records"].pop(0)
            source["attempts"] -= 1
            findings, stage = self.result_files(self.snapshot, frozen_hash, rows)
            with self.assertRaisesRegex(BriefError, "omits a frozen source cancellation"):
                verify((), editor=False, include_grant=False)

    def test_editor_preflight_does_not_upgrade_unattempted_coverage(self):
        old = deepcopy(self.snapshot)
        old["checks"]["discovery_scheduling"] = {
            "status": "not_checked", "source_ids": [], "reason": "No real search in the declared window",
        }
        self.assertIn("discovery_scheduling", self.verify(old)["unattempted_checks"])
        with self.assertRaisesRegex(BriefError, "unattempted checks: discovery_scheduling"):
            self.verify(old, for_editor=True)
