"""Small live smoke check against a running KRIKORA API (default http://127.0.0.1:8000)."""
from __future__ import annotations

import json
import os
import sys
import urllib.request

BASE = os.environ.get("KRIKORA_API", "http://127.0.0.1:8000")


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    status, health = call("GET", "/api/v1/health")
    checks.append(("health", status == 200 and health.get("status") == "ok", f"{status} matches={health.get('counts', {}).get('matches')}"))

    status, pred = call("POST", "/api/v1/intelligence/predict/chase", {"target": 181, "score": 95, "overs_completed": 11, "wickets_lost": 3})
    ok = status == 200 and 0.0 <= float(pred.get("chasing_team_win_probability", -1)) <= 1.0 and "disclosure" in pred
    checks.append(("predict/chase", ok, f"{status} p={pred.get('chasing_team_win_probability')} conf={pred.get('confidence')}"))

    status, q = call("POST", "/api/v1/intelligence/query", {"question": "Best death-over bowlers in T20"})
    data = q.get("data") if isinstance(q.get("data"), dict) else {}
    top = (data.get("items") or [{}])[0]
    checks.append(("intelligence/query", status == 200 and q.get("supported") is True and bool(top), f"{status} intent={q.get('intent')} top={top.get('player_name') or top.get('player')}"))

    status, live = call("GET", "/api/v1/live/status")
    enabled = bool(live.get("live_scoring_enabled"))
    checks.append(("live/status", status == 200 and ((enabled and live.get("provider") in ("sportmonks", "cricketdata")) or (not enabled and live.get("enabled") is False)), f"{status} enabled={enabled} provider={live.get('provider')}"))
    if enabled:
        status, lm = call("GET", "/api/v1/live/matches")
        ok_m = status == 200 and lm.get("enabled") is True and not lm.get("error") and isinstance(lm.get("matches"), list)
        checks.append(("live/matches", ok_m, f"{status} count={len(lm.get('matches') or [])} error={lm.get('error')}"))
        status, lf = call("GET", "/api/v1/live/fixtures")
        ok_f = status == 200 and lf.get("enabled") is True and not lf.get("error") and isinstance(lf.get("fixtures"), list)
        checks.append(("live/fixtures", ok_f, f"{status} count={len(lf.get('fixtures') or [])} error={lf.get('error')}"))

    status, fresh = call("GET", "/api/v1/coverage/freshness")
    checks.append(("coverage/freshness", status == 200 and "verified through" in fresh.get("label", "").lower(), fresh.get("label", "")))

    status, m = call("GET", "/api/v1/matches?page_size=1")
    checks.append(("matches list", status == 200 and len(m.get("items", [])) == 1, f"{status} total={m.get('total')}"))
    if m.get("items"):
        mid = m["items"][0]["id"]
        status, md = call("GET", f"/api/v1/matches/{mid}?include_deliveries=true")
        checks.append(("match detail + deliveries", status == 200 and bool(md.get("innings")) and md.get("deliveries") is not None, f"{status} innings={len(md.get('innings', []))} deliveries={len(md.get('deliveries') or [])}"))

    status, comps = call("GET", "/api/v1/competitions?q=Indian%20Premier")
    ipl = (comps.get("items") or [{}])[0]
    if ipl.get("id"):
        status, st = call("GET", f"/api/v1/competitions/{ipl['id']}/seasons/2024/standings")
        checks.append(("IPL 2024 standings", status == 200 and st.get("available") is True and len(st.get("standings", [])) > 0, f"{status} rows={len(st.get('standings', []))}"))

    status, sr = call("GET", "/api/v1/search?q=Kohli&limit=3")
    checks.append(("search", status == 200 and len(sr.get("groups", {}).get("players", [])) > 0, f"{status} players={len(sr.get('groups', {}).get('players', []))}"))

    status, cm = call("GET", "/api/v1/community/matches")
    checks.append(("community list", status == 200, f"{status} total={cm.get('total')}"))

    failed = 0
    for name, ok, detail in checks:
        print(("PASS" if ok else "FAIL"), name, "-", detail)
        failed += 0 if ok else 1
    print("RESULT:", "ALL PASS" if failed == 0 else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
