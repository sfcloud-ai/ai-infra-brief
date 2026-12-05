"""在预约或存档前验证直连研究交接。"""

from collections import Counter, defaultdict, deque
import hashlib
import json
import re

from jsonschema import Draft202012Validator

from .contracts import RESOURCE_ROOT, validate, validate_schema
from .coverage import source_matches
from .discovery import CHECKS, CONTRACT, executed_source_status, validate_search_request
from .research_audit import (
    MAX_PACKAGE_BYTES, _independent_grants, _json, _not_dispatched_observed,
    _require, _require_coverage_failure, _retained_timing_subtotal, _timestamp_not_before, _timing_status_records, _validate_attempt_aggregate,
)
from .research_continuation import SHA, UUID, settled_research_input, valid_source_duration, validate_stage_input
from .source_identity import source_identity
from .storage import BriefError, read_json

FIELDS = ("sources", "checks", "discovery")
DIRECT_INPUT_MAX_BYTES = 512 * 1024
NATIVE_MEMBER_MAX_BYTES = 8 * 1024 * 1024

# 事件键沿用 Reports 归档合同，发布文件继续使用独立的严格路径格式。
REPORT_EVENT_KEY = re.compile(
    r"(?:[a-z0-9][a-z0-9-]{0,79}|arxiv-[0-9]{4}\.[0-9]{4,5}(?:v[1-9][0-9]*)?(?:-[a-z0-9]+)*)"
)


def _report_event_key(key):
    return len(key) <= 80 and REPORT_EVENT_KEY.fullmatch(key) is not None



def _read(path, label, limit=MAX_PACKAGE_BYTES):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    _require(0 < len(raw) <= limit, f"Invalid {label} size")
    document = _json(raw, label)
    _require(isinstance(document, dict), f"Invalid {label} object")
    return hashlib.sha256(raw).hexdigest(), document


def _validate_snapshot(snapshot):
    # 研究交接阶段尚未生成草稿，按冻结审计规范核对已有的研究证据。
    schema = read_json(RESOURCE_ROOT / "schemas" / "research-audit.schema.json")
    edition = {"schema_version": "1.4", "coverage_contract": CONTRACT}
    projection = {"type": "object", "required": list(FIELDS), "properties": {
        key: schema["properties"][key] for key in FIELDS
    }, "allOf": []}
    for rule in schema["allOf"]:
        if Draft202012Validator(rule["if"]).is_valid(edition):
            fields = {k: v for k, v in rule["then"].get("properties", {}).items() if k in FIELDS}
            if fields:
                projection["allOf"].append({"properties": fields})
    validate_schema("research-snapshot", {key: snapshot[key] for key in FIELDS if key in snapshot}, projection,
                    expose_values=False)
    validate("candidates", snapshot.get("candidates", {}), expose_values=False)
    _require(snapshot["candidates"]["mode"] == "live", "Research candidates must be live")
    for candidate in snapshot["candidates"]["items"]:
        _require(_report_event_key(candidate["event_key"]),
                 "Research candidate event_key is incompatible with the Reports archive")



def _source_artifact(directory, digest):
    _require(directory is not None and isinstance(digest, str) and SHA.fullmatch(digest),
             "Research needs its frozen source evidence directory and digest")
    with (directory / (digest + ".json")).open("rb") as stream:
        raw = stream.read(MAX_PACKAGE_BYTES + 1)
    _require(0 < len(raw) <= MAX_PACKAGE_BYTES and hashlib.sha256(raw).hexdigest() == digest,
             "Frozen research source artifact fingerprint mismatch")
    return raw


