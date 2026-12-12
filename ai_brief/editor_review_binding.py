"""将结算前的编辑结果与独立事实审核绑定。"""
from base64 import b64decode, b64encode
from datetime import datetime
import re
from sys import float_info
from hashlib import sha256
import json


class EditorPublicationError(ValueError):
    """允许回显封存器定义的诊断，不回显底层异常中的私有值。"""


def _require(condition, message):
    if not condition:
        raise EditorPublicationError(message)


def _digest(data):
    return sha256(data).hexdigest(), len(data)


def _descriptor(value):
    return value.get("sha256"), value.get("bytes")


def _members(items):
    result = {}
    for item in items:
        key = item["publication_path"]
        _require(key not in result, "duplicate publication member")
        result[key] = _descriptor(item)
    return result


def bind_editor_review(grant, review_request_bytes, signoff_bytes, bundle, draft, files):
    """返回与现有操作绑定的独立审核摘要。

    授权来自原生控制回执，审核结果来自已配置的独立审核角色。
    两份载荷声明的路径仅作为元数据。
    参与校验的内容均为调用方提供的最终原始字节。
    """
    request = json.loads(review_request_bytes)
    signoff = json.loads(signoff_bytes)
    claim = signoff["editor_grant"]
    _require(request["request_id"] == signoff["request_id"] == grant["request_id"]
             and request["operation_id"] == signoff["editor_operation_id"] == grant["operation_id"]
             and claim["epoch"] == grant["epoch"] and claim["grant_revision"] == grant["grant_revision"]
             and claim["input_sha256"] == grant["input_sha256"]
             and claim["grant_command_id"] == grant["grant_command_id"]
             and request["independent_role"] == grant["audit_thread_id"],
             "review does not match the active Editor operation")
    _require(request["stage"] == "editor"
             and request["review_type"] == signoff["type"] == "in_stage_independent_fact_check"
             and signoff["decision"] == "facts_approved",
             "independent fact approval is required")
    started, signed, deadline = map(datetime.fromisoformat,
                                    (grant["started_at"], signoff["signed_at"], grant["deadline"]))
    _require(all(t.tzinfo is not None for t in (started, signed, deadline)) and started <= signed
             and (grant.get("editor_clock_version") == 1 or signed < deadline),
             "fact approval is outside the original Editor operation")
    _validate_signed_members(request, signoff, review_request_bytes, bundle, draft, files)
    return sha256(signoff_bytes).hexdigest()


def _validate_signed_members(request, signoff, review_request_bytes, bundle, draft, files):
    exact = signoff["exact_candidate"]
    _require(_descriptor(exact["editor-review-request.json"]) == _digest(review_request_bytes),
             "fact approval belongs to a different review request")
    for name, key, actual in (("ai-brief-bundle.json", "bundle", bundle), ("draft.json", "draft", draft)):
        _require(_descriptor(exact[name]) == _descriptor(request[key]) == _digest(actual),
                 f"fact approval does not match final {key}")
    expected = _members(request["files"])
    _require(bool(expected) and _members(signoff["publication_members"]) == expected
             and {path: _digest(raw) for path, raw in files.items()} == expected,
             "fact approval does not match final publication files")


