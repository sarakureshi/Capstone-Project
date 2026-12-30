"""Email to teams. Settings come from instance/mail.json or HV_SMTP_* environment variables."""
import json
import os
import smtplib
import ssl
import threading
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from .db import get_db, now, one, query

ENV = {"host": "HV_SMTP_HOST", "port": "HV_SMTP_PORT", "user": "HV_SMTP_USER",
       "password": "HV_SMTP_PASSWORD", "from": "HV_MAIL_FROM", "security": "HV_SMTP_SECURITY"}


def settings_path(app):
    return Path(app.config["UPLOAD_DIR"]).parent / "mail.json"


def settings(app):
    """Return the SMTP settings, or None when no email server has been set up."""
    cfg = dict(app.config.get("SMTP") or {})
    path = settings_path(app)
    if not cfg and path.exists():
        try:
            cfg = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError:
            cfg = {}
    for key, var in ENV.items():
        if os.environ.get(var):
            cfg[key] = os.environ[var]
    try:
        cfg["port"] = int(cfg.get("port") or 587)
    except ValueError:
        return None
    cfg["security"] = (cfg.get("security") or "starttls").lower()
    cfg["from"] = cfg.get("from") or cfg.get("user") or ""
    return cfg if cfg.get("host") and cfg["from"] else None


def _connect(cfg):
    context = ssl.create_default_context()
    if cfg["security"] == "ssl":
        server = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=20, context=context)
    else:
        server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=20)
        server.ehlo()
        if cfg["security"] == "starttls":
            server.starttls(context=context)
            server.ehlo()
    if cfg.get("user"):
        server.login(cfg["user"], cfg.get("password", ""))
    return server


def _compose(cfg, message, row):
    mail = EmailMessage()
    mail["From"] = cfg["from"]
    mail["To"] = formataddr((" ".join(row["to_name"].split()), row["to_email"]))
    mail["Subject"] = " ".join(message["subject"].split())  # one line, so no header can be injected
    mail.set_content(f"{message['body']}\n\n--\nSent by the HackVerse administrator to team "
                     f"{row['team_name']} ({row['group_no']}).")
    return mail


def _mark(row, status, error=""):
    conn = get_db()
    conn.execute("UPDATE outbox SET status = ?, error = ?, sent_at = ? WHERE id = ?",
                 (status, error[:200], now() if status == "sent" else None, row["id"]))
    conn.commit()


def deliver(app, message_id):
    """Send every queued, failed or unsent email of one message."""
    with app.app_context():
        message = one("SELECT * FROM messages WHERE id = ?", message_id)
        rows = query("SELECT * FROM outbox WHERE message_id = ? AND status != 'sent' ORDER BY id", message_id)
        cfg = settings(app)
        if message is None or not rows:
            return
        if cfg is None:
            for row in rows:
                _mark(row, "unsent", "The email server is not set up.")
            return
        try:
            server = _connect(cfg)
        except Exception as err:  # wrong host, password, firewall...
            for row in rows:
                _mark(row, "failed", f"Could not connect: {err}")
            return
        try:
            for row in rows:
                try:
                    server.send_message(_compose(cfg, message, row))
                except Exception as err:
                    _mark(row, "failed", str(err))
                else:
                    _mark(row, "sent")
        finally:
            try:
                server.quit()
            except Exception:
                pass


def queue_delivery(app, message_id):
    if app.testing or app.config.get("MAIL_SYNC"):
        deliver(app, message_id)
    else:  # a team list can be long, so the admin does not wait for the mail server
        threading.Thread(target=deliver, args=(app, message_id), daemon=True).start()
