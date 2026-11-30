#!/usr/bin/env python3
"""Email this weekend's (Fri/Sat/Sun) matches for my teams, then publish the website.

Runs weekly on GitHub Actions (.github/workflows/weekly.yml), where the Gmail address,
recipients and app password come from encrypted repository secrets.

Run locally, they come from local_config.json (not uploaded; see .gitignore) and the
macOS Keychain (service "movie-checker-gmail", same as Tuesday Movies).

  python3 send_email.py             send the email and update the website
  python3 send_email.py --preview   write email_preview.html instead of sending
"""

import html
import json
import os
import smtplib
import subprocess
import sys
import time
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

from fetch_matches import (LOGO_URL, SITE_DIR, TEAMS, TZ, collect, pretty_time, upcoming_weekends,
                           weekend_label, weekend_matches, write_site_data, WEEKENDS)

# No addresses in this file: the repo is public.
_local = Path(__file__).with_name("local_config.json")
_cfg = json.loads(_local.read_text()) if _local.exists() else {}
SENDER = os.environ.get("GMAIL_USER") or _cfg.get("sender", "")
RECIPIENTS = [a.strip() for a in (os.environ.get("EMAIL_TO") or ",".join(_cfg.get("recipients", []))).split(",") if a.strip()]
KEYCHAIN_SERVICE = "movie-checker-gmail"
SITE_URL = "https://borakkutlu.github.io/weekend-soccer/"

TEAMS = [{**t, "logo": LOGO_URL.format(id=t["id"])} for t in TEAMS]
TEAM_COLOR = {t["id"]: t["color"] for t in TEAMS}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
DISPLAY = "'Barlow Condensed','Arial Narrow','Helvetica Neue',Arial,sans-serif"
BG, PANEL, PANEL2, LINE, TEXT, MUTED, DIM, ACCENT = (
    "#07090d", "#10141b", "#161b24", "#232a36", "#eef2f7", "#8b95a7", "#5b6576", "#c6f432")


