"""Event creation, deadlines, problem statements, judge assignment and results."""
from datetime import datetime

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .core import (STATEMENTS_PER_TOPIC, deadline_for, team_statement, topics_for, certificate_code, field, get_hackathon, hackathon_user_ids, leaderboard, log,
                   login_required, member_ids, notify, team_members)
from .db import TIME_FMT, execute, get_db, now, one, query

bp = Blueprint("organizer", __name__)
staff = login_required("organizer", "admin")


def to_manage(hid):
    return redirect(url_for("organizer.manage", hid=hid))


def read_event_form():
    data = {
        "title": field("title", "Title", 120),
        "description": field("description", "Description", 3000),
        "venue": field("venue", "Venue", 120),
    }
    for key, label in (("start_at", "Start time"), ("registration_deadline", "Registration deadline")):
        value = field(key, label, 16)
        try:
            data[key] = datetime.strptime(value, TIME_FMT).strftime(TIME_FMT)
        except ValueError:
            raise ValueError(f"{label} is not a valid date and time.")
    # The hackathon always runs for 24 hours; submissions close when the 24 hours end.
    data["submission_deadline"] = deadline_for(data["start_at"])
    if data["registration_deadline"] > data["submission_deadline"]:
        raise ValueError("Registration must close before the hackathon ends.")
    data["max_teams"] = request.form.get("max_teams", type=int)
    if not data["max_teams"] or not 1 <= data["max_teams"] <= 999:
        raise ValueError("Maximum teams must be between 1 and 999.")
    data["live_leaderboard"] = 1 if request.form.get("live_leaderboard") else 0
    return data


@bp.route("/hackathons/new", methods=["GET", "POST"])
@staff
def create():
    if request.method == "POST":
        try:
            data = read_event_form()
            if data["submission_deadline"] <= now():
                raise ValueError("The hackathon must finish in the future: choose a later start time.")
        except ValueError as err:
            flash(str(err), "error")
        else:
            data.update(organizer_id=g.user["id"], created_at=now())
            hid = execute(f"INSERT INTO hackathons ({','.join(data)}) VALUES ({','.join('?' * len(data))})",
                          *data.values())
            notify([r["id"] for r in query("SELECT id FROM users WHERE role='participant' AND active=1")],
                   f"New hackathon open: {data['title']}", url_for("main.hackathon", hid=hid))
            log(f"Created hackathon '{data['title']}'")
            flash("Hackathon created. Add a topic with problem statements so teams can register.", "success")
            return to_manage(hid)
    return render_template("event_form.html", h=None, values=request.form)


@bp.route("/hackathons/<int:hid>/edit", methods=["GET", "POST"])
@staff
def edit(hid):
    h = get_hackathon(hid, manage=True)
    if h["results_published"]:
        flash("Results are published, so this event is locked.", "error")
        return to_manage(hid)
    if request.method == "POST":
        try:
            data = read_event_form()
            judged = one("SELECT 1 FROM evaluations e JOIN teams t ON t.id = e.team_id "
                         "WHERE t.hackathon_id = ?", hid)
            if judged and data["submission_deadline"] != h["submission_deadline"]:
                raise ValueError("Judging has started, so the start time can no longer change.")
        except ValueError as err:
            flash(str(err), "error")
        else:
            execute(f"UPDATE hackathons SET {','.join(k + '=?' for k in data)} WHERE id = ?",
                    *data.values(), hid)
            changed = any(data[k] != h[k] for k in ("start_at", "registration_deadline",
                                                    "submission_deadline"))
            if changed:
                notify(hackathon_user_ids(hid), f"Dates changed for {data['title']}. Check the new deadlines.",
                       url_for("main.hackathon", hid=hid))
            log(f"Updated hackathon '{data['title']}'")
            flash("Changes saved.", "success")
            return to_manage(hid)
    return render_template("event_form.html", h=h, values=request.form or h)


