import argparse
import csv
import json
import os
import sys

from .core import clean, profile, readiness
from .formats import load_table, write_table
from .urlsource import load_link


def build_parser():
    ap = argparse.ArgumentParser(
        prog="data-kondo", description="Tidy tables (CSV, TSV, JSON, JSONL, Excel) so agents can use them."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("profile")
    p.add_argument("csv", metavar="table", nargs="?", help="CSV, TSV, JSON, JSONL or .xlsx file")
    p.add_argument("--url", help="read the table from a link instead: a Google Sheet or any https file")
    p.add_argument("--sheet", help="Excel sheet name (default: the first)")
    p.add_argument("--json", action="store_true")
    c = sub.add_parser("clean")
    c.add_argument("csv", metavar="table", nargs="?", help="CSV, TSV, JSON, JSONL or .xlsx file")
    c.add_argument("--url", help="read the table from a link instead: a Google Sheet or any https file")
    c.add_argument("out", help="output file; .csv, .tsv, .json or .jsonl")
    c.add_argument("--sheet", help="Excel sheet name (default: the first)")
    c.add_argument("--key", help="dedupe on this (cleaned) column name")
    return ap


def _run(argv=None):
    ap = build_parser()
    a = ap.parse_args(argv)

    if bool(a.csv) == bool(a.url):
        raise ValueError("give a table file or --url, not both and not neither")
    text = load_link(a.url, a.sheet) if a.url else load_table(a.csv, a.sheet)
    if a.cmd == "profile":
        prof = profile(text)
        score, issues = readiness(prof)
        if a.json:
            print(json.dumps({**prof, "readiness": score, "issues": issues}, indent=2))
            return 0
        print(f"{prof['rows']} rows, {len(prof['columns'])} columns - agent-readiness {score}/100")
        for col in prof["columns"]:
            print(f"  {col['name']:<24} {col['type']:<6} nulls {col['null_rate']:.0%}  distinct {col['distinct']}")
        for i in issues:
            print(f"  - {i}")
        return 0
    out, log = clean(text, a.key)
    write_table(a.out, out)
    before, _ = readiness(profile(text))
    after, _ = readiness(profile(out))
    for line in log:
        print(f"  + {line}")
    print(f"agent-readiness {before} -> {after}. Thank the old mess and let it go.")
    return 0


def main(argv=None):
    """Run the CLI; a bad input file or argument exits 2 with a one-line error instead of a traceback.

    Set AGENT_ECONOMY_DEBUG=1 to see the full traceback.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        return _run(argv)
    except (OSError, ValueError, KeyError, csv.Error) as e:
        if os.environ.get("AGENT_ECONOMY_DEBUG"):
            raise
        msg = e.args[0] if isinstance(e, KeyError) and e.args else e
        print(f"error: {msg}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
