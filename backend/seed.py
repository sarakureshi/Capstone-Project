"""Fill an empty database with demo accounts and three hackathons at different stages."""
import os
import secrets
import zipfile
from datetime import datetime, timedelta

from flask import current_app

from werkzeug.security import generate_password_hash

from hackverse import create_app
from hackverse.core import certificate_code
from hackverse.db import TIME_FMT, execute, now, one
from hackverse.judge import weighted_total

PASSWORD = "Demo@1234"


def at(days):
    return (datetime.now() + timedelta(days=days)).strftime(TIME_FMT)


def user(name, email, role, college=""):
    return execute("INSERT INTO users (name,email,password_hash,role,college,created_at) VALUES (?,?,?,?,?,?)",
                   name, email, generate_password_hash(PASSWORD), role, college, now())


def event(org, title, text, start, reg, live=0):
    """Every hackathon lasts 24 hours from its start."""
    return execute("INSERT INTO hackathons (organizer_id,title,description,venue,start_at,registration_deadline,"
                   "submission_deadline,max_teams,live_leaderboard,created_at) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?)", org, title, text, "Online", at(start), at(reg),
                   at(start + 1), 50, live, now())


TOPICS = {
    "Education": ["Students cannot tell which lab systems are free",
                  "Notes and previous question papers are scattered across chat groups",
                  "Teachers spend class time taking attendance by hand",
                  "Students miss deadlines because notices are hard to track",
                  "Beginners struggle to find peers to practise coding with"],
    "Healthcare": ["Patients forget to take medicines on time",
                   "People cannot find the nearest clinic that is open",
                   "Blood donors are hard to reach in an emergency",
                   "Long waiting queues at hospital registration counters",
                   "Medical records are lost between visits to different doctors"],
    "Environment": ["Campus waste is not segregated",
                    "Water leaks go unreported for days",
                    "Lights and fans stay on in empty classrooms",
                    "Edible canteen food is thrown away every day",
                    "Students have no easy way to share rides to campus"],
}


def add_topic(hid, title):
    tid = execute("INSERT INTO topics (hackathon_id, title) VALUES (?,?)", hid, title)
    for body in TOPICS[title]:
        execute("INSERT INTO statements (topic_id, body) VALUES (?,?)", tid, body)


def team(hid, name, members):
    """members: four (name, email) pairs; the first one is the leader and gets the account."""
    existing = one("SELECT id FROM users WHERE email = ?", members[0][1])
    leader = existing["id"] if existing else user(*members[0], "participant", "City Engineering College")
    h = one("SELECT * FROM hackathons WHERE id = ?", hid)
    code = f"HV{h['start_at'][:4]}-{hid:02d}-G{h['next_group']:03d}"
    statement = one("SELECT s.id FROM statements s JOIN topics p ON p.id = s.topic_id WHERE p.hackathon_id = ? "
                    "AND s.id NOT IN (SELECT statement_id FROM teams) ORDER BY s.id", hid)["id"]
    tid = execute("INSERT INTO teams (hackathon_id,name,leader_id,group_no,statement_id,registered_at,created_at) "
                  "VALUES (?,?,?,?,?,?,?)", hid, name, leader, code, statement, now(), now())
    for position, (member, email) in enumerate(members, 1):
        execute("INSERT INTO team_members VALUES (?,?,?,?,?,?)", tid, position, member, email,
                f"90000000{position:02d}", "City Engineering College")
    execute("UPDATE hackathons SET next_group = next_group + 1 WHERE id=?", hid)
    return tid, leader


