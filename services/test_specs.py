"""Default test limits.

DEMO VALUES ONLY. Real limits depend on each product's pharmacopoeia
monograph (BP / USP) or registered specification. The Lab Manager can
change numeric limits while assigning tests.
"""

TEST_SPECS = {
    "pH": {"low": 4.0, "high": 8.0, "unit": ""},
    "ELISA": {"low": 80, "high": 125, "unit": "% potency"},
    "Osmolality": {"low": 270, "high": 330, "unit": "mOsm/kg"},
    "Sterility": {"expected": "No growth"},
    "PCR": {"expected": "Not detected"},
    "Particle count": {"low": 0, "high": 6000, "unit": "per container"},
}


def suggest_tests(dosage_form, risk_level):
    """Tests to pre-tick for the Lab Manager, based on form and risk."""
    base = {
        "Tablets": ["pH"],
        "Capsules": ["pH"],
        "Syrup": ["pH", "Osmolality"],
        "Injection": ["pH", "Sterility", "Particle count", "Osmolality"],
        "Vaccine": ["pH", "Sterility", "ELISA"],
        "Drops": ["pH", "Sterility", "Osmolality"],
        "Cream": ["pH"],
    }.get(dosage_form, ["pH"])
    extra = []
    if risk_level == "High":
        extra = ["ELISA", "PCR", "Sterility"]
    elif risk_level == "Medium":
        extra = ["ELISA"]
    return list(dict.fromkeys(base + extra))
