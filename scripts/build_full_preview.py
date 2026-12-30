"""Build preview/full.html: the complete KRIKORA app preview.

Sources:
  preview/index.html    - base app screens (Home, Matches, Explore, Statistics,
                          Profile, Match/Player/Team/Competition, Coverage,
                          Community, Intelligence)
  preview/universe.html - the 15 Cricket Universe tools (FEATURES)

Adds to the base app:
  - Home quick cards: "Cricket Universe" and "Live scores" (when live is on)
  - Cricket Universe hub + the 15 tools (scoped styles under .ku)
  - Live Scores screen (live matches + next 7 days fixtures from the API)
  - API host: public HTTPS tunnel (underdone-zealous-self.ngrok-free.dev)

Run from the project root:  python scripts/build_full_preview.py
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PREVIEW = ROOT / "preview"


def between(src: str, start: str, end: str) -> str:
    a = src.index(start)
    b = src.index(end, a)
    return src[a:b]


def replace_once(src: str, old: str, new: str) -> str:
    if old not in src:
        raise SystemExit(f"anchor not found: {old[:70]!r}")
    return src.replace(old, new, 1)


def main() -> None:
    idx = (PREVIEW / "index.html").read_text(encoding="utf-8")
    uni = (PREVIEW / "universe.html").read_text(encoding="utf-8")

    # ---------------------------------------------------------- universe JS
    helpers = between(uni, "const esc = s => String(", "\nconst FEATURES = [")
    features = between(uni, "const FEATURES = [", "\nconst state = {")

    ku_css = """
/* ----- full preview: Cricket Universe tools (scoped under .ku) ----- */
.ku { --surface:#0E1D16; --surface2:#172B21; --line:#2C4437; --text:#F4F7EE; --muted:#9DB3A5; --primary:#3DDC97; --onPrimary:#04241A; --accent:#FFB454; --err:#FF7A72; color: var(--text); }
.ku .ku-card { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 12px; margin: 0 16px 8px; }
.ku .ku-card .ku-tags { margin: 0 0 8px; }
.ku .ku-h1 { font-size: 16px; font-weight: 800; margin-bottom: 4px; }
.ku .ku-section { margin: 16px 20px 7px; font-size: 11px; letter-spacing: .09em; text-transform: uppercase; color: var(--turf); font-weight: 700; }
.ku .ku-tags { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 16px 8px; }
.ku .ku-tag { font-size: 10px; font-weight: 700; letter-spacing: .04em; padding: 3px 9px; border-radius: 50px; background: rgba(61,220,151,.16); color: var(--turf); border: 1px solid rgba(61,220,151,.35); }
.ku .ku-row { display: flex; justify-content: space-between; gap: 10px; padding: 3px 0; font-size: 12px; }
.ku .ku-row span { color: var(--muted); flex: 1 1 45%; }
.ku .ku-row b { font-weight: 600; text-align: right; flex: 1 1 55%; color: var(--ink); }
.ku .ku-note { font-size: 11px; color: var(--muted); margin-top: 5px; line-height: 15px; }
.ku .ku-tap { display: flex; justify-content: space-between; gap: 8px; align-items: center; padding: 7px 2px; border-bottom: 1px solid rgba(44,68,55,.55); }
.ku .ku-tap:last-child { border-bottom: 0; }
.ku .ku-t1 { font-size: 13px; font-weight: 600; color: var(--ink); }
.ku .ku-t2 { font-size: 11px; color: var(--muted); margin-top: 1px; }
.ku .ku-tr { font-size: 12px; font-weight: 700; color: var(--turf); white-space: nowrap; }
.ku .ku-barwrap { margin: 6px 0; }
.ku .ku-barlabel { display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); margin-bottom: 3px; }
.ku .ku-barlabel span:first-child { color: var(--ink); }
.ku .ku-bar { height: 8px; border-radius: 4px; background: var(--elevated); border: 1px solid var(--line); overflow: hidden; }
.ku .ku-bar i { display: block; height: 100%; background: var(--turf); border-radius: 4px; }
.ku .ku-empty { padding: 18px 10px; text-align: center; font-size: 12px; color: var(--muted); }
.ku .ku-chip { display: inline-block; margin: 0 6px 6px 0; padding: 6px 11px; border-radius: 50px; border: 1px solid var(--line); background: var(--surface); font-size: 12px; }
.ku .ku-chip.ku-sel { background: var(--turf); color: var(--on-lime); border-color: var(--turf); font-weight: 700; }
.ku .ku-big { font-size: 30px; font-weight: 800; color: var(--turf); line-height: 1.1; }
"""

    ku_js = """
// =====================================================================
// FULL PREVIEW ADDITIONS: Cricket Universe tools + Live Scores
// =====================================================================
const KU = (() => {
  async function api(path, opts) {
    const o = Object.assign({}, opts || {});
    o.headers = Object.assign({ 'ngrok-skip-browser-warning': 'true' }, o.headers || {});
    const res = await fetch(API + '/' + path, o);
    if (!res.ok) {
      let msg = 'The server answered with an error (' + res.status + ').';
      try { const j = await res.json(); if (j && j.error && j.error.message) msg = j.error.message; } catch (e) {}
      throw new Error(msg);
    }
    return res.json();
  }
  const post = (path, body) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
""" + helpers + features + """
  const prefix = html => String(html || '').replace(/class="([^"]*)"/g, (m, cls) =>
    'class="' + cls.split(/\\s+/).filter(Boolean).map(c => 'ku-' + c).join(' ') + '"');
  function find(id) { return FEATURES.find(x => x.id === id) || null; }
  async function load(id) {
    const f = find(id);
    if (!f) throw new Error('This tool is not available.');
    return await f.load();
  }
  function render(id, data) {
    const f = find(id);
    if (!f) throw new Error('This tool is not available.');
    return prefix(f.render(data));
  }
  return { HUB, find, load, render };
})();

