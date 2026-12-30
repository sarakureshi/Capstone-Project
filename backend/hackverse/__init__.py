import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from . import core
from .db import TIME_FMT, close_db, init_db, one


def _secret_key(instance):
    """Use HV_SECRET_KEY if set, otherwise create one random key and keep it."""
    if os.environ.get("HV_SECRET_KEY"):
        return os.environ["HV_SECRET_KEY"]
    path = instance / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text()


def create_app(config=None):
    root = Path(__file__).resolve().parent
    tpl, sta = root.parent.parent / "frontend" / "web" / "templates", root.parent.parent / "frontend" / "web" / "static"
    if tpl.is_dir():
        app = Flask(__name__, template_folder=str(tpl), static_folder=str(sta))
    else:
        app = Flask(__name__)
    instance = Path((config or {}).get("INSTANCE") or os.environ.get("HV_INSTANCE")
                    or Path(__file__).resolve().parent.parent / "instance")
    (instance / "uploads").mkdir(parents=True, exist_ok=True)
    app.config.update(
        SECRET_KEY=_secret_key(instance),
        DATABASE=str(instance / "hackverse_v2.db"),
        UPLOAD_DIR=str(instance / "uploads"),
        MAX_CONTENT_LENGTH=25 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("HV_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )
    app.config.update(config or {})
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()

    from . import admin, auth, judge, main, organizer, participant, registration
    for module in (auth, registration, main, participant, organizer, judge, admin):
        app.register_blueprint(module.bp)

    @app.before_request
    def load_user_and_check_csrf():
        g.user = None
        if "uid" in session:
            user = one("SELECT * FROM users WHERE id = ? AND active = 1", session["uid"])
            if user and user["session_version"] == session.get("ver"):
                g.user = user
            else:
                session.clear()
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            expected = session.get("csrf", "")
            if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
                abort(400, "Your form expired. Go back, reload the page and try again.")

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    # Globals (not just context) so that imported template macros can use them.
    app.jinja_env.globals.update(csrf_token=csrf_token, phase=core.phase,
                                 position_label=core.position_label,
                                 countdown=core.countdown)

    @app.context_processor
    def inject():
        unread = 0
        if g.get("user"):
            unread = one("SELECT COUNT(*) c FROM notifications WHERE user_id = ? AND is_read = 0",
                         g.user["id"])["c"]
        return dict(unread=unread, TEAM_SIZE=core.TEAM_SIZE, CRITERIA=core.CRITERIA)

    @app.template_filter("when")
    def when(value):
        try:
            return datetime.strptime(value, TIME_FMT).strftime("%d %b %Y, %I:%M %p")
        except (TypeError, ValueError):
            return value or ""

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        return response

    @app.errorhandler(413)
    def too_large(_e):
        flash("That file is too large. The limit is 25 MB.", "error")
        tid = (request.view_args or {}).get("tid")
        return redirect(url_for("participant.team", tid=tid) if tid else url_for("main.dashboard"))

    for code in (400, 403, 404):
        app.register_error_handler(
            code, lambda e: (render_template("error.html", error=e), e.code))

    return app
