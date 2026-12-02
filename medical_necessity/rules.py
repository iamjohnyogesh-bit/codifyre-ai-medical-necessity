"""Curated sample LCD/NCD coverage rules.

Each rule maps a CPT/HCPCS procedure to the ICD-10-CM diagnoses that establish
medical necessity, plus an optional frequency limit (max units per patient per
rolling period). These are representative sample tables modeled on real CMS
coverage policies (NCD 190.x lab policies, common LCD patterns) and are meant
for demonstration and testing, not adjudication of live claims.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class CoverageRule:
    cpt: str
    description: str
    policy_ref: str            # e.g. "NCD 190.21" or "LCD L33776"
    covered_dx: frozenset      # ICD-10-CM codes (or prefixes ending in '*')
    max_units: Optional[int] = None     # frequency limit; None = no limit
    period_days: int = 365              # window the limit applies to
    notes: str = ""


def _dx(*codes: str) -> frozenset:
    return frozenset(codes)


RULES = [
    CoverageRule(
        cpt="82306",
        description="Vitamin D; 25-hydroxy",
        policy_ref="LCD L33776",
        covered_dx=_dx(
            "E55.0", "E55.9",                      # rickets, vitamin D deficiency
            "E83.52",                              # hypercalcemia
            "E83.51",                              # hypocalcemia
            "N25.81",                              # secondary hyperparathyroidism, renal
            "K90.0", "K90.9",                      # celiac / malabsorption
            "M81.0", "M81.8",                      # osteoporosis
            "E21.0", "E21.1",                      # hyperparathyroidism
            "Z79.3*",                              # long-term hormone therapy
        ),
        max_units=4, period_days=365,
        notes="Routine screening not covered; a covered condition or risk factor is required.",
    ),
    CoverageRule(
        cpt="83036",
        description="Hemoglobin A1c (glycated hemoglobin)",
        policy_ref="NCD 190.21",
        covered_dx=_dx(
            "E08*", "E09*", "E10*", "E11*", "E13*",   # diabetes mellitus
            "R73.01", "R73.02", "R73.03",             # abnormal glucose / prediabetes
            "O24.4*",                                  # gestational diabetes
        ),
        max_units=4, period_days=365,
        notes="More than 4/year requires documentation of uncontrolled diabetes or therapy change.",
    ),
    CoverageRule(
        cpt="80061",
        description="Lipid panel",
        policy_ref="NCD 190.23",
        covered_dx=_dx(
            "E78.0", "E78.1", "E78.2", "E78.3", "E78.4", "E78.5",  # lipoprotein disorders
            "I25.1*", "I21.*", "I70.0", "I70.2*",                  # atherosclerotic disease
            "E11.65",                                              # T2DM with hyperglycemia
            "N18.*",                                               # CKD
            "E66.9", "E66.01",                                     # obesity
        ),
        max_units=4, period_days=365,
        notes="Monitoring limits apply; screening uses Z13.220 under wellness benefit.",
    ),
    CoverageRule(
        cpt="84443",
        description="Thyroid stimulating hormone (TSH)",
        policy_ref="NCD 190.22",
        covered_dx=_dx(
            "E03.9", "E04.2", "E05.90", "E06.3", "E07.9",  # thyroid disorders
            "E89.0",                                        # postprocedural hypothyroidism
            "R94.6",                                        # abnormal thyroid function study
            "F03.90", "G31.84",                             # dementia / MCI (work-up)
            "Z79.899",                                      # other long-term drug therapy (amiodarone, lithium)
        ),
        max_units=6, period_days=365,
        notes="Screening in asymptomatic adults is not a covered Medicare service.",
    ),
    CoverageRule(
        cpt="85610",
        description="Prothrombin time (PT)",
        policy_ref="NCD 190.17",
        covered_dx=_dx(
            "I26.*", "I82.4*", "I82.9*",      # PE / venous embolism
            "I48.*",                           # atrial fibrillation
            "Z79.01",                          # long-term anticoagulant use
            "T45.515*",                        # anticoagulant adverse effect
            "D68.9", "D65",                    # coagulation defects / DIC
        ),
        max_units=None,
        notes="Unlimited when monitoring anticoagulation.",
    ),
    CoverageRule(
        cpt="87086",
        description="Urine culture, bacterial",
        policy_ref="LCD L36396",
        covered_dx=_dx(
            "N39.0",                 # UTI
            "R30.0", "R30.9",        # dysuria / painful urination
            "R35.0",                 # frequency of micturition
            "R82.71",                # bacteriuria
            "N10", "N11.9",          # pyelonephritis
            "O23.4*",                # UTI in pregnancy
        ),
        max_units=6, period_days=365,
        notes="Repeat cultures require persistent symptoms or treatment failure.",
    ),
    CoverageRule(
        cpt="85025",
        description="Complete blood count (CBC) with differential",
        policy_ref="NCD 190.15",
        covered_dx=_dx(
            "D50.9", "D64.9",             # anemia
            "D70.9", "D72.829",           # neutropenia / elevated WBC
            "R50.9",                      # fever
            "R53.83",                     # fatigue
            "C91.*", "C92.*", "C95.*",    # leukemia
            "Z51.1*",                     # chemo/immunotherapy encounter
        ),
        max_units=None,
        notes="One of the most broadly covered tests; watch for screening-only orders.",
    ),
]

RULES_BY_CPT = {r.cpt: r for r in RULES}


def dx_matches(dx_code: str, rule: CoverageRule) -> bool:
    """True if an ICD-10 code is covered, honoring trailing-* prefixes."""
    code = dx_code.strip().upper()
    for covered in rule.covered_dx:
        if covered.endswith("*"):
            if code.startswith(covered[:-1]):
                return True
        elif code == covered:
            return True
    return False