function renderHubDetail(d) {
  let out = screenHeader('Cricket Universe', '15 tools built on stored KRIKORA data', true);
  out += '<div class="pad-x"><div class="card"><div class="body-sm">Every tool states where its numbers come from. Official records, user content and hypothetical simulations are kept apart and labelled.</div></div></div>';
  out += '<div class="pad-x"><div class="section-title">Explore</div></div>';
  out += '<div class="pad-x">' + KU.HUB.map(f =>
    '<div class="card click" data-act="ku-open" data-val="' + esc(f.id) + '" style="margin:0 0 8px">' +
      '<div class="pills-row" style="padding:0;margin-bottom:6px"><span class="pill lime">' + esc(f.tag) + '</span></div>' +
      '<div class="title-md">' + esc(f.title) + '</div>' +
      '<div class="body-sm" style="margin-top:3px">' + esc(f.body) + '</div></div>').join('') +
    '</div><div class="bottom-gap"></div>';
  return out;
}

function renderKuDetail(d) {
  const f = KU.find(d.id);
  const out = screenHeader(f ? f.title : 'Cricket Universe', f ? f.subtitle : '', true);
  if (d.loading) return out + loadingView('Loading live data from the API…');
  if (d.error) return out + errorView(d.error, 'ku-retry');
  try {
    return out + '<div class="ku">' + KU.render(d.id, d.data) + '</div><div class="bottom-gap"></div>';
  } catch (e) {
    return out + errorView('This tool could not be drawn: ' + String(e.message || e), 'ku-retry');
  }
}

function liveStatusLabel(s) {
  const v = String(s || '').trim();
  if (!v) return '';
  const l = v.toLowerCase();
  if (l === 'ns') return 'Not started';
  if (l === 'finished') return 'Finished';
  return v;
}
function liveOvers(v) {
  if (v == null) return '';
  const n = Number(v);
  return n === Math.floor(n) ? String(Math.floor(n)) : String(v);
}
function liveScoreText(r) {
  if (r.runs == null) return '';
  const main = r.wickets != null ? r.runs + '/' + r.wickets : String(r.runs);
  return r.overs != null ? main + ' (' + liveOvers(r.overs) + ' ov)' : main;
}
function liveTeamRow(team, scores) {
  const rows = (scores || []).filter(r =>
    (team && team.id != null && r.team_id === team.id) || (r.team && team && r.team === team.name));
  return '<div class="mt-row"><div class="mt-name clamp1">' + esc((team && team.name) || 'Team') + '</div>' +
    '<div class="mt-score">' + esc(rows.map(liveScoreText).filter(Boolean).join('  ')) + '</div></div>';
}
function liveMatchCard(m) {
  const league = (m.league && m.league.name) || '';
  const venue = [m.venue && m.venue.name, m.venue && m.venue.city, m.venue && m.venue.country].filter(Boolean).join(', ');
  const dt = m.starting_at
    ? fmtDate(m.starting_at) + (m.starting_at.length >= 16 ? ' · ' + m.starting_at.slice(11, 16) + ' UTC' : '')
    : '—';
  const openAttr = m.source_id ? ' click" data-act="live-open" data-val="' + esc(m.source_id) : '';
  let out = '<div class="card-wrap"><div class="card' + openAttr + '"><div class="mc-top">' +
    (m.is_live ? '<span class="pill lime">LIVE</span>' : '<span class="pill outline">' + esc(liveStatusLabel(m.status).toUpperCase() || 'MATCH') + '</span>') +
    (m.format ? ' <span class="pill">' + esc(m.format) + '</span>' : '') +
    '<span class="grow"></span><span class="mc-date">' + esc(dt) + '</span></div>';
  if (league) out += '<div class="label-sm" style="margin-top:6px">' + esc(league) + (m.round ? ' · ' + esc(m.round) : '') + '</div>';
  out += '<div style="margin-top:8px">' + liveTeamRow(m.home_team, m.scores) + liveTeamRow(m.away_team, m.scores) + '</div>';
  if (m.note) out += '<div class="mc-outcome">' + esc(m.note) + '</div>';
  const sub = [m.is_live ? '' : liveStatusLabel(m.status), venue].filter(Boolean).join(' · ');
  if (sub) out += '<div class="mc-venue">' + esc(sub) + '</div>';
  return out + '</div></div>';
}

function renderLiveDetail(d) {
  const data = d.data || {};
  const m = data.matches || {};
  const f = data.fixtures || {};
  const subtitle = m.provider_name || f.provider_name || 'Live and upcoming matches';
  let out = screenHeader('Live Scores', subtitle, true,
    '<button class="icon-btn" data-act="live-refresh" aria-label="Refresh">' + icon('refresh', 22) + '</button>');
  if (d.loading) return out + loadingView('Loading live scores…');
  if (d.error) return out + errorView(d.error, 'live-refresh');
  if (!m.enabled && !f.enabled) return out + '<div class="pad-x">' + liveDisabledCard(m) + '</div>';
  const matches = m.matches || [];
  const upcoming = (f.fixtures || []).filter(x => !x.is_live);
  out += '<div class="pad-x"><div class="section-title">Live now</div></div>';
  if (m.error) out += errorView(m.error, 'live-refresh');
  else if (!matches.length) out += '<div class="pad-x"><div class="card"><div class="body-sm">' +
    esc(m.message || 'No match is live right now. Upcoming matches are listed below.') + '</div></div></div>';
  else out += matches.map(liveMatchCard).join('');
  out += '<div class="pad-x" style="margin-top:12px"><div class="section-title">Upcoming · next 7 days</div></div>';
  if (f.error) out += errorView(f.error, 'live-refresh');
  else if (!upcoming.length) out += '<div class="pad-x"><div class="card"><div class="body-sm">' +
    esc(f.message || 'No upcoming fixtures were returned for the next 7 days.') + '</div></div></div>';
  else out += upcoming.map(liveMatchCard).join('');
  const r = data.recent || {};
  const recent = r.matches || [];
  out += '<div class="pad-x" style="margin-top:12px"><div class="section-title">Recent results · last 7 days</div></div>';
  if (r.error) out += errorView(r.error, 'live-refresh');
  else if (!recent.length) out += '<div class="pad-x"><div class="card"><div class="body-sm">' +
    esc(r.message || 'No recent results were returned for the last 7 days.') + '</div></div></div>';
  else out += recent.map(liveMatchCard).join('');
  const noteText = m.note || f.note || '';
  if (noteText) out += '<div class="pad-x"><div class="body-sm" style="margin-top:6px">' + esc(noteText) + '</div></div>';
  return out + '<div class="bottom-gap"></div>';
}

