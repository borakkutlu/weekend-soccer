# Weekend Soccer

Every Thursday at 12:00 PM (noon), emails you the weekend's matches (Friday, Saturday, Sunday) for:

Real Madrid · Arsenal · Manchester United · Manchester City · Liverpool · Chelsea · Fenerbahçe

Each match shows the kickoff time (Eastern), opponent, home/away, competition, stadium and city, and the US TV channels.
Every competition is included (league, cups, Champions League, …). When two of your teams play each other it's marked ★ Big match.

Website / iPhone app: https://borakkutlu.github.io/weekend-soccer/

## How it works

It runs on **GitHub Actions**, so your Mac doesn't need to be on. Every **Thursday at 12:00 PM (noon) Eastern**, GitHub:

1. Fetches the schedules from ESPN for all 7 teams.
2. Emails this weekend's matches to you.
3. Updates the website.

GitHub's scheduled jobs can start a few minutes late, so the workflow starts at 11:30 and waits until noon.
It's rare, but on a very busy day GitHub can start it late enough that the email arrives a bit after 4.

The website also refreshes itself live from ESPN whenever it's open, with live scores during matches,
final scores, kickoff time changes, and tabs for last weekend plus the next 3 weekends. Tap a team crest to show only that team.

## Files

| File | What it does |
|---|---|
| `fetch_matches.py` | Fetches the schedules, prints this weekend's matches, and writes `site/data.js`. Teams are listed in `TEAMS`. |
| `send_email.py` | Fetches and sends the email. |
| `.github/workflows/weekly.yml` | The Thursday schedule on GitHub. |
| `site/` | The website (also the iPhone app), deployed to GitHub Pages. |
| `local_config.json` | Your email addresses, for running it on the Mac. **Never uploaded** (it's in `.gitignore`). |
| `start.command` | Double-click to refresh and open the website locally at http://localhost:8001. |

## Everyday commands

```sh
gh workflow run weekly.yml -R borakkutlu/weekend-soccer                 # send a [Test] email now, from GitHub
gh workflow run weekly.yml -R borakkutlu/weekend-soccer -f test=false   # send the real email now
gh run list -R borakkutlu/weekend-soccer                                # see past runs, and whether they worked

python3 fetch_matches.py            # show this weekend's matches on the Mac (no email)
python3 send_email.py --preview     # build the email into email_preview.html, don't send
```

GitHub emails you if a run fails.

## Changing things

- **Teams:** edit `TEAMS` in `fetch_matches.py`. The id is the ESPN team id (it's in the team's espn.com URL, e.g. `/team/_/id/86/real-madrid`). Then commit and push.
- **Recipients:** update the `EMAIL_TO` secret (comma-separated for several):
  `gh secret set EMAIL_TO -R borakkutlu/weekend-soccer`
- **Time:** edit the two `cron` lines and the `1600` in `.github/workflows/weekly.yml` (cron is UTC).

## iPhone app

Open https://borakkutlu.github.io/weekend-soccer/ in **Safari** → **Share** → **Add to Home Screen**.

## Accounts and safety

- The repo `borakkutlu/weekend-soccer` is public, but it contains **no email addresses or passwords**.
  Commits use your private GitHub "noreply" address.
- Your Gmail address, recipients and Gmail **app password** are stored as encrypted GitHub **secrets**
  (`GMAIL_USER`, `EMAIL_TO`, `GMAIL_APP_PASSWORD`). Nobody can read them back, including you. GitHub only hands them to
  the workflow, and never to workflows from other people's pull requests.
- The app password can only be used to send/read mail. It's not your Google password, and you can revoke it anytime at
  https://myaccount.google.com/apppasswords (then update it in the Keychain and with `gh secret set GMAIL_APP_PASSWORD`).
