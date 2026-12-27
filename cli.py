from __future__ import annotations
import argparse
import json
from pathlib import Path
from .engine import analyze, compare_drift
from .io import read_csv_bytes, MAX_BYTES
from .sample import make_sample, RULES


def _load(path: Path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("CSV exceeds 10 MiB.")
    return read_csv_bytes(path.read_bytes())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dataguard", description="Profile, validate, and monitor tabular data.")
    subs = parser.add_subparsers(dest="command", required=True)
    check = subs.add_parser("analyze", help="Generate a JSON quality report.")
    check.add_argument("csv", type=Path)
    check.add_argument("--rules", type=Path)
    check.add_argument("--contamination", type=float, default=.03)
    check.add_argument("--output", "-o", type=Path)
    check.add_argument("--fail-below", type=float, help="Exit 2 if the heuristic score is below this threshold.")
    drift = subs.add_parser("drift", help="Compare two CSV files.")
    drift.add_argument("baseline", type=Path)
    drift.add_argument("current", type=Path)
    drift.add_argument("--output", "-o", type=Path)
    sample = subs.add_parser("sample", help="Create a synthetic demonstration dataset.")
    sample.add_argument("--output", "-o", type=Path, default=Path("sample.csv"))
    sample.add_argument("--rules", type=Path)
    serve = subs.add_parser("serve", help="Run the local dashboard and API.")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    try:
        if args.command == "serve":
            import uvicorn
            uvicorn.run("dataguard.api:app", host=args.host, port=args.port)
            return 0
        if args.command == "sample":
            make_sample().to_csv(args.output, index=False)
            if args.rules:
                args.rules.write_text(json.dumps(RULES, indent=2) + "\n", encoding="utf-8")
            return 0
        if args.command == "analyze":
            rules = json.loads(args.rules.read_text(encoding="utf-8")) if args.rules else None
            report = analyze(_load(args.csv), rules, args.contamination)
        else:
            report = compare_drift(_load(args.baseline), _load(args.current))
        content = json.dumps(report, indent=2, allow_nan=False)
        if args.output:
            args.output.write_text(content + "\n", encoding="utf-8")
        else:
            print(content)
        if args.command == "analyze" and args.fail_below is not None and report["quality_score"] < args.fail_below:
            return 2
        return 0
    except (OSError, ValueError, TypeError, KeyError) as e:
        parser.exit(1, f"dataguard: {e}\n")


if __name__ == "__main__":
    raise SystemExit(main())
