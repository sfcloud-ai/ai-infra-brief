"""Validate a new direct Research handoff before reservation or archival."""

from collections import Counter
import hashlib
import math
import re

from jsonschema import Draft202012Validator

from .contracts import RESOURCE_ROOT, validate, validate_schema
from .coverage import source_matches
from .discovery import CHECKS, CONTRACT, executed_source_status
from .research_audit import MAX_PACKAGE_BYTES, _json, _require, _validate_attempt_aggregate
from .research_continuation import SHA, UUID, settled_research_input, validate_stage_input
from .source_identity import source_identity
from .storage import BriefError, read_json

FIELDS = ("sources", "checks", "discovery")
DIRECT_INPUT_MAX_BYTES = 512 * 1024

# Match the Reports archive event identity contract. Publication filenames
# keep their own strict slug grammar; no alias rewrites the archived key.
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
    # Reuse exactly the frozen audit properties and applicable layered/discovery
    # requirements. A draft and model ledger do not exist at Research handoff.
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
            _require(type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed >= 0,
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
                 and type(raw.get("elapsed_seconds")) in (int, float)
                 and math.isfinite(raw["elapsed_seconds"]) and raw["elapsed_seconds"] >= 0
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
    return {**payload, "sources": [*prior, *additions]}


def preflight_research(input_path, *, payload=None, result=None, findings=None, for_editor=False, source_artifacts=None):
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
        return receipt
    result_hash, stage_result = _read(result, "research result")
    findings_hash, snapshot = _read(findings, "research findings")
    _require(stage_result.get("request_id") == snapshot.get("request_id") == request
             and stage_result.get("stage") == "research"
             and stage_result.get("input_sha256") == snapshot.get("input_sha256") == input_hash
             and stage_result.get("stage_status", stage_result.get("status")) in ("ok", "success", "partial")
             and stage_result.get("output_sha256") == findings_hash, "Research result does not bind the original input and findings")
    outputs = stage_result.get("outputs")
    _require(isinstance(outputs, list), "Invalid research output list")
    descriptors = [item for item in outputs if isinstance(item, dict) and item.get("name") == "findings.json"]
    _require(len(descriptors) == 1 and descriptors[0].get("sha256") == findings_hash,
             "Research findings descriptor mismatch")
    _validate_snapshot(snapshot)
    retained = {row["id"]: row for row in snapshot["sources"]}
    _require(len(retained) == len(snapshot["sources"]), "Duplicate research source ID")
    known = {(row.get("url"), row.get("body_sha256"), row.get("status")) for row in staged_input["sources"]}
    attempts = Counter((row.get("url"), row.get("status"), row.get("elapsed_seconds")) for row in staged_input["sources"])
    for source in retained.values():
        records = source["attempt_records"]
        _require(source["attempts"] == len(records), "Research source attempt count differs")
        measured_seconds = sum(attempt["elapsed_seconds"] for attempt in records if attempt["elapsed_seconds"] is not None)
        _validate_attempt_aggregate(source["elapsed_seconds"], records, measured_seconds)
        for attempt in records:
            if attempt["status"] != "not_dispatched":
                key = source["url"], attempt["status"], attempt["elapsed_seconds"]
                _require(attempts[key] > 0, "Research snapshot attempts differ from its frozen input")
                attempts[key] -= 1
        _require(source["content_sha256"] is None
                 or (source["url"], source["content_sha256"], executed_source_status(source)) in known,
                 "Research snapshot contains evidence outside its frozen input")
    _require(not any(attempts.values()), "Research snapshot omits a frozen source attempt")
    queries = snapshot["discovery"]["queries"]
    current = {}
    used_attempts = set()
    for query in queries:
        source = retained.get(query["source_id"])
        identity = (query["source_id"], query["attempt"])
        _require(source and identity not in used_attempts
                 and 1 <= query["attempt"] <= len(source["attempt_records"]),
                 "Discovery query has no distinct retained attempt")
        used_attempts.add(identity)
        status = source["attempt_records"][query["attempt"] - 1]["status"]
        fingerprint = query["response_sha256"]
        if status == "not_dispatched":
            _require(fingerprint is None and not query["results"], "Undispatched discovery retained a response")
            continue
        _require((source["url"], fingerprint, status) in known and (status != "ok" or fingerprint is not None),
                 "Discovery query has no retained response")
        if query["mode"] == "current":
            current.setdefault(query["family"], set()).add(source["id"])
    for key, check in snapshot["checks"].items():
        _require(all(source_id in retained for source_id in check["source_ids"]),
                 "Research coverage links an absent source")
        matching = [retained[ref] for ref in check["source_ids"]
                    if (ref in current.get(key, ()) if key in CHECKS
                        else source_matches(key, retained[ref]["url"]))]
        if check["status"] in ("checked", "no_qualifying_items"):
            _require(any(executed_source_status(source) == "ok" for source in matching),
                     f"Research coverage has no matching successful evidence: {key}")
        elif check["status"] == "failed":
            _require(any(executed_source_status(source) in ("ok", "failed", "timeout") for source in matching),
                     f"Research failed coverage has no matching executed attempt: {key}")
    unattempted = [key for key, value in snapshot["checks"].items() if value["status"] == "not_checked"]
    _require(not for_editor or not unattempted, "First-edition Editor preflight has unattempted checks: " + ", ".join(unattempted))
    return {**receipt, "preflight": "snapshot", "result_sha256": result_hash, "findings_sha256": findings_hash,
            "unattempted_checks": unattempted, "delivery_allowed": False}
