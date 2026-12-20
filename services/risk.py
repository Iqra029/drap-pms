"""Risk score (0 to 1) for a sample, with simple reasons."""
import json
from datetime import date
from pathlib import Path

import joblib
import pandas as pd

ML_DIR = Path(__file__).resolve().parent.parent / "ml"
MODEL_PATH = ML_DIR / "risk_model.joblib"
METRICS_PATH = ML_DIR / "metrics.json"
NUMERIC = ["fail_rate", "past_samples", "cold_chain_broken", "days_to_expiry"]
CATEGORICAL = ["region", "dosage_form"]
FEATURES = NUMERIC + CATEGORICAL

_model = None


def load_metrics():
    """Results saved by the training script, or None if not trained."""
    if not METRICS_PATH.exists():
        return None
    return json.loads(METRICS_PATH.read_text())


def flag_threshold():
    """Scores at or above this are at least Medium risk."""
    metrics = load_metrics()
    return metrics["models"][metrics["best"]]["threshold"] if metrics else 0.3


def manufacturer_history(manufacturer_id, exclude_id=None):
    """(failure rate, number of finished samples) for a manufacturer."""
    from models import Product, SampleLog

    query = SampleLog.query.join(Product).filter(
        Product.manufacturer_id == manufacturer_id, SampleLog.status == "Completed"
    )
    if exclude_id:
        query = query.filter(SampleLog.id != exclude_id)
    done = query.all()
    if not done:
        return 0.0, 0
    failed = sum(1 for s in done if s.overall_result == "FAIL")
    return failed / len(done), len(done)


def build_features(sample, product):
    fail_rate, past = manufacturer_history(product.manufacturer_id, sample.id)
    return {
        "fail_rate": fail_rate,
        "past_samples": past,
        "cold_chain_broken": int(sample.cold_chain == "Not OK"),
        "days_to_expiry": (sample.expiry_date - date.today()).days,
        "region": sample.region,
        "dosage_form": product.dosage_form,
    }


def rule_score(f):
    """Simple fallback used when no model has been trained."""
    score = 0.1 + 0.5 * f["fail_rate"] + 0.3 * f["cold_chain_broken"]
    if f["days_to_expiry"] < 90:
        score += 0.2
    return min(score, 0.99)


def score(features):
    global _model
    if _model is None and MODEL_PATH.exists():
        _model = joblib.load(MODEL_PATH)
    if _model is None:
        return rule_score(features)
    row = pd.DataFrame([features])[FEATURES]
    return float(_model.predict_proba(row)[0, 1])


def predict_risk(sample, product):
    return score(build_features(sample, product))


def explain(sample):
    """What-if reasons: replace one factor with a normal value and see
    how much the score drops. Returns (current score, reasons)."""
    features = build_features(sample, sample.product)
    current = score(features)
    checks = [
        ("cold_chain_broken", 0, "Cold chain was broken"),
        ("fail_rate", 0.0,
         f"Manufacturer failed {features['fail_rate']:.0%} of its earlier samples"),
        ("days_to_expiry", 540,
         "Already expired" if features["days_to_expiry"] < 0
         else f"Only {features['days_to_expiry']} days left before expiry"),
        ("dosage_form", "Tablets", f"Dosage form is {features['dosage_form']}"),
    ]
    reasons = []
    for name, normal, text in checks:
        # Only explain factors that are actually unusual for this sample
        if name == "days_to_expiry" and features[name] >= 180:
            continue
        if name == "dosage_form" and features[name] not in ("Injection", "Vaccine"):
            continue
        if features[name] == normal:
            continue
        points = round((current - score({**features, name: normal})) * 100)
        if points >= 1:
            reasons.append((text, points))
    return current, sorted(reasons, key=lambda r: -r[1])