function liveInnBlock(inn) {
  const bat = (inn.batting || []).filter(b => b.batted !== false);
  const bowl = inn.bowling || [];
  const row = (cells, head) => '<div class="mc-top" style="gap:0;padding:3px 0">' + cells.map((c, i) =>
    '<div class="' + (head ? 'label-sm' : 'body-sm') + '" style="' + (i === 0 ? 'flex:1;min-width:0;font-weight:' + (head ? '500' : '600') : 'width:' + (i === 5 ? '44px' : '30px') + ';text-align:right') + '">' + esc(String(c == null ? '' : c)) + '</div>').join('') + '</div>';
  let out = '<div class="pad-x"><div class="row-between"><div class="title-md">' + esc((inn.batting_team && inn.batting_team.name) || 'Innings') + ' — ' + esc(String(inn.total_runs)) + '/' + esc(String(inn.total_wickets)) + '</div>' +
    '<div class="body-sm">' + esc(inn.overs || '') + ' ov · RR ' + esc(inn.run_rate == null ? '—' : Number(inn.run_rate).toFixed(2)) + '</div></div></div>';
  out += '<div class="pad-x"><div class="section-title">Batting</div><div class="card"><div class="card-body">';
  out += row(['Batter', 'R', 'B', '4s', '6s', 'SR'], true);
  bat.forEach(b => {
    out += row([b.player + (b.not_out ? ' *' : ''), b.runs, b.balls, b.fours, b.sixes, b.strike_rate == null ? '—' : Number(b.strike_rate).toFixed(1)], false);
    if (!b.not_out && b.dismissal_kind) out += '<div class="label-sm" style="padding-bottom:6px">' + esc(b.dismissal_kind) + '</div>';
  });
  out += '<div class="title-sm" style="padding:4px 0">Total ' + esc(String(inn.total_runs)) + '/' + esc(String(inn.total_wickets)) + ' (' + esc(inn.overs || '') + ' overs)</div>';
  out += '</div></div></div>';
  out += '<div class="pad-x"><div class="section-title">Bowling</div><div class="card"><div class="card-body">';
  out += row(['Bowler', 'O', 'M', 'R', 'W', 'Econ'], true);
  bowl.forEach(b => { out += row([b.player, b.overs, b.maidens, b.runs_conceded, b.wickets, b.economy == null ? '—' : Number(b.economy).toFixed(2)], false); });
  out += '</div></div></div>';
  return out;
}

function renderLiveMatchDetail(d) {
  const data = d.data || {};
  const m = data.match;
  const title = m && m.teams && m.teams.length ? m.teams.map(t => t.name).join(' vs ') : 'Live scorecard';
  const sub = [data.provider_name, m && m.match_type, m && m.venue && m.venue.name, m && m.match_date].filter(Boolean).join(' · ');
  let out = screenHeader(title, sub, true,
    '<button class="icon-btn" data-act="live-match-refresh" aria-label="Refresh">' + icon('refresh', 22) + '</button>');
  if (d.loading) return out + loadingView('Loading scorecard…');
  if (!m) return out + errorView(data.error || data.message || 'No scorecard is available for this match.', 'live-match-refresh');
  out += '<div class="pad-x"><div class="card"><div class="card-body">' +
    '<div class="mc-top">' + (m.record_type === 'live' ? '<span class="pill lime">LIVE</span> ' : '') +
    (m.match_type ? '<span class="pill">' + esc(String(m.match_type).toUpperCase()) + '</span>' : '') +
    '<span class="grow"></span><span class="pill outline">PROVIDER DATA</span></div>';
  const scoreOf = t => {
    const inn = (m.innings || []).filter(i => !i.is_super_over).find(i => i.batting_team && t && i.batting_team.name === t.name);
    return inn ? inn.total_runs + '/' + inn.total_wickets + ' (' + inn.overs + ')' : '—';
  };
  out += '<div style="margin-top:10px">' + (m.teams || []).map(t =>
    '<div class="mt-row"><div class="mt-name clamp1">' + esc(t.name) + '</div><div class="mt-score">' + esc(scoreOf(t)) + '</div></div>').join('') + '</div>';
  if (m.outcome && m.outcome.text) out += '<div class="mc-outcome" style="margin-top:10px">' + esc(m.outcome.text) + '</div>';
  if (m.toss && m.toss.winner) out += '<div class="body-sm" style="margin-top:6px">' + esc(m.toss.winner + ' won the toss and chose to ' + (m.toss.decision || 'bat')) + '</div>';
  out += '</div></div></div>';
  const inns = m.innings || [];
  if (!inns.length) {
    out += '<div class="pad-x" style="margin-top:12px"><div class="section-title">Scorecard</div><div class="card"><div class="card-body"><div class="body-sm">The provider has not sent a scorecard for this match yet. Check again after play starts.</div></div></div></div>';
  } else {
    const idx = Math.min(d.idx || 0, inns.length - 1);
    out += '<div class="pills-row" style="margin-top:10px">' + inns.map((inn, i) =>
      '<button class="spill' + (i === idx ? ' sel' : '') + '" data-act="live-match-inn" data-val="' + i + '">' +
      esc(((inn.batting_team && inn.batting_team.name) || 'Innings') + ' ' + inn.total_runs + '/' + inn.total_wickets + (inn.is_super_over ? ' (Super Over)' : '')) + '</button>').join('') + '</div>';
    out += liveInnBlock(inns[idx]);
  }
  const lim = m.data && m.data.limitations;
  out += '<div class="pad-x" style="margin-top:12px"><div class="section-title">Match information</div><div class="card"><div class="card-body">' +
    kv('Competition', (m.event_name || (m.competition && m.competition.name) || '—')) +
    kv('Date', m.match_date ? fmtDate(m.match_date) : '—') +
    kv('Venue', (m.venue && m.venue.name) || '—') +
    kv('Source', (m.data && m.data.source && m.data.source.name) || data.provider_name || '—') +
    kv('Match ID at source', (m.data && m.data.source_match_id) || m.source_id || '—') +
    (lim ? '<div class="label-sm" style="margin-top:6px">' + esc(lim) + '</div>' : '') +
    '</div></div></div>';
  return out + '<div class="bottom-gap"></div>';
}

