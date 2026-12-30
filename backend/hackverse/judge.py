from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .core import (CRITERIA, field, get_hackathon, log, login_required, member_ids, notify,
                   team_statement)
from .db import execute, now, one, query

bp = Blueprint("judge", __name__)


def weighted_total(scores):
    """Each criterion is marked 0-10; the weights add to 100, so the total is out of 100."""
    return round(sum(scores[key] * weight / 10 for key, _label, weight in CRITERIA), 2)


@bp.route("/review/<int:tid>", methods=["GET", "POST"])
@login_required("judge")
def review(tid):
    uid = g.user["id"]
    if not one("SELECT 1 FROM assignments WHERE judge_id = ? AND team_id = ?", uid, tid):
        abort(403, "You are not assigned to this team.")
    t = one("SELECT * FROM teams WHERE id = ?", tid)
    h = get_hackathon(t["hackathon_id"])
    sub = one("SELECT * FROM submissions WHERE team_id = ?", tid)
    # Judging opens after the deadline so a project cannot change once it is scored.
    open_ = bool(sub) and now() > h["submission_deadline"] and not h["results_published"]
    if request.method == "POST":
        try:
            if not open_:
                raise ValueError("Judging is not open for this project.")
            scores = {}
            for key, label, _w in CRITERIA:
                value = request.form.get(key, "").strip()
                if not (value.isascii() and value.isdigit()) or int(value) > 10:
                    raise ValueError(f"{label}: enter a whole number from 0 to 10.")
                scores[key] = int(value)
            feedback = field("feedback", "Feedback", 2000)
        except ValueError as err:
            flash(str(err), "error")
        else:
            total = weighted_total(scores)
            keys = [c[0] for c in CRITERIA]
            execute(f"INSERT OR REPLACE INTO evaluations (judge_id, team_id, {','.join(keys)}, total, "
                    f"feedback, updated_at) VALUES ({','.join('?' * (len(keys) + 5))})",
                    uid, tid, *[scores[k] for k in keys], total, feedback, now())
            notify([h["organizer_id"]], f"A judge scored {t['group_no']}.",
                   url_for("organizer.manage", hid=h["id"]))
            notify(member_ids(tid), f"A judge has reviewed your project in {h['title']}.",
                   url_for("participant.team", tid=tid))
            log(f"Evaluated {t['group_no']}")
            flash(f"Evaluation saved. Weighted score: {total:.2f} / 100", "success")
            return redirect(url_for("main.dashboard"))
    mine = one("SELECT * FROM evaluations WHERE judge_id = ? AND team_id = ?", uid, tid)
    files = query("SELECT * FROM files WHERE team_id = ? AND kind = 'extra'", tid)
    zip_file = one("SELECT * FROM files WHERE team_id = ? AND kind = 'zip'", tid)
    return render_template("review.html", t=t, h=h, sub=sub, statement=team_statement(tid), mine=mine,
                           files=files, zip=zip_file, open=open_)