@bp.route("/hackathons/<int:hid>/manage")
@staff
def manage(hid):
    h = get_hackathon(hid, manage=True)
    teams = []
    for t in query("SELECT t.*, s.title AS project, s.github_url, s.demo_url, "
                   "(SELECT f.id FROM files f WHERE f.team_id = t.id AND f.kind = 'zip') AS zip_id "
                   "FROM teams t LEFT JOIN submissions s ON s.team_id = t.id "
                   "WHERE t.hackathon_id = ? ORDER BY t.group_no IS NULL, t.group_no, t.id", hid):
        item = dict(t)
        item["members"] = team_members(t["id"])
        item["statement"] = team_statement(t["id"])
        item["judges"] = query(
            "SELECT u.id, u.name, e.total FROM assignments a JOIN users u ON u.id = a.judge_id "
            "LEFT JOIN evaluations e ON e.judge_id = a.judge_id AND e.team_id = a.team_id "
            "WHERE a.team_id = ? ORDER BY u.name", t["id"])
        teams.append(item)
    judges = query("SELECT id, name FROM users WHERE role = 'judge' AND active = 1 ORDER BY name")
    return render_template("manage.html", h=h, teams=teams, topics=topics_for(hid), per_topic=STATEMENTS_PER_TOPIC, judges=judges,
                           blockers=publish_blockers(h))


@bp.post("/hackathons/<int:hid>/topics")
@staff
def add_topic(hid):
    h = get_hackathon(hid, manage=True)
    try:
        if h["results_published"]:
            raise ValueError("Results are published, so this event is locked.")
        title = field("topic", "Topic", 80)
        bodies = [field(f"statement{n}", f"Problem statement {n}", 300)
                  for n in range(1, STATEMENTS_PER_TOPIC + 1)]
        if len({b.lower() for b in bodies}) != len(bodies):
            raise ValueError("The problem statements in a topic must be different.")
        if one("SELECT 1 FROM topics WHERE hackathon_id = ? AND title = ?", hid, title):
            raise ValueError("This hackathon already has a topic with that name.")
    except ValueError as err:
        flash(str(err), "error")
    else:
        conn = get_db()
        topic_id = conn.execute("INSERT INTO topics (hackathon_id, title) VALUES (?,?)",
                                (hid, title)).lastrowid
        conn.executemany("INSERT INTO statements (topic_id, body) VALUES (?,?)",
                         [(topic_id, b) for b in bodies])
        conn.commit()
        log(f"Added topic '{title}' to '{h['title']}'")
        flash("Topic and problem statements added.", "success")
    return to_manage(hid)


@bp.post("/topics/<int:topic_id>/delete")
@staff
def delete_topic(topic_id):
    topic = one("SELECT * FROM topics WHERE id = ?", topic_id)
    if topic is None:
        abort(404)
    h = get_hackathon(topic["hackathon_id"], manage=True)
    # One statement does the check and the delete, so a team cannot slip in between.
    conn = get_db()
    deleted = 0
    if not h["results_published"]:
        deleted = conn.execute(
            "DELETE FROM topics WHERE id = ? AND NOT EXISTS (SELECT 1 FROM statements s "
            "JOIN teams t ON t.statement_id = s.id WHERE s.topic_id = ?)", (topic_id, topic_id)).rowcount
        conn.commit()
    if deleted:
        log(f"Deleted topic '{topic['title']}' from '{h['title']}'")
        flash("Topic deleted.", "info")
    else:
        flash("This topic cannot be deleted because a team has taken one of its statements.", "error")
    return to_manage(h["id"])


def add_assignment(judge_id, team, title):
    if one("SELECT 1 FROM assignments WHERE judge_id = ? AND team_id = ?", judge_id, team["id"]):
        return False
    execute("INSERT INTO assignments VALUES (?,?)", judge_id, team["id"])
    notify([judge_id], f"You were assigned to review {team['group_no']} in {title}.",
           url_for("main.dashboard"))
    return True