def audit_editor_publication(read, result_sha, draft, report_date, request_id, prompt_commit, attempt, *,
                             correction_sha=None, status_keys=()):
    """从已结算的编辑阶段原件重验发布字节。"""
    def artifact(digest):
        _require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
                 "Editor publication artifact requires its original hash")
        data = read(f"stage_artifacts/{digest}.json", 8 * 1024 * 1024)
        _require(_digest(data)[0] == digest, "Editor publication artifact fingerprint mismatch")
        return data

    stage = json.loads(artifact(result_sha))
    _require(all(type(attempt.get(field)) in (int, float) and type(stage.get(field)) in (int, float)
                 and stage[field] == attempt[field] for field in ("elapsed_seconds", "reserved_seconds"))
             and stage.get("input_sha256") == attempt.get("input_sha256"),
             "Editor audit timing or input differs from the settled result")
    _require(stage.get("stage") == "editor" and stage.get("request_id") == request_id
             and stage.get("stage_status") in ("success", "ok") and stage.get("dispatch_started") is True,
             "A settled Editor output is required")
    final_draft = draft
    if correction_sha is not None:
        draft = artifact(stage["draft_sha256"])
    draft_sha = _digest(draft)[0]
    _require(draft_sha == stage.get("draft_sha256") == stage.get("output_sha256"),
             "Audited draft differs from the settled Editor draft")
    bundle_sha = stage.get("bundle_sha256")
    review = stage.get("independent_fact_check", {})
    signoff_sha = review.get("sha256")
    bundle = artifact(bundle_sha)
    signoff_bytes = artifact(signoff_sha)
    _require(_digest(signoff_bytes) == _descriptor(review), "Editor signoff descriptor differs")
    signoff = json.loads(signoff_bytes)
    request_bytes = artifact(signoff["exact_candidate"]["editor-review-request.json"]["sha256"])
    request = json.loads(request_bytes)
    _require(signoff.get("decision") == "facts_approved" and signoff.get("type") == "in_stage_independent_fact_check"
             and request.get("stage") == "editor" and request.get("review_type") == signoff["type"]
             and request_id == signoff.get("request_id") == request.get("request_id")
             and stage.get("operation_id") == request.get("operation_id") == signoff.get("editor_operation_id"),
             "Editor publication signoff identity differs")
    times = (stage.get("started_at"), signoff.get("signed_at"), stage.get("finished_at"))
    _require(all(isinstance(value, str) for value in times), "Editor publication review timestamps required")
    try:
        started, approved, finished = map(datetime.fromisoformat, times)
    except ValueError:
        raise EditorPublicationError("Editor publication review timestamps must be valid ISO-8601") from None
    _require(all(t.tzinfo is not None for t in (started, approved, finished)) and started <= approved <= finished,
             "Editor approval must be inside the settled Editor interval")
    grant = signoff["editor_grant"]
    _require(all(k in grant and k in stage and grant[k] == stage[k] for k in ("epoch", "grant_command_id", "input_sha256"))
             and grant.get("grant_revision") is not None and grant["grant_revision"] == stage.get("revision"), "Editor publication grant differs")
    package = json.loads(bundle)
    _require(package.get("prompt_commit_sha") == prompt_commit, "Editor publication prompt differs")
    files = {item["path"]: b64decode(item["base64"], validate=True) for item in package["files"]}
    _validate_signed_members(request, signoff, request_bytes, bundle, draft, files)
    _validate_publication_bundle(bundle, draft, files, report_date, request_id)
    proof = {"result_sha256": result_sha, "bundle_sha256": bundle_sha, "signoff_sha256": signoff_sha}
    if correction_sha is None:
        return proof
    correction = json.loads(artifact(correction_sha))
    final_bundle = artifact(correction["bundle_sha256"])
    _require(correction["event_key"] in status_keys, "Only an audited status entry may be corrected")
    _validate_status_correction(correction, proof, request, finished, package, draft, final_bundle, final_draft,
                                report_date)
    return {**proof, "bundle_sha256": correction["bundle_sha256"], "correction_sha256": correction_sha}


