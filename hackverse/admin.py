import csv
import io

from flask import (Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request,
                   url_for)
from werkzeug.security import generate_password_hash

from .auth import check_new_password, create_user
from . import mailer
from .core import ROLES, field, get_hackathon, leaderboard, log, login_required, notify
from .db import execute, get_db, now, one, query
from .organizer import remove_uploads

bp = Blueprint("admin", __name__, url_prefix="/admin")
admin_only = login_required("admin")


@bp.route("/users", methods=["GET", "POST"])
@admin_only
def users():
    if request.method == "POST":
        try:
            role = request.form.get("role")
            if role not in ROLES:
                raise ValueError("Choose a valid role.")
            email = field("email", "Email", 120)
            create_user(field("name", "Name", 80), email, request.form.get("password", ""), role,
                        field("college", "College", 120, required=False))
        except ValueError as err:
            flash(str(err), "error")
        else:
            log(f"Created {role} account {email}")
            flash("Account created.", "success")
        return redirect(url_for("admin.users"))
    q = request.args.get("q", "").strip()
    rows = query("SELECT * FROM users WHERE name LIKE ? OR email LIKE ? OR role = ? ORDER BY id",
                 f"%{q}%", f"%{q}%", q)
    return render_template("admin_users.html", users=rows, roles=ROLES, q=q)


def has_history(uid):
    return any(one(f"SELECT 1 FROM {table} WHERE {col} = ?", uid) for table, col in (
        ("teams", "leader_id"), ("assignments", "judge_id"), ("hackathons", "organizer_id"),
        ("certificates", "leader_id")))


@bp.post("/users/<int:uid>")
@admin_only
def update_user(uid):
    user = one("SELECT * FROM users WHERE id = ?", uid)
    if user is None:
        abort(404)
    action = request.form.get("action")
    if uid == g.user["id"]:
        flash("You cannot change your own account here. Use Profile to change your password.", "error")
    elif action == "toggle":
        execute("UPDATE users SET active = 1 - active, session_version = session_version + 1 "
                "WHERE id = ?", uid)
        log(f"{'Disabled' if user['active'] else 'Enabled'} account {user['email']}")
        flash("Account status updated.", "success")
    elif action == "role":
        role = request.form.get("role")
        if role not in ROLES:
            abort(400)
        if role != user["role"] and has_history(uid):
            flash("This user already has teams or events, so the role cannot change.", "error")
        else:
            execute("UPDATE users SET role = ? WHERE id = ?", role, uid)
            log(f"Changed role of {user['email']} to {role}")
            flash("Role updated.", "success")
    elif action == "reset":
        password = request.form.get("password", "")
        try:
            check_new_password(password)
        except ValueError as err:
            flash(str(err), "error")
        else:
            execute("UPDATE users SET password_hash = ?, session_version = session_version + 1 "
                    "WHERE id = ?", generate_password_hash(password), uid)
            log(f"Reset password of {user['email']}")
            flash("Password reset.", "success")
    else:
        abort(400)
    return redirect(url_for("admin.users"))


@bp.post("/hackathons/<int:hid>/delete")
@admin_only
def delete_hackathon(hid):
    h = get_hackathon(hid)
    if request.form.get("confirm", "").strip() != h["title"]:
        flash("Type the exact hackathon title to confirm deletion.", "error")
        return redirect(url_for("organizer.manage", hid=hid))
    stored = [r["stored_name"] for r in query(
        "SELECT f.stored_name FROM files f JOIN teams t ON t.id = f.team_id WHERE t.hackathon_id = ?", hid)]
    conn = get_db()
    conn.execute("DELETE FROM submissions WHERE team_id IN "
                 "(SELECT id FROM teams WHERE hackathon_id = ?)", (hid,))
    conn.execute("DELETE FROM hackathons WHERE id = ?", (hid,))
    conn.commit()
    remove_uploads(stored)
    log(f"Deleted hackathon '{h['title']}'")
    flash("Hackathon deleted.", "info")
    return redirect(url_for("main.dashboard"))


@bp.route("/activity")
@admin_only
def activity():
    rows = query("SELECT a.*, u.name, u.role FROM activity a LEFT JOIN users u ON u.id = a.user_id "
                 "ORDER BY a.id DESC LIMIT 300")
    return render_template("admin_activity.html", rows=rows)


REPORT_SQL = (
    "SELECT h.id, h.title, "
    "(SELECT COUNT(*) FROM teams t WHERE t.hackathon_id=h.id AND group_no IS NOT NULL) AS teams, "
    "(SELECT COUNT(*) FROM team_members m JOIN teams t ON t.id=m.team_id "
    "  WHERE t.hackathon_id=h.id AND t.group_no IS NOT NULL) AS participants, "
    "(SELECT COUNT(*) FROM statements s JOIN topics p ON p.id=s.topic_id WHERE p.hackathon_id=h.id) AS statements, "
    "(SELECT COUNT(*) FROM submissions s JOIN teams t ON t.id=s.team_id WHERE t.hackathon_id=h.id) AS projects, "
    "(SELECT COUNT(*) FROM evaluations e JOIN teams t ON t.id=e.team_id WHERE t.hackathon_id=h.id) AS evaluations "
    "FROM hackathons h ORDER BY h.id")


