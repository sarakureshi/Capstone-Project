"""Public pages, dashboards, leaderboard, notifications, files and certificates."""
import io
import os

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template,
                   request, send_file, send_from_directory, url_for)

from .core import (topics_for, can_manage, field, get_hackathon, hackathon_user_ids, leaderboard, log,
                   login_required, notify, position_label)
from .db import execute, now, one, query

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    events = query("SELECT * FROM hackathons ORDER BY results_published, submission_deadline")
    news = query("SELECT a.*, h.title AS event FROM announcements a "
                 "LEFT JOIN hackathons h ON h.id = a.hackathon_id ORDER BY a.id DESC LIMIT 4")
    return render_template("home.html", events=events, news=news)


@bp.route("/dashboard")
@login_required()
def dashboard():
    uid, role = g.user["id"], g.user["role"]
    data = {"announcements": query(
        "SELECT a.*, h.title AS event FROM announcements a "
        "LEFT JOIN hackathons h ON h.id = a.hackathon_id ORDER BY a.id DESC LIMIT 5")}
    if role == "participant":
        data["teams"] = query(
            "SELECT t.*, h.title AS event, h.results_published, h.submission_deadline, h.start_at "
            "FROM teams t JOIN hackathons h ON h.id = t.hackathon_id "
            "WHERE t.leader_id = ? ORDER BY t.id DESC", uid)
        data["teams"] = [dict(t, sub=one("SELECT * FROM submissions WHERE team_id = ?", t["id"]),
                              zip=one("SELECT * FROM files WHERE team_id = ? AND kind = 'zip'", t["id"]),
                              submit_open=t["start_at"] <= now() <= t["submission_deadline"]
                              and not t["results_published"])
                         for t in data["teams"]]
        data["certificates"] = query(
            "SELECT c.*, h.title AS event FROM certificates c JOIN hackathons h "
            "ON h.id = c.hackathon_id WHERE c.leader_id = ? ORDER BY c.issued_at DESC, c.recipient", uid)
    elif role == "judge":
        data["assigned"] = query(
            "SELECT t.id AS team_id, t.name, t.group_no, h.title AS event, h.submission_deadline, "
            "h.results_published, s.title AS project, s.github_url, "
            "(SELECT f.id FROM files f WHERE f.team_id = t.id AND f.kind = 'zip') AS zip_id, e.total FROM assignments a "
            "JOIN teams t ON t.id = a.team_id JOIN hackathons h ON h.id = t.hackathon_id "
            "LEFT JOIN submissions s ON s.team_id = t.id "
            "LEFT JOIN evaluations e ON e.team_id = a.team_id AND e.judge_id = a.judge_id "
            "WHERE a.judge_id = ? ORDER BY h.results_published, e.total IS NOT NULL, t.group_no", uid)
    else:
        owner = None if role == "admin" else uid
        data["events"] = query(
            "SELECT h.*, "
            " (SELECT COUNT(*) FROM teams t WHERE t.hackathon_id = h.id AND group_no IS NOT NULL) teams,"
            " (SELECT COUNT(*) FROM submissions s JOIN teams t ON t.id = s.team_id "
            "   WHERE t.hackathon_id = h.id) projects,"
            " (SELECT COUNT(*) FROM statements s JOIN topics p ON p.id = s.topic_id "
            "   WHERE p.hackathon_id = h.id) statements "
            "FROM hackathons h WHERE ? IS NULL OR h.organizer_id = ? ORDER BY h.id DESC", owner, owner)
    if role == "admin":
        data["stats"] = [(label, one(sql)[0]) for label, sql in (
            ("Users", "SELECT COUNT(*) FROM users"),
            ("Hackathons", "SELECT COUNT(*) FROM hackathons"),
            ("Registered teams", "SELECT COUNT(*) FROM teams WHERE group_no IS NOT NULL"),
            ("Projects", "SELECT COUNT(*) FROM submissions"),
            ("Evaluations", "SELECT COUNT(*) FROM evaluations"),
            ("Certificates", "SELECT COUNT(*) FROM certificates"))]
    return render_template(f"dash_{role}.html", **data)


@bp.route("/hackathons/<int:hid>")
def hackathon(hid):
    h = get_hackathon(hid)
    mine = None
    if g.user:
        mine = one("SELECT * FROM teams WHERE hackathon_id = ? AND leader_id = ?", hid, g.user["id"])
    news = query("SELECT * FROM announcements WHERE hackathon_id = ? ORDER BY id DESC", hid)
    count = one("SELECT COUNT(*) c FROM teams WHERE hackathon_id = ? AND group_no IS NOT NULL", hid)["c"]
    return render_template("hackathon.html", h=h, mine=mine, news=news, count=count,
                           topics=topics_for(hid), manage=can_manage(h), board_visible=board_visible(h), now=now())