async function chooseApi() {
  for (const host of ['https://underdone-zealous-self.ngrok-free.dev']) {
    try {
      const r = await fetch(host + '/api/v1/health', { headers: { 'ngrok-skip-browser-warning': 'true' } });
      if (r.ok) {
        API = host + '/api/v1';
        setApi(true, 'Local API connected · ' + host.replace('http://', ''));
        return true;
      }
    } catch (e) {}
  }
  setApi(false, 'API offline — check your internet connection');
  return false;
}
"""

    home_css = """
/* ----- full preview: home live / upcoming / recent sections ----- */
.hm-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 20px; padding: 0 16px; }
.hm-title { display: flex; align-items: center; gap: 7px; font-size: 11.5px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; color: var(--turf); }
.hm-count { background: var(--elevated); color: var(--muted); border-radius: 50px; padding: 1px 8px; font-size: 10.5px; letter-spacing: .2px; font-weight: 600; }
.hm-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.hm-dot-live { background: var(--lime); box-shadow: 0 0 0 4px rgba(214,244,91,.16); animation: hm-blink 1.4s ease-in-out infinite; }
.hm-dot-upcoming { background: var(--turf); }
.hm-dot-recent { background: var(--amber); }
@keyframes hm-blink { 50% { opacity: .35; } }
.hm-more { background: none; border: 1px solid var(--line); color: var(--lime); font-size: 12px; font-weight: 600; border-radius: 50px; padding: 5px 12px; cursor: pointer; white-space: nowrap; }
.hm-more:hover { background: rgba(214,244,91,.1); }
.hm-chips { display: flex; gap: 6px; overflow-x: auto; padding: 8px 16px 2px; scrollbar-width: none; }
.hm-chips::-webkit-scrollbar { display: none; }
.hm-chip { border: 1px solid rgba(44,68,55,.7); background: var(--surface); color: var(--muted); border-radius: 50px; padding: 5px 12px; font-size: 12px; font-weight: 600; cursor: pointer; white-space: nowrap; flex-shrink: 0; }
.hm-chip.sel { background: var(--lime); color: var(--on-lime); border-color: var(--lime); font-weight: 700; }
.hm-carousel { display: flex; gap: 10px; overflow-x: auto; padding: 10px 16px 6px; scrollbar-width: none; }
.hm-carousel::-webkit-scrollbar { display: none; }
.hm-marquee { overflow: hidden; padding: 10px 0 6px; -webkit-mask-image: linear-gradient(90deg, transparent 0, #000 14px, #000 calc(100% - 18px), transparent 100%); mask-image: linear-gradient(90deg, transparent 0, #000 14px, #000 calc(100% - 18px), transparent 100%); }
.hm-track { display: flex; width: max-content; animation: hm-move linear infinite; }
.hm-marquee:hover .hm-track, .hm-marquee:active .hm-track { animation-play-state: paused; }
@keyframes hm-move { from { transform: translateX(0); } to { transform: translateX(-50%); } }
.hm-set { display: flex; gap: 10px; padding: 0 10px 0 16px; flex-shrink: 0; }
.hm-list { padding: 4px 0; }
.hm-card { width: 268px; flex-shrink: 0; background: var(--surface); border: 1px solid rgba(44,68,55,.55); border-radius: 18px; padding: 13px 14px; display: flex; flex-direction: column; gap: 9px; }
.hm-card.click { cursor: pointer; }
.hm-card.click:hover { border-color: rgba(61,220,151,.6); }
.hm-card.hm-live { background: linear-gradient(155deg, rgba(61,220,151,.16) 0%, rgba(18,72,50,.35) 38%, var(--surface) 78%); border-color: rgba(61,220,151,.45); box-shadow: 0 12px 26px rgba(0,0,0,.28); }
.hm-card.hm-upcoming { background: linear-gradient(155deg, rgba(61,220,151,.06) 0%, var(--surface) 42%); }
.hm-card.hm-recent { background: linear-gradient(155deg, rgba(255,180,84,.08) 0%, var(--surface) 42%); }
.hm-card.wide { width: auto; margin: 0 16px; }
.hm-top { display: flex; align-items: center; gap: 6px; }
.hm-date { font-size: 10.5px; line-height: 14px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hm-live-pill { gap: 5px; }
.hm-pulse { width: 6px; height: 6px; border-radius: 50%; background: var(--on-lime); display: inline-block; animation: hm-blink 1s ease-in-out infinite; }
.hm-series { font-size: 11px; line-height: 15px; letter-spacing: .3px; color: var(--muted); font-weight: 500; }
.hm-team-row { display: flex; align-items: center; gap: 8px; padding: 3px 0; }
.hm-team-name { flex: 1; min-width: 0; font-size: 14px; line-height: 19px; font-weight: 600; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hm-score { font-size: 12.5px; line-height: 17px; font-weight: 700; color: var(--ink); white-space: nowrap; font-variant-numeric: tabular-nums; }
.hm-live .hm-score { color: var(--lime); }
.hm-note { font-size: 12px; line-height: 16px; color: var(--muted); }
.hm-live .hm-note { color: var(--ink); background: rgba(7,18,14,.4); border-left: 2px solid var(--lime); padding: 5px 8px; border-radius: 0 8px 8px 0; }
.hm-recent .hm-note { color: var(--turf); font-weight: 600; border-left: 2px solid var(--amber); padding: 2px 8px; }
.hm-empty { margin: 10px 16px 0; padding: 14px; border-radius: 16px; border: 1px dashed var(--line); color: var(--muted); font-size: 12.5px; line-height: 18px; }
.hm-credit { margin-top: 4px; font-size: 11px; line-height: 15px; color: var(--muted); }
@media (prefers-reduced-motion: reduce) { .hm-track { animation: none; } .hm-pulse, .hm-dot-live { animation: none; } }
"""

    home_js = """
// =====================================================================
// FULL PREVIEW: Home live / upcoming / recent match sections
// =====================================================================
function hmCatLabel(c) {
  if (c === 'international') return 'International';
  if (c === 'league') return 'League';
  if (c === 'domestic') return 'Domestic';
  return 'Other';
}
function hmWhen(m) { return String(m.starting_at || ''); }
function hmSort(list, sec) {
  const arr = (list || []).slice();
  arr.sort((a, b) => {
    const pa = a.priority != null ? a.priority : 99;
    const pb = b.priority != null ? b.priority : 99;
    if (pa !== pb) return pa - pb;
    return sec === 'recent' ? hmWhen(b).localeCompare(hmWhen(a)) : hmWhen(a).localeCompare(hmWhen(b));
  });
  return arr;
}
function hmCats(list) {
  const order = ['international', 'league', 'domestic', 'other'];
  const have = {};
  list.forEach(m => { have[m.category || 'other'] = true; });
  return order.filter(c => have[c]);
}
function hmScore(r) {
  if (r.runs == null) return '';
  const main = r.wickets != null ? r.runs + '/' + r.wickets : String(r.runs);
  return r.overs != null ? main + ' (' + liveOvers(r.overs) + ' ov)' : main;
}
function hmTeamRow(team, scores) {
  const rows = (scores || []).filter(r =>
    (team && team.id != null && r.team_id === team.id) || (r.team && team && r.team === team.name));
  const txt = rows.map(hmScore).filter(Boolean).join('  ');
  return '<div class="hm-team-row"><span class="hm-team-name">' + esc((team && team.name) || 'Team') + '</span>' +
    (txt ? '<span class="hm-score">' + esc(txt) + '</span>' : '') + '</div>';
}
function hmCard(m, sec, wide) {
  const league = (m.league && m.league.name) || '';
  const fmt = m.format ? String(m.format).toUpperCase() : '';
  const dt = m.starting_at
    ? fmtDate(m.starting_at) + (m.starting_at.length >= 16 ? ' · ' + m.starting_at.slice(11, 16) + ' UTC' : '')
    : '';
  let pill;
  if (sec === 'live') pill = '<span class="pill lime hm-live-pill"><span class="hm-pulse"></span>LIVE</span>';
  else if (sec === 'recent') pill = '<span class="pill amber">RESULT</span>';
  else pill = '<span class="pill turf">UPCOMING</span>';
  const note = sec === 'live' ? (m.note || m.status || '') : sec === 'recent' ? (m.status || m.note || '') : (liveStatusLabel(m.status) || m.note || '');
  let out = '<div class="hm-card hm-' + sec + (wide ? ' wide' : '') + ' click" data-act="' + (m.source_id ? 'live-open" data-val="' + esc(m.source_id) : 'goto" data-target="live') + '">' +
    '<div class="hm-top">' + pill +
    (fmt ? '<span class="pill">' + esc(fmt) + '</span>' : '') +
    '<span class="grow"></span>' +
    (dt ? '<span class="hm-date">' + esc(dt) + '</span>' : '') + '</div>';
  if (league) out += '<div class="hm-series clamp1">' + esc(league) + '</div>';
  out += '<div class="hm-teams">' + hmTeamRow(m.home_team, m.scores) + hmTeamRow(m.away_team, m.scores) + '</div>';
  if (note) out += '<div class="hm-note clamp2">' + esc(note) + '</div>';
  return out + '</div>';
}
function hmSection(sec, title, data, emptyMsg) {
  if (!data || data.enabled === false) return '';
  const h = S.home;
  const all = hmSort(sec === 'upcoming' ? (data.fixtures || []) : (data.matches || []), sec);
  const cats = hmCats(all);
  let filter = h[sec + 'Filter'] || null;
  if (filter && cats.indexOf(filter) < 0) filter = null;
  const list = filter ? all.filter(m => (m.category || 'other') === filter) : all;
  const open = !!h[sec + 'All'];
  let out = '<div class="hm-head"><div class="hm-title"><span class="hm-dot hm-dot-' + sec + '"></span>' +
    esc(title) + '<span class="hm-count">' + list.length + '</span></div>';
  if (list.length > 2) out += '<button class="hm-more" data-act="home-more" data-sec="' + sec + '">' + (open ? 'Show less' : 'Show more') + '</button>';
  out += '</div>';
  if (cats.length > 1) {
    out += '<div class="hm-chips"><button class="hm-chip' + (!filter ? ' sel' : '') + '" data-act="home-filter" data-sec="' + sec + '" data-val="">All</button>' +
      cats.map(c => '<button class="hm-chip' + (filter === c ? ' sel' : '') + '" data-act="home-filter" data-sec="' + sec + '" data-val="' + c + '">' + hmCatLabel(c) + '</button>').join('') +
      '</div>';
  }
  if (data.error) return out + '<div class="hm-empty">' + esc(data.error) + '</div>';
  if (!list.length) return out + '<div class="hm-empty">' + esc(data.message || emptyMsg) + '</div>';
  if (open) {
    out += '<div class="hm-list">' + list.map(m => hmCard(m, sec, true)).join('') + '</div>';
  } else if (sec === 'live') {
    if (list.length === 1) {
      out += '<div class="hm-carousel">' + hmCard(list[0], sec, false) + '</div>';
    } else {
      const set = '<div class="hm-set">' + list.map(m => hmCard(m, sec, false)).join('') + '</div>';
      const dur = Math.max(24, list.length * 6);
      out += '<div class="hm-marquee"><div class="hm-track" style="animation-duration:' + dur + 's">' + set + set + '</div></div>';
    }
  } else {
    out += '<div class="hm-carousel">' + list.map(m => hmCard(m, sec, false)).join('') + '</div>';
  }
  return out;
}
function renderHome() {
  const h = S.home;
  const overall = h.coverage && h.coverage.overall;
  const matches = overall ? overall.total_matches : (h.freshness && h.freshness.total_matches);
  const gaps = overall ? overall.gap_count : null;
  const latest = overall ? overall.latest_match_date : null;
  let out = '<div class="hero"><div class="hero-top"><div>' +
    '<div class="hero-tag">THE WORLD OF CRICKET. REIMAGINED.</div>' +
    '<div class="hero-brand">KRIKORA</div></div>' +
    '<button class="icon-btn" data-act="refresh-home" aria-label="Refresh"' + (h.loading ? ' disabled' : '') + '>' + icon('refresh', 24) + '</button></div>' +
    '<div class="hero-stats">' +
    (matches != null ? heroStat(num(matches), 'matches') : '') +
    (gaps != null ? heroStat(num(gaps), 'data gaps') : '') +
    (matches == null && gaps == null ? heroStat('Free', 'no ads, no account') : '') +
    '</div>' +
    (latest ? '<div class="hero-latest">Ball-by-ball archive up to ' + fmtDate(latest) + '</div>' : '') + '</div>';
  if (h.loading) out += loadingView('Loading your cricket world…');
  if (!h.loading && h.error && !h.matches.length) out += errorView(h.error, 'refresh-home');
  if (h.freshness) out += '<div class="pad-x">' + freshnessCard(h.freshness) + '</div>';
  const liveOn = !!(h.live && (h.live.live_scoring_enabled || h.live.enabled));
  if (liveOn) {
    out += hmSection('live', 'Live now', h.liveMatches, 'No match is live right now.');
    out += hmSection('upcoming', 'Upcoming', h.fixtures, 'No upcoming matches were returned for the next 7 days.');
    out += hmSection('recent', 'Recent results', h.recent, 'No recent results were returned for the last 7 days.');
    const prov = (h.liveMatches && h.liveMatches.provider_name) || (h.fixtures && h.fixtures.provider_name) || (h.recent && h.recent.provider_name) || '';
    if (prov) out += '<div class="pad-x"><div class="hm-credit">Live and upcoming data from ' + esc(prov) + '. Shown as received. Separate from the stored history of KRIKORA.</div></div>';
  } else if (h.live) {
    out += '<div class="pad-x" style="margin-top:14px">' + liveDisabledCard(h.live) + '</div>';
  }
  out += '<div class="pad-x"><div class="quick-grid">' +
    '<div class="quick-card" data-act="goto" data-target="community">' + iconBadge('cricket', 34) +
      '<div class="qc-title">Community scoring</div><div class="qc-body">Score a local match ball by ball. Unverified and clearly labelled.</div></div>' +
    '<div class="quick-card" data-act="goto" data-target="coverage">' + iconBadge('compass', 34) +
      '<div class="qc-title">Data coverage</div><div class="qc-body">' + (overall ? num(overall.total_matches) + ' matches · ' + num(overall.gap_count) + ' gaps' : 'What KRIKORA has and does not have.') + '</div></div>' +
    '</div>' +
    '<div class="quick-card quick-full" data-act="goto" data-target="intelligence">' + iconBadge('spark', 34) +
      '<div class="qc-title">Cricket Intelligence</div><div class="qc-body">Ask a data-backed question and estimate a T20 run chase. Answers come from stored records, with sample notes.</div></div>' +
    '<div class="quick-card quick-full" data-act="goto" data-target="hub" style="margin-top:10px">' + iconBadge('trophy', 34) +
      '<div class="qc-title">Cricket Universe</div><div class="qc-body">15 new tools: Player DNA, What-If Simulator, Rivalries, Dream XI, Records Explorer, Stadium Universe, Atlas and more.</div></div>' +
    '</div>';
  const cat = h.category;
  const title = cat === 'international' ? 'International matches' : cat === 'domestic' ? 'Domestic matches' : cat === 'league' ? 'League matches' : 'International & league';
  out += '<div class="pad-x">' +
    '<div class="row-between" style="align-items:flex-end"><div class="section-title grow">' + esc(title) + '</div><span class="pill outline">HISTORICAL · VERIFIED</span></div>' +
    '<div class="pills-row" style="padding-left:0;padding-right:0">' +
    spill('International', cat === 'international', 'cat', 'international') +
    spill('Domestic', cat === 'domestic', 'cat', 'domestic') +
    spill('League', cat === 'league', 'cat', 'league') + '</div>' +
    '<div class="body-sm" style="margin-top:6px">' +
    (cat == null ? 'Showing international and league matches. Pick a filter to change this. Tap it again to clear.' : 'Filtered matches. Tap the filter again to clear.') + '</div></div>';
  if (h.matches.length) {
    out += h.matches.map(matchCard).join('');
    out += '<div class="center-row"><button class="btn" data-act="goto" data-target="matches">See all matches</button></div>';
  } else if (!h.loading && !h.error) {
    out += emptyView('No stored matches for this filter.');
  }
  out += '<div class="pad-x"><div class="label-sm">' + esc(ATTRIBUTION) + '</div>' +
    '<div class="label-sm" style="color:var(--turf);margin-top:4px">Free forever. No ads, no paywall, no account.</div></div><div class="bottom-gap"></div>';
  return out;
}
async function loadHome() {
  const h = S.home;
  h.loading = true; h.error = null; render(true);
  try {
    const res = await Promise.all([
      get('/coverage/freshness').catch(() => null),
      get('/coverage/summary').catch(() => null),
      get('/live/status').catch(() => null),
      get('/matches', { category: h.category || 'international,league', page: 1 }),
      get('/live/matches').catch(e => ({ enabled: true, error: e.message || 'Live matches could not be loaded.', matches: [] })),
      get('/live/fixtures').catch(e => ({ enabled: true, error: e.message || 'Upcoming matches could not be loaded.', fixtures: [] })),
      get('/live/recent').catch(e => ({ enabled: true, error: e.message || 'Recent matches could not be loaded.', matches: [] }))
    ]);
    h.freshness = res[0]; h.coverage = res[1]; h.live = res[2];
    h.matches = (res[3] && res[3].items) || [];
    h.liveMatches = res[4]; h.fixtures = res[5]; h.recent = res[6];
    h.loaded = true;
  } catch (e) { h.error = e.message; }
  h.loading = false;
  if (!S.detail && S.view === 'home') render(true);
}
"""

    full = idx

    # 1. API base: LAN first, fallback handled by chooseApi()
    full = replace_once(
        full,
        "const API = 'https://underdone-zealous-self.ngrok-free.dev/api/v1';",
        "let API = 'https://underdone-zealous-self.ngrok-free.dev/api/v1';",
    )
    full = replace_once(
        full,
        "<title>KRIKORA — Live Preview</title>",
        "<title>KRIKORA — Full App Preview</title>",
    )
    full = replace_once(
        full,
        '<div class="brand"><b>KRIKORA</b><span>Live preview</span></div>',
        '<div class="brand"><b>KRIKORA</b><span>Full app preview</span></div>',
    )
    full = replace_once(
        full,
        'Live data from the KRIKORA API · underdone-zealous-self.ngrok-free.dev · Browser preview of the Android app',
        'Live data from the KRIKORA API (underdone-zealous-self.ngrok-free.dev) · Browser preview of the full Android app',
    )

    # 2. CSS
    full = replace_once(full, "</style>", ku_css + home_css + "</style>")

    # 3. live card ON state
    old_live = """function liveDisabledCard(live) {
  const message = (live && live.message && live.message.trim()) || 'Live scoring is disabled. No free, legally redistributable live data source is available.';
  return '<div class="card"><span class="pill amber">LIVE SCORING OFF</span>' +
    '<div class="title-md" style="margin-top:8px">No live scores</div>' +
    '<div class="body-sm" style="margin-top:4px">' + esc(message) + '</div>' +
    '<div class="body-sm" style="margin-top:6px">You can follow a match ball by ball with Community Scoring. Community scores are clearly marked unverified.</div></div>';
}"""
    new_live = """function liveDisabledCard(live, onTap) {
  const enabled = !!(live && (live.live_scoring_enabled || live.enabled));
  const message = (live && live.message && live.message.trim()) ||
    (enabled ? 'Live scores come from the provider set on the server.' : 'Live scoring is disabled. No free, legally redistributable live data source is available.');
  const inner = '<span class="pill ' + (enabled ? 'lime' : 'amber') + '">' + (enabled ? 'LIVE SCORING ON' : 'LIVE SCORING OFF') + '</span>' +
    '<div class="title-md" style="margin-top:8px">' + (enabled ? 'Live scores on' : 'No live scores') + '</div>' +
    '<div class="body-sm" style="margin-top:4px">' + esc(message) + '</div>' +
    '<div class="body-sm" style="margin-top:6px">' + (enabled
      ? 'Tap to see live matches and the next 7 days of fixtures. Live data is separate from KRIKORA\\'s stored history.'
      : 'You can follow a match ball by ball with Community Scoring. Community scores are clearly marked unverified.') + '</div>';
  return onTap
    ? '<div class="card click" data-act="goto" data-target="live">' + inner + '</div>'
    : '<div class="card">' + inner + '</div>';
}"""
    full = replace_once(full, old_live, new_live)

    # 4. Home: Universe card + live card
    old_home = """    '<div class="quick-card quick-full" data-act="goto" data-target="intelligence">' + iconBadge('spark', 34) +
      '<div class="qc-title">Cricket Intelligence</div><div class="qc-body">Ask a data-backed question and estimate a T20 run chase. Answers come from stored records, with sample notes.</div></div>' +
    '</div>';
  out += '<div class="pad-x" style="margin-top:14px">' + liveDisabledCard(h.live) + '</div>';"""
    new_home = """    '<div class="quick-card quick-full" data-act="goto" data-target="intelligence">' + iconBadge('spark', 34) +
      '<div class="qc-title">Cricket Intelligence</div><div class="qc-body">Ask a data-backed question and estimate a T20 run chase. Answers come from stored records, with sample notes.</div></div>' +
    '<div class="quick-card quick-full" data-act="goto" data-target="hub" style="margin-top:10px">' + iconBadge('trophy', 34) +
      '<div class="qc-title">Cricket Universe</div><div class="qc-body">15 new tools: Player DNA, What-If Simulator, Rivalries, Dream XI, Records Explorer, Stadium Universe, Atlas and more.</div></div>' +
    '</div>';
  const liveOn = !!(h.live && (h.live.live_scoring_enabled || h.live.enabled));
  out += '<div class="pad-x" style="margin-top:14px">' + liveDisabledCard(h.live, liveOn) + '</div>';"""
    full = replace_once(full, old_home, new_home)

    # 5. detail dispatch
    old_dispatch = """  if (d.kind === 'intelligence') return renderIntelligenceDetail(d);
  return '';"""
    new_dispatch = """  if (d.kind === 'intelligence') return renderIntelligenceDetail(d);
  if (d.kind === 'hub') return renderHubDetail(d);
  if (d.kind === 'ku') return renderKuDetail(d);
  if (d.kind === 'live') return renderLiveDetail(d);
  if (d.kind === 'live_match') return renderLiveMatchDetail(d);
  return '';"""
    full = replace_once(full, old_dispatch, new_dispatch)

    # 6. loadDetail branches
    old_load = """    else if (d.kind === 'intelligence') d.extra = await get('/intelligence/query/examples').catch(() => ({ examples: [] }));"""
    new_load = """    else if (d.kind === 'intelligence') d.extra = await get('/intelligence/query/examples').catch(() => ({ examples: [] }));
    else if (d.kind === 'hub') d.data = {};
    else if (d.kind === 'ku') d.data = await KU.load(d.id);
    else if (d.kind === 'live') {
      const res = await Promise.all([get('/live/matches'), get('/live/fixtures'), get('/live/recent').catch(e => ({ enabled: true, error: e.message || 'Recent results could not be loaded.', matches: [] }))]);
      d.data = { matches: res[0], fixtures: res[1], recent: res[2] };
    }
    else if (d.kind === 'live_match') {
      d.data = await get('/live/match/' + encodeURIComponent(d.id));
      d.idx = 0;
    }"""
    full = replace_once(full, old_load, new_load)

    # 7. goto targets + new acts
    # home section filter and show-more handlers
    full = replace_once(
        full,
        "  if (act === 'cat') { setHomeCategory(val); return; }",
        """  if (act === 'cat') { setHomeCategory(val); return; }
  if (act === 'home-filter') {
    const sec = t.dataset.sec || '';
    if (!sec) return;
    h[sec + 'Filter'] = (h[sec + 'Filter'] || '') === val ? null : val;
    render(false); return;
  }
  if (act === 'home-more') {
    const sec = t.dataset.sec || '';
    if (!sec) return;
    h[sec + 'All'] = !h[sec + 'All'];
    render(false); return;
  }""",
    )
    old_goto = """    if (target === 'matches') switchTab('matches');
    else if (target === 'coverage') openDetail('coverage', 0);
    else if (target === 'intelligence') openDetail('intelligence', 0);
    else toast('Community scoring is only in the Android app.');
    return;
  }"""
    new_goto = """    if (target === 'matches') switchTab('matches');
    else if (target === 'coverage') openDetail('coverage', 0);
    else if (target === 'intelligence') openDetail('intelligence', 0);
    else if (target === 'hub') openDetail('hub', 0);
    else if (target === 'live') openDetail('live', 0);
    else toast('Community scoring is only in the Android app.');
    return;
  }
  if (act === 'ku-open') { openDetail('ku', val); return; }
  if (act === 'ku-retry') {
    if (S.detail) { S.detail.loading = true; S.detail.error = null; S.detail.data = null; render(false); loadDetail(); }
    return;
  }
  if (act === 'live-refresh') {
    cache.clear();
    if (S.detail) { S.detail.loading = true; S.detail.error = null; S.detail.data = null; render(false); loadDetail(); }
    return;
  }
  if (act === 'live-open') { openDetail('live_match', val); return; }
  if (act === 'live-match-refresh') {
    cache.clear();
    if (S.detail) { S.detail.loading = true; S.detail.error = null; S.detail.data = null; render(false); loadDetail(); }
    return;
  }
  if (act === 'live-match-inn') {
    if (S.detail) { S.detail.idx = Number(val) || 0; render(false); }
    return;
  }"""
    full = replace_once(full, old_goto, new_goto)

    # 8. inject KU script + home sections before the events section
    anchor = "// ------------------------------------------------------------------ events"
    full = replace_once(full, anchor, ku_js + "\n" + home_js + "\n" + anchor)

    # 9. choose API host at start
    old_start = """renderNav();
loadHome();"""
    new_start = """renderNav();
chooseApi();
loadHome();"""
    full = replace_once(full, old_start, new_start)

    out_path = PREVIEW / "full.html"
    out_path.write_text(full, encoding="utf-8")
    print("wrote", out_path, len(full), "bytes")


if __name__ == "__main__":
    main()
