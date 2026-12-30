import re
import time

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .core import field, log, login_required
from .db import execute, now, one

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_FAILS, WINDOW = 5, 300  # 5 wrong passwords locks that email + address for 5 minutes
_fails = {}
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def check_new_password(password):
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("Password needs at least 8 characters with a letter and a number.")


def create_user(name, email, password, role, college=""):
    if not EMAIL_RE.match(email):
        raise ValueError("Enter a valid email address.")
    check_new_password(password)
    if one("SELECT 1 FROM users WHERE email = ?", email):
        raise ValueError("An account with this email already exists.")
    return execute("INSERT INTO users (name, email, password_hash, role, college, created_at) "
                   "VALUES (?,?,?,?,?,?)", name, email.lower(), generate_password_hash(password),
                   role, college, now())


def start_session(user_id):
    user = one("SELECT session_version FROM users WHERE id = ?", user_id)
    session.clear()
    session.permanent = True
    session["uid"] = user_id
    session["ver"] = user["session_version"]


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        key = (email, request.remote_addr)
        recent = [t for t in _fails.get(key, []) if time.time() - t < WINDOW]
        if len(recent) >= MAX_FAILS:
            flash("Too many failed attempts. Try again in a few minutes.", "error")
        else:
            user = one("SELECT * FROM users WHERE email = ?", email)
            ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH,
                                     request.form.get("password", ""))
            if user and ok and user["active"]:
                _fails.pop(key, None)
                start_session(user["id"])
                log("Logged in", user["id"])
                return redirect(url_for("main.dashboard"))
            _fails[key] = recent + [time.time()]
            flash("Wrong email or password, or the account is disabled.", "error")
    return render_template("login.html")


@bp.post("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required()
def profile():
    if request.method == "POST":
        new = request.form.get("new_password", "")
        try:
            if not check_password_hash(g.user["password_hash"], request.form.get("current_password", "")):
                raise ValueError("Current password is wrong.")
            check_new_password(new)
        except ValueError as err:
            flash(str(err), "error")
        else:
            execute("UPDATE users SET password_hash = ?, session_version = session_version + 1 "
                    "WHERE id = ?", generate_password_hash(new), g.user["id"])
            start_session(g.user["id"])
            log("Changed password")
            flash("Password updated.", "success")
    return render_template("profile.html")
