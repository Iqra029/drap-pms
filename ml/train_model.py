"""Train and evaluate the risk model (Random Forest vs XGBoost).

    python ml/train_model.py            # synthetic demo data
    python ml/train_model.py --from-db  # your completed samples (200+ needed)

Method: 80/20 train/test split. The model and its flag threshold are chosen with
5-fold cross-validation on the training part only. The test part is used once,
to report results.
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from models import DOSAGE_FORMS, REGIONS  # noqa: E402
from services.risk import (CATEGORICAL, FEATURES, METRICS_PATH, MODEL_PATH,  # noqa: E402
                           build_features)

TARGET_RECALL = 0.75  # aim to catch at least 3 of every 4 failing samples


def synthetic_data(n=3000, seed=42):
    """Invented data so the system can be demonstrated. Not real evidence."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "fail_rate": rng.beta(1.2, 8, n),
        "past_samples": rng.integers(0, 60, n),
        "cold_chain_broken": rng.binomial(1, 0.12, n),
        "days_to_expiry": rng.integers(-30, 1100, n),
        "region": rng.choice(REGIONS, n),
        "dosage_form": rng.choice(DOSAGE_FORMS, n),
    })
    logit = (-2.8 + 6 * df.fail_rate + 1.8 * df.cold_chain_broken
             + 1.3 * (df.days_to_expiry < 90)
             + 0.5 * df.dosage_form.isin(["Injection", "Vaccine"]))
    df["failed"] = rng.binomial(1, 1 / (1 + np.exp(-logit)))
    return df


def database_data():
    from run import create_app
    from models import SampleLog

    rows = []
    with create_app().app_context():
        for s in SampleLog.query.filter_by(status="Completed").all():
            f = build_features(s, s.product)
            # expiry measured from the day the sample arrived
            f["days_to_expiry"] = (s.expiry_date - s.date_received).days
            f["failed"] = int(s.overall_result == "FAIL")
            rows.append(f)
    return pd.DataFrame(rows)


def make_pipeline(model):
    return Pipeline([
        ("prep", ColumnTransformer(
            [("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL)],
            remainder="passthrough")),
        ("model", model),
    ])


def pick_threshold(y, prob):
    """Highest threshold that still reaches the target recall."""
    for threshold in np.arange(0.50, 0.04, -0.01):
        if recall_score(y, prob >= threshold) >= TARGET_RECALL:
            return round(float(threshold), 2)
    return 0.05


def scores(y, prob, threshold):
    predicted = (prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return {
        "threshold": threshold,
        "accuracy": accuracy_score(y, predicted),
        "precision": precision_score(y, predicted, zero_division=0),
        "recall": recall_score(y, predicted),
        "f1": f1_score(y, predicted),
        "roc_auc": roc_auc_score(y, prob),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def main():
    from_db = "--from-db" in sys.argv
    df = database_data() if from_db else synthetic_data()
    if from_db and (len(df) < 200 or df.failed.sum() < 20):
        sys.exit(f"Not enough data yet: {len(df)} completed samples. Need 200+ with 20+ failures.")

    X_train, X_test, y_train, y_test = train_test_split(
        df[FEATURES], df.failed, test_size=0.2, stratify=df.failed, random_state=42)
    folds = StratifiedKFold(5, shuffle=True, random_state=42)

    candidates = {
        "Random Forest": RandomForestClassifier(n_estimators=300, max_depth=6,
                                                min_samples_leaf=5, random_state=42),
        "XGBoost": XGBClassifier(n_estimators=150, max_depth=3, learning_rate=0.05,
                                 eval_metric="logloss", random_state=42),
    }
    results, best = {}, None
    for name, model in candidates.items():
        pipe = make_pipeline(model)
        cv_prob = cross_val_predict(pipe, X_train, y_train, cv=folds,
                                    method="predict_proba")[:, 1]
        cv_auc = roc_auc_score(y_train, cv_prob)
        threshold = pick_threshold(y_train, cv_prob)
        pipe.fit(X_train, y_train)
        test_prob = pipe.predict_proba(X_test)[:, 1]
        results[name] = scores(y_test, test_prob, threshold)
        results[name]["default_recall"] = recall_score(y_test, test_prob >= 0.5)
        print(f"{name}: " + "  ".join(
            f"{k}={results[name][k]:.2f}" for k in ("roc_auc", "recall", "precision", "threshold")))
        if best is None or cv_auc > best[0]:
            best = (cv_auc, name, pipe)

    _, name, pipe = best
    importance = permutation_importance(pipe, X_test, y_test, scoring="roc_auc",
                                        n_repeats=10, random_state=42).importances_mean
    METRICS_PATH.write_text(json.dumps({
        "data": "your database" if from_db else "synthetic (invented) data",
        "rows": len(df), "test_rows": len(y_test), "failure_rate": float(df.failed.mean()),
        "best": name, "models": results,
        "importance": dict(sorted(zip(FEATURES, map(float, importance)), key=lambda x: -x[1])),
    }, indent=2))
    joblib.dump(pipe, MODEL_PATH)
    print(f"\nSaved: {name}")


if __name__ == "__main__":
    main()
