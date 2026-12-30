"""Live-data provider abstraction.

Two providers are registered:

* ``DisabledLiveProvider`` when ``LIVE_PROVIDER`` is not set (default).
* ``CricketDataLiveProvider`` when ``LIVE_PROVIDER=cricketdata`` and
  ``CRICKETDATA_API_KEY`` is set in the server environment (.env).
* ``SportmonksLiveProvider`` when ``LIVE_PROVIDER=sportmonks`` and
  ``SPORTMONKS_API_KEY`` is set in the server environment (.env).

Keys stay on the server and are never sent to the app. Live scores are shown
as received and are kept apart from KRIKORA's stored historical records.
Responses are cached to protect the API quota.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import zlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Protocol

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# The upstream APIs take the key in the query string. Silence httpx request
# logging so the upstream URL (and the key) is never written to server logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

LIVE_DISABLED_MESSAGE = (
    "Live professional scoring is not available. No live data provider is configured on this server. "
    "Historical results, scorecards and community scoring remain available."
)
MISSING_KEY_MESSAGE = (
    "Live provider is set to SportMonks but SPORTMONKS_API_KEY is empty. "
    "Add the key to the server .env file and restart the API."
)

SPORTMONKS_BASE_URL = "https://cricket.sportmonks.com/api/v2.0"
CRICKETDATA_BASE_URL = "https://api.cricapi.com/v1"
LIVE_CACHE_TTL_SECONDS = 15.0
# CricketData free plan allows 100 hits per day. One cached call returns live,
# upcoming and recent matches, so the cache is held longer.
CRICKETDATA_CACHE_TTL_SECONDS = 60.0
CRICKETDATA_FIXTURE_LIMIT = 100
CRICKETDATA_RECENT_LIMIT = 100
# A live scorecard changes during the match; a finished one never changes.
CRICKETDATA_SCORECARD_LIVE_TTL_SECONDS = 600.0
CRICKETDATA_SCORECARD_DONE_TTL_SECONDS = 86400.0

# Priority order used by every live, upcoming and recent list: international
# matches first, then franchise leagues, then domestic cricket. The category is
# guessed from the series name because CricketData does not send one.
_INTL_HINTS = (
    "tour of", "t20i", "icc", "world cup", "champions trophy", "asia cup",
    "qualifier", "tri-series", "tri series", "quadrangular", "bilateral",
    "commonwealth", "olympic", "test championship",
)
_LEAGUE_HINTS = (
    "league", "big bash", "bbl", "ipl", "indian premier", "premier league",
    "psl", "cpl", "lpl", "bpl", "sa20", "ilt20", "mlc", "major league",
    "the hundred", "vitality blast", "t10", "wbb",
)
_DOMESTIC_HINTS = (
    "ranji", "duleep", "syed mushtaq", "vijay hazare", "csa ", "county",
    "sheffield", "marsh cup", "ford trophy", "plunket", "state championship",
    "one-day cup", "t20 blast", "super smash", "national cricket",
)


def _series_category(series: Any) -> str:
    text = str(series or "").lower()
    if any(hint in text for hint in _INTL_HINTS):
        return "international"
    if any(hint in text for hint in _LEAGUE_HINTS):
        return "league"
    if any(hint in text for hint in _DOMESTIC_HINTS):
        return "domestic"
    return "other"


def _category_priority(category: str) -> int:
    return {"international": 10, "league": 20, "domestic": 30}.get(category, 40)

_CACHE: dict[str, tuple[float, Any]] = {}
# Last good list per endpoint. It is kept after the short cache expires so a
# failed call (for example, the daily quota is used up) can show old data.
# It is also saved to a JSON file so it survives an API restart.
_LAST_GOOD: dict[str, dict[str, Any]] = {}
_LAST_GOOD_LOCK = threading.Lock()
_LAST_GOOD_LOADED = False
# Scorecards are much larger than the lists. Keep only the newest ones so the
# save file cannot grow without limit.
_MAX_SAVED_DETAILS = 50

DECISION_EVIDENCE = [
    {
        "candidate": "Cricsheet",
        "free": True, "live": False, "redistribution": "yes (ODC-By 1.0)",
        "verdict": "REJECTED_FOR_LIVE", "reason": "Cricsheet publishes completed matches after the match, not live scores.",
    },
    {
        "candidate": "OpenCricket API",
        "free": True, "live": False, "redistribution": "no on free tier",
        "verdict": "REJECTED_FOR_LIVE",
        "reason": "Free Starter plan (1,000 requests/month, 10/minute, last 12 months) has no live scores or ball-by-ball. Live scores need the paid Developer plan ($14/month) and are sourced from ESPN's public scoreboard; a free key is not permission to redistribute live data to unlimited users.",
    },
    {
        "candidate": "ESPNcricinfo public scoreboard",
        "free": False, "live": True, "redistribution": "no",
        "verdict": "REJECTED", "reason": "No open licence; terms prohibit scraping and redistribution.",
    },
    {
        "candidate": "SportMonks Cricket API",
        "free": False, "live": True, "redistribution": "per SportMonks plan",
        "verdict": "SUPPORTED_WHEN_KEY_SET",
        "reason": "Used only when LIVE_PROVIDER=sportmonks and SPORTMONKS_API_KEY is set on the server. The key belongs to the deployment owner; live data is shown as received from SportMonks.",
    },
    {
        "candidate": "CricketData API (cricapi.com)",
        "free": True, "live": True, "redistribution": "per CricketData plan",
        "verdict": "SUPPORTED_WHEN_KEY_SET",
        "reason": "Used only when LIVE_PROVIDER=cricketdata and CRICKETDATA_API_KEY is set on the server. Free plan is 100 hits per day, so the server caches the response for 60 seconds. Live data is shown as received from CricketData.",
    },
]


def _cached(key: str, fetch: Callable[[], Any], ttl: float | None = None) -> Any:
    now = time.monotonic()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < (ttl if ttl is not None else LIVE_CACHE_TTL_SECONDS):
        return hit[1]
    value = fetch()
    _CACHE[key] = (now, value)
    return value


def _last_good_path() -> Path:
    return get_settings().data_dir / "live_last_good.json"


def _load_last_good() -> None:
    global _LAST_GOOD_LOADED
    if _LAST_GOOD_LOADED:
        return
    _LAST_GOOD_LOADED = True
    try:
        raw = _last_good_path().read_text(encoding="utf-8")
        data = json.loads(raw)
    except FileNotFoundError:
        return
    except Exception:
        logger.warning("Could not read the saved live data. The fallback starts empty.")
        return
    if not isinstance(data, dict):
        return
    for key, entry in data.items():
        if (
            isinstance(entry, dict)
            and entry.get("provider")
            and entry.get("fetched_at")
            and isinstance(entry.get("items"), list)
        ):
            _LAST_GOOD.setdefault(key, entry)


def _save_last_good() -> None:
    path = _last_good_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(_LAST_GOOD, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        logger.warning("Could not save the live data to disk. The fallback stays in memory only.")


def _prune_saved_details() -> None:
    keys = [k for k in _LAST_GOOD if k.startswith("detail:")]
    if len(keys) <= _MAX_SAVED_DETAILS:
        return
    keys.sort(key=lambda k: str(_LAST_GOOD[k].get("fetched_at") or ""))
    for key in keys[:-_MAX_SAVED_DETAILS]:
        _LAST_GOOD.pop(key, None)


def _remember_good(key: str, provider_slug: str, items: list[dict[str, Any]]) -> None:
    with _LAST_GOOD_LOCK:
        # Load the saved file first so a save after a restart keeps the other
        # entries that are on disk but not yet in memory.
        _load_last_good()
        _LAST_GOOD[key] = {
            "provider": provider_slug,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "items": list(items),
        }
        _prune_saved_details()
        _save_last_good()


def _last_good(key: str, provider_slug: str) -> dict[str, Any] | None:
    with _LAST_GOOD_LOCK:
        _load_last_good()
        entry = _LAST_GOOD.get(key)
    if entry and entry.get("provider") == provider_slug:
        return entry
    return None


def _stale_note(fetched_at: str, base_note: str) -> str:
    return "Data is from the last successful call at %s. %s" % (fetched_at, base_note)


class LiveMatchProvider(Protocol):
    slug: str
    display_name: str

    def status(self) -> dict[str, Any]: ...
    def live_matches(self) -> list[dict[str, Any]]: ...
    def fixtures(self, days: int = 7) -> list[dict[str, Any]]: ...
    def recent_matches(self, days: int = 7) -> list[dict[str, Any]]: ...
    def match_detail(self, source_id: str) -> dict[str, Any] | None: ...


@dataclass
class DisabledLiveProvider:
    slug: str = "disabled"
    display_name: str = "Live data disabled"
    reason: str = "not_configured"
    message: str = LIVE_DISABLED_MESSAGE

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.slug, "provider_name": self.display_name, "enabled": False,
            "reason": self.reason, "message": self.message,
        }

    def live_matches(self) -> list[dict[str, Any]]:
        return []

    def fixtures(self, days: int = 7) -> list[dict[str, Any]]:
        return []

    def recent_matches(self, days: int = 7) -> list[dict[str, Any]]:
        return []

    def match_detail(self, source_id: str) -> dict[str, Any] | None:
        return None


# SportMonks status values that mean the match is not in progress.
# "NS" = not started. Everything else (1st Innings, 2nd Innings, Innings Break,
# Stumps, Rain, Int., etc.) counts as a match in progress.
_NOT_LIVE_STATUSES = {
    "ns", "finished", "aban.", "aban", "abandoned", "canc.", "canc", "cancelled",
    "postp.", "postp", "postponed", "delayed", "no result", "nr", "", "none",
}


def _scoreboard_inning(sb: dict[str, Any], fallback: int) -> int:
    raw = sb.get("scoreboard") or sb.get("inning")
    if isinstance(raw, int) and raw > 0:
        return raw
    if isinstance(raw, str):
        digits = "".join(ch for ch in raw if ch.isdigit())
        if digits:
            return int(digits)
    return fallback


def _map_fixture(f: dict[str, Any]) -> dict[str, Any]:
    local = f.get("localteam") or {}
    visitor = f.get("visitorteam") or {}
    league = f.get("league") or {}
    venue = f.get("venue") or {}
    team_names = {local.get("id"): local.get("name"), visitor.get("id"): visitor.get("name")}
    status = (f.get("status") or "").strip()
    # SportMonks "live" on a fixture means the match is being tracked, not that
    # it is in progress. Use the score status for the live flag.
    is_live = status.lower() not in _NOT_LIVE_STATUSES
    scores: list[dict[str, Any]] = []
    for i, sb in enumerate(f.get("scoreboards") or []):
        if not isinstance(sb, dict):
            continue
        if sb.get("type") not in (None, "total"):
            continue
        runs = sb.get("total")
        if runs is None:
            runs = sb.get("score", sb.get("runs"))
        scores.append({
            "team_id": sb.get("team_id"),
            "team": team_names.get(sb.get("team_id")),
            "inning": _scoreboard_inning(sb, i + 1),
            "runs": runs,
            "wickets": sb.get("wickets"),
            "overs": sb.get("overs"),
        })
    scores.sort(key=lambda s: (s.get("inning") or 0))
    category = _series_category(league.get("name"))
    return {
        "category": category,
        "priority": _category_priority(category),
        "id": f.get("id"),
        "status": status,
        "is_live": is_live,
        "note": (f.get("note") or "").strip() or None,
        "live": is_live,
        "starting_at": f.get("starting_at"),
        "format": f.get("type"),
        "round": f.get("round"),
        "league": {"id": league.get("id"), "name": league.get("name")} if league else None,
        "venue": {"id": venue.get("id"), "name": venue.get("name"), "city": venue.get("city"),
                  "country": venue.get("country_name") or venue.get("country")} if venue else None,
        "home_team": {"id": f.get("localteam_id"), "name": local.get("name") or "Home team"},
        "away_team": {"id": f.get("visitorteam_id"), "name": visitor.get("name") or "Away team"},
        "scores": scores,
    }


@dataclass
class SportmonksLiveProvider:
    api_key: str
    slug: str = "sportmonks"
    display_name: str = "SportMonks Cricket API v2.0"

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query: dict[str, Any] = {"api_token": self.api_key}
        query.update(params or {})
        with httpx.Client(base_url=SPORTMONKS_BASE_URL, timeout=15.0) as client:
            res = client.get(path, params=query)
            res.raise_for_status()
            return res.json()

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.slug, "provider_name": self.display_name, "enabled": True,
            "reason": "configured",
            "message": "Live scores come from the SportMonks Cricket API (your own key, set on this server). "
                       "SportMonks data is shown as received and is separate from KRIKORA's stored historical records.",
        }

    def live_matches(self) -> list[dict[str, Any]]:
        body = _cached("live", lambda: self._get(
            "/livescores",
            {"include": "localteam,visitorteam,league,venue,scoreboards"},
        ))
        return [_map_fixture(f) for f in (body.get("data") or []) if isinstance(f, dict)]

    def fixtures(self, days: int = 7) -> list[dict[str, Any]]:
        def fetch() -> dict[str, Any]:
            today = datetime.now(timezone.utc).date()
            end = today + timedelta(days=max(1, days))
            return self._get(
                "/fixtures",
                {
                    "include": "localteam,visitorteam,league,venue",
                    "filter[starts_between]": f"{today.isoformat()},{end.isoformat()}",
                    "sort": "starting_at",
                },
            )
        body = _cached(f"fixtures_{days}", fetch)
        return [_map_fixture(f) for f in (body.get("data") or []) if isinstance(f, dict)]

    def recent_matches(self, days: int = 7) -> list[dict[str, Any]]:
        today = datetime.now(timezone.utc).date()
        start = today - timedelta(days=max(1, days))

        def fetch() -> dict[str, Any]:
            return self._get(
                "/fixtures",
                {
                    "include": "localteam,visitorteam,league,venue,scoreboards",
                    "filter[starts_between]": f"{start.isoformat()},{today.isoformat()}",
                    "sort": "-starting_at",
                },
            )

        body = _cached(f"recent_{days}", fetch)
        rows = [_map_fixture(f) for f in (body.get("data") or []) if isinstance(f, dict)]
        rows = [r for r in rows if str(r.get("status") or "").strip().lower() == "finished"]
        rows.sort(key=lambda r: str(r.get("starting_at") or ""), reverse=True)
        rows.sort(key=lambda r: r.get("priority") or 99)
        return rows[:CRICKETDATA_RECENT_LIMIT]

    def match_detail(self, source_id: str) -> dict[str, Any] | None:
        # SportMonks needs a separate fixtures-by-id call; the app uses
        # CricketData for live detail. Return None so the caller reports it.
        return None


# ---------------------------------------------------------------------------
# CricketData (cricapi.com) provider
# ---------------------------------------------------------------------------
_CD_TEAM_SHORT = re.compile(r"\s*\[[^\]]*\]\s*$")
_CD_SCORE_PART = re.compile(r"(\d+)(?:\s*/\s*(\d+))?\s*(?:\(\s*([\d.]+)\s*\))?")


def _cd_team_name(raw: Any) -> str:
    name = _CD_TEAM_SHORT.sub("", str(raw or "").strip()).strip()
    return name or "Team"


def _cd_time(raw: Any) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _cd_is_live(m: dict[str, Any]) -> bool:
    if str(m.get("ms") or "").strip().lower() != "live":
        return False
    # CricketData marks some old matches as "live" even when they never
    # started. Those have status "Match starts at ...".
    status = str(m.get("status") or "").strip().lower()
    return not status.startswith("match starts at")


def _cd_numeric_id(raw: Any, start: datetime | None) -> int:
    # The Android model uses an Int id. CricketData ids are UUID strings, so
    # make a stable positive Int from the UUID. The real id is not needed.
    base = str(raw or "") or (start.isoformat() if start else "")
    return zlib.crc32(base.encode("utf-8")) % 2_000_000_000 + 1


def _cd_score_rows(text: Any, team_name: str, first_inning: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for match in _CD_SCORE_PART.finditer(str(text or "")):
        rows.append({
            "team_id": None,
            "team": team_name,
            "inning": first_inning + len(rows),
            "runs": int(match.group(1)),
            "wickets": int(match.group(2)) if match.group(2) is not None else None,
            "overs": float(match.group(3)) if match.group(3) is not None else None,
        })
    return rows


def _map_cricketdata(m: dict[str, Any], is_live: bool) -> dict[str, Any]:
    home = _cd_team_name(m.get("t1"))
    away = _cd_team_name(m.get("t2"))
    scores = _cd_score_rows(m.get("t1s"), home, 1)
    scores += _cd_score_rows(m.get("t2s"), away, len(scores) + 1)
    status = str(m.get("status") or "").strip()
    start = _cd_time(m.get("dateTimeGMT"))
    series = str(m.get("series") or "").strip()
    fmt = str(m.get("matchType") or "").strip() or None
    category = _series_category(series)
    return {
        "category": category,
        "priority": _category_priority(category),
        "id": _cd_numeric_id(m.get("id"), start),
        "source_id": str(m.get("id") or "").strip() or None,
        "status": status,
        "is_live": is_live,
        "note": status if is_live else None,
        "live": is_live,
        "starting_at": start.strftime("%Y-%m-%dT%H:%M:%SZ") if start else None,
        "format": fmt,
        "round": None,
        "league": {"id": None, "name": series} if series else None,
        "venue": None,
        "home_team": {"id": None, "name": home},
        "away_team": {"id": None, "name": away},
        "scores": scores,
    }


@dataclass
class CricketDataLiveProvider:
    api_key: str
    slug: str = "cricketdata"
    display_name: str = "CricketData API (cricapi.com)"

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query: dict[str, Any] = {"apikey": self.api_key}
        query.update(params or {})
        with httpx.Client(base_url=CRICKETDATA_BASE_URL, timeout=15.0) as client:
            res = client.get(path, params=query)
            res.raise_for_status()
            body = res.json()
        if not isinstance(body, dict):
            raise ValueError("CricketData sent an unexpected answer.")
        if str(body.get("status", "")).strip().lower() != "success":
            reason = str(body.get("reason") or body.get("message") or "CricketData refused the request.").strip()
            raise ValueError(reason[:200].replace(self.api_key, ""))
        return body

    def _items(self) -> list[dict[str, Any]]:
        body = _cached("cricketdata:cricScore", lambda: self._get("/cricScore"), CRICKETDATA_CACHE_TTL_SECONDS)
        return [m for m in (body.get("data") or []) if isinstance(m, dict)]

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.slug, "provider_name": self.display_name, "enabled": True,
            "reason": "configured",
            "message": "Live scores come from the CricketData API (your own key, set on this server). "
                       "CricketData data is shown as received and is separate from KRIKORA's stored historical records.",
        }

    def live_matches(self) -> list[dict[str, Any]]:
        return [_map_cricketdata(m, True) for m in self._items() if _cd_is_live(m)]

    def fixtures(self, days: int = 7) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        end = now + timedelta(days=max(1, days))
        rows: list[tuple[datetime, dict[str, Any]]] = []
        seen: set[str] = set()
        for m in self._items():
            ms = str(m.get("ms") or "").strip().lower()
            if ms not in ("fixture", "live"):
                continue
            if ms == "live" and _cd_is_live(m):
                continue  # already in Live now
            start = _cd_time(m.get("dateTimeGMT"))
            if start is None or start < now - timedelta(minutes=30) or start > end:
                continue
            key = str(m.get("id") or "")
            if key and key in seen:
                continue
            seen.add(key)
            rows.append((start, _map_cricketdata(m, False)))
        # Same priority order as live and recent: international first, then
        # leagues, then domestic. Time breaks ties.
        rows.sort(key=lambda pair: (pair[1].get("priority") or 99, pair[0]))
        return [row for _, row in rows[:CRICKETDATA_FIXTURE_LIMIT]]

    def recent_matches(self, days: int = 7) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        start = now - timedelta(days=max(1, days))
        rows: list[tuple[datetime, dict[str, Any]]] = []
        seen: set[str] = set()
        for m in self._items():
            if str(m.get("ms") or "").strip().lower() != "result":
                continue
            when = _cd_time(m.get("dateTimeGMT"))
            if when is None or when < start or when > now + timedelta(hours=6):
                continue
            key = str(m.get("id") or "")
            if key and key in seen:
                continue
            seen.add(key)
            rows.append((when, _map_cricketdata(m, False)))
        rows.sort(key=lambda pair: (pair[1].get("priority") or 99, -pair[0].timestamp()))
        return [row for _, row in rows[:CRICKETDATA_RECENT_LIMIT]]

    def match_detail(self, source_id: str) -> dict[str, Any] | None:
        key = f"cricketdata:scorecard:{source_id}"
        hit = _CACHE.get(key)
        if hit is not None:
            ttl = CRICKETDATA_SCORECARD_DONE_TTL_SECONDS if hit[1].get("match_ended") else CRICKETDATA_SCORECARD_LIVE_TTL_SECONDS
            if time.monotonic() - hit[0] < ttl:
                return hit[1]
        body = self._get("/match_scorecard", {"id": source_id})
        data = body.get("data")
        if not isinstance(data, dict) or not data:
            return None
        detail = _map_cd_scorecard(data, source_id)
        ttl = CRICKETDATA_SCORECARD_DONE_TTL_SECONDS if detail.get("match_ended") else CRICKETDATA_SCORECARD_LIVE_TTL_SECONDS
        return _cached(key, lambda: detail, ttl)


def _cd_overs_to_balls(raw: Any) -> int:
    if isinstance(raw, str) and "." in raw.strip():
        whole_s, _, part_s = raw.strip().partition(".")
        try:
            return int(whole_s) * 6 + int(part_s[:1] or 0)
        except ValueError:
            return 0
    try:
        overs = float(raw or 0)
    except (TypeError, ValueError):
        return 0
    whole = int(overs)
    part = int(round((overs - whole) * 10))
    return whole * 6 + part


def _cd_name(value: Any) -> str:
    """CricketData sends a player as {"name": ...} or, sometimes, as plain text."""
    if isinstance(value, dict):
        return str(value.get("name") or "Unknown")
    return str(value or "Unknown")


def _cd_team_candidates(teams: list[str], raw: Any) -> list[str]:
    """Match a provider team label to the names in the teams list.

    CricketData sends the same team in different case in different places
    ("UP Kings" in teams, "up kings" in an innings label). A combined label
    such as "UP Kings,Rajasthani Yodhas Inning 1" lists both teams.
    """
    text = str(raw or "").strip()
    if not text:
        return []
    by_low = {t.lower(): t for t in teams}
    found: list[str] = []
    for part in [text] + text.split(","):
        key = part.strip().lower()
        if key in by_low and by_low[key] not in found:
            found.append(by_low[key])
    return found


def _map_cd_scorecard(d: dict[str, Any], source_id: str) -> dict[str, Any]:
    """Map a CricketData scorecard to the stored-match detail payload shape."""
    teams = [_cd_team_name(t) for t in (d.get("teams") or []) if str(t or "").strip()]
    score_by_inning: dict[str, dict[str, Any]] = {}
    for s in d.get("score") or []:
        if isinstance(s, dict) and s.get("inning"):
            score_by_inning[str(s.get("inning"))] = s
    innings: list[dict[str, Any]] = []
    used_teams: set[str] = set()
    matched_labels: set[str] = set()
    for index, inn in enumerate(d.get("scorecard") or []):
        if not isinstance(inn, dict):
            continue
        label = str(inn.get("inning") or f"Innings {index + 1}").strip()
        team_raw = re.sub(r"\s+Inning\s+\d+$", "", label, flags=re.I).strip()
        candidates = _cd_team_candidates(teams, team_raw)
        batting_team = candidates[0] if candidates else (team_raw or None)
        if batting_team:
            used_teams.add(batting_team)
        bowling_team = next((t for t in teams if t != batting_team), None)
        for key in score_by_inning:
            if key.strip().lower() == label.lower():
                matched_labels.add(key.strip().lower())
        batting = []
        did_not_bat: list[str] = []
        for row in inn.get("batting") or []:
            if not isinstance(row, dict):
                continue
            text = str(row.get("dismissal-text") or "").strip()
            low = text.lower()
            # CricketData sends "batting" for a batter at the crease and
            # "not out" for an unbeaten batter who is not at the crease.
            not_batted = low in ("did not bat", "dnb")
            # The kind is the short dismissal ("bowled"), the text is the long one ("b X").
            kind = text or str(row.get("dismissal") or "").strip()
            not_out = low in ("not out", "batting", "retired hurt", "retired not out") or not kind
            name = _cd_name(row.get("batsman") or row.get("name") or row.get("player"))
            if not_batted:
                did_not_bat.append(name)
            runs = int(row.get("r") or 0)
            balls = int(row.get("b") or 0)
            sr = row.get("sr")
            bowler_raw = row.get("bowler")
            bowler = _cd_name(bowler_raw) if bowler_raw else None
            catcher_raw = row.get("catcher")
            fielders = [_cd_name(catcher_raw)] if catcher_raw else []
            batting.append({
                "player": name, "position": len(batting) + 1,
                "runs": runs, "balls": balls,
                "fours": int(row.get("4s") or 0), "sixes": int(row.get("6s") or 0), "dots": 0,
                "not_out": not_out and not not_batted,
                "dismissal_kind": None if (not_out or not_batted) else kind,
                "bowler": None if not_batted else bowler, "fielders": fielders,
                "batted": not not_batted,
                "strike_rate": float(sr) if sr is not None else (round(runs * 100.0 / balls, 2) if balls else None),
            })
        bowling = []
        for row in inn.get("bowling") or []:
            if not isinstance(row, dict):
                continue
            overs = row.get("o")
            balls = _cd_overs_to_balls(overs)
            runs = int(row.get("r") or 0)
            eco = row.get("eco")
            bowling.append({
                "player": _cd_name(row.get("bowler") or row.get("name") or row.get("player")),
                "overs": str(overs if overs is not None else "0"),
                "balls": balls,
                "runs_conceded": runs, "wickets": int(row.get("w") or 0),
                "maidens": int(row.get("m") or 0), "dots": 0,
                "wides": int(row.get("wd") or 0), "noballs": int(row.get("nb") or 0),
                "fours_conceded": 0, "sixes_conceded": 0,
                "economy": float(eco) if eco is not None else (round(runs * 6.0 / balls, 2) if balls else None),
            })
        extras_raw = inn.get("extras") if isinstance(inn.get("extras"), dict) else {}
        extras_total = int(extras_raw.get("r") or extras_raw.get("total") or 0)
        extras = {
            "wides": int(extras_raw.get("w") or extras_raw.get("wd") or extras_raw.get("wides") or 0),
            "noballs": int(extras_raw.get("nb") or extras_raw.get("noballs") or 0),
            "byes": int(extras_raw.get("b") or extras_raw.get("byes") or 0),
            "legbyes": int(extras_raw.get("lb") or extras_raw.get("legbyes") or 0),
            "penalty": int(extras_raw.get("p") or extras_raw.get("penalty") or 0),
            "total": extras_total,
        }
        extras["other"] = max(0, extras_total - extras["wides"] - extras["noballs"] - extras["byes"] - extras["legbyes"] - extras["penalty"])
        total = score_by_inning.get(label) or {}
        if not total:
            # Score labels can differ in case or spacing from the scorecard label.
            total = next((v for k, v in score_by_inning.items()
                          if k.strip().lower() == label.lower()), {})
            if total:
                matched_labels.add(label.lower())
        totals_raw = inn.get("totals") if isinstance(inn.get("totals"), dict) else {}
        # The scorecard totals block uses upper-case keys (R, O, W, RR) and is
        # recalculated from the card. Use it first, then the score list.
        total_runs = totals_raw.get("R", totals_raw.get("r"))
        if total_runs is None:
            total_runs = total.get("r")
        if total_runs is None:
            total_runs = sum(int(b["runs"] or 0) for b in batting) + extras_total
        total_wickets = totals_raw.get("W", totals_raw.get("w"))
        if total_wickets is None:
            total_wickets = total.get("w")
        if total_wickets is None:
            total_wickets = sum(1 for b in batting if b["batted"] and not b["not_out"])
        overs_raw = totals_raw.get("O", totals_raw.get("o"))
        if overs_raw is None:
            overs_raw = total.get("o")
        legal_balls = _cd_overs_to_balls(overs_raw)
        if overs_raw is None:
            legal_balls = sum(int(b["balls"] or 0) for b in batting)
            overs_raw = f"{legal_balls // 6}.{legal_balls % 6}"
        total_runs = int(total_runs or 0)
        rr_raw = totals_raw.get("RR", totals_raw.get("rr"))
        run_rate = float(rr_raw) if rr_raw is not None else (round(total_runs * 6.0 / legal_balls, 2) if legal_balls else None)
        innings.append({
            "innings_number": index + 1,
            "batting_team": {"id": None, "name": batting_team},
            "bowling_team": {"id": None, "name": bowling_team},
            "is_super_over": "super over" in label.lower(),
            "declared": False, "forfeited": False, "target": None,
            "total_runs": total_runs, "total_wickets": int(total_wickets or 0),
            "legal_balls": legal_balls, "overs": str(overs_raw),
            "run_rate": run_rate,
            "extras": extras, "batting": batting, "bowling": bowling,
            "did_not_bat": did_not_bat,
            "fall_of_wickets": [], "partnerships": [], "has_ball_by_ball": False,
        })
    # The score list can hold an innings that the scorecard does not include
    # yet (for example the chase). Add it as a summary row. Its label can be
    # combined, like "UP Kings,Rajasthani Yodhas Inning 1", so pick the team
    # that is not already used as a batting team.
    for s in d.get("score") or []:
        if not isinstance(s, dict):
            continue
        label = str(s.get("inning") or "").strip()
        if not label or label.lower() in matched_labels:
            continue
        if s.get("r") is None and s.get("w") is None and s.get("o") is None:
            continue
        team_raw = re.sub(r"\s+Inning\s+\d+$", "", label, flags=re.I).strip()
        candidates = _cd_team_candidates(teams, team_raw)
        batting_team = next((t for t in candidates if t not in used_teams), candidates[0] if candidates else (team_raw or None))
        if batting_team:
            used_teams.add(batting_team)
        bowling_team = next((t for t in teams if t != batting_team), None)
        runs = int(s.get("r") or 0)
        wickets = int(s.get("w") or 0)
        overs_raw = s.get("o")
        legal_balls = _cd_overs_to_balls(overs_raw)
        if overs_raw is None:
            overs_raw = f"{legal_balls // 6}.{legal_balls % 6}"
        innings.append({
            "innings_number": len(innings) + 1,
            "batting_team": {"id": None, "name": batting_team},
            "bowling_team": {"id": None, "name": bowling_team},
            "is_super_over": "super over" in label.lower(),
            "declared": False, "forfeited": False, "target": None,
            "total_runs": runs, "total_wickets": wickets,
            "legal_balls": legal_balls, "overs": str(overs_raw),
            "run_rate": round(runs * 6.0 / legal_balls, 2) if legal_balls else None,
            "extras": {"wides": 0, "noballs": 0, "byes": 0, "legbyes": 0, "penalty": 0, "total": 0, "other": 0},
            "batting": [], "bowling": [],
            "did_not_bat": [], "fall_of_wickets": [], "partnerships": [],
            "has_ball_by_ball": False,
        })
    start = _cd_time(d.get("dateTimeGMT"))
    status = str(d.get("status") or "").strip()
    started = bool(d.get("matchStarted"))
    ended = bool(d.get("matchEnded"))
    toss_winner = str(d.get("tossWinner") or "").strip()
    toss_choice = str(d.get("tossChoice") or "").strip()
    toss = None
    if toss_winner or toss_choice:
        # CricketData sends the toss winner in lower case.
        named = next((t for t in teams if t.lower() == toss_winner.lower()), toss_winner.title())
        toss = {"winner_team_id": None, "winner": named or None, "decision": toss_choice or None, "uncontested": False}
    winner_raw = str(d.get("matchWinner") or "").strip()
    winner = next((t for t in teams if t.lower() == winner_raw.lower()), winner_raw) or None
    outcome = {"result": None, "winner_team_id": None, "winner": winner,
               "by_runs": None, "by_wickets": None, "by_innings": None, "method": None,
               "text": status or None}
    venue = str(d.get("venue") or "").strip()
    venue_name, venue_city = venue, None
    if "," in venue:
        head, _, tail = venue.rpartition(",")
        if head.strip() and tail.strip():
            venue_name, venue_city = head.strip(), tail.strip()
    return {
        "id": _cd_numeric_id(source_id, start),
        "source_id": source_id,
        "source": "cricketdata",
        "is_live": started and not ended,
        "match_started": started,
        "match_ended": ended,
        "status": status,
        "match_date": start.strftime("%Y-%m-%dT%H:%M:%SZ") if start else None,
        "match_type": str(d.get("matchType") or "").strip() or None,
        "gender": None,
        "event_name": str(d.get("name") or "").strip() or None,
        "competition": None,
        "venue": {"id": None, "name": venue_name, "city": venue_city, "country": None} if venue else None,
        "teams": [{"id": None, "name": t} for t in teams],
        "toss": toss,
        "outcome": outcome,
        "player_of_match": [],
        "officials": {},
        "innings": innings,
        "match_statistics": None,
        "data": {
            "has_ball_by_ball": False,
            "data_completeness": "live_scorecard",
            "verification_status": "provider_data",
            "source": {"slug": "cricketdata", "name": "CricketData API (cricapi.com)",
                       "url": None, "license": None, "license_url": None,
                       "attribution": "Live scorecard from CricketData API, shown as received."},
            "source_url": None,
            "source_match_id": source_id,
            "imported_at": None,
            "limitations": "Live scorecard from CricketData, shown as received. It is not part of KRIKORA's stored history. "
                           "Fall of wickets and partnerships are not sent by the provider.",
        },
        "record_type": "live",
    }


def get_live_provider() -> LiveMatchProvider:
    settings = get_settings()
    name = settings.live_provider.strip().lower()
    if name == "cricketdata":
        key = (settings.cricketdata_api_key or "").strip()
        if key:
            return CricketDataLiveProvider(api_key=key)
        return DisabledLiveProvider(
            reason="missing_api_key",
            message="Live provider is set to CricketData but CRICKETDATA_API_KEY is empty. "
                    "Add the key to the server .env file and restart the API.",
        )
    if name == "sportmonks":
        key = (settings.sportmonks_api_key or "").strip()
        if key:
            return SportmonksLiveProvider(api_key=key)
        return DisabledLiveProvider(reason="missing_api_key", message=MISSING_KEY_MESSAGE)
    return DisabledLiveProvider()


def live_status(db: Session) -> dict[str, Any]:
    provider = get_live_provider()
    from app.models import DataSource
    live_sources = [
        {"slug": s.slug, "name": s.name, "status": s.status, "notes": s.notes}
        for s in db.query(DataSource).all()
        if "live_scores" in (s.data_types or [])
    ]
    status = provider.status()
    enabled = bool(status.get("enabled"))
    status.update({
        "live_scoring_enabled": enabled,
        "evaluated_sources": live_sources,
        "decision_evidence": DECISION_EVIDENCE,
        "community_scoring_available": True,
        "data_freshness_note": "Stored matches are historical records. They are never presented as live.",
    })
    return status


def _provider_error(exc: Exception, provider_name: str) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in (401, 403):
            return "%s refused the API key (HTTP %d). Check your plan covers the Cricket API and that the key is active." % (provider_name, code)
        if code == 429:
            return "%s rate limit reached (HTTP 429). Try again in a minute." % provider_name
        if code == 404:
            return "%s answered with HTTP 404. Check the provider base URL." % provider_name
        return "%s answered with an error (HTTP %d)." % (provider_name, code)
    if isinstance(exc, httpx.RequestError):
        return "%s did not answer. Check the internet connection of the server." % provider_name
    if isinstance(exc, ValueError):
        return "%s: %s" % (provider_name, exc)
    return "Live data could not be loaded from %s." % provider_name


def live_matches() -> dict[str, Any]:
    provider = get_live_provider()
    st = provider.status()
    if not st.get("enabled"):
        return {"enabled": False, "provider": st.get("provider"), "message": st.get("message"), "matches": []}
    key = "live"
    note = "Live matches from %s, shown as received. Not part of KRIKORA's stored history." % provider.display_name
    try:
        matches = provider.live_matches()
    except Exception as exc:  # network or API error: report it, do not hide it
        error = _provider_error(exc, provider.display_name)
        old = _last_good(key, provider.slug)
        if old is None:
            return {"enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
                    "error": error, "matches": []}
        return {
            "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
            "error": error, "stale": True, "cached_at": old["fetched_at"],
            "fetched_at": old["fetched_at"], "count": len(old["items"]), "matches": old["items"],
            "note": _stale_note(old["fetched_at"], note),
        }
    matches.sort(key=lambda m: (m.get("priority") or 99, str(m.get("starting_at") or "")))
    _remember_good(key, provider.slug, matches)
    return {
        "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "count": len(matches), "matches": matches,
        "note": note,
    }


def live_fixtures(days: int = 7) -> dict[str, Any]:
    provider = get_live_provider()
    st = provider.status()
    if not st.get("enabled"):
        return {"enabled": False, "provider": st.get("provider"), "message": st.get("message"), "fixtures": []}
    key = "fixtures:%d" % max(1, days)
    note = "Upcoming matches from %s for the next %d day(s), shown as received." % (provider.display_name, days)
    try:
        fixtures = provider.fixtures(days)
    except Exception as exc:
        error = _provider_error(exc, provider.display_name)
        old = _last_good(key, provider.slug)
        if old is None:
            return {"enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
                    "error": error, "fixtures": []}
        return {
            "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
            "error": error, "stale": True, "cached_at": old["fetched_at"],
            "fetched_at": old["fetched_at"], "count": len(old["items"]), "fixtures": old["items"],
            "note": _stale_note(old["fetched_at"], note),
        }
    fixtures.sort(key=lambda m: (m.get("priority") or 99, str(m.get("starting_at") or "")))
    _remember_good(key, provider.slug, fixtures)
    return {
        "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "count": len(fixtures), "fixtures": fixtures,
        "note": note,
    }


def _stale_match_detail(key: str, provider: Any, error: str, note: str) -> dict[str, Any]:
    old = _last_good(key, provider.slug)
    if old is None or not old["items"]:
        return {"enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
                "error": error, "match": None}
    return {
        "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
        "error": error, "stale": True, "cached_at": old["fetched_at"],
        "fetched_at": old["fetched_at"], "match": old["items"][0],
        "note": _stale_note(old["fetched_at"], note),
    }


def live_match_detail(source_id: str) -> dict[str, Any]:
    provider = get_live_provider()
    st = provider.status()
    if not st.get("enabled"):
        return {"enabled": False, "provider": st.get("provider"), "message": st.get("message"), "match": None}
    key = "detail:%s" % source_id
    note = "Live scorecard from %s, shown as received. Not part of KRIKORA's stored history." % provider.display_name
    try:
        detail = provider.match_detail(source_id)
    except Exception as exc:
        error = _provider_error(exc, provider.display_name)
        return _stale_match_detail(key, provider, error, note)
    if detail is None:
        error = "No live scorecard is available for this match from %s." % provider.display_name
        return _stale_match_detail(key, provider, error, note)
    # Keep the last good scorecard per match so a failed call can show it.
    _remember_good(key, provider.slug, [detail])
    return {
        "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "match": detail,
        "note": note,
    }


def live_recent(days: int = 7) -> dict[str, Any]:
    provider = get_live_provider()
    st = provider.status()
    if not st.get("enabled"):
        return {"enabled": False, "provider": st.get("provider"), "message": st.get("message"), "matches": []}
    key = "recent:%d" % max(1, days)
    note = "Recent results from %s for the last %d day(s), shown as received." % (provider.display_name, days)
    try:
        matches = provider.recent_matches(days)
    except Exception as exc:
        error = _provider_error(exc, provider.display_name)
        old = _last_good(key, provider.slug)
        if old is None:
            return {"enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
                    "error": error, "matches": []}
        return {
            "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
            "error": error, "stale": True, "cached_at": old["fetched_at"],
            "fetched_at": old["fetched_at"], "count": len(old["items"]), "matches": old["items"],
            "note": _stale_note(old["fetched_at"], note),
        }
    matches.sort(key=lambda m: str(m.get("starting_at") or ""), reverse=True)
    matches.sort(key=lambda m: m.get("priority") or 99)
    _remember_good(key, provider.slug, matches)
    return {
        "enabled": True, "provider": provider.slug, "provider_name": provider.display_name,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "count": len(matches), "matches": matches,
        "note": note,
    }
