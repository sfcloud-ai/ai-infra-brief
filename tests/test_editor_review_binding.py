from base64 import b64encode
from datetime import datetime
from hashlib import sha256
import json
import unittest

from ai_brief.editor_review_binding import audit_editor_publication, bind_editor_review, seal_editor_archive, _validate_operation_clock, _validate_publication_bundle


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


def meta(data):
    return {"sha256": sha256(data).hexdigest(), "bytes": len(data)}


class EditorReviewBindingTests(unittest.TestCase):
    def setUp(self):
        self.grant = {"request_id": "morning-20261204-r1", "operation_id": "editor-op",
                      "epoch": 2, "grant_revision": 37, "input_sha256": "a" * 64,
                      "grant_command_id": "reserve", "audit_thread_id": "fixed-audit-role",
                      "started_at": "2026-12-04T07:00:00+08:00", "deadline": "2026-12-04T07:15:00+08:00"}
        self.bundle, self.draft = b"bundle v2", b"draft v2"
        self.files = {"reports/date/articles/one.md": b"corrected capacity",
                      "reports/date/assets/overview.png": b"corrected labels"}
        members = [{"publication_path": path, **meta(data)} for path, data in self.files.items()]
        self.request = {"request_id": self.grant["request_id"], "operation_id": self.grant["operation_id"],
                        "stage": "editor", "independent_role": self.grant["audit_thread_id"],
                        "review_type": "in_stage_independent_fact_check", "bundle": meta(self.bundle),
                        "draft": meta(self.draft), "files": members}
        self.signoff = {"request_id": self.grant["request_id"], "editor_operation_id": self.grant["operation_id"],
                        "editor_grant": dict(self.grant), "type": self.request["review_type"],
                        "decision": "facts_approved", "signed_at": "2026-12-03T23:10:00Z",
                        "exact_candidate": {"editor-review-request.json": meta(encode(self.request)),
                                            "ai-brief-bundle.json": meta(self.bundle), "draft.json": meta(self.draft)},
                        "publication_members": members}

    def bind(self, **changes):
        args = {"grant": self.grant, "review_request_bytes": encode(self.request),
                "signoff_bytes": encode(self.signoff), "bundle": self.bundle, "draft": self.draft,
                "files": self.files}
        return bind_editor_review(**(args | changes))

    def test_editor_charge_uses_original_start_and_measured_interval(self):
        grant = self.grant | {"reserved_seconds": 900}
        start = grant | {"stage": "editor", "start_monotonic_ns": "1000000000"}
        result = {"start_monotonic_ns": start["start_monotonic_ns"], "end_monotonic_ns": "701000000000"}
        started = datetime.fromisoformat(grant["started_at"])
        finished = datetime.fromisoformat("2026-12-04T07:11:40.003+08:00")
        _validate_operation_clock(grant, start, result, started, finished, 700)
        native_grant = grant | {"receipt_sha256": "b" * 64}
        dispatch = dict(status="dispatch_consumed", kind="model", key="editor",
                        request_id=grant["request_id"], operation_id=grant["operation_id"],
                        command_id=grant["grant_command_id"], receipt_hash=native_grant["receipt_sha256"],
                        input_sha256=grant["input_sha256"], reserved_seconds=900)
        native_start = start | {"clock": "node_hrtime_v1", "native_dispatch": dispatch}
        self.assertTrue(_validate_operation_clock(native_grant, native_start, result, started, finished, 700))
        hosted_grant = native_grant | {"editor_clock_version": 1}
        hosted_start = native_start | {"host_clock_version": 1, "execution_sha256": "c" * 64}
        self.assertTrue(_validate_operation_clock(hosted_grant, hosted_start, result, started, finished, 700))
        for g, record in ((hosted_grant, native_start), (native_grant, hosted_start),
                          (hosted_grant, hosted_start | {"host_clock_version": True})):
            with self.assertRaisesRegex(ValueError, "hosted clock protocol"):
                _validate_operation_clock(g, record, result, started, finished, 700)
        for bad_start in (start, native_start | {"native_dispatch": {**dispatch, "operation_id": "other"}}):
            with self.assertRaisesRegex(ValueError, "original native dispatch"):
                _validate_operation_clock(native_grant, bad_start, result, started, finished, 700)
        with self.assertRaisesRegex(ValueError, "operation clock"):
            _validate_operation_clock(grant, start, result, started, finished, 1)
        with self.assertRaisesRegex(ValueError, "stage start"):
            _validate_operation_clock(grant, start | {"epoch": 3}, result, started, finished, 700)
        short = result | {"end_monotonic_ns": "2000000000"}
        with self.assertRaisesRegex(ValueError, "operation clock"):
            _validate_operation_clock(grant, start, short, started, finished, 1)

    def test_hosted_failure_preserves_measured_clock_and_never_binds_publication(self):
        grant = self.grant | {
            "operation_id": "5ecdb294-a073-4f58-88f3-ff09f3398e4c",
            "editor_clock_version": 1, "reserved_seconds": 60, "receipt_sha256": "a" * 64,
            "started_at": "2026-12-04T07:15:10+08:00", "deadline": "2026-12-04T07:15:00+08:00",
        }
        identity = {key: grant[key] for key in ("request_id", "operation_id", "input_sha256",
                                                "grant_command_id", "epoch", "reserved_seconds")}
        dispatch = {"status": "dispatch_consumed", "kind": "model", "key": "editor",
                    "request_id": grant["request_id"], "operation_id": grant["operation_id"],
                    "command_id": grant["grant_command_id"], "receipt_hash": grant["receipt_sha256"],
                    "input_sha256": grant["input_sha256"], "reserved_seconds": 60}
        start = encode(dict(identity, stage="editor", started_at=grant["started_at"], start_monotonic_ns="1000000000",
                           native_dispatch=dispatch, clock="node_hrtime_v1", host_clock_version=1,
                           execution_sha256="c"*64, grant_revision=grant["grant_revision"]))
        finish_fields = dict(stage="editor", request_id=grant["request_id"], operation_id=grant["operation_id"],
                             finished_at="2026-12-04T07:15:11+08:00", elapsed_seconds=1, end_monotonic_ns="2000000000")
        finish = encode(dict(finish_fields, stage_start_sha256=meta(start)["sha256"]))
        result = {**identity, **finish_fields, "stage_status": "timeout", "dispatch_started": True,
                  "delivery_allowed": False, "report_date": "2026-12-04", "revision": grant["grant_revision"],
                  "start_monotonic_ns": "1000000000", "started_at": grant["started_at"], "error": "Original Editor timed out"}
        host_deadline = int(datetime.fromisoformat(grant["deadline"]).timestamp() * 1000)
        receipts = {}
        for phase, sample, seconds_before in (("start", start, 30), ("finish", finish, 29)):
            h = sha256(f"brief-editor-clock-v1:{grant['operation_id']}:{phase}".encode()).hexdigest()
            receipts[phase] = dict(status="editor_clock_committed", command_transport="t4_direct_control_v1", phase=phase,
                                   operation_id=grant["operation_id"], request_id=grant["request_id"],
                                   command_id=f"{h[:8]}-{h[8:12]}-4{h[13:16]}-8{h[17:20]}-{h[20:32]}",
                                   dispatch_granted=False, clock_sha256=meta(sample)["sha256"],
                                   clock_base64=b64encode(sample).decode(), committed_at_ms=host_deadline - seconds_before*1000,
                                   execution_deadline_ms=host_deadline, lease_until_ms=host_deadline)
        witness = dict(status="editor_clock_recovered", request_id=grant["request_id"],
                       operation_id=grant["operation_id"], dispatch_granted=False, receipts=receipts)

        def seal(output=result, proof=witness, **kwargs):
            return seal_editor_archive(grant, None, None, None, None, {}, encode(output), stage_start=start,
                                       stage_finish=finish, failed=True, host_clock_readback=encode(proof),
                                       command_id="214b365c-cb3c-4811-aba7-f517361e085b", previous_sha256=None, **kwargs)

        archive, receipt = seal()
        self.assertEqual(receipt["elapsed_seconds"], 1)
        files = json.loads(archive)["files"]
        self.assertEqual({entry["path"].rsplit("/", 1)[-1] for entry in files},
                         {"stage-start.json", "stage-finish.json", "stage-result.json", "clock-readback.json"})
        self.assertTrue(all(entry["path"].startswith(f"editor/{grant['operation_id']}/") for entry in files))
        for field, bad in (("committed_at_ms", host_deadline), ("clock_sha256", "b"*64), ("request_id", "morning-20261205-r1")):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "clock commit"):
                seal(proof={**witness, "receipts": {**receipts, "finish": {**receipts["finish"], field: bad}}})
        with self.assertRaisesRegex(ValueError, "publication or signoff"):
            seal(result | {"bundle_sha256": "b"*64})
        with self.assertRaisesRegex(ValueError, "both original T4 clock commits"):
            seal(proof=witness | {"receipts": {"start": receipts["start"]}})

    def test_exact_approved_revision(self):
        self.assertEqual(self.bind(), meta(encode(self.signoff))["sha256"])

    def test_direct_audit_rejects_article_or_poster_changed_after_editor_signoff(self):
        date = "2026-12-04"
        prefix = f"reports/{date}/"
        files = {prefix + f"articles/topic-{index}.md": b"verified page" for index in range(6)}
        files[prefix + "assets/overview.png"] = b"verified poster"
        self.draft = encode({"articles": [{"id": f"topic-{index}", "sha256": meta(b"verified page")["sha256"]} for index in range(6)],
                             "entries": [{"event_key": "status", "article_id": "topic-0",
                                          "source_urls": ["https://example.org/topic", "https://example.org/other"]}],
                             "images": [{"path": "assets/overview.png", "sha256": meta(b"verified poster")["sha256"]}],
                             "poster": "assets/overview.png"})
        files[prefix + "report.json"] = self.draft
        signed_members = [{"publication_path": path, **meta(raw)} for path, raw in files.items()]
        prompt = "c" * 40

        def package(members):
            return encode({"schema_version": "1.0", "request_id": self.grant["request_id"],
                           "repository": "sfcloud-ai/ai-infra-reports", "expected_base_sha": "d" * 40,
                           "prompt_commit_sha": prompt, "files": [
                               {"path": path, "sha256": meta(raw)["sha256"], "base64": b64encode(raw).decode("ascii")}
                               for path, raw in members.items()]})

        bundle = package(files)
        request = encode(self.request | {"bundle": meta(bundle), "draft": meta(self.draft), "files": signed_members})
        signoff = encode(self.signoff | {"publication_members": signed_members, "exact_candidate": {
            "editor-review-request.json": meta(request), "ai-brief-bundle.json": meta(bundle), "draft.json": meta(self.draft)}})
        base = dict(self.grant, stage="editor", stage_status="ok", dispatch_started=True, revision=self.grant["grant_revision"],
                    draft_sha256=meta(self.draft)["sha256"], output_sha256=meta(self.draft)["sha256"],
                    independent_fact_check=meta(signoff), finished_at="2026-12-04T07:13:00+08:00",
                    elapsed_seconds=780, reserved_seconds=900)

        def evaluate(candidate, signed=signoff, **changes):
            stage = encode(base | {"bundle_sha256": meta(candidate)["sha256"],
                                   "independent_fact_check": meta(signed)} | changes)
            evidence = {f"stage_artifacts/{meta(raw)['sha256']}.json": raw for raw in [stage, request, signed, candidate]}
            return audit_editor_publication(lambda path, _limit: evidence[path], meta(stage)["sha256"],
                                            self.draft, date, self.grant["request_id"], prompt,
                                            dict(elapsed_seconds=780, reserved_seconds=900, input_sha256=self.grant["input_sha256"]))

        self.assertEqual(evaluate(bundle)["bundle_sha256"], meta(bundle)["sha256"])
        with self.assertRaisesRegex(ValueError, "approval must be inside"):
            evaluate(bundle, finished_at=self.grant["started_at"])
        with self.assertRaisesRegex(ValueError, "timestamps required"):
            evaluate(bundle, finished_at=None)
        with self.assertRaisesRegex(ValueError, "timing or input differs"):
            evaluate(bundle, elapsed_seconds=1)
        malformed = "private-timestamp-value"
        with self.assertRaisesRegex(ValueError, "timestamps must be valid ISO-8601") as error:
            evaluate(bundle, signed=encode(json.loads(signoff) | {"signed_at": malformed}))
        self.assertNotIn(malformed, str(error.exception))
        for path in (prefix + "articles/topic-0.md", prefix + "assets/overview.png"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "does not match final bundle"):
                evaluate(package(files | {path: b"unapproved bytes"}))

        change = b"verified same-topic status"
        revised = json.loads(self.draft)
        revised["entries"][0]["source_urls"].pop()
        revised["articles"][0]["sha256"] = meta(change)["sha256"]
        revised_draft = encode(revised)
        revised_files = files | {prefix + "report.json": revised_draft, prefix + "articles/topic-0.md": change}
        settled = encode(base | {"bundle_sha256": meta(bundle)["sha256"]})
        result_sha = meta(settled)["sha256"]

        def correction(new_bundle, *, reviewer=self.request["independent_role"], status_keys=("status",),
                       signed_at="2026-12-04T07:14:00+08:00"):
            approval = encode({"type": "editor_status_correction_v1", "request_id": self.grant["request_id"],
                               "result_sha256": result_sha, "original_bundle_sha256": meta(bundle)["sha256"],
                               "bundle_sha256": meta(new_bundle)["sha256"], "draft_sha256": meta(revised_draft)["sha256"],
                               "event_key": "status", "decision": "facts_approved", "reviewer": reviewer,
                               "signed_at": signed_at})
            evidence = {f"stage_artifacts/{meta(raw)['sha256']}.json": raw
                        for raw in [settled, request, signoff, bundle, self.draft, approval, new_bundle]}
            return audit_editor_publication(lambda path, _limit: evidence[path], result_sha,
                                            revised_draft, date, self.grant["request_id"], prompt,
                                            dict(elapsed_seconds=780, reserved_seconds=900,
                                                 input_sha256=self.grant["input_sha256"]),
                                            correction_sha=meta(approval)["sha256"], status_keys=status_keys)

        revised_bundle = package(revised_files)
        self.assertEqual(correction(revised_bundle)["bundle_sha256"], meta(revised_bundle)["sha256"])
        with self.assertRaisesRegex(ValueError, "audited status entry"):
            correction(revised_bundle, status_keys=())
        with self.assertRaisesRegex(ValueError, "approval differs"):
            correction(revised_bundle, reviewer="wrong")
        for invalid_stamp in ("2026-12-04T07:14+08:00", "2026-12-04T07:14:00+08:99"):
            with self.assertRaisesRegex(ValueError, "timestamp with seconds"):
                correction(revised_bundle, signed_at=invalid_stamp)
        with self.assertRaisesRegex(ValueError, "article and image declarations"):
            correction(package(revised_files | {prefix + "assets/overview.png": b"different poster"}))

    def test_stale_signoff_cannot_follow_new_draft_or_poster(self):
        with self.assertRaisesRegex(ValueError, "does not match final draft"):
            self.bind(draft=b"draft v3")
        with self.assertRaisesRegex(ValueError, "does not match final publication files"):
            self.bind(files=self.files | {"reports/date/assets/overview.png": b"old labels"})

    def test_feedback_is_not_approval_and_a_different_operation_cannot_reuse_approval(self):
        with self.assertRaisesRegex(ValueError, "approval is required"):
            self.bind(signoff_bytes=encode(self.signoff | {"decision": "changes_requested"}))
        with self.assertRaisesRegex(ValueError, "active Editor operation"):
            self.bind(grant=self.grant | {"grant_revision": 38})
        with self.assertRaisesRegex(ValueError, "active Editor operation"):
            self.bind(grant=self.grant | {"audit_thread_id": "other-role"})

    def test_approved_hash_does_not_validate_a_different_request_or_an_expired_window(self):
        with self.assertRaisesRegex(ValueError, "different review request"):
            self.bind(review_request_bytes=encode(self.request) + b" ")
        with self.assertRaisesRegex(ValueError, "outside the original"):
            self.bind(signoff_bytes=encode(self.signoff | {"signed_at": self.grant["deadline"]}))


