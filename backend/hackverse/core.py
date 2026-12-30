"""Rules and helpers shared by every role."""
import secrets
from datetime import datetime, timedelta
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, request, url_for

from .db import TIME_FMT, execute, get_db, now, one, query

TEAM_SIZE = 4
ROLES = ("participant", "organizer", "judge", "admin")
# key, label, weight in percent
CRITERIA = (
    ("innovation", "Innovation", 25),
    ("technical", "Technical execution", 30),
    ("impact", "Real-world impact", 20),
    ("design", "UI / UX", 15),
    ("presentation", "Presentation", 10),
)


def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please log in to continue.", "info")
                return redirect(url_for("auth.login"))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def back(default="main.dashboard", **kwargs):
    return redirect(url_for(default, **kwargs))


def field(name, label, max_len=200, required=True):
    """Read a trimmed form field; raise ValueError with a readable message."""
    value = request.form.get(name, "").strip()
    if required and not value:
        raise ValueError(f"{label} is required.")
    if len(value) > max_len:
        raise ValueError(f"{label} must be at most {max_len} characters.")
    return value


def valid_url(value, host=None):
    try:
        parts = urlsplit(value)
        hostname = (parts.hostname or "").lower()
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or "." not in hostname:
        return False
    if host:
        return hostname in (host, "www." + host) and len(parts.path.strip("/").split("/")) >= 2
    return True


def log(action, user_id=None):
    uid = user_id or (g.user["id"] if g.get("user") else None)
    execute("INSERT INTO activity (user_id, action, created_at) VALUES (?,?,?)", uid, action, now())


def notify(user_ids, message, link=""):
    conn = get_db()
    conn.executemany(
        "INSERT INTO notifications (user_id, message, link, created_at) VALUES (?,?,?,?)",
        [(uid, message, link, now()) for uid in set(user_ids)],
    )
    conn.commit()


def get_hackathon(hid, manage=False):
    h = one("SELECT h.*, u.name AS organizer_name FROM hackathons h "
            "JOIN users u ON u.id = h.organizer_id WHERE h.id = ?", hid)
    if h is None:
        abort(404)
    if manage and not can_manage(h):
        abort(403)
    return h


def can_manage(h):
    u = g.user
    return bool(u) and (u["role"] == "admin" or (u["role"] == "organizer" and h["organizer_id"] == u["id"]))


def phase(h):
    t = now()
    if h["results_published"]:
        return "Completed"
    if t > h["submission_deadline"]:
        return "Judging"
    if t <= h["registration_deadline"]:
        return "Registration open"
    if t < h["start_at"]:
        return "Starting soon"
    return "In progress"


HACKATHON_HOURS = 24


def deadline_for(start_at):
    """Every hackathon lasts exactly 24 hours from its start."""
    return (datetime.strptime(start_at, TIME_FMT) + timedelta(hours=HACKATHON_HOURS)).strftime(TIME_FMT)


def countdown(h):
    """Seconds left, worked out on the server so the browser's time zone cannot skew it."""
    t = datetime.now()
    start = datetime.strptime(h["start_at"], TIME_FMT)
    end = datetime.strptime(h["submission_deadline"], TIME_FMT)
    if t < start:
        state, seconds, label = "waiting", (start - t).total_seconds(), "Hackathon starts in"
    elif t < end:
        state, seconds, label = "running", (end - t).total_seconds(), "Time left to submit"
    else:
        return {"state": "ended", "seconds": 0, "label": "Submission window closed", "text": ""}
    seconds = int(seconds)
    days, rest = divmod(seconds, 86400)
    text = (f"{days}d " if days else "") + f"{rest // 3600:02d}:{rest % 3600 // 60:02d}:{rest % 60:02d}"
    return {"state": state, "seconds": seconds, "label": label, "text": text}


def team_members(team_id):
    return query("SELECT * FROM team_members WHERE team_id = ? ORDER BY position", team_id)


def member_ids(team_id):
    """Accounts to notify for a team: only the leader signs in."""
    return [r["leader_id"] for r in query("SELECT leader_id FROM teams WHERE id = ?", team_id)]


def hackathon_user_ids(hid):
    rows = query("SELECT leader_id AS id FROM teams WHERE hackathon_id = ? "
                 "UNION SELECT a.judge_id FROM assignments a JOIN teams t ON t.id = a.team_id "
                 "WHERE t.hackathon_id = ?", hid, hid)
    return [r["id"] for r in rows]


STATEMENTS_PER_TOPIC = 5


def topics_for(hid):
    """Topics with their statements and, for staff views, the team holding each one."""
    topics = {}
    for r in query("SELECT p.id AS topic_id, p.title, s.id, s.body, t.id AS team_id, t.name AS team, "
                   "t.group_no FROM topics p JOIN statements s ON s.topic_id = p.id "
                   "LEFT JOIN teams t ON t.statement_id = s.id WHERE p.hackathon_id = ? "
                   "ORDER BY p.id, s.id", hid):
        topic = topics.setdefault(r["topic_id"], {"id": r["topic_id"], "title": r["title"], "statements": []})
        topic["statements"].append(dict(r))
    return list(topics.values())


def team_statement(team_id):
    return one("SELECT p.title AS topic, s.body FROM teams t JOIN statements s ON s.id = t.statement_id "
               "JOIN topics p ON p.id = s.topic_id WHERE t.id = ?", team_id)


def leaderboard(hid):
    """Average of judges' weighted totals. Equal scores share a rank."""
    rows = query(
        "SELECT t.id AS team_id, t.name, t.group_no, s.title AS project, "
        "  AVG(e.total) AS score, COUNT(e.judge_id) AS reviews, "
        "  (SELECT COUNT(*) FROM assignments a WHERE a.team_id = t.id) AS assigned "
        "FROM teams t JOIN submissions s ON s.team_id = t.id "
        "LEFT JOIN evaluations e ON e.team_id = t.id "
        "WHERE t.hackathon_id = ? AND t.group_no IS NOT NULL "
        "GROUP BY t.id ORDER BY score IS NULL, score DESC, t.group_no", hid)
    board, rank, last = [], 0, None
    for i, row in enumerate(rows, 1):
        item = dict(row)
        if item["score"] is not None:
            item["score"] = round(item["score"], 2)
            if item["score"] != last:
                rank, last = i, item["score"]
            item["rank"] = rank
        else:
            item["rank"] = None
        board.append(item)
    return board


def certificate_code():
    return "HVC-" + secrets.token_hex(6).upper()


def position_label(position):
    return {1: "Winner", 2: "First Runner-up", 3: "Second Runner-up"}.get(position, "Participant")
