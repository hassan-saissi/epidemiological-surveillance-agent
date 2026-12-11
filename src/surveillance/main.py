"""
Command-line entry point.

    surveillance download                 # fetch fresh ECDC Atlas data into data/raw
    surveillance run                      # run the 4 agents on data/raw, save results
    surveillance run --as-of 2019-06      # backtest: analyse as if June 2019 were "now"
    surveillance run --mode api           # download + analyse
    surveillance api                      # start the FastAPI backend

(or: python -m surveillance.main run ...)
"""

from __future__ import annotations

import argparse
import json
import sys

from surveillance.config import get_settings, resolve_path
from surveillance.utils.logging import setup_logging


def cmd_download(args) -> int:
    from surveillance.agents.collector.connectors.ecdc_atlas import EcdcAtlasClient

    src = get_settings()["data_source"]
    client = EcdcAtlasClient(src["base_url"], src.get("timeout_seconds", 180))
    raw_dir = resolve_path(get_settings()["paths"]["raw_dir"])
    ok = True
    for m in src["measures"]:
        try:
            print("saved", client.download_measure(
                m["id"], raw_dir, src.get("geo_level", 2), src.get("time_resolution", "M")))
        except Exception as e:
            ok = False
            print(f"measure {m['id']} failed: {e}", file=sys.stderr)
    return 0 if ok else 1


def cmd_run(args) -> int:
    from surveillance.database.repositories import save_run
    from surveillance.graph.workflow import run_workflow

    state = run_workflow(
        source_mode=args.mode,
        as_of=args.as_of,
        country_codes=args.countries.split(",") if args.countries else None,
    )
    report = state.get("report", {})
    print("\n" + report.get("headline", state.get("status", "")))
    for a in state.get("alerts", []):
        print(f"\n[{a['severity'].upper()}] {a['title']}\n  {a['summary']}")
    if state.get("errors"):
        print("\nWarnings/errors:", *state["errors"], sep="\n  - ")

    if not args.no_save:
        save_run(state)
        print(f"\nRun {state['run_id']} saved to the database.")
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump({k: state.get(k) for k in ("report", "alerts", "anomalies", "correlations")},
                      f, ensure_ascii=False, indent=2, default=str)
        print(f"Results written to {args.output}")
    return 0


def cmd_api(args) -> int:
    import uvicorn

    uvicorn.run("surveillance.api.routes:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    parser = argparse.ArgumentParser(prog="surveillance",
                                     description="Measles surveillance agent (ECDC Atlas)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("download", help="download ECDC Atlas data into data/raw").set_defaults(func=cmd_download)

    p = sub.add_parser("run", help="run the four agents")
    p.add_argument("--mode", choices=["local", "api"], default=None,
                   help="local = read data/raw, api = download first (default: settings.yaml)")
    p.add_argument("--as-of", default=None, help="YYYY-MM, analyse as if it were the latest month")
    p.add_argument("--countries", default=None, help="comma-separated ECDC codes, e.g. FR,IT,RO")
    p.add_argument("--no-save", action="store_true", help="do not write to the database")
    p.add_argument("--output", default=None, help="also write results to this JSON file")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("api", help="start the FastAPI backend")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true")
    p.set_defaults(func=cmd_api)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