def _continuation_payload(document, payload):
    _require(payload is not None, "Continuation requires its frozen payload")
    digest, staged = _read(payload, "research payload", DIRECT_INPUT_MAX_BYTES)
    _require(digest == document.get("payload_sha256"), "Research payload fingerprint mismatch")
    fields = {"previous_operation_id", "checkpoint_archive_sha256", "checkpoint_file_sha256", "added_evidence"}
    prior = document.get("previous_operation_id")
    evidence = document.get("added_evidence")
    _require(set(document) == fields | {"schema_version", "request_id", "stage", "payload_sha256"}
             and isinstance(prior, str) and UUID.fullmatch(prior)
             and all(isinstance(document[k], str) and SHA.fullmatch(document[k])
                     for k in ("checkpoint_archive_sha256", "checkpoint_file_sha256"))
             and isinstance(evidence, list) and 1 <= len(evidence) <= 64
             and all(isinstance(row, dict) and set(row) == {"operation_id", "archive_sha256", "file_sha256"}
                     and isinstance(row["operation_id"], str) and UUID.fullmatch(row["operation_id"])
                     and all(isinstance(row[k], str) and SHA.fullmatch(row[k]) for k in ("archive_sha256", "file_sha256"))
                     for row in evidence)
             and len({row["operation_id"] for row in evidence}) == len(evidence)
             and staged.get("continuation") == {k: document[k] for k in fields},
             "Research continuation checkpoint and evidence binding mismatch")
    return staged


def _project_source_results(document, request, directory):
    def blob(digest):
        return _source_artifact(directory, digest)

    projected = settled_research_input(document, request, blob, _require)
    validate_stage_input(projected, request, "research", _require)
    sources = []
    for row in projected["sources"]:
        if "elapsed_seconds" in row:
            elapsed = row["elapsed_seconds"]
            _require(valid_source_duration(elapsed),
                     "Frozen source timing must be a nonnegative number")
        if "result_sha256" not in row and {"url", "status", "elapsed_seconds"} <= row.keys():
            try:
                identity = source_identity(row["url"])["hash"]
            except ValueError as exc:
                raise BriefError("Frozen source result URL is unsupported") from exc
            _require(row.get("input_sha256", identity) == identity, "Frozen source result identity differs")
            sources.append(row)
            continue
        _require("result_sha256" in row, "Frozen source needs URL, status and timing or an original source result")
        raw = _json(blob(row.get("result_sha256")), "retained source result")
        operation = row.get("operation_id")
        _require(isinstance(raw, dict) and isinstance(operation, str) and UUID.fullmatch(operation)
                 and raw.get("request_id") == request and raw.get("operation_id") == operation
                 and raw.get("status") in ("ok", "failed", "timeout")
                 and valid_source_duration(raw.get("elapsed_seconds"))
                 and raw.get("content_sha256", raw.get("body_sha256")) == row["body_sha256"]
                 and all(key not in row or row[key] == raw.get(key) for key in ("status", "elapsed_seconds", "input_sha256")),
                 "Frozen source operation and result differ")
        try:
            canonical = source_identity(raw.get("url"))["hash"]
            same_url = "url" not in row or source_identity(row["url"])["hash"] == canonical
        except ValueError as exc:
            raise BriefError("Frozen source result URL is unsupported") from exc
        _require(same_url and raw.get("input_sha256") == canonical, "Frozen source result identity differs")
        sources.append({**row, **{key: raw[key] for key in ("status", "elapsed_seconds", "input_sha256")},
                        "url": row.get("url", raw["url"])})
    normalized = {**projected, "sources": sources}
    validate_stage_input(normalized, request, "research", _require)
    return normalized, projected["sources"]


