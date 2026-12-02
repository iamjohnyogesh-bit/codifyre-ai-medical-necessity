# Codifyre AI - Medical Necessity Checker

Validate claim lines against **LCD/NCD-style coverage rules** before submission:
does the diagnosis on the claim actually support the procedure, and does the
service stay inside the policy's frequency limit?

Part of the **Codifyre AI** series of small, complete healthcare revenue cycle
tools by Yogesh Ramasubbu.

## What it does

- Checks each claim line's CPT against a curated rule table (7 sample policies:
  vitamin D, HbA1c, lipid panel, TSH, PT, urine culture, CBC) modeled on real
  CMS NCD 190.x lab policies and common LCD patterns.
- Matches ICD-10-CM diagnoses exactly or by prefix (e.g. `E11*` covers all of
  type 2 diabetes).
- Enforces per-patient frequency limits over a rolling window (e.g. HbA1c max
  4/year under NCD 190.21).
- Classifies every line: `PASS`, `NO_RULE_ON_FILE`, `MISSING_DIAGNOSIS`,
  `MEDICAL_NECESSITY_FAIL`, or `FREQUENCY_EXCEEDED`.
- Writes a line-level CSV report, a JSON summary, and a self-contained HTML
  dashboard (dark theme with a light toggle) with KPIs, a status chart,
  flagged-by-procedure rollup, and a denial-risk worklist.

The rule tables are sample data for demonstration and testing. Swap in your
MAC's LCD tables or the CMS NCD download to use it on real claims.

## Quickstart

No dependencies beyond Python 3.8+ (standard library only).

```bash
python gen_sample.py                          # writes sample_claims.csv (64 claims)
python check.py --claims sample_claims.csv --out out/
```

Output on the bundled sample:

```
Checked 64 claim lines from sample_claims.csv
  Flagged: 15 lines, $476.18 at risk
  FREQUENCY_EXCEEDED         1 lines   $     31.05
  MEDICAL_NECESSITY_FAIL     8 lines   $    268.92
  MISSING_DIAGNOSIS          6 lines   $    176.21
  NO_RULE_ON_FILE           12 lines   $  1,022.34
  PASS                      37 lines   $    977.14
```

Then open `out/dashboard.html` in a browser. Committed sample output lives in
`out/` so you can look without running anything.

## Claims CSV schema

| column | meaning |
| --- | --- |
| `claim_id` | unique claim/line id |
| `patient_id` | used for frequency counting |
| `service_date` | `YYYY-MM-DD` |
| `cpt` | procedure code |
| `dx_codes` | pipe-separated ICD-10-CM codes, may be empty |
| `units` | units billed (default 1) |
| `charge` | charge amount |

## Running the tests

```bash
python -m unittest discover -s tests -v
```

17 tests cover rule lookup, exact and prefix diagnosis matching, missing and
non-covered diagnoses, frequency limits (trip, window reset, per-patient
isolation, unlimited rules), CSV load/report roundtrip, summary math, and
dashboard rendering.

## Project layout

```
medical_necessity/
  rules.py      coverage rule tables (LCD/NCD sample data) + dx matching
  checker.py    validation engine, summary, CSV report
  dashboard.py  self-contained HTML dashboard (dark/light)
gen_sample.py   deterministic sample claims generator
check.py        CLI entry point
tests/          unittest suite
sample_claims.csv  committed sample input
out/               committed sample output (report, summary, dashboard)
```

## License

MIT - see [LICENSE](LICENSE). Copyright (c) 2026 Yogesh Ramasubbu.
