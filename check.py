"""CLI entry point: run the medical necessity checker over a claims CSV.

Usage:
    python check.py --claims sample_claims.csv --out out/
"""

import argparse
import json
import os

from medical_necessity.checker import check_claims, load_claims, summarize, write_report
from medical_necessity.dashboard import render_dashboard


def main():
    ap = argparse.ArgumentParser(description="Medical necessity checker (LCD/NCD sample rules)")
    ap.add_argument("--claims", required=True, help="claims CSV (see README for the schema)")
    ap.add_argument("--out", default="out", help="output directory")
    ap.add_argument("--no-dashboard", action="store_true", help="skip dashboard.html")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    rows = load_claims(args.claims)
    results = check_claims(rows)
    summary = summarize(results)

    report_path = os.path.join(args.out, "necessity_report.csv")
    write_report(results, report_path)
    summary_path = os.path.join(args.out, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    dash_path = None
    if not args.no_dashboard:
        dash_path = os.path.join(args.out, "dashboard.html")
        with open(dash_path, "w", encoding="utf-8") as fh:
            fh.write(render_dashboard(results, summary, source_name=os.path.basename(args.claims)))

    # Console summary
    print(f"Checked {summary['total_lines']} claim lines from {args.claims}")
    print(f"  Flagged: {summary['flagged_lines']} lines, ${summary['flagged_charge']:,.2f} at risk")
    for status, info in summary["by_status"].items():
        print(f"  {status:<24} {info['count']:>3} lines   ${info['charge']:>10,.2f}")
    print(f"Wrote: {report_path}")
    print(f"Wrote: {summary_path}")
    if dash_path:
        print(f"Wrote: {dash_path}")


if __name__ == "__main__":
    main()
