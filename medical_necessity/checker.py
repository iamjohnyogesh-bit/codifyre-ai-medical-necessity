"""Core medical-necessity validation engine.

Input claim lines (CSV):

    claim_id,patient_id,service_date,cpt,dx_codes,units,charge

  - dx_codes: pipe-separated ICD-10-CM codes ("E11.9|Z79.84"), may be empty
  - service_date: YYYY-MM-DD

For every line the checker answers: is this service supported by the
diagnoses under its coverage policy, and does it stay inside the policy's
frequency limit?
"""

import csv
from collections import defaultdict
from datetime import date, datetime

from .rules import RULES_BY_CPT, dx_matches

PASS = "PASS"
FAIL_NO_RULE_DX = "MEDICAL_NECESSITY_FAIL"
MISSING_DX = "MISSING_DIAGNOSIS"
FREQ_EXCEEDED = "FREQUENCY_EXCEEDED"
NO_RULE = "NO_RULE_ON_FILE"


def parse_date(s: str) -> date:
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def load_claims(path: str) -> list:
    """Read a claims CSV into a list of normalized dict rows."""
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        required = {"claim_id", "patient_id", "service_date", "cpt", "dx_codes", "units", "charge"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"claims file is missing columns: {sorted(missing)}")
        for i, raw in enumerate(reader, start=2):  # row 1 is the header
            row = {
                "line_no": i,
                "claim_id": (raw.get("claim_id") or "").strip(),
                "patient_id": (raw.get("patient_id") or "").strip(),
                "service_date": (raw.get("service_date") or "").strip(),
                "cpt": (raw.get("cpt") or "").strip(),
                "dx_codes": [d.strip().upper() for d in (raw.get("dx_codes") or "").split("|") if d.strip()],
                "units": int((raw.get("units") or "1").strip() or 1),
                "charge": float((raw.get("charge") or "0").strip() or 0),
            }
            if not row["claim_id"] or not row["cpt"]:
                raise ValueError(f"line {i}: claim_id and cpt are required")
            parse_date(row["service_date"])  # validate format early
            rows.append(row)
    return rows


def check_claims(rows: list) -> list:
    """Run all rows through the rule tables. Returns one result per row."""
    results = []
    # usage[(patient, cpt)] = list of (date, units) for frequency checks
    usage = defaultdict(list)

    for row in rows:
        rule = RULES_BY_CPT.get(row["cpt"])
        base = dict(row)
        base.update({
            "status": PASS,
            "reason": "",
            "policy_ref": rule.policy_ref if rule else "",
            "matched_dx": "",
        })

        if rule is None:
            base["status"] = NO_RULE
            base["reason"] = "No coverage rule on file for this CPT; line passes through."
            results.append(base)
            continue

        if not row["dx_codes"]:
            base["status"] = MISSING_DX
            base["reason"] = f"{rule.policy_ref}: no diagnosis on the claim; medical necessity cannot be shown."
            results.append(base)
            _record_usage(usage, row)
            continue

        matched = next((d for d in row["dx_codes"] if dx_matches(d, rule)), None)
        if matched is None:
            base["status"] = FAIL_NO_RULE_DX
            base["reason"] = (
                f"{rule.policy_ref}: none of {', '.join(row['dx_codes'])} is a covered "
                f"diagnosis for {row['cpt']} ({rule.description})."
            )
            results.append(base)
            _record_usage(usage, row)
            continue

        base["matched_dx"] = matched

        if rule.max_units is not None:
            svc_date = parse_date(row["service_date"])
            window_start = svc_date.toordinal() - rule.period_days
            prior_units = sum(
                u for d, u in usage[(row["patient_id"], row["cpt"])]
                if d.toordinal() > window_start and d <= svc_date
            )
            if prior_units + row["units"] > rule.max_units:
                base["status"] = FREQ_EXCEEDED
                base["reason"] = (
                    f"{rule.policy_ref}: {prior_units + row['units']} units in {rule.period_days} "
                    f"days exceeds the limit of {rule.max_units} (matched dx {matched})."
                )
                results.append(base)
                _record_usage(usage, row)
                continue

        base["reason"] = f"{rule.policy_ref}: covered by {matched}."
        results.append(base)
        _record_usage(usage, row)

    return results


def _record_usage(usage, row):
    usage[(row["patient_id"], row["cpt"])].append((parse_date(row["service_date"]), row["units"]))


def summarize(results: list) -> dict:
    """Roll results up into headline numbers."""
    total = len(results)
    by_status = defaultdict(lambda: {"count": 0, "charge": 0.0})
    by_cpt = defaultdict(lambda: {"count": 0, "flagged": 0, "charge": 0.0})
    for r in results:
        st = by_status[r["status"]]
        st["count"] += 1
        st["charge"] += r["charge"]
        c = by_cpt[r["cpt"]]
        c["count"] += 1
        c["charge"] += r["charge"]
        if r["status"] not in (PASS, NO_RULE):
            c["flagged"] += 1
    flagged = sum(v["count"] for k, v in by_status.items() if k not in (PASS, NO_RULE))
    flagged_charge = sum(v["charge"] for k, v in by_status.items() if k not in (PASS, NO_RULE))
    return {
        "total_lines": total,
        "flagged_lines": flagged,
        "flagged_charge": round(flagged_charge, 2),
        "total_charge": round(sum(r["charge"] for r in results), 2),
        "by_status": {k: dict(v, charge=round(v["charge"], 2)) for k, v in sorted(by_status.items())},
        "by_cpt": {k: dict(v, charge=round(v["charge"], 2)) for k, v in sorted(by_cpt.items())},
    }


def write_report(results: list, path: str) -> None:
    fields = [
        "claim_id", "patient_id", "service_date", "cpt", "units", "charge",
        "dx_codes", "status", "policy_ref", "matched_dx", "reason",
    ]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in results:
            out = {k: r[k] for k in fields if k != "dx_codes"}
            out["dx_codes"] = "|".join(r["dx_codes"])
            writer.writerow(out)