def project(tid, title, leader):
    stored = secrets.token_hex(16) + ".zip"
    path = os.path.join(current_app.config["UPLOAD_DIR"], stored)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("README.md", f"# {title}\nDemo project for HackVerse.\n")
        archive.writestr("main.py", "print('hello hackathon')\n")
    execute("INSERT INTO files (team_id,uploaded_by,original_name,stored_name,size,uploaded_at,kind) "
            "VALUES (?,?,?,?,?,?,'zip')", tid, leader, f"{title.lower()}.zip", stored,
            os.path.getsize(path), now())
    execute("INSERT INTO submissions (team_id,title,summary,github_url,demo_url,submitted_at) "
            "VALUES (?,?,?,?,?,?)", tid, title, f"{title} is a working prototype for our problem statement.",
            f"https://github.com/example/{title.lower()}", "", now())


def score(judge, tid, marks=None):
    execute("INSERT INTO assignments VALUES (?,?)", judge, tid)
    if marks:
        keys = ("innovation", "technical", "impact", "design", "presentation")
        values = dict(zip(keys, marks))
        execute("INSERT INTO evaluations VALUES (?,?,?,?,?,?,?,?,?,?)", judge, tid, *marks,
                weighted_total(values), "Good work. Add more testing and explain your design choices.", now())


def main():
    if one("SELECT 1 FROM users"):
        raise SystemExit("The database already has users. Delete the 'instance' folder to start again.")
    user("Admin", "admin@hackverse.test", "admin")
    org = user("Priya Organizer", "organizer@hackverse.test", "organizer")
    j1 = user("Dr. Rao", "judge1@hackverse.test", "judge")
    j2 = user("Ms. Sen", "judge2@hackverse.test", "judge")
    names = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Isha", "Arjun", "Nisha", "Vikram", "Tara",
             "Dev", "Anika", "Farhan", "Sneha", "Yash", "Pooja"]
    p = [(n, f"student{i}@hackverse.test") for i, n in enumerate(names, 1)]

    open_ = event(org, "CodeSprint 2026", "A 24-hour build sprint. Teams of exactly four. Choose a "
                  "problem statement, then submit your GitHub link and zip before the countdown ends.", -0.1, 0.5)
    for title in TOPICS:
        add_topic(open_, title)

    judging = event(org, "Smart Campus Challenge", "Build technology that makes campus life better.",
                    -3, -3.5, live=1)
    add_topic(judging, "Environment")
    for name, group, title, marks in (("Null Pointers", p[4:8], "SortSmart", (8, 8, 9, 7, 8)),
                                      ("Pixel Pioneers", p[8:12], "LeakAlert", (7, 9, 7, 8, 7)),
                                      ("Green Loop", p[12:16], "PowerSave", (9, 6, 9, 7, 8))):
        tid, leader = team(judging, name, group)
        project(tid, title, leader)
        score(j1, tid, marks)
        score(j2, tid, None if name == "Green Loop" else tuple(max(m - 1, 0) for m in marks))

    done = event(org, "HealthHack 2026", "Technology for accessible healthcare.", -60, -62)
    add_topic(done, "Healthcare")
    for name, group, title, marks in (("Care Crew", p[0:4], "MediRemind", (9, 8, 9, 8, 9)),
                                      ("Pulse", p[4:8], "ClinicMap", (7, 7, 8, 7, 6))):
        tid, leader = team(done, name, group)
        project(tid, title, leader)
        score(j1, tid, marks)
        row = one("SELECT t.group_no, e.total FROM teams t JOIN evaluations e ON e.team_id=t.id WHERE t.id=?", tid)
        for member, email in group:
            execute("INSERT INTO certificates VALUES (?,?,?,?,?,?,?,?,?,?)", certificate_code(), done, leader,
                    email, member, name, row["group_no"], 1 if name == "Care Crew" else 2, row["total"], now())
    execute("UPDATE hackathons SET results_published=1 WHERE id=?", done)
    execute("INSERT INTO announcements (hackathon_id,author_id,title,body,created_at) VALUES (?,?,?,?,?)",
            open_, org, "CodeSprint registrations are open",
            "Your team leader registers all four members in one form.", now())
    print(f"Demo data ready. Every demo account uses the password: {PASSWORD}")


if __name__ == "__main__":
    with create_app().app_context():
        main()
