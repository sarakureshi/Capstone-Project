# HackVerse

An online hackathon management platform for participants, organizers, judges and administrators.

Built with Python, Flask, SQLite, HTML/CSS and a little JavaScript.

## Run it

Needs Python 3.9 or newer.

```bash
cd hackverse
python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate
pip install -r requirements.txt
python seed.py        # optional: loads demo data
python run.py
```

Open http://127.0.0.1:5000

## Demo accounts (created by seed.py)

Password for all of them: `Demo@1234`

| Role | Email |
|---|---|
| Admin | admin@hackverse.test |
| Organizer | organizer@hackverse.test |
| Judges | judge1@hackverse.test, judge2@hackverse.test |
| Team leaders | student1, student5, student9, student13 (@hackverse.test) |

The demo data has three events:

* **CodeSprint 2026** – open for registration. Use **Sign Up** to register a team.
* **Smart Campus Challenge** – in judging. `judge2` still has one team to score; after that the **admin** can publish.
* **HealthHack 2026** – completed, with results and certificates (`student1` leads the winning team).

For real use, delete the `instance` folder, skip `seed.py`, and run `python create_admin.py`.

## Workflow

1. The admin creates organizer and judge accounts. Participants sign up themselves.
2. The organizer creates a hackathon, sets the registration deadline and start time (the hackathon
   always lasts **24 hours** from its start) and adds topics, each with five
   problem statements. Registration opens once a statement is available.
3. The team leader fills in one **Sign Up** form: hackathon, problem statement, team name and
   all four members
   (name, email, phone, college), then sets a password.
4. The team is saved and receives a unique registration number such as `HV2026-01-G001`.
   Only the leader has a login.
5. A live countdown on the team dashboard shows the time until the start, then the 24 hours left.
   While it runs the team leader submits the **GitHub link** and the **project zip file**
   (both required; the demo link is optional).
6. The organizer assigns judges. Judges, the organizer and the admin can open each team's GitHub link
   and download its zip (judges only for the teams assigned to them). Judging opens when the 24 hours end.
7. When every assigned score is in, only the **admin** publishes the results, which freezes the
   leaderboard and creates the certificates. The organizer sees the status.
8. The admin can write a message to one team or to all teams (**Messages** in the menu). It is emailed
   to all four members and shown as a notification to the team leader.

## Sending email

The website sends email through your own mail account (SMTP). Until this is set up, messages are saved
and marked **Not sent**; after setting it up press **Send again**. Create `instance/mail.json`:

```json
{"host": "smtp.gmail.com", "port": 587, "user": "you@gmail.com",
 "password": "your-app-password", "from": "you@gmail.com", "security": "starttls"}
```

For Gmail, turn on 2-step verification and create an *App password*; do not use your normal password.
Instead of the file you can set `HV_SMTP_HOST`, `HV_SMTP_PORT`, `HV_SMTP_USER`, `HV_SMTP_PASSWORD`,
`HV_MAIL_FROM` and `HV_SMTP_SECURITY` (`starttls`, `ssl` or `none`). Restart the website afterwards.
Keep `mail.json` private.

## Scoring

Each judge marks five criteria from 0 to 10.

| Criterion | Weight |
|---|---|
| Innovation | 25% |
| Technical execution | 30% |
| Real-world impact | 20% |
| UI / UX | 15% |
| Presentation | 10% |

A judge's total is out of 100. A team's score is the average of its judges' totals.
Equal scores share a rank. Change the weights in `hackverse/core.py` (keep the sum at 100).

## Rules enforced by the server

* Registration closes at its deadline and a registered team cannot be edited.
* A team has exactly four members with different emails.
* An email can appear in only one team per hackathon.
* A problem statement can be taken by only one team (enforced by the database). It becomes
  available again if the organizer deletes that team.
* Participants see only their own team. Error messages do not name other teams or members.
* No project or file changes after the submission deadline.
* Scores and feedback are hidden from teams until results are published.
* The leaderboard is public during judging only if the organizer enables it.
* Each of the four members of a team that submitted a project gets a certificate; the team
  leader downloads them.

## Security

Hashed passwords, CSRF tokens on every form, role and ownership checks, temporary lockout after
repeated wrong passwords, restricted upload types (25 MB limit, random file names), URL checks
and a Content-Security-Policy header.

## Project layout

```
run.py, seed.py, create_admin.py
hackverse/
  __init__.py     app setup and security
  schema.sql      database tables
  core.py         shared rules, 24-hour countdown, leaderboard
  mailer.py       email to teams (SMTP)
  auth.py  registration.py  main.py  participant.py  organizer.py  judge.py  admin.py
  certificate.py  PDF certificates
  templates/  static/
tests/test_flow.py
```

Tests: `python -m unittest discover tests`

## Limitations

* Notifications are shown inside the site. Email is sent only for admin messages, and only once SMTP is set up.
* Password recovery is done by the admin.
* Member emails are not verified, and the form can reveal that an email cannot be used.
* Certificate PDFs support Latin characters only.
* Dates use the server computer's local time.
* `run.py` is a development server. To put the site online, serve `hackverse:create_app()` with a
  production WSGI server (for example Waitress or Gunicorn) over HTTPS, set `HV_HTTPS=1`, and keep
  the `instance` folder on persistent storage.
