"""The team leader's pages: team, project submission (GitHub link + zip) and extra files."""
import os
import secrets
import zipfile

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from .core import (can_manage, field, get_hackathon, log, login_required, member_ids, notify,
                   team_members, team_statement, valid_url)
from .db import execute, get_db, now, one, query

bp = Blueprint("participant", __name__)

ALLOWED = {"pdf", "ppt", "pptx", "doc", "docx", "png", "jpg", "jpeg", "txt", "md", "mp4"}
MAX_FILES = 10


def get_team(tid):
    team = one("SELECT * FROM teams WHERE id = ?", tid)
    if team is None:
        abort(404)
    return team


def require_member(tid):
    """Team work is done from the leader's account, the only login a team has."""
    team = get_team(tid)
    if team["leader_id"] != g.user["id"]:
        abort(403)
    return team


def to_team(tid):
    return redirect(url_for("participant.team", tid=tid))


def upload_path(stored):
    return os.path.join(current_app.config["UPLOAD_DIR"], stored)


def remove_upload(stored):
    if os.path.exists(upload_path(stored)):
        os.remove(upload_path(stored))


def valid_zip(stream):
    """A real, non-empty zip archive (the extension alone proves nothing)."""
    try:
        with zipfile.ZipFile(stream) as archive:
            return bool(archive.namelist())
    except zipfile.BadZipFile:
        return False
    finally:
        stream.seek(0)


@bp.route("/teams/<int:tid>")
@login_required()
def team(tid):
    t = get_team(tid)
    h = get_hackathon(t["hackathon_id"])
    is_leader = t["leader_id"] == g.user["id"]
    if not is_leader and not can_manage(h):
        abort(403)
    sub = one("SELECT * FROM submissions WHERE team_id = ?", tid)
    zip_file = one("SELECT * FROM files WHERE team_id = ? AND kind = 'zip'", tid)
    files = query("SELECT * FROM files WHERE team_id = ? AND kind = 'extra' ORDER BY id", tid)
    # Scores and feedback stay private until results are published (judges stay anonymous).
    reviews = []
    if h["results_published"] or can_manage(h):
        reviews = query("SELECT * FROM evaluations WHERE team_id = ? ORDER BY updated_at", tid)
    t_now = now()
    return render_template(
        "team.html", t=t, h=h, members=team_members(tid), is_member=is_leader,
        statement=team_statement(tid), sub=sub, zip=zip_file, files=files, reviews=reviews,
        submit_open=h["start_at"] <= t_now <= h["submission_deadline"] and not h["results_published"])


def require_submit_window(t):
    h = get_hackathon(t["hackathon_id"])
    if now() < h["start_at"]:
        raise ValueError("Submissions open when the hackathon starts.")
    if now() > h["submission_deadline"] or h["results_published"]:
        raise ValueError("The submission deadline has passed.")
    return h


@bp.post("/teams/<int:tid>/submission")
@login_required("participant")
def submit_project(tid):
    t = require_member(tid)
    upload, old_zip = None, one("SELECT * FROM files WHERE team_id = ? AND kind = 'zip'", tid)
    try:
        require_submit_window(t)
        title = field("title", "Project title", 150)
        summary = field("summary", "Summary", 3000)
        github = field("github_url", "GitHub link", 300)
        demo = field("demo_url", "Demo link", 300, required=False)
        if not valid_url(github, "github.com"):
            raise ValueError("GitHub link must look like https://github.com/user/repository")
        if demo and not valid_url(demo):
            raise ValueError("Demo link must be a full web address starting with http:// or https://")
        upload = request.files.get("zip_file")
        if not upload or not upload.filename:
            upload = None
            if old_zip is None:
                raise ValueError("Upload your project as a .zip file.")
        else:
            name = os.path.basename(upload.filename.replace("\\", "/"))[-150:]
            if not name.lower().endswith(".zip") or not valid_zip(upload.stream):
                raise ValueError("The project file must be a valid, non-empty .zip archive.")
    except ValueError as err:
        flash(str(err), "error")
        return to_team(tid)
    conn, stored = get_db(), None
    try:
        if upload:
            stored = f"{secrets.token_hex(16)}.zip"
            upload.save(upload_path(stored))
            conn.execute("DELETE FROM files WHERE team_id = ? AND kind = 'zip'", (tid,))
            conn.execute("INSERT INTO files (team_id, uploaded_by, original_name, stored_name, size, "
                         "uploaded_at, kind) VALUES (?,?,?,?,?,?,'zip')",
                         (tid, g.user["id"], name, stored, os.path.getsize(upload_path(stored)), now()))
        conn.execute("INSERT INTO submissions (team_id, title, summary, github_url, demo_url, "
                     "submitted_at) VALUES (?,?,?,?,?,?) ON CONFLICT(team_id) DO UPDATE SET "
                     "title=excluded.title, summary=excluded.summary, github_url=excluded.github_url, "
                     "demo_url=excluded.demo_url, submitted_at=excluded.submitted_at",
                     (tid, title, summary, github, demo, now()))
        conn.commit()
    except Exception:
        conn.rollback()
        if stored:
            remove_upload(stored)
        raise
    if upload and old_zip:
        remove_upload(old_zip["stored_name"])
    notify(member_ids(tid), f"Project '{title}' and its zip were saved for {t['group_no']}.",
           url_for("participant.team", tid=tid))
    log(f"Saved project '{title}' for {t['group_no']}")
    flash("Project saved. You can edit it until the deadline.", "success")
    return to_team(tid)


@bp.post("/teams/<int:tid>/files")
@login_required("participant")
def upload(tid):
    t = require_member(tid)
    try:
        require_submit_window(t)
        f = request.files.get("file")
        if not f or not f.filename:
            raise ValueError("Choose a file to upload.")
        name = os.path.basename(f.filename.replace("\\", "/"))[-150:]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ALLOWED:
            raise ValueError("Allowed file types: " + ", ".join(sorted(ALLOWED))
                             + ". Send your project zip with the project form above.")
        if one("SELECT COUNT(*) c FROM files WHERE team_id = ? AND kind = 'extra'", tid)["c"] >= MAX_FILES:
            raise ValueError(f"A team can keep at most {MAX_FILES} extra files.")
    except ValueError as err:
        flash(str(err), "error")
    else:
        # The name on disk is random, so uploads can never overwrite or escape the folder.
        stored = f"{secrets.token_hex(16)}.{ext}"
        f.save(upload_path(stored))
        execute("INSERT INTO files (team_id, uploaded_by, original_name, stored_name, size, uploaded_at) "
                "VALUES (?,?,?,?,?,?)", tid, g.user["id"], name or secure_filename(f.filename), stored,
                os.path.getsize(upload_path(stored)), now())
        log(f"Uploaded file '{name}' for {t['group_no']}")
        flash("File uploaded.", "success")
    return to_team(tid)


@bp.post("/teams/<int:tid>/files/<int:fid>/delete")
@login_required("participant")
def delete_file(tid, fid):
    t = require_member(tid)
    f = one("SELECT * FROM files WHERE id = ? AND team_id = ? AND kind = 'extra'", fid, tid)
    if f is None:
        abort(404)
    try:
        require_submit_window(t)
    except ValueError as err:
        flash(str(err), "error")
    else:
        execute("DELETE FROM files WHERE id = ?", fid)
        remove_upload(f["stored_name"])
        flash("File deleted.", "info")
    return to_team(tid)