@bp.post("/hackathons/<int:hid>/assign")
@staff
def assign(hid):
    h = get_hackathon(hid, manage=True)
    if h["results_published"]:
        flash("Results are published, so this event is locked.", "error")
        return to_manage(hid)
    judge = one("SELECT id, name FROM users WHERE id = ? AND role = 'judge' AND active = 1",
                request.form.get("judge_id", type=int))
    target = request.form.get("team_id", "")
    teams = query("SELECT * FROM teams WHERE hackathon_id = ? AND group_no IS NOT NULL "
                  "AND (? = 'all' OR CAST(id AS TEXT) = ?)", hid, target, target)
    if judge is None or not teams:
        flash("Choose a judge and a registered team.", "error")
    else:
        added = sum(add_assignment(judge["id"], t, h["title"]) for t in teams)
        log(f"Assigned judge {judge['name']} to {added} team(s) in '{h['title']}'")
        flash(f"{judge['name']} assigned to {added} new team(s).", "success")
    return to_manage(hid)


@bp.post("/teams/<int:tid>/unassign/<int:jid>")
@staff
def unassign(tid, jid):
    t = one("SELECT * FROM teams WHERE id = ?", tid)
    if t is None:
        abort(404)
    h = get_hackathon(t["hackathon_id"], manage=True)
    if h["results_published"]:
        flash("Results are published, so this event is locked.", "error")
    else:
        execute("DELETE FROM assignments WHERE judge_id = ? AND team_id = ?", jid, tid)
        log(f"Removed a judge from {t['group_no']}")
        flash("Judge removed, along with any score they gave this team.", "info")
    return to_manage(h["id"])


@bp.post("/teams/<int:tid>/delete")
@staff
def delete_team(tid):
    t = one("SELECT * FROM teams WHERE id = ?", tid)
    if t is None:
        abort(404)
    h = get_hackathon(t["hackathon_id"], manage=True)
    if h["results_published"]:
        flash("Results are published, so this event is locked.", "error")
    else:
        ids = member_ids(tid)
        stored = [f["stored_name"] for f in query("SELECT stored_name FROM files WHERE team_id = ?", tid)]
        conn = get_db()
        conn.execute("DELETE FROM submissions WHERE team_id = ?", (tid,))  # before its problem
        conn.execute("DELETE FROM teams WHERE id = ?", (tid,))
        conn.commit()
        remove_uploads(stored)
        notify(ids, f"Team '{t['name']}' was removed from {h['title']} by the organizer.")
        log(f"Removed team '{t['name']}' from '{h['title']}'")
        flash("Team removed.", "info")
    return to_manage(h["id"])


def remove_uploads(names):
    import os
    from flask import current_app
    for name in names:
        path = os.path.join(current_app.config["UPLOAD_DIR"], name)
        if os.path.exists(path):
            os.remove(path)


def publish_blockers(h):
    if h["results_published"]:
        return []
    blockers = []
    if now() <= h["submission_deadline"]:
        blockers.append("The submission deadline has not passed yet.")
    board = leaderboard(h["id"])
    if not board:
        blockers.append("No projects have been submitted.")
    for row in board:
        if row["assigned"] == 0:
            blockers.append(f"{row['group_no']} has no judge assigned.")
        elif row["reviews"] < row["assigned"]:
            blockers.append(f"{row['group_no']} is waiting for {row['assigned'] - row['reviews']} score(s).")
    return blockers


@bp.post("/hackathons/<int:hid>/publish")
@login_required("admin")  # only the administrator creates certificates and publishes
def publish(hid):
    h = get_hackathon(hid, manage=True)
    blockers = publish_blockers(h)
    if h["results_published"] or blockers:
        flash(blockers[0] if blockers else "Results are already published.", "error")
        return to_manage(hid)
    board = leaderboard(hid)
    conn = get_db()
    for row in board:
        leader = member_ids(row["team_id"])[0]
        for m in team_members(row["team_id"]):
            conn.execute("INSERT OR IGNORE INTO certificates VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (certificate_code(), hid, leader, m["email"], m["name"], row["name"],
                          row["group_no"], row["rank"], row["score"], now()))
    conn.execute("UPDATE hackathons SET results_published = 1 WHERE id = ?", (hid,))
    conn.commit()
    notify(hackathon_user_ids(hid), f"Results are out for {h['title']}! Certificates are ready.",
           url_for("main.board", hid=hid))
    log(f"Published results of '{h['title']}'")
    flash("Results published and certificates generated.", "success")
    return to_manage(hid)
