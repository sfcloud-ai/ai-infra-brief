import argparse
from datetime import datetime
from pathlib import Path
import sys

from .contracts import RESOURCE_ROOT
from .storage import BriefError, json_text
from .research_audit import validate_audit
from .research_preflight import preflight_research
from .source_followup import PreflightError, source_followup


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local-only AI brief prototype; no real messages, model calls, or schedules")
    parser.add_argument("--state-dir", type=Path, default=Path("var"), help="Local state directory (default: ./var)")
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("run", help="Build a mock dry-run report once for the Asia/Shanghai day")
    generate.add_argument("--fixture", type=Path, default=RESOURCE_ROOT / "fixtures" / "empty.json")
    generate.add_argument("--history-dir", type=Path, help="Explicit prior brief JSON/dated Markdown directory")
    generate.add_argument("--as-of", help="Explicit ISO 8601 timestamp with UTC offset")
    generate.add_argument("--date", help="Must match --as-of in Asia/Shanghai; never backfills a range")
    generate.add_argument("--allow-backfill", action="store_true", help="Explicit single-date mock replay only")
    generate.add_argument("--adapter", default="mock", help="Only mock is connected; live fails closed")
    deliver = commands.add_parser("simulate-delivery", help="Write one LOCAL mock receipt, never an external message")
    deliver.add_argument("--date")
    deliver.add_argument("--adapter", default="mock")
    audit = commands.add_parser("audit-research", help="Validate a PRIVATE live research package; never publish or send")
    audit.add_argument("directory", type=Path)
    audit.add_argument("--edition-migration", type=Path, help="Exact private Publisher migration receipt for this frozen edition")
    audit.add_argument("--grant-receipt", type=Path, action="append", default=[],
                       help="Independently read T4 control receipt outside the package; repeat per direct cancellation grant")
    audit.add_argument("--retained-timing-status", type=Path, action="append", default=[],
                       help="Independent one-operation T4 status page for each direct cancellation, plus Research if needed for a measured subtotal")
    audit.add_argument("--expected-audit-prompt-sha256", help="Audit prompt digest from the independent frozen launch inputs")
    audit.add_argument("--editor-correction-sha256", help="Digest of the independent approval for a first-edition status correction")
    audit.add_argument("--historical-unpinned", action="store_true", help="Explicitly verify a private historical Slack fixture")
    preflight = commands.add_parser("preflight-research", help="Validate frozen Research input and optional private stage output")
    preflight.add_argument("input", type=Path)
    preflight.add_argument("--payload", type=Path)
    preflight.add_argument("--source-artifacts", type=Path, help="Folder of original source result and settle command files named by SHA-256")
    preflight.add_argument("--result", type=Path)
    preflight.add_argument("--findings", type=Path)
    preflight.add_argument("--grant-receipt", type=Path, action="append", default=[],
                           help="Independent T4 receipt for a retained cancellation grant")
    preflight.add_argument("--retained-timing-status", type=Path, action="append", default=[],
                           help="Independent one-operation T4 status page for a retained cancellation or settled Research")
    preflight.add_argument("--for-editor", action="store_true", help="Require attempted coverage before first-edition editing")
    sources = commands.add_parser("source-followup", help="Plan the next source batch from retained native receipts")
    sources.add_argument("ledger", type=Path)
    sources.add_argument("operations", type=Path)
    sources.add_argument("--since", required=True, help="Frozen source window lower bound, including timezone")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            from .pipeline import run
            result = run(args.state_dir, args.fixture, as_of=args.as_of, requested_date=args.date,
                         allow_backfill=args.allow_backfill, adapter=args.adapter, history_dir=args.history_dir)
        elif args.command == "audit-research":
            result = validate_audit(args.directory, edition_migration=args.edition_migration, grant_receipts=args.grant_receipt,
                                    expected_audit_prompt_sha256=args.expected_audit_prompt_sha256,
                                    retained_timing_status=args.retained_timing_status,
                                    historical_unpinned=args.historical_unpinned,
                                    editor_correction_sha256=args.editor_correction_sha256)
        elif args.command == "preflight-research":
            result = preflight_research(args.input, payload=args.payload, result=args.result, findings=args.findings,
                                        for_editor=args.for_editor, source_artifacts=args.source_artifacts,
                                        grant_receipts=args.grant_receipt, retained_timing_status=args.retained_timing_status)
        elif args.command == "source-followup":
            result = source_followup(args.ledger, args.operations, args.since)
        else:
            from .pipeline import TZ, simulate_delivery
            result = simulate_delivery(args.state_dir, args.date or datetime.now(TZ).date().isoformat(), adapter=args.adapter)
        print(json_text(result), end="")
        return 3 if args.command == "audit-research" and result["readiness"] == "blocked" else 0
    except (BriefError, PreflightError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
