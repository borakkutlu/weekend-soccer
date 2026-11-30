#!/usr/bin/env python3
"""Find weekend (Fri/Sat/Sun) matches for my teams and write site/data.js.

Data comes from ESPN's public soccer API, which covers every competition
(league, domestic cups, Champions League, Europa League, ...).
All times are shown in US Eastern time.
"""

import json
import sys
import urllib.request
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Detroit")
SITE_DIR = Path(__file__).resolve().parent / "site"
WEEKENDS = 4  # how many weekends the website shows

# ESPN team id, name, short name, club color
TEAMS = [
    {"id": "86",  "name": "Real Madrid",       "abbr": "RMA", "short": "Real Madrid", "color": "#febe10"},
    {"id": "359", "name": "Arsenal",           "abbr": "ARS", "short": "Arsenal",     "color": "#ef0107"},
    {"id": "360", "name": "Manchester United", "abbr": "MUN", "short": "Man United",  "color": "#da291c"},
    {"id": "382", "name": "Manchester City",   "abbr": "MCI", "short": "Man City",    "color": "#6cabdd"},
    {"id": "364", "name": "Liverpool",         "abbr": "LIV", "short": "Liverpool",   "color": "#c8102e"},
    {"id": "363", "name": "Chelsea",           "abbr": "CHE", "short": "Chelsea",     "color": "#034694"},
    {"id": "436", "name": "Fenerbahçe",        "abbr": "FEN", "short": "Fenerbahçe",  "color": "#ffed00"},
]
TEAM_IDS = {t["id"] for t in TEAMS}

SCHEDULE_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/teams/{id}/schedule"
LOGO_URL = "https://a.espncdn.com/i/teamlogos/soccer/500/{id}.png"


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def upcoming_weekends(n, today=None):
    """Friday dates of the next n weekends. If it's already the weekend, start with this one."""
    today = today or datetime.now(TZ).date()
    friday = today + timedelta(days=(4 - today.weekday()) % 7)
    if today.weekday() >= 5:  # Sat/Sun: this weekend is still on
        friday = today - timedelta(days=today.weekday() - 4)
    return [friday + timedelta(weeks=i) for i in range(n)]


def score(comp):
    s = comp.get("score")
    if isinstance(s, dict):
        s = s.get("displayValue")
    if s in (None, ""):
        return None
    shootout = comp["score"].get("shootoutScore") if isinstance(comp.get("score"), dict) else None
    return f"{s} ({int(shootout)})" if shootout is not None else str(s)


def parse_event(e):
    c = e["competitions"][0]
    kickoff = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(TZ)
    venue = c.get("venue") or {}
    addr = venue.get("address") or {}
    side = {}
    for comp in c["competitors"]:
        t = comp["team"]
        side[comp["homeAway"]] = {
            "id": t["id"],
            "name": next((x["name"] for x in TEAMS if x["id"] == t["id"]), t["displayName"]),
            "abbr": t.get("abbreviation", ""),
            "logo": LOGO_URL.format(id=t["id"]),
            "mine": t["id"] in TEAM_IDS,
            "score": score(comp),
            "winner": comp.get("winner"),
        }
    tv = []
    for b in c.get("broadcasts", []):
        name = (b.get("media") or {}).get("shortName")
        if name and name not in tv:
            tv.append(name)
    status = c.get("status", {}).get("type", {})
    return {
        "id": e["id"],
        "kickoff": kickoff.isoformat(),
        "date": kickoff.date().isoformat(),
        "timeKnown": bool(c.get("timeValid", True)),
        "competition": (e.get("league") or {}).get("name", ""),
        "home": side["home"],
        "away": side["away"],
        "venue": venue.get("fullName", ""),
        "city": ", ".join(x for x in [addr.get("city"), addr.get("country")] if x),
        "tv": tv,
        "status": status.get("name", ""),
        "statusText": status.get("shortDetail", ""),
        "finished": bool(status.get("completed")),
    }


def collect():
    """Results + upcoming matches for my teams, de-duplicated (Arsenal v Chelsea appears once)."""
    matches, errors = {}, []
    for team in TEAMS:
        try:
            for query in ("", "?fixture=true"):  # past results, then upcoming fixtures
                data = get_json(SCHEDULE_URL.format(id=team["id"]) + query)
                for e in data.get("events", []):
                    matches[e["id"]] = parse_event(e)
        except Exception as ex:  # one team failing shouldn't stop the rest
            errors.append(f"{team['name']} ({ex})")
    return sorted(matches.values(), key=lambda m: m["kickoff"]), errors


def weekend_matches(matches, friday):
    days = {(friday + timedelta(days=i)).isoformat() for i in range(3)}
    return [m for m in matches if m["date"] in days]


def pretty_time(m):
    if not m["timeKnown"]:
        return "Time TBD"
    return datetime.fromisoformat(m["kickoff"]).strftime("%-I:%M %p")


def weekend_label(friday):
    sunday = friday + timedelta(days=2)
    if friday.month == sunday.month:
        return f"{friday.strftime('%b %-d')}–{sunday.day}"
    return f"{friday.strftime('%b %-d')} – {sunday.strftime('%b %-d')}"


def write_site_data(weekends, matches, errors):
    data = {
        "updated": datetime.now(TZ).isoformat(timespec="minutes"),
        "teams": [{**t, "logo": LOGO_URL.format(id=t["id"])} for t in TEAMS],
        # first entry is last weekend (results); then the upcoming weekends
        "weekends": [
            {"friday": f.isoformat(), "label": weekend_label(f), "matches": weekend_matches(matches, f)}
            for f in [weekends[0] - timedelta(weeks=1)] + weekends
        ],
        "errors": errors,
    }
    (SITE_DIR / "data.js").write_text("window.SOCCER_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")


def main():
    weekends = upcoming_weekends(WEEKENDS)
    matches, errors = collect()
    write_site_data(weekends, matches, errors)

    games = weekend_matches(matches, weekends[0])
    print(f"Weekend of {weekend_label(weekends[0])}: {len(games)} matches\n")
    for m in games:
        day = datetime.fromisoformat(m["kickoff"]).strftime("%a")
        print(f"  {day} {pretty_time(m):>9}  {m['home']['name']} vs {m['away']['name']}"
              f"  [{m['competition']}]  {m['venue']}, {m['city']}  TV: {', '.join(m['tv']) or '-'}")
    playing = {s["id"] for m in games for s in (m["home"], m["away"])}
    off = [t["name"] for t in TEAMS if t["id"] not in playing]
    if off:
        print(f"\n  No match: {', '.join(off)}")
    for e in errors:
        print(f"  Could not load {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