def app_password():
    if os.environ.get("GMAIL_APP_PASSWORD"):
        return os.environ["GMAIL_APP_PASSWORD"].replace(" ", "")
    result = subprocess.run(
        ["security", "find-generic-password", "-a", SENDER, "-s", KEYCHAIN_SERVICE, "-w"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"No Gmail app password found in Keychain. Add it with:\n"
                 f"  security add-generic-password -a {SENDER} -s {KEYCHAIN_SERVICE} -w")
    return result.stdout.strip().replace(" ", "")


def esc(s):
    return html.escape(str(s or ""))


def comp_style(c):
    c = c.lower()
    if any(k in c for k in ("champions", "europa", "conference")):
        return "#10225c", "#b9c8ff"
    if any(k in c for k in ("cup", "copa", "kupa", "shield")):
        return "#3a2a08", "#ffd27a"
    return "#1e2532", "#c3cad6"


def kick_cell(m):
    if "POSTPONED" in m["status"] or "CANCELED" in m["status"]:
        return f'<div style="font-family:{DISPLAY};font-weight:700;font-size:15px;color:{MUTED}">{esc(m["statusText"] or "PPD")}</div>'
    if not m["timeKnown"]:
        return (f'<div style="font-family:{DISPLAY};font-weight:700;font-size:18px;color:{MUTED}">TBD</div>'
                f'<div style="font-size:10px;font-weight:600;color:{MUTED};letter-spacing:.06em">TIME</div>')
    t, ap = pretty_time(m).split(" ")
    return (f'<div style="font-family:{DISPLAY};font-weight:700;font-size:26px;line-height:1;color:{TEXT}">{t}</div>'
            f'<div style="font-size:10px;font-weight:600;color:{MUTED};letter-spacing:.06em;margin-top:3px">{ap} ET</div>')


def side_row(s, ha):
    weight, color = ("700", TEXT) if s["mine"] else ("500", MUTED)
    return f"""
      <tr>
        <td width="30" style="padding:3px 0;vertical-align:middle"><img src="{esc(s['logo'])}" width="24" height="24" alt="" style="display:block;border:0"></td>
        <td style="padding:3px 0;vertical-align:middle;font-size:15px;font-weight:{weight};color:{color}">{esc(s['name'])}</td>
        <td align="right" style="padding:3px 0;vertical-align:middle;font-size:10px;font-weight:700;letter-spacing:.06em;color:{DIM}">{ha}</td>
      </tr>"""


def match_card(m):
    mine = [s["id"] for s in (m["home"], m["away"]) if s["mine"]]
    big = len(mine) == 2
    c1 = TEAM_COLOR.get(mine[0], ACCENT) if mine else ACCENT
    c2 = TEAM_COLOR.get(mine[1], c1) if big else c1
    bg, fg = comp_style(m["competition"])
    pills = (f'<span style="display:inline-block;margin:0 4px 0 0;padding:3px 8px;border-radius:999px;background:{ACCENT};color:#0b0f05;'
             f'font-size:10px;font-weight:700;letter-spacing:.05em">★ BIG MATCH</span>') if big else ""
    pills += (f'<span style="display:inline-block;padding:3px 8px;border-radius:999px;background:{bg};color:{fg};'
              f'font-size:10px;font-weight:700;letter-spacing:.05em;text-transform:uppercase">{esc(m["competition"])}</span>')
    where = esc(m["venue"]) + (f", {esc(m['city'])}" if m["city"] else "")
    tv = "".join(
        f'<span style="display:inline-block;margin:2px 4px 0 0;padding:1px 6px;border:1px solid {LINE};border-radius:5px;'
        f'font-size:11px;font-weight:600;color:#c3cad6">{esc(t)}</span>' for t in m["tv"]
    ) or f'<span style="color:{MUTED}">Not listed yet</span>'
    return f"""
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:separate;margin:0 0 10px;background:{PANEL};border:1px solid {LINE};border-radius:16px">
    <tr>
      <td width="4" style="width:4px;padding:0;border-radius:16px 0 0 16px;background:{c1};background-image:linear-gradient({c1} 50%,{c2} 50%)"></td>
      <td width="70" align="center" style="width:70px;padding:14px 4px;background:{PANEL2};border-right:1px solid {LINE};vertical-align:middle">{kick_cell(m)}</td>
      <td style="padding:12px 14px;vertical-align:top">
        <div style="margin-bottom:8px">{pills}</div>
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0">{side_row(m["home"], "HOME")}{side_row(m["away"], "AWAY")}</table>
        <div style="margin-top:9px;padding-top:9px;border-top:1px dashed {LINE};font-size:12.5px;line-height:1.6;color:{MUTED}">
          📍 {where}<br>📺 {tv}
        </div>
      </td>
    </tr>
  </table>"""


def build_message(friday, matches, errors=()):
    games = weekend_matches(matches, friday)
    label = weekend_label(friday)
    playing = {s["id"] for m in games for s in (m["home"], m["away"])}
    off = [t for t in TEAMS if t["id"] not in playing]
    big = [m for m in games if m["home"]["mine"] and m["away"]["mine"]]

    # ----- plain text -----
    text = [f"Weekend soccer: {label}", ""]
    for d in range(3):
        day = friday + timedelta(days=d)
        dm = [m for m in games if m["date"] == day.isoformat()]
        if not dm:
            continue
        text.append(day.strftime("%A, %B %-d").upper())
        for m in dm:
            text.append(f"  {pretty_time(m)} ET  {m['home']['name']} vs {m['away']['name']}  ({m['competition']})")
            text.append(f"      {m['venue']}, {m['city']}" + (f"  ·  TV: {', '.join(m['tv'])}" if m["tv"] else ""))
        text.append("")
    if not games:
        text.append("None of your teams play this weekend.")
    if off:
        text.append("No match: " + ", ".join(t["name"] for t in off))
    text.append(f"\n{SITE_URL}")

    # ----- HTML -----
    days_html = ""
    for d in range(3):
        day = friday + timedelta(days=d)
        dm = [m for m in games if m["date"] == day.isoformat()]
        if not dm:
            continue
        days_html += f"""
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:22px 0 8px">
    <tr>
      <td style="font-family:{DISPLAY};font-weight:800;font-size:26px;line-height:1;text-transform:uppercase;color:{TEXT};letter-spacing:.01em">
        {day.strftime('%A')} <span style="font-family:{FONT};font-weight:400;font-size:13px;text-transform:none;color:{MUTED}">&nbsp;{day.strftime('%B %-d')}</span>
      </td>
      <td align="right" style="font-size:12px;color:{DIM}">{len(dm)} {'match' if len(dm) == 1 else 'matches'}</td>
    </tr>
  </table>
  {''.join(match_card(m) for m in dm)}"""

    if not games:
        days_html = f"""
  <div style="margin:22px 0;padding:36px 16px;text-align:center;border:1px dashed {LINE};border-radius:16px;color:{MUTED}">
    <div style="font-family:{DISPLAY};font-weight:800;font-size:24px;text-transform:uppercase;color:{TEXT}">No matches</div>
    None of your teams play this weekend.
  </div>"""

    off_html = ""
    if off and games:
        off_html = (f'<div style="margin-top:14px;padding:12px 14px;border-radius:14px;background:{PANEL};border:1px solid {LINE};font-size:13px;color:{MUTED}">'
                    f'<strong style="color:{TEXT}">No match this weekend:</strong> '
                    + " · ".join(f'<img src="{esc(t["logo"])}" width="16" height="16" alt="" style="vertical-align:-3px;border:0;opacity:.6"> {esc(t["short"])}'
                                 for t in off)
                    + "</div>")

    highlight = ""
    if big:
        b = big[0]
        highlight = (f' · <span style="color:{ACCENT}">★ {esc(b["home"]["name"])} vs {esc(b["away"]["name"])}</span>')

    crest_row = "".join(
        f'<img src="{esc(t["logo"])}" width="22" height="22" alt="{esc(t["short"])}" '
        f'style="display:inline-block;margin:0 6px 0 0;border:0;{"" if t["id"] in playing else "opacity:.3"}">'
        for t in TEAMS
    )

    html_body = f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@700;800&display=swap" rel="stylesheet">
</head>
<body style="margin:0;padding:0;background:{BG}">
<div style="background:{BG};padding:0">
<div style="max-width:640px;margin:0 auto;padding:24px 14px 32px;font-family:{FONT};color:{TEXT}">

  <div style="border-radius:20px;padding:22px 20px;background:#0d1117;background-image:radial-gradient(500px 220px at 0% 0%,rgba(198,244,50,.16),transparent 70%),radial-gradient(400px 200px at 100% 0%,rgba(80,140,255,.14),transparent 70%);border:1px solid rgba(255,255,255,.08)">
    <div style="font-family:{DISPLAY};font-weight:800;font-size:34px;line-height:.92;text-transform:uppercase;color:{TEXT}">Weekend<br><span style="color:{ACCENT}">Soccer</span></div>
    <div style="margin-top:12px;font-size:14px;color:#c3cad6"><strong style="color:{TEXT}">{esc(label)}</strong> · {len(games)} {'match' if len(games) == 1 else 'matches'}{highlight}</div>
    <div style="margin-top:12px">{crest_row}</div>
  </div>

  {days_html}
  {off_html}
  {''.join(f'<div style="font-size:12px;color:#ff8a95;margin-top:12px">⚠️ Could not load {esc(e)}</div>' for e in errors)}

  <div style="text-align:center;margin-top:24px">
    <a href="{SITE_URL}" style="display:inline-block;padding:12px 22px;border-radius:12px;background:{ACCENT};color:#0b0f05;font-weight:700;font-size:14px;text-decoration:none">Open Weekend Soccer →</a>
  </div>
  <div style="text-align:center;margin-top:16px;font-size:11px;color:{DIM}">All times Eastern · Every competition · Data from ESPN</div>
</div></div></body></html>"""

    msg = EmailMessage()
    subject = f"⚽ Weekend soccer ({label}): "
    subject += f"{len(games)} {'match' if len(games) == 1 else 'matches'}" if games else "no matches"
    if big:
        subject += f" · {big[0]['home']['name']} vs {big[0]['away']['name']}"
    msg["Subject"] = subject
    msg["From"] = f"Weekend Soccer <{SENDER}>"
    msg["To"] = ", ".join(RECIPIENTS)
    msg.set_content("\n".join(text))
    msg.add_alternative(html_body, subtype="html")
    return msg


def publish_site():
    """Push the refreshed site to GitHub Pages (site/ is its own git repo)."""
    git = ["git", "-C", str(SITE_DIR)]
    if subprocess.run(git + ["remote", "get-url", "origin"], capture_output=True).returncode != 0:
        print("Site not published: no GitHub remote set up yet")
        return
    subprocess.run(git + ["add", "-A"], check=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
        print("Site already up to date")
        return
    subprocess.run(git + ["commit", "-q", "-m", "Update matches"], check=True)
    result = subprocess.run(git + ["push", "-q", "origin", "main"], capture_output=True, text=True)
    print("Published site to GitHub Pages" if result.returncode == 0 else f"Could not publish site: {result.stderr.strip()}")


def main():
    print(f"--- {datetime.now(TZ):%Y-%m-%d %H:%M %Z}")
    weekends = upcoming_weekends(WEEKENDS)
    matches, errors = collect()
    write_site_data(weekends, matches, errors)
    msg = build_message(weekends[0], matches, errors)

    if "--preview" in sys.argv:
        path = "email_preview.html"
        with open(path, "w") as f:
            f.write(msg.get_body(("html",)).get_content())
        print(f"Wrote {path} (not sent). Subject: {msg['Subject']}")
        return

    if not SENDER or not RECIPIENTS:
        sys.exit("No sender/recipients configured (GMAIL_USER / EMAIL_TO, or local_config.json)")
    if "--test" in sys.argv:
        subject = msg["Subject"]
        del msg["Subject"]
        msg["Subject"] = "[Test] " + subject

    recipients = RECIPIENTS
    if "--to" in sys.argv:
        recipients = [sys.argv[sys.argv.index("--to") + 1]]

    password = app_password()
    failed = []
    for recipient in recipients:
        del msg["To"]
        msg["To"] = recipient
        for attempt in range(1, 4):
            try:
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
                    smtp.login(SENDER, password)
                    smtp.send_message(msg)
                print(f"Sent \"{msg['Subject']}\" to {recipient}")
                break
            except (smtplib.SMTPException, OSError) as e:
                print(f"Attempt {attempt} to {recipient} failed: {e}")
                if attempt < 3:
                    time.sleep(30 * attempt)
        else:
            failed.append(recipient)

    if "--publish" in sys.argv:
        publish_site()
    if failed:
        sys.exit(f"Could not send to: {', '.join(failed)}")


if __name__ == "__main__":
    main()
