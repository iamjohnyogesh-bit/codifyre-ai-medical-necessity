import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from medical_necessity.checker import (
    FAIL_NO_RULE_DX, FREQ_EXCEEDED, MISSING_DX, NO_RULE, PASS,
    check_claims, load_claims, summarize, write_report,
)
from medical_necessity.rules import RULES, RULES_BY_CPT, dx_matches
from medical_necessity.dashboard import render_dashboard


def row(**kw):
    base = {
        "line_no": 2, "claim_id": "C001", "patient_id": "P1",
        "service_date": "2026-03-01", "cpt": "83036", "dx_codes": ["E11.9"],
        "units": 1, "charge": 25.0,
    }
    base.update(kw)
    return base


class TestRules(unittest.TestCase):
    def test_all_sample_cpts_present(self):
        self.assertEqual(len(RULES), 7)
        for cpt in ("82306", "83036", "80061", "84443", "85610", "87086", "85025"):
            self.assertIn(cpt, RULES_BY_CPT)

    def test_exact_dx_match(self):
        rule = RULES_BY_CPT["83036"]
        self.assertTrue(dx_matches("E11.9", rule))

    def test_prefix_dx_match(self):
        rule = RULES_BY_CPT["83036"]
        self.assertTrue(dx_matches("E10.65", rule))      # E10* prefix
        self.assertTrue(dx_matches("O24.415", rule))     # O24.4* prefix
        self.assertFalse(dx_matches("E66.9", rule))      # not a prefix of anything

    def test_no_false_prefix(self):
        rule = RULES_BY_CPT["82306"]
        self.assertFalse(dx_matches("E55", rule))        # E55.9 is exact, not prefix


class TestChecker(unittest.TestCase):
    def test_pass_with_covered_dx(self):
        res = check_claims([row()])
        self.assertEqual(res[0]["status"], PASS)
        self.assertEqual(res[0]["matched_dx"], "E11.9")

    def test_no_rule_on_file(self):
        res = check_claims([row(cpt="99213")])
        self.assertEqual(res[0]["status"], NO_RULE)

    def test_missing_diagnosis(self):
        res = check_claims([row(dx_codes=[])])
        self.assertEqual(res[0]["status"], MISSING_DX)

    def test_non_covered_dx_fails(self):
        res = check_claims([row(dx_codes=["Z00.00"])])
        self.assertEqual(res[0]["status"], FAIL_NO_RULE_DX)

    def test_any_of_several_dx_can_match(self):
        res = check_claims([row(dx_codes=["Z00.00", "E11.9"])])
        self.assertEqual(res[0]["status"], PASS)
        self.assertEqual(res[0]["matched_dx"], "E11.9")

    def test_frequency_limit_trips(self):
        rows = [row(claim_id=f"C{i}", service_date=f"2026-0{m}-01", cpt="83036") for i, m in enumerate((1, 2, 3, 4), start=1)]
        res = check_claims(rows)
        self.assertEqual([r["status"] for r in res], [PASS, PASS, PASS, PASS])
        rows.append(row(claim_id="C5", service_date="2026-05-01", cpt="83036"))
        res = check_claims(rows)
        self.assertEqual(res[-1]["status"], FREQ_EXCEEDED)

    def test_frequency_resets_after_window(self):
        rows = [
            row(claim_id="C1", service_date="2025-01-01"),
            row(claim_id="C2", service_date="2025-02-01"),
            row(claim_id="C3", service_date="2025-03-01"),
            row(claim_id="C4", service_date="2025-04-01"),
            row(claim_id="C5", service_date="2026-03-01"),  # >365 days after C1/C2
        ]
        res = check_claims(rows)
        self.assertEqual(res[-1]["status"], PASS)

    def test_frequency_counts_per_patient(self):
        rows = [row(claim_id="C1", patient_id="PA"), row(claim_id="C2", patient_id="PB")]
        res = check_claims(rows)
        self.assertTrue(all(r["status"] == PASS for r in res))

    def test_unlimited_rule_never_trips(self):
        rows = [row(claim_id=f"C{i}", cpt="85610", dx_codes=["I48.0"],
                    service_date=f"2026-01-{d:02d}") for i, d in enumerate(range(1, 15), start=1)]
        res = check_claims(rows)
        self.assertTrue(all(r["status"] == PASS for r in res))


class TestFiles(unittest.TestCase):
    def test_load_claims_missing_column(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "bad.csv")
            with open(p, "w") as fh:
                fh.write("claim_id,cpt\nC1,83036\n")
            with self.assertRaises(ValueError):
                load_claims(p)

    def test_load_and_report_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "claims.csv")
            with open(inp, "w") as fh:
                fh.write("claim_id,patient_id,service_date,cpt,dx_codes,units,charge\n")
                fh.write("C1,P1,2026-03-01,83036,E11.9|Z79.84,1,25.50\n")
                fh.write("C2,P1,2026-03-05,82306,,1,42.00\n")
            rows = load_claims(inp)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["dx_codes"], ["E11.9", "Z79.84"])
            res = check_claims(rows)
            self.assertEqual(res[1]["status"], MISSING_DX)
            outp = os.path.join(td, "report.csv")
            write_report(res, outp)
            reread = load_claims(outp)
            self.assertEqual(len(reread), 2)

    def test_summarize_totals(self):
        res = check_claims([
            row(claim_id="C1", charge=10.0),
            row(claim_id="C2", dx_codes=["Z00.00"], charge=20.0),
            row(claim_id="C3", dx_codes=[], charge=30.0),
            row(claim_id="C4", cpt="99213", charge=40.0),
        ])
        s = summarize(res)
        self.assertEqual(s["total_lines"], 4)
        self.assertEqual(s["flagged_lines"], 2)
        self.assertEqual(s["flagged_charge"], 50.0)
        self.assertEqual(s["total_charge"], 100.0)


class TestDashboard(unittest.TestCase):
    def test_dashboard_renders_key_data(self):
        res = check_claims([
            row(claim_id="C1", charge=10.0),
            row(claim_id="C2", dx_codes=["Z00.00"], charge=20.0),
        ])
        s = summarize(res)
        page = render_dashboard(res, s, source_name="sample_claims.csv")
        self.assertIn("Codifyre AI", page)
        self.assertIn("theme-toggle", page)
        self.assertIn("C2", page)
        self.assertIn("$20.00", page)
        self.assertNotIn("C1</td><td>P1</td>", page)  # passing lines are not in the worklist


if __name__ == "__main__":
    unittest.main()
