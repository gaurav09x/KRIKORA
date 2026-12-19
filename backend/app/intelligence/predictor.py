"""Validated predictive model: T20 chase win probability (deterministic features).

Train with:
    python -m app.intelligence.predictor train

The model is a regularised logistic regression trained on chase states at the
end of each over in the second innings of stored T20 matches. Train/test split
is by match date (earlier matches train, later matches test) to prevent leakage.
Predictions are estimates with uncertainty, never stated as facts.
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "data" / "models"
MODEL_PATH = MODEL_DIR / "t20_chase_model.pkl"
METRICS_PATH = MODEL_DIR / "t20_chase_metrics.json"
MODEL_VERSION = "t20-chase-logreg-v1"
FEATURES = ["runs_needed", "balls_remaining", "wickets_lost", "required_run_rate", "current_run_rate"]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


class ChasePredictor:
    def __init__(self, coefs: list[float], intercept: float, calibrator: tuple[float, float] | None = None) -> None:
        self.coefs = coefs
        self.intercept = intercept
        self.calibrator = calibrator  # (a, b) Platt-style scaling on log-odds

    @staticmethod
    def features(runs_needed: float, balls_remaining: float, wickets_lost: float,
                 runs_scored: float = 0.0, balls_bowled: float = 0.0) -> list[float]:
        balls_remaining = max(1.0, balls_remaining)
        required = runs_needed / (balls_remaining / 6.0)
        current = (runs_scored / (balls_bowled / 6.0)) if balls_bowled > 0 else 0.0
        return [runs_needed, balls_remaining, wickets_lost, required, current]

    def raw_logit(self, feats: list[float]) -> float:
        return self.intercept + sum(c * f for c, f in zip(self.coefs, feats))

    def predict_proba(self, feats: list[float]) -> float:
        logit = self.raw_logit(feats)
        if self.calibrator:
            a, b = self.calibrator
            logit = a * logit + b
        return _sigmoid(logit)


def load_model() -> tuple[ChasePredictor | None, dict[str, Any]]:
    if not MODEL_PATH.exists() or not METRICS_PATH.exists():
        return None, {}
    try:
        with MODEL_PATH.open("rb") as fh:
            obj = pickle.load(fh)
        metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        if isinstance(obj, dict):
            obj = ChasePredictor(obj["coefs"], obj["intercept"], obj.get("calibrator"))
        return obj, metrics
    except Exception:
        return None, {}


def train(db) -> dict[str, Any]:
    from sqlalchemy import text
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

    # Build chase states at the end of every over in the 2nd innings of T20 matches.
    rows = db.execute(text("""
        SELECT m.id AS match_id, m.match_date AS match_date, m.overs_limit AS overs_limit,
               m.winner_team_id AS winner, i.batting_team_id AS chasing_team,
               d.over_number AS over_number,
               SUM(d.total_runs) AS runs_total,
               SUM(CASE WHEN d.is_legal THEN 1 ELSE 0 END) AS legal_balls,
               SUM(CASE WHEN w.id IS NOT NULL THEN 1 ELSE 0 END) AS wickets
        FROM matches m
        JOIN innings i ON i.match_id = m.id AND i.innings_number = 2
        JOIN deliveries d ON d.innings_id = i.id
        LEFT JOIN wickets w ON w.innings_id = d.innings_id AND w.over_number = d.over_number
             AND w.ball_in_over = d.ball_in_over AND w.kind NOT IN ('retired hurt', 'retired not out')
        WHERE m.match_type = 'T20' AND m.winner_team_id IS NOT NULL AND i.is_super_over = false
        GROUP BY m.id, m.match_date, m.overs_limit, m.winner_team_id, i.batting_team_id, d.over_number
        ORDER BY m.id, d.over_number
    """)).all()
    # First-innings targets
    targets = dict(db.execute(text("""
        SELECT i.match_id, SUM(i.total_runs)
        FROM innings i JOIN matches m ON m.id = i.match_id
        WHERE i.innings_number = 1 AND m.match_type = 'T20'
        GROUP BY i.match_id
    """)).all())
    samples: dict[int, dict[str, Any]] = {}
    for r in rows:
        if r.match_id not in targets:
            continue
        s = samples.setdefault(r.match_id, {"match_id": r.match_id, "date": str(r.match_date), "target": int(targets[r.match_id]) + 1,
                                            "winner": r.winner, "chasing_team": r.chasing_team,
                                            "overs_limit": int(r.overs_limit or 20), "states": []})
        s["states"].append(r)

    X, y, dates, match_ids = [], [], [], []
    for s in samples.values():
        quota = s["overs_limit"] * 6
        target = s["target"]
        if target <= 0 or target > 400:
            continue
        win = 1 if s["winner"] == s["chasing_team"] else 0
        for st in s["states"]:
            over = int(st.over_number)
            legal = int(st.legal_balls)
            runs = int(st.runs_total)
            wickets = int(st.wickets)
            if wickets >= 10 or legal >= quota:
                continue
            balls_remaining = quota - legal
            # Skip already-decided chases
            if runs >= target:
                continue
            runs_needed = target - runs
            if runs_needed > balls_remaining * 6:
                continue
            feats = ChasePredictor.features(runs_needed, balls_remaining, wickets, runs, legal)
            X.append(feats)
            y.append(win)
            dates.append(s["date"])
            match_ids.append(s["match_id"])
    if len(X) < 500:
        raise RuntimeError(f"not enough chase samples to train: {len(X)}")
    X = np.array(X, dtype=float)
    y = np.array(y, dtype=int)
    dates_arr = np.array(dates)
    order = np.argsort(dates_arr)
    X, y, dates_arr = X[order], y[order], dates_arr[order]
    split = int(len(X) * 0.8)
    X_train, X_test, y_train, y_test = X[:split], X[split:], y[:split], y[split:]
    # Cap training rows for speed while keeping the most recent training window
    if len(X_train) > 80_000:
        X_train, y_train = X_train[-80_000:], y_train[-80_000:]
    mean = X_train.mean(axis=0)
    std = X_train.std(axis=0)
    std[std == 0] = 1.0
    clf = LogisticRegression(max_iter=1000, C=1.0)
    clf.fit((X_train - mean) / std, y_train)
    coefs = (clf.coef_[0] / std).tolist()
    intercept = float(clf.intercept_[0] - np.sum(clf.coef_[0] * mean / std))

    # Baseline: predict chase win if required run rate at that state <= 8.5
    def baseline_proba(feats):
        return 1.0 if (feats[0] / (feats[1] / 6.0)) <= 8.5 else 0.0

    from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
    model = ChasePredictor(coefs, intercept)
    test_probs = np.array([model.predict_proba(list(f)) for f in X_test])
    base_probs = np.array([baseline_proba(list(f)) for f in X_test])
    # Calibration bins
    bins = []
    for lo in [0.0, 0.2, 0.4, 0.6, 0.8]:
        hi = lo + 0.2 if lo < 0.8 else 1.0001
        mask = (test_probs >= lo) & (test_probs < hi)
        if mask.sum() > 0:
            bins.append({"bin": f"{int(lo*100)}-{int(min(hi,1.0)*100)}%", "samples": int(mask.sum()),
                         "mean_predicted": round(float(test_probs[mask].mean()), 4),
                         "observed_win_rate": round(float(y_test[mask].mean()), 4)})
    metrics = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "features": FEATURES,
        "train_samples": int(len(X_train)), "test_samples": int(len(X_test)),
        "test_matches_from": str(dates_arr[split]) if split < len(dates_arr) else None,
        "test_matches_to": str(dates_arr[-1]),
        "split": "time-based by match date (first 80% train, last 20% test)",
        "model": {
            "accuracy": round(float(accuracy_score(y_test, test_probs >= 0.5)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, test_probs)), 4),
            "brier": round(float(brier_score_loss(y_test, test_probs)), 4),
            "log_loss": round(float(log_loss(y_test, np.clip(test_probs, 1e-6, 1 - 1e-6))), 4),
        },
        "baseline_rule_required_rr_8_5": {
            "accuracy": round(float(accuracy_score(y_test, base_probs >= 0.5)), 4),
            "brier": round(float(brier_score_loss(y_test, base_probs)), 4),
        },
        "calibration_bins": bins,
        "limitations": [
            "Trained on T20 matches (not international-only) present in the imported archives.",
            "Does not know pitch, weather, players, or innings context beyond the score state.",
            "Only applies to the second innings of a T20 match.",
        ],
        "disclosure": "Predictions are statistical estimates, not facts. Use them only as one input among many.",
    }
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with MODEL_PATH.open("wb") as fh:
        # Store plain parameters (not the class instance) so the model loads from any entry point.
        pickle.dump({"coefs": model.coefs, "intercept": model.intercept, "calibrator": model.calibrator}, fh)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def predict_chase(target: int, score: int, overs_completed: float, wickets_lost: int,
                  overs_limit: int = 20, balls_per_over: int = 6) -> dict[str, Any]:
    model, metrics = load_model()
    if model is None:
        from app.core.errors import ServiceUnavailableError
        raise ServiceUnavailableError(
            "Prediction model is not trained yet. Run: python -m app.intelligence.predictor train",
            {"trains_on": "stored T20 matches"},
        )
    from app.core.errors import BadRequestError
    if target <= 0 or score < 0 or wickets_lost < 0 or wickets_lost > 10:
        raise BadRequestError("invalid match state")
    whole = int(overs_completed)
    frac = round((overs_completed - whole) * 10)
    balls_bowled = whole * balls_per_over + frac
    quota = overs_limit * balls_per_over
    if balls_bowled < 0 or balls_bowled >= quota:
        raise BadRequestError("overs_completed must be within the innings")
    if score >= target:
        return {"probability": 1.0, "chasing_team_win_probability": 1.0, "note": "Target already reached.", "model_version": MODEL_VERSION, "disclosure": metrics.get("disclosure")}
    if wickets_lost >= 10:
        return {"probability": 0.0, "chasing_team_win_probability": 0.0, "note": "All out.", "model_version": MODEL_VERSION, "disclosure": metrics.get("disclosure")}
    runs_needed = target - score
    balls_remaining = quota - balls_bowled
    feats = ChasePredictor.features(runs_needed, balls_remaining, wickets_lost, score, balls_bowled)
    p = model.predict_proba(feats)
    confidence = "moderate" if 0.25 <= p <= 0.75 and balls_bowled > 18 else ("high" if (p > 0.85 or p < 0.15) and balls_bowled > 60 else "low")
    return {
        "chasing_team_win_probability": round(p, 4),
        "probability_percent": round(p * 100, 1),
        "confidence": confidence,
        "state": {"target": target, "score": score, "overs_completed": overs_completed, "wickets_lost": wickets_lost,
                  "runs_needed": runs_needed, "balls_remaining": balls_remaining,
                  "required_run_rate": round(runs_needed / (balls_remaining / balls_per_over), 2)},
        "model_version": MODEL_VERSION,
        "model_metrics": {k: metrics.get(k) for k in ("trained_at", "test_samples", "model", "baseline_rule_required_rr_8_5")},
        "disclosure": metrics.get("disclosure", "Predictions are estimates, not facts."),
        "limitations": metrics.get("limitations", []),
    }


if __name__ == "__main__":  # pragma: no cover
    if len(sys.argv) > 1 and sys.argv[1] == "train":
        from app.core.db import SessionLocal
        with SessionLocal() as db:
            m = train(db)
        print(json.dumps(m, indent=2))
    else:
        print("usage: python -m app.intelligence.predictor train")