def _prior_source_inventory(manifest, payload, declared_sources, directory):
    checkpoint = _json(_source_artifact(directory, manifest["checkpoint_file_sha256"]), "original Research checkpoint")
    _require(isinstance(checkpoint, dict) and checkpoint.get("request_id") == manifest["request_id"]
             and checkpoint.get("stage") == "research"
             and checkpoint.get("operation_id") == manifest["previous_operation_id"]
             and checkpoint.get("stage_status", checkpoint.get("status")) in ("ok", "success", "partial"),
             "Research continuation does not retain the previous successful checkpoint")
    original = _json(_source_artifact(directory, checkpoint.get("input_sha256")), "original Research input")
    _require(isinstance(original, dict), "Invalid original Research input")
    prior_document, original_rows = _project_source_results(original, manifest["request_id"], directory)
    prior = prior_document["sources"]

    def identity(row):
        key = row.get("operation_id")
        return ("operation", key) if key is not None else ("legacy", *(row[k] for k in ("url", "status", "elapsed_seconds", "body_sha256")))

    remaining = Counter(map(identity, prior))
    prior_by_operation = {row["operation_id"]: row for row in prior if "operation_id" in row}
    _require(all(row["operation_id"] not in prior_by_operation for row in manifest["added_evidence"]),
             "Research continuation added evidence was already retained by the previous operation")
    additions = []
    original_by_operation = {row["operation_id"]: row for row in original_rows if "operation_id" in row}
    added_operations = {row["operation_id"] for row in manifest["added_evidence"]}
    for declared, row in zip(declared_sources, payload["sources"], strict=True):
        if row.get("operation_id") not in added_operations:
            same_declared_row = (declared == original_by_operation[row["operation_id"]]
                                 if row.get("operation_id") in original_by_operation else declared in original_rows)
            _require(same_declared_row, "Research continuation changed a retained source operation")
        key = identity(row)
        if remaining[key]:
            remaining[key] -= 1
        else:
            additions.append(row)
    ledger_fields = {key: prior_document[key] for key in ("source_cancellations", "plan_sha256", "inputs_sha256")
                     if key in prior_document}
    _require(all(key not in payload or key in ledger_fields and payload[key] == ledger_fields[key]
                 for key in ("source_cancellations", "plan_sha256", "inputs_sha256")),
             "Research continuation changed frozen cancellation or ledger evidence")
    return {**payload, **ledger_fields, "sources": [*prior, *additions]}


