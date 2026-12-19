"""Rebuild stored partnerships for ball-by-ball matches from the delivery table.

The original engine dropped middle-order partnerships (the second batter name
was empty), so only the opening partnership was stored for most matches.
This script recomputes partnerships directly from deliveries and wickets and
replaces the partnership rows for every match that has ball-by-ball data.
It is idempotent and can be run again safely.
"""
from __future__ import annotations

import sys
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "data-engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Delivery, Innings, Match, Partnership, Wicket  # noqa: E402

CHUNK = 1000
NON_TEAM_WICKET = {"retired hurt", "retired not out"}


def _partnerships_for_innings(rows, wickets_by_ball):
    """rows: (over, ball, batter_id, non_striker_id, total_runs, is_legal) in order."""
    out = []
    total = 0
    legal_balls = 0
    start_runs = 0
    start_balls = 0
    wicket_no = 0
    pair = None
    for over, ball, batter_id, non_striker_id, total_runs, is_legal in rows:
        total += int(total_runs or 0)
        if is_legal:
            legal_balls += 1
        pair = (batter_id, non_striker_id)
        wl = wickets_by_ball.pop((over, ball), None)
        if wl:
            base_pair = pair
            for (kind, player_out_id) in wl:
                if kind in NON_TEAM_WICKET:
                    continue
                wicket_no += 1
                b1, b2 = base_pair
                if isinstance(b1, int) and isinstance(b2, int):
                    out.append((wicket_no, b1, b2, total - start_runs, legal_balls - start_balls, False))
                start_runs = total
                start_balls = legal_balls
                survivors = [x for x in base_pair if x != player_out_id]
                pair = (survivors[0] if survivors else "", "")
    if pair and wicket_no >= 0:
        runs = total - start_runs
        balls = legal_balls - start_balls
        if isinstance(pair[0], int) and isinstance(pair[1], int) and (runs > 0 or balls > 0 or wicket_no == 0):
            out.append((wicket_no + 1, pair[0], pair[1], runs, balls, True))
    return out


def backfill(chunk: int = CHUNK) -> dict[str, int]:
    db = SessionLocal()
    start_ts = time.time()
    stats = {"matches": 0, "partnerships_inserted": 0}
    try:
        match_ids = [r[0] for r in db.execute(
            select(Match.id).where(Match.has_ball_by_ball.is_(True)).order_by(Match.id)
        ).all()]
        total_matches = len(match_ids)
        for start in range(0, total_matches, chunk):
            ids = match_ids[start:start + chunk]
            inns = {r[0]: (r[1], r[2]) for r in db.execute(
                select(Innings.id, Innings.innings_number, Innings.is_super_over).where(Innings.match_id.in_(ids))
            ).all()}
            by_match: dict[int, dict[int, list]] = {}
            rows_iter = db.execute(
                select(Delivery.match_id, Delivery.innings_id, Delivery.over_number, Delivery.ball_in_over,
                       Delivery.batter_id, Delivery.non_striker_id, Delivery.total_runs, Delivery.is_legal)
                .where(Delivery.match_id.in_(ids))
                .order_by(Delivery.innings_id, Delivery.over_number, Delivery.ball_in_over, Delivery.id)
            )
            for mid, iid, over, ball, b1, b2, runs, legal in rows_iter:
                by_match.setdefault(mid, {}).setdefault(iid, []).append((over, ball, b1, b2, runs, legal))
            wickets: dict[int, dict[tuple[int, int], list]] = {}
            for mid, iid, over, ball, kind, pout in db.execute(
                select(Wicket.match_id, Wicket.innings_id, Wicket.over_number, Wicket.ball_in_over,
                       Wicket.kind, Wicket.player_out_id)
                .where(Wicket.match_id.in_(ids)).order_by(Wicket.id)
            ):
                wickets.setdefault(mid, {}).get(iid, None)
                wmap = wickets.setdefault(mid, {}).setdefault(iid, {})
                wmap.setdefault((over, ball), []).append((kind, pout))

            db.execute(delete(Partnership).where(Partnership.match_id.in_(ids)))
            ins = []
            for mid in ids:
                for iid, drows in by_match.get(mid, {}).items():
                    inn_meta = inns.get(iid)
                    if inn_meta is None or inn_meta[1]:
                        continue  # skip super overs
                    wmap = dict(wickets.get(mid, {}).get(iid, {}))
                    for wno, b1, b2, runs, balls, unbroken in _partnerships_for_innings(drows, wmap):
                        ins.append({
                            "match_id": mid, "innings_id": iid, "innings_number": inn_meta[0],
                            "wicket_number": wno, "batter1_id": b1, "batter2_id": b2,
                            "runs": runs, "balls": balls, "start_over": 0.0, "end_over": 0.0,
                            "unbroken": unbroken,
                        })
            for s in range(0, len(ins), 5000):
                db.execute(Partnership.__table__.insert(), ins[s:s + 5000])
            db.commit()
            stats["matches"] += len(ids)
            stats["partnerships_inserted"] += len(ins)
            if (start // chunk) % 2 == 0:
                print(f"processed {stats['matches']}/{total_matches} matches, {stats['partnerships_inserted']} partnerships, "
                      f"{time.time() - start_ts:.1f}s", flush=True)
    finally:
        db.close()
    return stats


if __name__ == "__main__":
    print(backfill())