def board_visible(h):
    return bool(h["results_published"] or h["live_leaderboard"] or can_manage(h))


@bp.route("/hackathons/<int:hid>/leaderboard")
def board(hid):
    h = get_hackathon(hid)
    if not board_visible(h):
        abort(403, "The leaderboard is hidden until results are published.")
    return render_template("leaderboard.html", h=h, rows=leaderboard(hid))


@bp.route("/hackathons/<int:hid>/leaderboard.json")
def board_json(hid):
    h = get_hackathon(hid)
    if not board_visible(h):
        abort(403)
    keys = ("rank", "group_no", "name", "project", "score", "reviews", "assigned")
    return jsonify(final=bool(h["results_published"]),
                   rows=[{k: r[k] for k in keys} for r in leaderboard(hid)])


@bp.route("/announcements", methods=["GET", "POST"])
def announcements():
    user = g.user
    if request.method == "POST":
        if not user or user["role"] not in ("organizer", "admin"):
            abort(403)
        try:
            title = field("title", "Title", 120)
            body = field("body", "Message", 2000)
            hid = request.form.get("hackathon_id", type=int)
            if hid:
                get_hackathon(hid, manage=True)
            elif user["role"] != "admin":
                raise ValueError("Choose one of your hackathons.")
        except ValueError as err:
            flash(str(err), "error")
        else:
            execute("INSERT INTO announcements (hackathon_id, author_id, title, body, created_at) "
                    "VALUES (?,?,?,?,?)", hid, user["id"], title, body, now())
            ids = hackathon_user_ids(hid) if hid else [
                r["id"] for r in query("SELECT id FROM users WHERE active = 1")]
            notify(ids, f"Announcement: {title}", url_for("main.announcements"))
            log(f"Posted announcement '{title}'")
            flash("Announcement posted.", "success")
        return redirect(url_for("main.announcements"))
    items = query("SELECT a.*, h.title AS event, u.name AS author FROM announcements a "
                  "JOIN users u ON u.id = a.author_id "
                  "LEFT JOIN hackathons h ON h.id = a.hackathon_id ORDER BY a.id DESC")
    events = []
    if user and user["role"] in ("organizer", "admin"):
        events = query("SELECT id, title FROM hackathons WHERE ? = 'admin' OR organizer_id = ?",
                       user["role"], user["id"])
    return render_template("announcements.html", items=items, events=events)


@bp.route("/notifications")
@login_required()
def notifications():
    items = query("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 100",
                  g.user["id"])
    return render_template("notifications.html", items=items)


@bp.post("/notifications/read")
@login_required()
def read_notifications():
    execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", g.user["id"])
    return redirect(url_for("main.notifications"))


@bp.route("/files/<int:fid>")
@login_required()
def download(fid):
    f = one("SELECT f.*, t.hackathon_id FROM files f JOIN teams t ON t.id = f.team_id "
            "WHERE f.id = ?", fid)
    if f is None:
        abort(404)
    uid = g.user["id"]
    allowed = (can_manage(get_hackathon(f["hackathon_id"]))
               or one("SELECT 1 FROM teams WHERE id = ? AND leader_id = ?", f["team_id"], uid)
               or (g.user["role"] == "judge" and one(
                   "SELECT 1 FROM assignments WHERE team_id = ? AND judge_id = ?", f["team_id"], uid)))
    if not allowed:
        abort(403)
    return send_from_directory(os.path.abspath(current_app.config["UPLOAD_DIR"]), f["stored_name"],
                               as_attachment=True, download_name=f["original_name"])


@bp.route("/certificates/<code>.pdf")
@login_required()
def certificate(code):
    c = one("SELECT * FROM certificates WHERE code = ?", code)
    if c is None:
        abort(404)
    h = get_hackathon(c["hackathon_id"])
    if c["leader_id"] != g.user["id"] and not can_manage(h):
        abort(403)
    from .certificate import build
    return send_file(io.BytesIO(build(c, h, position_label(c["position"]),
                                      url_for("main.verify", code=code, _external=True))),
                     mimetype="application/pdf", as_attachment=True,
                     download_name=f"HackVerse-{code}.pdf")


@bp.route("/verify")
@bp.route("/verify/<code>")
def verify(code=None):
    code = (code or request.args.get("code", "")).strip().upper()
    cert = one("SELECT c.*, h.title AS event FROM certificates c JOIN hackathons h "
               "ON h.id = c.hackathon_id WHERE c.code = ?", code) if code else None
    return render_template("verify.html", code=code, cert=cert)