def _validate_native_outputs(stage_result, result_path, result_hash, findings_path, findings_hash, snapshot):
    operation = stage_result.get("operation_id")
    _require(isinstance(operation, str) and UUID.fullmatch(operation)
             and valid_source_duration(stage_result.get("elapsed_seconds")),
             "Invalid native Research operation or elapsed time")
    _require((snapshot.get("operation_id") == operation and snapshot.get("stage") == "research"
              and isinstance(snapshot.get("source_records"), dict))
             or (isinstance(stage_result.get("source_checkpoint_sha256"), str)
                 and SHA.fullmatch(stage_result["source_checkpoint_sha256"])
                 and snapshot.get("source_checkpoint_sha256") == stage_result["source_checkpoint_sha256"]),
             "Research findings do not bind the operation or original source checkpoint")
    _require(result_path.name == "stage-result.json", "Research result must use its native filename")
    names = set()
    total = result_path.stat().st_size
    members = [{"path": f"research/{operation}/stage-result.json", "sha256": result_hash, "content_base64": ""}]
    encoded_bytes = 4 * ((total + 2) // 3)
    outputs = stage_result.get("outputs")
    _require(isinstance(outputs, list) and 1 <= len(outputs) <= 3, "Invalid research output list")
    for item in outputs:
        name = item.get("name") if isinstance(item, dict) else None
        _require(name in ("findings.json", "candidates.json", "editor-handoff.md") and name not in names
                 and item.get("path") == f"research/{operation}/{name}"
                 and type(item.get("bytes")) is int and 0 < item["bytes"] <= NATIVE_MEMBER_MAX_BYTES,
                 "Invalid Research output descriptor")
        path = result_path.parent / name
        _require(name != "findings.json" or path.resolve() == findings_path.resolve(),
                 "Research findings must be the original sibling output")
        with path.open("rb") as stream:
            raw = stream.read(item["bytes"] + 1)
        _require(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item.get("sha256")
                 and (name != "findings.json" or item["sha256"] == findings_hash),
                 "Research output descriptor fingerprint or size differs")
        total += len(raw)
        encoded_bytes += 4 * ((len(raw) + 2) // 3)
        members.append({"path": item["path"], "sha256": item["sha256"], "content_base64": ""})
        names.add(name)
    _require(total <= 12 * 1024 * 1024, "Research native checkpoint exceeds size limit")
    # 按 Node 的紧凑格式计算封皮和编码长度，为非空前档摘要保留空间。
    request = stage_result["request_id"]
    day = f"{request[8:12]}-{request[12:14]}-{request[14:16]}"
    envelope = dict(schema_version="research_archive_v1", command_id="0" * 36,
                    request_id=request, report_date=day, previous_sha256="0" * 64, files=members)
    framing = len(json.dumps(envelope, separators=(",", ":")).encode("ascii"))
    _require(framing + encoded_bytes <= 16 * 1024 * 1024, "Research native checkpoint exceeds wire limit")
    _require("findings.json" in names, "Research findings descriptor required")


def _bind_frozen_cancellations(stage_input, sources, source_artifacts):
    frozen = stage_input.get("source_cancellations", [])
    _require(isinstance(frozen, list), "Invalid frozen cancellation evidence")
    declared = {}
    for row in frozen:
        operation = row.get("operation_id") if isinstance(row, dict) else None
        digest = row.get("not_dispatched_evidence_sha256") if isinstance(row, dict) else None
        _require(isinstance(operation, str) and UUID.fullmatch(operation) and operation not in declared
                 and isinstance(digest, str) and SHA.fullmatch(digest), "Invalid frozen cancellation reference")
        declared[operation] = digest
    observed = set()
    for source in sources:
        for attempt in source["attempt_records"]:
            if attempt["status"] != "not_dispatched":
                continue
            op = attempt["operation_id"]
            digest = attempt["not_dispatched_evidence_sha256"]
            _require(op not in observed and declared.get(op) == digest,
                     "Research snapshot cancellation differs from the frozen input")
            result = _json(_source_artifact(source_artifacts, digest), "frozen cancellation result")
            _require(isinstance(result, dict) and result.get("schema_version") == "source_not_dispatched_v1"
                     and result.get("request_id") == stage_input["request_id"] and result.get("operation_id") == op
                     and result.get("input_sha256") == source_identity(source["url"])["hash"]
                     and result.get("status") == "not_dispatched" and result.get("dispatch_started") is False
                     and type(result.get("source_requests")) is int and result["source_requests"] == 0
                     and result.get("elapsed_seconds") is None
                     and valid_source_duration(result.get("reserved_seconds"))
                     and result["reserved_seconds"] == attempt["reserved_seconds"] > 0,
                     "Research cancellation does not preserve its original reservation")
            observed.add(op)
    _require(observed == set(declared), "Research snapshot omits a frozen source cancellation")


def _bind_source_records(staged_input, snapshot, for_editor):
    native = {}
    missing_bodies = {}
    for row in staged_input["sources"]:
        operation = row.get("operation_id")
        result = row.get("result_sha256")
        if operation is None or result is None:
            _require(not for_editor, "Editor preflight requires the complete frozen native source inventory")
            continue
        _require(operation not in native, "Frozen native source inventory repeats an operation")
        native[operation] = (row["input_sha256"], result, row["body_sha256"])
        if row["body_sha256"] is None:
            missing_bodies[operation] = row["status"]
    if not native:
        return
    records = snapshot.get("source_records")
    _require(isinstance(records, dict) and len(records) == len(native),
             "Research findings source inventory differs from frozen operations")
    inventory = {}
    for item in records.values():
        operation = item.get("operation_id") if isinstance(item, dict) else None
        _require(isinstance(operation, str) and operation in native and operation not in inventory,
                 "Research findings repeats or changes a frozen source operation")
        _require(operation not in missing_bodies or "body_sha256" in item
                 and item.get("status") == missing_bodies[operation] and item["status"] in ("failed", "timeout"),
                 "Research findings must preserve the original failure when no response body was retained")
        inventory[operation] = tuple(item.get(key) for key in ("input_sha256", "result_sha256", "body_sha256"))
    _require(inventory == native, "Research findings source inventory digest differs from frozen operations")


def _verified_research_timing(document, stage_input, snapshot, stage_result, result_hash, source_artifacts,
                              grant_receipts, status_paths, for_editor):
    request = document["request_id"]
    subtotals = [source for source in snapshot["sources"] if source["elapsed_seconds"] is not None
                 and any(attempt["elapsed_seconds"] is None for attempt in source["attempt_records"])]
    if not subtotals and not for_editor:
        _require(not grant_receipts and not status_paths, "Timing proof requires a source subtotal or Editor preflight")
        return set()
    _require(status_paths and (not subtotals or source_artifacts is not None),
             "Timing proof requires the original settled Research result or frozen subtotal evidence")
    # 只读取来源归档目录外独立获取的 T4 回执。
    root = source_artifacts.resolve(strict=True) if source_artifacts is not None else None
    cancellation_count = sum(attempt["elapsed_seconds"] is None for source in subtotals
                             for attempt in source["attempt_records"])
    _require(len(grant_receipts) <= cancellation_count, "Too many independent grant receipts")
    records, head = _timing_status_records(status_paths, root, request, cancellation_count + int(for_editor))
    plan = stage_input.get("plan_sha256")
    inputs = stage_input.get("inputs_sha256")
    _require(head is not None and all(isinstance(v, str) and SHA.fullmatch(v) for v in (plan, inputs))
             and head[:2] == (plan, inputs)
             and ("grant_transport" not in stage_result or stage_result["grant_transport"] == "t4_direct_control_v1"),
             "Retained timing does not match the frozen direct research plan and inputs")
    grants = _independent_grants(grant_receipts, root, request)
    frozen = stage_input.get("source_cancellations", [])
    _require(isinstance(frozen, list) and all(isinstance(row, dict) and isinstance(row.get("operation_id"), str)
                                             for row in frozen), "Frozen cancellation evidence required")
    frozen_by_id = {row["operation_id"]: row for row in frozen}
    _require(len(frozen_by_id) == len(frozen), "Duplicate frozen source cancellation")
    proved_sources, cancellations, used_grants = set(), set(), set()
    for source in subtotals:
        records_in_order = source["attempt_records"]
        previous_observation = None
        for index, attempt in enumerate(records_in_order):
            if attempt["elapsed_seconds"] is not None:
                continue
            op = attempt.get("operation_id")
            row = frozen_by_id.get(op)
            proof = records.get(op)
            settlement = row.get("settlement") if row else None
            settle_args = settlement.get("args") if isinstance(settlement, dict) else None
            _require(attempt["status"] == "not_dispatched" and row and proof and op not in cancellations
                     and row.get("not_dispatched_evidence_sha256") == proof[0]["result_file"]
                     and isinstance(settle_args, dict) and settle_args.get("archive_sha256") == proof[0]["result_archive"],
                     "Retained timing does not match the frozen cancellation settlement")
            observed, grant = _not_dispatched_observed(
                attempt, source, request, lambda sha: _source_artifact(root, sha),
                direct_transport=True, authoritative_grants=grants, settled=proof, timing_head=head,
            )
            _require(_timestamp_not_before(stage_result.get("finished_at"), observed, False)
                     and (previous_observation is None or _timestamp_not_before(observed, previous_observation)),
                     "Retained cancellation time does not follow the original attempt order")
            retrieved_at = source["retrieved_at"]
            if any(other["status"] != "not_dispatched" for other in records_in_order[index + 1:]):
                _require(_timestamp_not_before(retrieved_at, observed), "Source retry retrieval precedes its retained cancellation")
            else:
                _require(_timestamp_not_before(observed, retrieved_at), "Trailing cancellation precedes its retained response")
            previous_observation = observed
            cancellations.add(op)
            used_grants.add(grant)
        _retained_timing_subtotal(source, records, cancellations)
        proved_sources.add(source["id"])
    if for_editor:
        operation = stage_result["operation_id"]
        settled = records.get(operation, ({}, None))[0]
        reserved = settled.get("reserved_seconds")
        _require(settled.get("kind") == "model" and settled.get("operation_key") == "research"
                 and settled.get("result_file") == result_hash and settled.get("input_hash") == stage_result["input_sha256"]
                 and valid_source_duration(settled.get("elapsed_seconds"))
                 and settled["elapsed_seconds"] == stage_result["elapsed_seconds"]
                 and valid_source_duration(reserved) and reserved > 0 and settled["elapsed_seconds"] <= reserved
                 and ("reserved_seconds" not in stage_result
                      or valid_source_duration(stage_result["reserved_seconds"]) and stage_result["reserved_seconds"] == reserved),
                 "Retained timing requires the original settled Research result")
        cancellations.add(operation)
    _require(cancellations == set(records) and used_grants == set(grants), "Unused retained timing proof")
    return proved_sources


def preflight_research(input_path, *, payload=None, result=None, findings=None, for_editor=False,
                       source_artifacts=None, grant_receipts=(), retained_timing_status=()):
    try:
        return _preflight_research(input_path, payload, result, findings, for_editor, source_artifacts,
                                   grant_receipts, retained_timing_status)
    except (OSError, RuntimeError) as exc:
        raise BriefError("Cannot read private Research preflight evidence") from exc


def _preflight_research(input_path, payload, result, findings, for_editor, source_artifacts,
                        grant_receipts, retained_timing_status):
    input_hash, document = _read(input_path, "frozen research input", DIRECT_INPUT_MAX_BYTES)
    request = document.get("request_id")
    _require(isinstance(request, str) and re.fullmatch(r"morning-\d{8}-r1", request)
             and document.get("stage") == "research", "Invalid research input identity")
    if document.get("schema_version") == "model_prepublication_continuation_v1":
        staged_input = _continuation_payload(document, payload)
    else:
        _require(payload is None, "Unexpected research payload")
        staged_input = document
    staged_input, declared_sources = _project_source_results(staged_input, request, source_artifacts)
    if payload is not None:
        for item in document["added_evidence"]:
            operation, result_digest, archive = (item[k] for k in ("operation_id", "file_sha256", "archive_sha256"))
            matches = [row for row in staged_input["sources"]
                       if row.get("operation_id") == operation and row.get("result_sha256") == result_digest]
            _require(len(matches) == 1, "Research continuation evidence does not identify a retained source result")
            _require(source_artifacts is not None, "Research continuation requires original source settlement commands")
            _, settlement = _read(source_artifacts / (operation + ".settle.json"), "original source settlement", DIRECT_INPUT_MAX_BYTES)
            _require(settlement.get("request_id") == request and settlement.get("action") == "settle"
                     and isinstance(settlement.get("args"), dict)
                     and all(settlement["args"].get(k) == value for k, value in {
                         "operation_id": operation, "outcome": "acknowledged", "archive_sha256": archive,
                         "file_sha256": result_digest, "elapsed_seconds": matches[0]["elapsed_seconds"],
                     }.items()), "Research continuation archive differs from the original source settlement")
        staged_input = _prior_source_inventory(document, staged_input, declared_sources, source_artifacts)
    _require((result is None) == (findings is None), "Research result and findings must be supplied together")
    receipt = {"request_id": request, "input_sha256": input_hash, "stage": "research", "preflight": "input"}
    if result is None:
        _require(not for_editor, "Editor preflight requires the settled research artifacts")
        _require(not grant_receipts and not retained_timing_status, "Timing proof requires Research output")
        return receipt
    result_hash, stage_result = _read(result, "research result", NATIVE_MEMBER_MAX_BYTES)
    findings_hash, snapshot = _read(findings, "research findings", NATIVE_MEMBER_MAX_BYTES)
    _require(stage_result.get("request_id") == snapshot.get("request_id") == request
             and stage_result.get("stage") == "research"
             and stage_result.get("input_sha256") == snapshot.get("input_sha256") == input_hash
             and stage_result.get("stage_status", stage_result.get("status")) in ("ok", "success", "partial")
             and stage_result.get("output_sha256") == findings_hash, "Research result does not bind the original input and findings")
    _validate_native_outputs(stage_result, result, result_hash, findings, findings_hash, snapshot)
    _validate_snapshot(snapshot)
    retained = {row["id"]: row for row in snapshot["sources"]}
    _require(len(retained) == len(snapshot["sources"]), "Duplicate research source ID")
    proved = _verified_research_timing(document, staged_input, snapshot, stage_result, result_hash, source_artifacts,
                                       grant_receipts, retained_timing_status, for_editor)
    frozen_attempts = defaultdict(deque)
    for row in staged_input["sources"]:
        frozen_attempts[row["url"]].append(row)
    executed_attempts = {}
    for source in retained.values():
        records = source["attempt_records"]
        _require(source["attempts"] == len(records), "Research source attempt count differs")
        if source["id"] not in proved:
            measured = sum(attempt["elapsed_seconds"] for attempt in records if attempt["elapsed_seconds"] is not None)
            _validate_attempt_aggregate(source["elapsed_seconds"], records, measured)
        last = None
        for index, attempt in enumerate(records, 1):
            if attempt["status"] == "not_dispatched":
                continue
            queue = frozen_attempts[source["url"]]
            _require(queue, "Research snapshot attempts differ from its frozen input")
            row = queue.popleft()
            _require((attempt["status"], attempt["elapsed_seconds"]) == (row["status"], row["elapsed_seconds"])
                     and ("operation_id" not in attempt or attempt["operation_id"] == row.get("operation_id")),
                     "Research snapshot attempts differ from its frozen input")
            executed_attempts[(source["id"], index)] = last = row
        _require(source["content_sha256"] == (last["body_sha256"] if last is not None else None),
                 "Research snapshot final response differs from its frozen attempt")
    _require(not any(frozen_attempts.values()), "Research snapshot omits a frozen source attempt")
    _bind_source_records(staged_input, snapshot, for_editor)
    _bind_frozen_cancellations(staged_input, retained.values(), source_artifacts)
    queries = snapshot["discovery"]["queries"]
    current = defaultdict(lambda: defaultdict(list))
    used_attempts = set()
    for query in queries:
        source = retained.get(query["source_id"])
        identity = (query["source_id"], query["attempt"])
        _require(source and identity not in used_attempts
                 and 1 <= query["attempt"] <= len(source["attempt_records"]),
                 "Discovery query has no distinct retained attempt")
        validate_search_request(query, source["url"], _require)
        used_attempts.add(identity)
        status = source["attempt_records"][query["attempt"] - 1]["status"]
        fingerprint = query["response_sha256"]
        if status == "not_dispatched":
            _require(fingerprint is None and not query["results"], "Undispatched discovery retained a response")
            continue
        _require(fingerprint == executed_attempts[identity]["body_sha256"]
                 and (status != "ok" or fingerprint is not None),
                 "Discovery query has no retained response")
        if query["mode"] == "current":
            current[query["family"]][source["id"]].append({
                **source, "status": status, "attempts": 1,
                "attempt_records": [source["attempt_records"][query["attempt"] - 1]],
                "content_sha256": fingerprint,
            })
    for key, check in snapshot["checks"].items():
        _require(all(source_id in retained for source_id in check["source_ids"]),
                 "Research coverage links an absent source")
        if key in CHECKS:
            matching = [attempt for ref in check["source_ids"] for attempt in current[key][ref]]
        else:
            matching = [retained[ref] for ref in check["source_ids"] if source_matches(key, retained[ref]["url"])]
        if check["status"] in ("checked", "no_qualifying_items"):
            _require(any(executed_source_status(source) == "ok" for source in matching),
                     f"Research coverage has no matching successful evidence: {key}")
        elif check["status"] == "failed":
            _require_coverage_failure(check, matching)
    unattempted = [key for key, value in snapshot["checks"].items() if value["status"] == "not_checked"]
    _require(not for_editor or not unattempted, "First-edition Editor preflight has unattempted checks: " + ", ".join(unattempted))
    return {**receipt, "preflight": "snapshot", "result_sha256": result_hash, "findings_sha256": findings_hash,
            "unattempted_checks": unattempted,
            "publication_ineligible_event_keys": sorted(item["event_key"] for item in snapshot["candidates"]["items"]
                                                        if "." in item["event_key"]),
            "delivery_allowed": False}
