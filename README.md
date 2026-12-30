# HackVerse: Hackathon Management System

HackVerse is a web-based platform that lets a college run a hackathon from start to finish. Team leaders register a team of four in a single form, choose a problem statement that no other team has taken, and submit a GitHub link and a project zip during a 24-hour window with a live countdown. Judges score only their assigned teams on a five-criterion rubric. Only the administrator publishes results, which freezes the leaderboard and creates certificates that anyone can verify online with a unique code. The administrator can also email all members of selected teams.

This repository is the capstone submission of the project: the working system is in `backend/` and `frontend/web/`, the report sections are in `docs/`, and the presentation is in `ppt/`. The project has no machine-learning component, so `ml/` holds only a note saying so.

**Tech stack:** Python 3, Flask, SQLite, Jinja templates, vanilla JavaScript, reportlab (PDF certificates).
**Roles:** participant (team leader), organizer, judge, administrator.

## Repository layout

| Folder | Contents |
|---|---|
| `backend/` | Flask application, SQLite schema, tests, `run.py`, `seed.py`, `create_admin.py` |
| `frontend/web/` | HTML templates (`templates/`), CSS and JavaScript (`static/`) |
| `docs/` | The 14 report sections (`01-INTRODUCTION.md` to `14-CONCLUSION-AND-FUTURE-SCOPE.md`), `diagrams/` and `screens/` |
| `ml/` | Not used |
| `ppt/` | Presentation |

## Run it (Windows)

```
cd backend
python -m venv ..\.venv
..\.venv\Scripts\python -m pip install -r requirements.txt
..\.venv\Scripts\python seed.py
..\.venv\Scripts\python run.py
```

Open http://127.0.0.1:5000. Demo accounts (password `Demo@1234`): `admin@hackverse.test`, `organizer@hackverse.test`, `judge1@hackverse.test`, `student1@hackverse.test`.
For a real installation skip `seed.py` and run `python create_admin.py`.

## Tests

```
cd backend
python -m unittest discover tests
```

## Secrets

Never commit `.env`, `instance/`, `mail.json` or any `.db` file. They are listed in `.gitignore`.
