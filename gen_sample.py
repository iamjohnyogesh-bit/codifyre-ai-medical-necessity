"""Generate a realistic sample claims file with a deliberate mix of outcomes.

Usage: python gen_sample.py [--rows N] [--out sample_claims.csv] [--seed 42]
"""

import argparse
import csv
import random
from datetime import date, timedelta

# (cpt, good dx pool, bad dx pool, charge range)
CATALOG = [
    ("82306", ["E55.9", "M81.0", "K90.9"], ["R53.83", "M54.5", "Z00.00"], (35, 60)),
    ("83036", ["E11.9", "E11.65", "R73.03"], ["Z00.00", "R60.0"], (20, 35)),
    ("80061", ["E78.5", "E78.2", "I25.10"], ["Z00.00", "R05.9"], (25, 45)),
    ("84443", ["E03.9", "E05.90", "R94.6"], ["Z00.00", "M79.3"], (22, 40)),
    ("85610", ["I48.0", "I26.99", "Z79.01"], ["M25.511"], (8, 18)),
    ("87086", ["N39.0", "R30.0"], ["K59.00", "Z00.00"], (15, 30)),
    ("85025", ["D50.9", "R50.9", "D64.9"], ["Z00.00", "M54.50"], (12, 25)),
    ("99213", ["Z00.00"], [], (90, 150)),          # office visit: no rule on file
    ("71046", ["J18.9"], [], (60, 110)),            # chest x-ray: no rule on file
]

FREQ_TARGET = "83036"   # give one patient 5 A1c draws to trip the 4/year limit
FREQ_PATIENT = "P1007"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=64)
    ap.add_argument("--out", default="sample_claims.csv")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    rows = []
    base = date(2026, 3, 1)

    # The frequency-tripping patient: 5 A1c draws, quarterly-ish.
    for i in range(5):
        rows.append({
            "claim_id": f"C{i+1:03d}",
            "patient_id": FREQ_PATIENT,
            "service_date": (base + timedelta(days=i * 80)).isoformat(),
            "cpt": FREQ_TARGET,
            "dx_codes": "E11.9",
            "units": 1,
            "charge": round(rng.uniform(*[c[3] for c in CATALOG if c[0] == FREQ_TARGET][0]), 2),
        })

    claim_n = 6
    while len(rows) < args.rows:
        cpt, good, bad, chg = rng.choice(CATALOG)
        roll = rng.random()
        if not good:
            dx = rng.choice(["Z00.00", "R05.9"]) if roll < 0.7 else ""
        elif roll < 0.60:
            dx = rng.choice(good)
        elif roll < 0.80:
            dx = rng.choice(bad) if bad else ""
        elif roll < 0.90:
            dx = ""                                   # missing diagnosis
        else:
            dx = rng.choice(bad + good) if bad else rng.choice(good)
        rows.append({
            "claim_id": f"C{claim_n:03d}",
            "patient_id": f"P{rng.randint(1001, 1040)}",
            "service_date": (base + timedelta(days=rng.randint(0, 300))).isoformat(),
            "cpt": cpt,
            "dx_codes": dx,
            "units": 1,
            "charge": round(rng.uniform(*chg), 2),
        })
        claim_n += 1

    rows.sort(key=lambda r: r["claim_id"])
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["claim_id", "patient_id", "service_date", "cpt", "dx_codes", "units", "charge"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} claims to {args.out}")


if __name__ == "__main__":
    main()
