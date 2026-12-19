"""Prediction Arena: free, non-monetary prediction challenges.

Status: BLOCKED_BY_DATA. No licensed fixtures feed is connected, so there are no
predictable matches and no scoring is run. This module explains that status
honestly and exposes the non-monetary rules the feature will follow.

Nothing here accepts money, odds or gambling features. No prediction is
recorded against a match that does not have a verified stored result.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.services.insight_core import coverage_block

PREDICTION_RULES = {
    "entry_cost": "free",
    "monetary_features": False,
    "betting_odds": False,
    "scoring": {
        "match_winner": 3,
        "top_scorer": 3,
        "top_wicket_taker": 3,
        "team_total_range": 2,
        "milestone": 2,
    },
    "editing_rule": "A prediction is locked at the scheduled start time; it cannot be edited after the cutoff.",
    "evaluation_rule": "Only objectively verifiable stored results are used to score a prediction.",
}


def arena_status(db: Session) -> dict[str, Any]:
    return {
        "feature": "prediction_arena",
        "status": "BLOCKED_BY_DATA",
        "available": False,
        "challenges": [],
        "reason": (
            "KRIKORA has no licensed upcoming-fixtures feed, so there is nothing to predict "
            "and no legal cutoff times to enforce. The feature stays off until fixtures and "
            "results can be verified from a legitimate source."
        ),
        "not_implemented": [
            "match_winner", "top_scorer", "top_wicket_taker", "team_total_range", "milestones",
        ],
        "rules": PREDICTION_RULES,
        "safety": (
            "No real-money betting, deposits, withdrawals, gambling integrations, paid prediction "
            "advantages, or odds presented as guaranteed outcomes exist in KRIKORA."
        ),
        "coverage": coverage_block(db),
    }


def leaderboard(db: Session) -> dict[str, Any]:
    return {
        "status": "BLOCKED_BY_DATA",
        "leaderboard": [],
        "note": "No predictions are recorded until the feature is available.",
    }
