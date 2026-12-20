"""只读校验不完整的研究交接，保留结算原件。"""
import json
import unittest
from copy import deepcopy

from ai_brief.research_audit import PAGE_CHECKS, _include_undispatched, _pull_merge_source, _status_by_page
from ai_brief.storage import BriefError


class SettledViewTests(unittest.TestCase):
    def test_missing_first_query_needs_authenticated_cancellation_and_exact_retry(self):
        retry = dict(id="search", source_id="s", query="gpu", attempt=2, results=["result"],
                     response_sha256="a" * 64, truncated=False, page=2)
        first = dict(retry, id="cancel", attempt=1, results=[], response_sha256=None, truncated=True)
        bound = {"s": {"attempt_records": [dict(status="not_dispatched", operation_id="op"), dict(status="ok")]}}
        settled, audit = dict(queries=[retry]), dict(queries=[first, retry])
        original = deepcopy(settled)
        warnings = []
        self.assertEqual(_include_undispatched(settled, audit, bound, {"op"}, warnings), audit)
        self.assertEqual(settled, original)
        self.assertEqual(len(warnings), 1)
        self.assertEqual(_include_undispatched(settled, audit, bound, {"other"}, []), settled)
        for edit in (dict(page=1), dict(results=["fake"]), dict(response_sha256="a" * 64), dict(query="other")):
            with self.subTest(edit=edit), self.assertRaises(BriefError):
                _include_undispatched(settled, dict(queries=[dict(first, **edit), retry]), bound, {"op"}, [])
        with self.assertRaises(BriefError):
            _include_undispatched(settled, dict(queries=[first, dict(retry, results=[])]), bound, {"op"}, [])
        bound["s"]["attempt_records"][0]["status"] = "failed"
        self.assertEqual(_include_undispatched(settled, audit, bound, {"op"}, []), settled)

    def test_status_rows_need_unique_page_and_original_successful_source(self):
        ids = ["s"]
        rows = [dict(event_key="status", source_ids=ids)]
        pages = {page: dict(selected=[], source_ids=[]) for page in PAGE_CHECKS}
        pages["hardware-status"]["source_ids"] = ids
        handoff = dict(six_articles=pages, page_status_sources=rows)
        snapshot = dict(status_entries=rows, checks={"hardware": dict(source_ids=ids)})
        source = dict(url="https://example.org/record", content_sha256="b" * 64)
        bound = {"s": dict(source, status="ok", error="")}
        mapped, events = _status_by_page(handoff, snapshot, snapshot, bound, PAGE_CHECKS)
        self.assertEqual(events, {"status": "hardware-status"})
        discovery = dict(snapshot, checks={"discovery_data_path": dict(source_ids=ids)})
        effective = {**PAGE_CHECKS, "hardware-status": ("hardware", "discovery_data_path")}
        self.assertEqual(_status_by_page(handoff, discovery, snapshot, bound, effective), (mapped, events))
        self.assertEqual(mapped["page_status_sources"], {"hardware-status": [dict(source, source_id="s")]})
        self.assertEqual(handoff["page_status_sources"], rows)
        for records in ({}, {"s": dict(bound["s"], status="failed")}):
            with self.assertRaises(BriefError):
                _status_by_page(handoff, snapshot, snapshot, records, PAGE_CHECKS)
        with self.assertRaises(BriefError):
            _status_by_page(handoff, snapshot, dict(status_entries=[]), bound, PAGE_CHECKS)
        pages["inference-engines"]["source_ids"] = ids
        with self.assertRaises(BriefError):
            _status_by_page(handoff, snapshot, snapshot, bound, PAGE_CHECKS)

    def test_patch_timestamp_requires_same_pull_and_both_bound_reads(self):
        api = "https://api.github.com/repos/sample/engine/pulls"
        url = api + "/12/files?per_page=100"
        merged, read = "2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z"
        source = dict(status="ok", error="", content_sha256="a" * 64, retrieved_at=read, published_at=None)
        bound = {"patch": dict(source, url=url), "list": dict(source, url=api + "?state=closed")}
        row = dict(event_key="event", primary_source_id="patch", body_source="list", url=url, row_index=0,
                   pr_url="https://github.com/sample/engine/pull/12", merged_at=merged, head="a" * 40,
                   merge="b" * 40, content_sha256=source["content_sha256"])
        pull = dict(url=api + "/12", number=12, html_url=row["pr_url"], merged_at=merged,
                    head=dict(sha=row["head"]), merge_commit_sha=row["merge"])
        candidate = dict(event_key="event", source_url=url, retrieved_at=read, published_at=merged)

        def resolve(record, ids=("list", "patch")):
            return _pull_merge_source(candidate, dict(source_ids=ids), dict(candidate_bindings_and_decisions=[row]),
                                      bound, {"list": json.dumps([record])})

        self.assertEqual(resolve(pull), bound["patch"])
        self.assertIsNone(resolve(pull, ["patch"]))
        for edit in (dict(number=13), dict(merged_at=read), dict(head={}), dict(merge_commit_sha=None)):
            self.assertIsNone(resolve(dict(pull, **edit)))
        bound["list"]["url"] = api.replace("engine", "other")
        self.assertIsNone(resolve(pull))
