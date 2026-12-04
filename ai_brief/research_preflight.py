"""Validate a new direct Research handoff before reservation or archival."""

from collections import Counter
import hashlib
import re

from jsonschema import Draft202012Validator

from .contracts import RESOURCE_ROOT, validate, validate_schema
from .coverage import source_matches
from .discovery import CHECKS, CONTRACT, executed_source_status
from .research_audit import MAX_PACKAGE_BYTES, _json, _require, _validate_attempt_aggregate
from .research_continuation import validate_stage_input
from .storage import read_json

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



def preflight_research(input_path, *, payload=None, result=None, findings=None, for_editor=False):
    input_hash, document = _read(input_path, "frozen research input", DIRECT_INPUT_MAX_BYTES)
    request = document.get("request_id")
    _require(isinstance(request, str) and re.fullmatch(r"morning-\d{8}-r1", request)
             and document.get("stage") == "research", "Invalid research input identity")
    if document.get("schema_version") == "model_prepublication_continuation_v1":
        _require(payload is not None, "Continuation requires its frozen payload")
        payload_hash, staged_input = _read(payload, "research payload", DIRECT_INPUT_MAX_BYTES)
        _require(payload_hash == document.get("payload_sha256"), "Research payload fingerprint mismatch")
    else:
        _require(payload is None, "Unexpected research payload")
        staged_input = document
    validate_stage_input(staged_input, request, "research", _require)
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