class PublicationBundleTests(unittest.TestCase):
    def check(self, files, *, bundle=None, draft=b"approved"):
        date, request = "2026-12-04", "morning-20261204-r1"
        if bundle is None:
            members = [{"path": path, "sha256": meta(raw)["sha256"], "base64": b64encode(raw).decode()}
                       for path, raw in files.items()]
            bundle = encode({"schema_version": "1.0", "request_id": request,
                             "repository": "sfcloud-ai/ai-infra-reports", "files": members,
                             "expected_base_sha": "a" * 40, "prompt_commit_sha": "b" * 40})
        _validate_publication_bundle(bundle, draft, files, date, request)

    def test_stable_and_legacy_r1_layouts(self):
        for version in ("", "r1/"):
            prefix = "reports/2026-12-04/" + version
            draft = encode({"articles": [{"id": "gpu", "sha256": meta(b"evidence")["sha256"]}],
                            "images": [{"path": "assets/overview.png", "sha256": meta(b"poster")["sha256"]}],
                            "poster": "assets/overview.png"})
            files = {prefix+"report.json": draft, prefix+"articles/gpu.md": b"evidence", prefix+"assets/overview.png": b"poster"}
            self.check(files, draft=draft)
            for path in (prefix + "articles/gpu.md", prefix + "assets/overview.png"):
                with self.assertRaisesRegex(ValueError, "article and image declarations"):
                    self.check({name: raw for name, raw in files.items() if name != path}, draft=draft)

    def test_noncanonical_mixed_and_stale_signed_members(self):
        prefix = "reports/2026-12-04/"
        with self.assertRaisesRegex(ValueError, "path"):
            self.check({prefix+"report.json": b"approved", prefix+"articles/with space.md": b"evidence"})
        with self.assertRaisesRegex(ValueError, "signed publication files"):
            self.check({prefix+"r1/report.json": b"approved", prefix+"articles/gpu.md": b"evidence"})
        with self.assertRaisesRegex(ValueError, "signed publication files"):
            self.check({prefix+"report.json": b"old revision"})
        for root in (b"null", b"[]"):
            with self.assertRaisesRegex(ValueError, "identity"):
                self.check({}, bundle=root)
        with self.assertRaisesRegex(ValueError, "identity"):
            self.check({}, bundle=encode({"schema_version": "1.0", "request_id": "morning-20261204-r1",
                                          "repository": "sfcloud-ai/ai-infra-reports", "files": [{}]}))

    def test_signed_article_must_fit_reports_intake_limit(self):
        prefix = "reports/2026-12-04/"
        for body, reason in ((b"x" * (256 * 1024 + 1), "exceeds Reports input limit"),
                             (b"\xef\xbb\xbf---\nsummary: example", "contains front matter"),
                             (b"sample\x00text", "contains front matter"), (b"\xfftext", "must be UTF-8")):
            with self.subTest(reason=reason):
                draft = encode({"articles": [{"id": "gpu", "sha256": meta(body)["sha256"]}],
                                "images": [{"path": "assets/overview.png", "sha256": meta(b"poster")["sha256"]}],
                                "poster": "assets/overview.png"})
                with self.assertRaisesRegex(ValueError, reason):
                    self.check({prefix+"report.json": draft, prefix+"articles/gpu.md": body,
                                prefix+"assets/overview.png": b"poster"}, draft=draft)


if __name__ == "__main__":
    unittest.main()