@bp.route("/reports")
@admin_only
def reports():
    roles = query("SELECT role, COUNT(*) AS total, SUM(active) AS active FROM users GROUP BY role")
    return render_template("admin_reports.html", rows=query(REPORT_SQL), roles=roles)


def safe_cell(value):
    """Stop spreadsheet programs from running user text as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def csv_response(name, header, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([[safe_cell(v) for v in row] for row in rows])
    return Response("﻿" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={name}"})


@bp.route("/reports/summary.csv")
@admin_only
def summary_csv():
    rows = query(REPORT_SQL)
    return csv_response("hackverse-summary.csv", rows[0].keys() if rows else ["id"], rows)


@bp.route("/reports/<int:hid>.csv")
@admin_only
def event_csv(hid):
    get_hackathon(hid)
    keys = ("rank", "group_no", "name", "project", "score", "reviews", "assigned")
    return csv_response(f"hackathon-{hid}-scores.csv", keys,
                        [[r[k] for k in keys] for r in leaderboard(hid)])


@bp.route("/email", methods=["GET", "POST"])
@admin_only
def email():
    """Write a message; each member of the chosen team(s) receives it at their email address."""
    if request.method == "POST":
        try:
            audience = request.form.get("audience", "")
            subject = field("subject", "Subject", 120)
            body = field("body", "Message", 5000)
            if audience[:1] == "h" and audience[1:].isdigit():
                h = get_hackathon(int(audience[1:]))
                teams = query("SELECT * FROM teams WHERE hackathon_id = ? AND group_no IS NOT NULL "
                              "ORDER BY group_no", h["id"])
                label = f"All teams: {h['title']}"
            elif audience[:1] == "t" and audience[1:].isdigit():
                teams = query("SELECT * FROM teams WHERE id = ? AND group_no IS NOT NULL", int(audience[1:]))
                if not teams:
                    raise ValueError("Choose a registered team.")
                h = get_hackathon(teams[0]["hackathon_id"])
                label = f"Team {teams[0]['group_no']}: {teams[0]['name']}"
            else:
                raise ValueError("Choose who should receive the message.")
            if not teams:
                raise ValueError("There are no registered teams in that hackathon yet.")
        except ValueError as err:
            flash(str(err), "error")
            return redirect(url_for("admin.email"))
        conn = get_db()
        mid = conn.execute("INSERT INTO messages (author_id, hackathon_id, audience, subject, body, "
                           "created_at) VALUES (?,?,?,?,?,?)",
                           (g.user["id"], h["id"], label, subject, body, now())).lastrowid
        for t in teams:
            conn.executemany(
                "INSERT INTO outbox (message_id, to_name, to_email, team_name, group_no) VALUES (?,?,?,?,?)",
                [(mid, m["name"], m["email"], t["name"], t["group_no"])
                 for m in query("SELECT name, email FROM team_members WHERE team_id = ? ORDER BY position",
                                t["id"])])
        conn.commit()
        notify([t["leader_id"] for t in teams], f"Message from the administrator: {subject}",
               url_for("main.notifications"))
        log(f"Sent message '{subject}' to {label}")
        mailer.queue_delivery(current_app._get_current_object(), mid)
        flash("Message saved and sent to the team notifications. Check its status below.", "success")
        return redirect(url_for("admin.email_detail", mid=mid))
    hackathons = []
    for h in query("SELECT id, title FROM hackathons ORDER BY id DESC"):
        hackathons.append(dict(h, teams=query(
            "SELECT id, name, group_no FROM teams WHERE hackathon_id = ? AND group_no IS NOT NULL "
            "ORDER BY group_no", h["id"])))
    messages = query(
        "SELECT x.*, "
        " (SELECT COUNT(*) FROM outbox o WHERE o.message_id = x.id AND o.status = 'sent') AS sent,"
        " (SELECT COUNT(*) FROM outbox o WHERE o.message_id = x.id AND o.status = 'failed') AS failed,"
        " (SELECT COUNT(*) FROM outbox o WHERE o.message_id = x.id AND o.status IN ('queued','unsent')) AS waiting "
        "FROM messages x ORDER BY x.id DESC LIMIT 100")
    return render_template("admin_email.html", hackathons=hackathons, messages=messages,
                           configured=mailer.settings(current_app) is not None,
                           settings_file=mailer.settings_path(current_app))


@bp.route("/email/<int:mid>")
@admin_only
def email_detail(mid):
    x = one("SELECT * FROM messages WHERE id = ?", mid)
    if x is None:
        abort(404)
    rows = query("SELECT * FROM outbox WHERE message_id = ? ORDER BY id", mid)
    return render_template("admin_email_detail.html", x=x, rows=rows,
                           retry=any(r["status"] != "sent" for r in rows),
                           configured=mailer.settings(current_app) is not None)


@bp.post("/email/<int:mid>/retry")
@admin_only
def email_retry(mid):
    if one("SELECT 1 FROM messages WHERE id = ?", mid) is None:
        abort(404)
    mailer.queue_delivery(current_app._get_current_object(), mid)
    flash("Sending again. Refresh this page in a moment to see the result.", "info")
    return redirect(url_for("admin.email_detail", mid=mid))