def _validate_status_correction(approval, original_proof, request, finished, original_bundle, original_draft,
                                final_bytes, final_draft, report_date):
    stamp = approval["signed_at"]
    _require(isinstance(stamp, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt ][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", stamp),
        "Status correction approval requires a timestamp with seconds and timezone")
    signed_at = datetime.fromisoformat(stamp.replace("t", "T"))
    _require(set(approval) == {"type", "request_id", "result_sha256", "original_bundle_sha256", "bundle_sha256",
                               "draft_sha256", "event_key", "decision", "reviewer", "signed_at"}
             and approval["type"] == "editor_status_correction_v1"
             and approval["decision"] == "facts_approved"
             and approval["request_id"] == request["request_id"]
             and approval["reviewer"] == request["independent_role"]
             and approval["result_sha256"] == original_proof["result_sha256"]
             and approval["original_bundle_sha256"] == original_proof["bundle_sha256"]
             and approval["bundle_sha256"] == _digest(final_bytes)[0]
             and approval["draft_sha256"] == _digest(final_draft)[0]
             and signed_at.tzinfo is not None and signed_at >= finished,
             "Independent status correction approval differs")
    final_bundle = json.loads(final_bytes)
    files = {item["path"]: b64decode(item["base64"], validate=True) for item in final_bundle["files"]}
    _validate_publication_bundle(final_bytes, final_draft, files, report_date, request["request_id"])

    before = json.loads(original_draft)
    after = json.loads(final_draft)
    entry, = [e for e in before["entries"] if e["event_key"] == approval["event_key"]]
    final_entry, = [e for e in after["entries"] if e["event_key"] == approval["event_key"]]
    article, = [a for a in before["articles"] if a["id"] == entry["article_id"]]
    retained = final_entry["source_urls"]
    urls = entry["source_urls"]
    _require(isinstance(retained, list) and 0 < len(retained) < len(urls)
             and retained == [url for url in urls if url in retained],
             "Status correction must only remove citations")
    report_path, = [path for path in files if path.endswith("/report.json")]
    article_path = report_path.removesuffix("report.json") + f"articles/{article['id']}.md"
    article["sha256"] = _digest(files[article_path])[0]
    entry["source_urls"] = retained
    _require(json.dumps(before, sort_keys=True) == json.dumps(after, sort_keys=True),
             "Status correction changed unrelated report metadata")
    old_files = {item["path"]: item for item in original_bundle["files"]}
    new_files = {item["path"]: item for item in final_bundle["files"]}
    _require({k: v for k, v in original_bundle.items() if k != "files"}
             == {k: v for k, v in final_bundle.items() if k != "files"}
             and old_files.keys() == new_files.keys()
             and {path for path in files if old_files[path] != new_files[path]} == {report_path, article_path},
             "Status correction changed unrelated publication files")


def _validate_operation_clock(grant, start_record, result, started, finished, elapsed):
    _require(isinstance(start_record, dict) and start_record.get("stage") == "editor"
             and all(key in start_record and start_record[key] == grant[key]
                     for key in ("request_id", "operation_id", "input_sha256", "epoch", "grant_revision",
                                 "grant_command_id", "started_at", "reserved_seconds")),
             "Editor timing does not match the original stage start")
    host_version = grant.get("editor_clock_version")
    if host_version is not None or "host_clock_version" in start_record:
        _require(type(host_version) is int and host_version == 1
                 and type(start_record.get("host_clock_version")) is int
                 and start_record["host_clock_version"] == host_version
                 and isinstance(start_record.get("execution_sha256"), str)
                 and re.fullmatch(r"[a-f0-9]{64}", start_record["execution_sha256"])
                 and "receipt_sha256" in grant,
                 "Editor timing does not match the hosted clock protocol")
    native_timing = ("receipt_sha256" in grant or "native_dispatch" in start_record
                     or "clock" in start_record)
    if native_timing:
        dispatch = start_record.get("native_dispatch")
        receipt = grant.get("receipt_sha256")
        expected = {
            "status": "dispatch_consumed", "kind": "model", "key": "editor",
            "request_id": grant["request_id"], "operation_id": grant["operation_id"],
            "command_id": grant["grant_command_id"], "receipt_hash": receipt,
            "input_sha256": grant["input_sha256"], "reserved_seconds": grant["reserved_seconds"],
        }
        _require(start_record.get("clock") == "node_hrtime_v1"
                 and isinstance(receipt, str) and re.fullmatch(r"[a-f0-9]{64}", receipt)
                 and isinstance(dispatch, dict) and all(dispatch.get(key) == value for key, value in expected.items()),
                 "Editor timing does not match the original native dispatch")
    start_ns = start_record.get("start_monotonic_ns")
    end_ns = result.get("end_monotonic_ns")
    _require(isinstance(start_ns, str) and re.fullmatch(r"[0-9]{1,20}", start_ns)
             and isinstance(end_ns, str) and re.fullmatch(r"[0-9]{1,20}", end_ns)
             and result.get("start_monotonic_ns") == start_ns,
             "Editor timing requires the original monotonic start and finish")
    measured = (int(end_ns) - int(start_ns)) / 1_000_000_000
    # 单调时钟决定计费。本机时间独立核对区间，允许亚秒记录和时钟漂移。
    _require(measured > 0 and abs(elapsed - measured) <= 1e-6
             and abs((finished - started).total_seconds() - measured) <= 1,
             "Editor elapsed time differs from the original operation clock")
    return native_timing


def _validate_host_clock_readback(raw, grant, stage_start, stage_finish):
    """核验从 T4 原账本独立读回的起止记录。"""
    readback = json.loads(raw) if raw is not None else {}
    operation = grant["operation_id"]
    request = grant["request_id"]
    _require(isinstance(readback, dict) and readback.get("status") == "editor_clock_recovered"
             and readback.get("request_id") == request and readback.get("operation_id") == operation
             and readback.get("dispatch_granted") is False and isinstance(readback.get("receipts"), dict)
             and set(readback["receipts"]) == {"start", "finish"}, "Hosted Editor requires both original T4 clock commits")
    receipts = readback["receipts"]
    for phase, sample in (("start", stage_start), ("finish", stage_finish)):
        receipt = receipts[phase]
        h = sha256(f"brief-editor-clock-v1:{operation}:{phase}".encode()).hexdigest()
        command_id = f"{h[:8]}-{h[8:12]}-4{h[13:16]}-8{h[17:20]}-{h[20:32]}"
        _require(isinstance(receipt, dict) and receipt.get("status") == "editor_clock_committed"
                 and receipt.get("command_transport") == "t4_direct_control_v1" and receipt.get("phase") == phase
                 and receipt.get("operation_id") == operation and receipt.get("request_id") == request
                 and receipt.get("command_id") == command_id and receipt.get("dispatch_granted") is False
                 and receipt.get("clock_sha256") == _digest(sample)[0]
                 and receipt.get("clock_base64") == b64encode(sample).decode("ascii")
                 and all(type(receipt.get(key)) is int and 0 < receipt[key] < 10**16 for key in
                         ("committed_at_ms", "execution_deadline_ms", "lease_until_ms"))
                 and receipt["committed_at_ms"] < min(receipt["execution_deadline_ms"], receipt["lease_until_ms"]),
                 "Hosted Editor T4 clock commit does not match the original sample or deadline")
    start, finish = receipts["start"], receipts["finish"]
    _require(start["execution_deadline_ms"] == finish["execution_deadline_ms"]
             and start["committed_at_ms"] <= finish["committed_at_ms"]
             and start["execution_deadline_ms"] <= start["committed_at_ms"] + grant["reserved_seconds"] * 1000,
             "Hosted Editor T4 clock commits have inconsistent times")


def seal_editor_archive(grant, review_request, signoff, bundle, draft, files, stage_result,
                        *, stage_start, stage_finish=None, command_id, previous_sha256,
                        host_clock_readback=None, failed=False):
    """将经审核的成稿或有计时的托管失败封存给原 T4 结算入口。"""
    result = json.loads(stage_result)
    status = result.get("stage_status")
    _require(result.get("stage") == "editor" and result.get("dispatch_started") is True
             and result.get("delivery_allowed") is False
             and result.get("request_id") == grant["request_id"]
             and result.get("operation_id") == grant["operation_id"]
             and result.get("epoch") == grant["epoch"] and result.get("revision") == grant["grant_revision"]
             and result.get("input_sha256") == grant["input_sha256"]
             and result.get("grant_command_id") == grant["grant_command_id"],
             "stage result does not match the original Editor operation")
    start, finish, limit = map(datetime.fromisoformat, (result["started_at"], result["finished_at"], grant["deadline"]))
    elapsed, reserved = result["elapsed_seconds"], grant["reserved_seconds"]
    hosted = grant.get("editor_clock_version") == 1
    _require(all(t.tzinfo is not None for t in (start, finish, limit))
             and start == datetime.fromisoformat(grant["started_at"]) and start <= finish
             and (hosted or finish < limit)
             and type(elapsed) in (int, float) and 0 < elapsed <= min(reserved, float_info.max)
             and result["reserved_seconds"] == reserved,
             "stage result is outside the original Editor budget")
    start_record = json.loads(stage_start)
    native_timing = _validate_operation_clock(grant, start_record, result, start, finish, elapsed)
    entries = {"stage-start.json": stage_start, "stage-result.json": stage_result}
    if stage_finish is not None or native_timing:
        timing = json.loads(stage_finish) if stage_finish is not None else None
        _require(isinstance(timing, dict) and timing.get("stage_start_sha256") == _digest(stage_start)[0]
                 and all(key in timing and key in result and timing[key] == result[key] for key in
                         ("stage", "request_id", "operation_id", "end_monotonic_ns", "finished_at", "elapsed_seconds")),
                 "Editor result does not match the immutable finish sample")
        entries["stage-finish.json"] = stage_finish
    if hosted:
        _validate_host_clock_readback(host_clock_readback, grant, stage_start, stage_finish)
        entries["clock-readback.json"] = host_clock_readback
    else:
        _require(host_clock_readback is None, "Unexpected hosted Editor clock readback")
    if failed:
        _require(hosted and status in ("failed", "timeout") and isinstance(result.get("error"), str)
                 and result["error"].strip() and result.get("status", status) == status
                 and result.get("outputs") in (None, []) and not files
                 and all(value is None for value in (review_request, signoff, bundle, draft))
                 and all(result.get(key) is None for key in
                         ("output_sha256", "bundle_sha256", "draft_sha256", "independent_fact_check")),
                 "Measured Editor failure cannot claim a publication or signoff")
    else:
        _require(status in ("success", "ok"), "Only successful Editor results may be packed with fact approval")
        signoff_hash = bind_editor_review(grant, review_request, signoff, bundle, draft, files)
        approved = datetime.fromisoformat(json.loads(signoff)["signed_at"])
        _require(start <= approved <= finish and result["bundle_sha256"] == _digest(bundle)[0]
                 and result["draft_sha256"] == result["output_sha256"] == _digest(draft)[0]
                 and _descriptor(result["independent_fact_check"]) == (signoff_hash, len(signoff)),
                 "stage result does not bind the approved bytes and review interval")
        entries.update({"editor-review-request.json": review_request, "checks/independent-fact-review.json": signoff,
                        "draft.json": draft, "ai-brief-bundle.json": bundle})
    request = re.fullmatch(r"morning-(\d{4})(\d{2})(\d{2})-r1", result["request_id"])
    uuid = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
    _require(request and re.fullmatch(uuid, result["operation_id"]) and re.fullmatch(uuid, command_id)
             and command_id != result["operation_id"]
             and (previous_sha256 is None or re.fullmatch(r"[a-f0-9]{64}", previous_sha256)),
             "invalid Editor archive identity")
    report_date = "-".join(request.groups())
    _require(result["report_date"] == report_date, "Editor report date differs")
    prefix = f"editor/{result['operation_id']}/"
    if not failed:
        report = json.loads(draft)
        _require(all(isinstance(entry.get("event_key"), str) and "." not in entry["event_key"]
                     for entry in report["entries"]), "Reports first-edition intake does not support new dotted event keys")
        _validate_publication_bundle(bundle, draft, files, report_date, result["request_id"])
    # Publisher 可从不可变报告包恢复成员的原始字节。
    # 保留独立草稿的原始字节，因为原生 stage-result 按其哈希引用草稿。
    total = 0
    packed = []
    for path, content in sorted(entries.items()):
        path = prefix + path
        _require(len(path) <= 200 and re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*", path, flags=re.ASCII)
                 and not {".", ".."}.intersection(path.split("/")) and len(content) <= 8 * 1024 * 1024,
                 "invalid Editor evidence path or size")
        total += len(content)
        _require(total <= 12 * 1024 * 1024 and len(packed) < 128, "Editor evidence exceeds archive limits")
        packed.append({"path": path, "sha256": _digest(content)[0],
                       "content_base64": b64encode(content).decode("ascii")})
    archive = json.dumps({"schema_version": "research_archive_v1", "command_id": command_id,
                          "request_id": result["request_id"], "report_date": report_date,
                          "previous_sha256": previous_sha256, "files": packed},
                         separators=(",", ":")).encode()
    _require(len(archive) <= 16 * 1024 * 1024, "Editor archive exceeds wire limit")
    return archive, {"archive_sha256": _digest(archive)[0], "result_sha256": _digest(stage_result)[0],
                     "elapsed_seconds": elapsed}


def _validate_publication_bundle(bundle, draft, files, report_date, request_id):
    _require(0 < len(bundle) <= 8 * 1024 * 1024, "publication bundle exceeds Reports input limit")
    package = json.loads(bundle)
    _require(isinstance(package, dict) and package.get("schema_version") == "1.0" and package.get("request_id") == request_id
             and package.get("repository") == "sfcloud-ai/ai-infra-reports"
             and all(isinstance(package.get(key), str) and re.fullmatch(r"[0-9a-f]{40}", package[key])
                     for key in ("expected_base_sha", "prompt_commit_sha"))
             and isinstance(package.get("files"), list) and 0 < len(package["files"]) <= 64,
             "publication bundle identity differs")
    members, member_bytes, directories = {}, 0, set()
    layout = re.compile(rf"(reports/{re.escape(report_date)}/(?:r1/)?)(report\.json|articles/[a-z0-9][a-z0-9-]{{0,79}}\.md|assets/[a-z0-9][a-z0-9-]{{0,79}}\.(?:png|jpg))")
    for item in package["files"]:
        _require(isinstance(item, dict) and set(item) == {"path", "sha256", "base64"}
                 and all(isinstance(x, str) for x in item.values()), "invalid publication bundle member")
        path = item["path"]
        match = layout.fullmatch(path)
        _require(match and path not in members, "invalid publication bundle member path")
        directories.add(match[1])
        content = b64decode(item["base64"], validate=True)
        _require(content and b64encode(content).decode("ascii") == item["base64"]
                 and _digest(content)[0] == item["sha256"], "publication bundle member bytes differ")
        if match[2].startswith("articles/"):
            _require(len(content) <= 256 * 1024, "publication article exceeds Reports input limit")
            try:
                article = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise EditorPublicationError("publication article must be UTF-8") from None
            _require(not article.startswith("---") and "\0" not in article,
                     "publication article contains front matter or a null character")
        if match[2] == "report.json":
            _require(len(content) < 128 * 1024, "publication report metadata exceeds Reports input limit")
        member_bytes += len(content)
        _require(member_bytes <= 6 * 1024 * 1024, "decoded publication bundle exceeds size limit")
        members[path] = _digest(content)
    _require(len(directories) == 1 and members == {path: _digest(raw) for path, raw in files.items()}
             and members.get(next(iter(directories)) + "report.json") == _digest(draft),
             "publication bundle does not match the signed publication files")
    prefix = next(iter(directories))
    report = json.loads(draft)
    articles, images = report.get("articles"), report.get("images")
    _require(isinstance(articles, list) and articles and isinstance(images, list) and images,
             "publication draft must declare article and image members")
    declarations = [(f"articles/{item['id']}.md", item["sha256"]) for item in articles]
    declarations += [(item["path"], item["sha256"]) for item in images]
    expected = {prefix + path: sha for path, sha in declarations}
    _require(len(expected) == len(declarations) and prefix + report["poster"] in expected
             and any(item["path"] == report["poster"] for item in images)
             and expected == {path: value[0] for path, value in members.items() if path != prefix + "report.json"},
             "publication bundle does not match the article and image declarations")
    _require(members[prefix + report["poster"]][1] <= 2_000_000, "publication poster exceeds Reports input limit")


def main(argv=None):
    import argparse
    import os
    from pathlib import Path
    from tempfile import NamedTemporaryFile

    parser = argparse.ArgumentParser(description="Pack a signed Editor result; never dispatch, upload or settle")
    parser.add_argument("operation_dir", type=Path)
    parser.add_argument("grant_context", type=Path)
    parser.add_argument("audit_signoff", type=Path)
    parser.add_argument("archive_command_id")
    parser.add_argument("previous_sha256", help="Exact existing T4 head, or head-none")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--host-clock-readback", type=Path, help="Independent T4 editor-clock-recover output")
    parser.add_argument("--failed", action="store_true", help="Pack only a measured hosted failure; pass - for signoff")
    a = parser.parse_args(argv)

    def read(path, limit=8 * 1024 * 1024):
        _require(path.is_file() and path.absolute() == path.resolve(), "invalid Editor evidence file")
        with path.open("rb") as stream:
            content = stream.read(limit + 1)
        _require(len(content) <= limit, "Editor evidence file exceeds archive limit")
        return content

    try:
        base = a.operation_dir
        grant = json.loads(read(a.grant_context, 32768))
        review_request = signoff = bundle = draft = None
        files = {}
        if a.failed:
            _require(a.audit_signoff == Path("-"), "Measured Editor failure takes no signoff")
        else:
            review_request = read(base / "editor-review-request.json", 2 * 1024 * 1024)
            signoff = read(a.audit_signoff, 2 * 1024 * 1024)
            names = _members(json.loads(review_request)["files"])
            _require(0 < len(names) <= 123, "invalid Editor publication file count")
            total = 0
            edition = (base / "edition").absolute()
            for name in names:
                path = edition / name
                _require(path.resolve().is_relative_to(edition), "invalid Editor publication path")
                raw = read(path, min(8 * 1024 * 1024, 12 * 1024 * 1024 - total))
                files[name] = raw
                total += len(raw)
            bundle, draft = read(base / "ai-brief-bundle.json"), read(base / "draft.json")
        archive, receipt = seal_editor_archive(
            grant, review_request, signoff, bundle, draft,
            files, read(base / "stage-result.json"), stage_start=read(base / "stage-start.json", 32768),
            stage_finish=read(base / "stage-finish.json", 32768) if (base / "stage-finish.json").is_file() else None,
            command_id=a.archive_command_id,
            previous_sha256=None if a.previous_sha256 == "head-none" else a.previous_sha256,
            host_clock_readback=read(a.host_clock_readback, 32768) if a.host_clock_readback else None,
            failed=a.failed,
        )
        with NamedTemporaryFile(mode="wb", dir=a.archive.parent, delete=False) as candidate:
            scratch = Path(candidate.name)
            try:
                candidate.write(archive)
                candidate.flush()
                os.fsync(candidate.fileno())
            except BaseException:
                candidate.close()
                scratch.unlink()
                raise
        try:
            try:
                os.link(scratch, a.archive)
            except FileExistsError:
                _require(read(a.archive, len(archive)) == archive, "existing Editor archive differs")
        finally:
            scratch.unlink()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"Editor archive not packed: {exc}\n")
    print(json.dumps({"status": "packed", **receipt}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
