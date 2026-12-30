"""One form registers a whole team: four members, then the leader's password."""
import re

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from .auth import EMAIL_RE, check_new_password, start_session
from .core import TEAM_SIZE, field, get_hackathon, log, notify, team_statement, topics_for
from .db import get_db, now, one, query

bp = Blueprint("registration", __name__)

PHONE_RE = re.compile(r"^\+?[0-9][0-9 -]{8,16}$")


def open_hackathons():
    return query("SELECT id, title FROM hackathons h WHERE results_published = 0 "
                 "AND registration_deadline >= ? AND max_teams > "
                 "(SELECT COUNT(*) FROM teams t WHERE t.hackathon_id = h.id) "
                 "AND EXISTS (SELECT 1 FROM topics p JOIN statements s ON s.topic_id = p.id "
                 "  WHERE p.hackathon_id = h.id AND s.id NOT IN (SELECT statement_id FROM teams)) "
                 "ORDER BY registration_deadline", now())


def read_members(leader):
    """Validate the four member blocks. A logged-in leader's email is fixed to their account."""
    members = []
    for n in range(1, TEAM_SIZE + 1):
        who = f"Member {n}"
        name = field(f"name{n}", f"{who} name", 80)
        if n == 1 and leader:
            email = leader["email"]
        else:
            email = field(f"email{n}", f"{who} email", 120).lower()
        phone = field(f"phone{n}", f"{who} phone number", 18)
        college = field(f"college{n}", f"{who} college", 120)
        if not EMAIL_RE.match(email):
            raise ValueError(f"{who}: enter a valid email address.")
        if not PHONE_RE.match(phone) or not 10 <= sum(c.isdigit() for c in phone) <= 15:
            raise ValueError(f"{who}: enter a valid phone number with 10 to 15 digits.")
        members.append((n, name, email, phone, college))
    if len({m[2] for m in members}) != TEAM_SIZE:
        raise ValueError("Each of the four members needs a different email address.")
    return members


def save_team(leader):
    """Check everything and write the account, team and members in one locked transaction."""
    hid = request.form.get("hackathon_id", type=int)
    if not hid:
        raise ValueError("Choose a hackathon.")
    statement_id = request.form.get("statement_id", type=int)
    if not statement_id:
        raise ValueError("Choose a problem statement.")
    team_name = field("team_name", "Team name", 60)
    members = read_members(leader)
    password_hash = None
    if not leader:
        try:
            password = request.form.get("password", "")
            check_new_password(password)
            if password != request.form.get("confirm_password", ""):
                raise ValueError("The two passwords do not match.")
        except ValueError as err:
            raise PasswordError(str(err))
        password_hash = generate_password_hash(password)

    conn = get_db()
    # Lock the database so two teams can never receive the same number or the last slot.
    conn.execute("BEGIN IMMEDIATE")
    try:
        h = get_hackathon(hid)
        if now() > h["registration_deadline"] or h["results_published"]:
            raise ValueError("Registration for this hackathon has closed.")
        if one("SELECT COUNT(*) c FROM teams WHERE hackathon_id = ?", hid)["c"] >= h["max_teams"]:
            raise ValueError("All team slots for this hackathon are full.")
        if one("SELECT 1 FROM teams WHERE hackathon_id = ? AND name = ?", hid, team_name):
            raise ValueError("That team name is taken.")
        if not one("SELECT 1 FROM statements s JOIN topics p ON p.id = s.topic_id "
                   "WHERE s.id = ? AND p.hackathon_id = ?", statement_id, hid):
            raise ValueError("Choose a problem statement from the selected hackathon.")
        # Checked inside the lock (and enforced by the database): first team to register wins.
        if one("SELECT 1 FROM teams WHERE statement_id = ?", statement_id):
            raise ValueError("Another team has already taken that problem statement. Choose a different one.")
        marks = ",".join("?" * TEAM_SIZE)
        # Deliberately vague: the form must not tell anyone who else has registered.
        if one(f"SELECT 1 FROM team_members m JOIN teams t ON t.id = m.team_id "
               f"WHERE t.hackathon_id = ? AND m.email IN ({marks})", hid, *[m[2] for m in members]):
            raise ValueError("These member details cannot be used for this hackathon. "
                             "Check the email addresses or contact the organizer.")
        if leader:
            uid = leader["id"]
        else:
            _n, name, email, _phone, college = members[0]
            if one("SELECT 1 FROM users WHERE email = ?", email):
                raise ValueError("The team leader email cannot be used for a new account. "
                                 "If it is yours, log in first and then register the team.")
            uid = conn.execute(
                "INSERT INTO users (name, email, password_hash, role, college, created_at) "
                "VALUES (?,?,?,'participant',?,?)", (name, email, password_hash, college, now())).lastrowid
        group_no = f"HV{h['start_at'][:4]}-{h['id']:02d}-G{h['next_group']:03d}"
        tid = conn.execute(
            "INSERT INTO teams (hackathon_id, name, leader_id, group_no, statement_id, registered_at, "
            "created_at) VALUES (?,?,?,?,?,?,?)",
            (hid, team_name, uid, group_no, statement_id, now(), now())).lastrowid
        conn.executemany("INSERT INTO team_members VALUES (?,?,?,?,?,?)", [(tid, *m) for m in members])
        conn.execute("UPDATE hackathons SET next_group = next_group + 1 WHERE id = ?", (hid,))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return h, tid, uid, team_name, group_no


class PasswordError(ValueError):
    """A problem on the second step of the form."""


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user and g.user["role"] != "participant":
        flash("Only participants register teams. Log out to use this form.", "info")
        return redirect(url_for("main.dashboard"))
    leader, step, error = g.user, 1, None
    if request.method == "POST":
        try:
            h, tid, uid, team_name, group_no = save_team(leader)
        except ValueError as err:
            error, step = str(err), 2 if isinstance(err, PasswordError) else 1
        else:
            if not leader:
                start_session(uid)
            notify([uid], f"Team '{team_name}' is registered for {h['title']}. "
                   f"Registration number: {group_no}", url_for("participant.team", tid=tid))
            log(f"Registered team '{team_name}' as {group_no}", uid)
            return redirect(url_for("registration.success", tid=tid))
    events = open_hackathons()
    groups = [(e["id"], topic) for e in events for topic in topics_for(e["id"])]
    return render_template("register.html", leader=leader, step=step, error=error,
                           events=events, groups=groups,
                           chosen=request.values.get("hackathon_id" if request.method == "POST"
                                                     else "hackathon", type=int))


@bp.route("/register/success/<int:tid>")
def success(tid):
    t = one("SELECT * FROM teams WHERE id = ?", tid)
    if t is None or not g.user or t["leader_id"] != g.user["id"]:
        abort(403)
    return render_template("success.html", t=t, h=get_hackathon(t["hackathon_id"]),
                           statement=team_statement(tid))
