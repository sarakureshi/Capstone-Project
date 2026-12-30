"""End-to-end tests.  Run:  python -m unittest discover tests"""
import io
import re
import shutil
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta

from hackverse import auth, create_app
from hackverse.auth import create_user
from hackverse.db import TIME_FMT, execute, one, query

PW = "Passw0rd!"


def at(days):
    return (datetime.now() + timedelta(days=days)).strftime(TIME_FMT)


class Flow(unittest.TestCase):
    def setUp(self):
        auth._fails.clear()
        self.dir = tempfile.mkdtemp()
        self.app = create_app({"INSTANCE": self.dir, "TESTING": True})
        with self.app.app_context():
            self.ids = {}
            for key, role in [("admin", "admin"), ("org", "organizer"), ("org2", "organizer"),
                              ("j1", "judge"), ("j2", "judge")] + [(f"p{i}", "participant") for i in range(1, 9)]:
                self.ids[key] = create_user(key, f"{key}@t.test", PW, role)
        self.c = {k: self.login(k) for k in self.ids}

    def tearDown(self):
        shutil.rmtree(self.dir)

    def token(self, client):
        client.get("/login")
        with client.session_transaction() as s:
            return s["csrf"]

    def post(self, who, url, data=None, **kw):
        client = self.c[who] if isinstance(who, str) else who
        return client.post(url, data={**(data or {}), "csrf_token": self.token(client)},
                           follow_redirects=True, **kw)

    def login(self, key, password=PW):
        client = self.app.test_client()
        self.post(client, "/login", {"email": f"{key}@t.test", "password": password})
        return client

    def db(self, sql, *args):
        with self.app.app_context():
            return [dict(r) for r in query(sql, *args)]

    def run_sql(self, sql, *args):
        with self.app.app_context():
            execute(sql, *args)

    def event(self, **over):
        data = {"title": "Test Hack", "description": "d", "venue": "Online", "start_at": at(-0.1),
                "registration_deadline": at(0.5),
                "max_teams": "10", **over}
        self.post("org", "/hackathons/new", data)
        hid = self.db("SELECT MAX(id) id FROM hackathons")[0]["id"]
        self.topic(hid)
        return hid

    def topic(self, hid, title="Education", who="org"):
        data = {"topic": title, **{f"statement{n}": f"{title} problem {n}" for n in range(1, 6)}}
        return self.post(who, f"/hackathons/{hid}/topics", data)

    def free(self, hid):
        rows = self.db("SELECT s.id FROM statements s JOIN topics p ON p.id = s.topic_id WHERE p.hackathon_id = ? "
                       "AND s.id NOT IN (SELECT statement_id FROM teams) ORDER BY s.id", hid)
        return rows[0]["id"] if rows else ""

    def form(self, hid, name="Alpha", keys=("p1", "p2", "p3", "p4"), **over):
        data = {"hackathon_id": hid, "statement_id": self.free(hid), "team_name": name, "password": PW, "confirm_password": PW}
        for n, key in enumerate(keys, 1):
            data.update({f"name{n}": key, f"email{n}": f"{key}@t.test",
                         f"phone{n}": "9876543210", f"college{n}": "College"})
        return {**data, **over}

    def team(self, hid, name="Alpha", keys=("p1", "p2", "p3", "p4")):
        self.post(keys[0], "/register", self.form(hid, name, keys))
        return self.db("SELECT id FROM teams WHERE name = ?", name)[0]["id"]

    def group(self, tid):
        return self.db("SELECT group_no FROM teams WHERE id = ?", tid)[0]["group_no"]

    @staticmethod
    def zipfile_(name="project.zip", content=b"print('hi')"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("main.py", content)
        buf.seek(0)
        return (buf, name)

    def project(self, tid, leader="p1", **over):
        data = {"title": "Proj", "summary": "s", "github_url": "https://github.com/a/b",
                "demo_url": "https://example.com", "zip_file": self.zipfile_()}
        data.update(over)
        return self.post(leader, f"/teams/{tid}/submission", data, content_type="multipart/form-data")

    MARKS = {"innovation": 8, "technical": 9, "impact": 7, "design": 6, "presentation": 10, "feedback": "Nice"}

    def test_complete_lifecycle(self):
        hid = self.event()
        tid = self.team(hid)
        r = self.c["p1"].get(f"/register/success/{tid}")
        code = self.group(tid)
        self.assertRegex(code, r"^HV\d{4}-\d\d-G001$")
        self.assertIn(code.encode(), r.data)
        self.assertIn(code.encode(), self.c["p1"].get(f"/teams/{tid}").data)
        self.project(tid)
        r = self.post("p1", f"/teams/{tid}/files", {"file": (io.BytesIO(b"hello"), "../../notes.txt")},
                      content_type="multipart/form-data")
        self.assertIn(b"File uploaded", r.data)
        f = self.db("SELECT * FROM files WHERE kind = 'extra'")[0]
        self.assertEqual(f["original_name"], "notes.txt")
        self.assertEqual(self.c["p1"].get(f"/files/{f['id']}").data, b"hello")
        self.assertEqual(self.c["p5"].get(f"/files/{f['id']}").status_code, 403)
        self.assertEqual(self.c["j1"].get(f"/files/{f['id']}").status_code, 403)

        for j in ("j1", "j2"):
            self.post("org", f"/hackathons/{hid}/assign", {"judge_id": self.ids[j], "team_id": "all"})
        r = self.post("j1", f"/review/{tid}", self.MARKS)
        self.assertIn(b"Judging is not open", r.data)
        self.run_sql("UPDATE hackathons SET submission_deadline = ?", at(-0.01))
        self.post("j1", f"/review/{tid}", self.MARKS)
        # 8*2.5 + 9*3 + 7*2 + 6*1.5 + 10*1 = 80
        self.assertEqual(self.db("SELECT total FROM evaluations")[0]["total"], 80.0)
        self.assertEqual(self.post("org", f"/hackathons/{hid}/publish").status_code, 403)
        r = self.post("admin", f"/hackathons/{hid}/publish")
        self.assertIn(b"waiting for 1 score", r.data)
        self.assertEqual(self.c["p1"].get(f"/hackathons/{hid}/leaderboard").status_code, 403)
        self.assertNotIn(b"Nice", self.c["p1"].get(f"/teams/{tid}").data)
        self.post("j2", f"/review/{tid}", {**self.MARKS, "innovation": 10})
        self.assertEqual(self.post("org", f"/hackathons/{hid}/publish").status_code, 403)
        self.assertEqual(self.db("SELECT results_published r FROM hackathons")[0]["r"], 0)
        self.post("admin", f"/hackathons/{hid}/publish")
        data = self.c["p1"].get(f"/hackathons/{hid}/leaderboard.json").get_json()
        self.assertTrue(data["final"])
        self.assertEqual(data["rows"][0]["score"], 82.5)
        self.assertIn(b"Nice", self.c["p1"].get(f"/teams/{tid}").data)
        certs = self.db("SELECT * FROM certificates")
        self.assertEqual(len(certs), 4)
        mine = next(c for c in certs if c["member_email"] == "p2@t.test")
        pdf = self.c["p1"].get(f"/certificates/{mine['code']}.pdf")
        self.assertTrue(pdf.data.startswith(b"%PDF"))
        self.assertEqual(self.c["p5"].get(f"/certificates/{mine['code']}.pdf").status_code, 403)
        self.assertIn(b"Valid certificate", self.c["p5"].get(f"/verify/{mine['code']}").data)
        r = self.post("j1", f"/review/{tid}", self.MARKS)
        self.assertIn(b"Judging is not open", r.data)

    def test_github_and_zip_are_required_and_visible_to_staff(self):
        hid = self.event()
        tid = self.team(hid)
        for over, text in (({"github_url": "https://example.com/a/b"}, b"GitHub link must look like"),
                           ({"zip_file": (io.BytesIO(b""), "")}, b"Upload your project as a .zip"),
                           ({"zip_file": (io.BytesIO(b"not a zip"), "a.zip")}, b"valid, non-empty .zip"),
                           ({"zip_file": self.zipfile_("a.txt")}, b"valid, non-empty .zip")):
            self.assertIn(text, self.project(tid, **over).data)
        self.assertEqual(self.db("SELECT COUNT(*) c FROM submissions")[0]["c"], 0)
        self.assertIn(b"saved", self.project(tid).data)
        dash = self.c["p1"].get("/dashboard").data
        self.assertIn(b"github.com/a/b", dash)
        self.assertIn(b"project.zip", dash)
        zid = self.db("SELECT id FROM files WHERE kind = 'zip'")[0]["id"]
        self.post("org", f"/hackathons/{hid}/assign", {"judge_id": self.ids["j1"], "team_id": "all"})
        for who, code in (("p1", 200), ("org", 200), ("admin", 200), ("j1", 200),
                          ("j2", 403), ("org2", 403), ("p5", 403)):
            self.assertEqual(self.c[who].get(f"/files/{zid}").status_code, code, who)
        self.assertIn(b"github.com/a/b", self.c["org"].get(f"/hackathons/{hid}/manage").data)
        self.assertIn(f"/files/{zid}".encode(), self.c["org"].get(f"/hackathons/{hid}/manage").data)
        self.assertIn(f"/files/{zid}".encode(), self.c["j1"].get("/dashboard").data)
        self.run_sql("UPDATE hackathons SET submission_deadline = ?", at(-0.01))
        self.assertIn(f"/files/{zid}".encode(), self.c["j1"].get(f"/review/{tid}").data)
        # replacing the zip keeps exactly one project zip
        self.run_sql("UPDATE hackathons SET submission_deadline = ?", at(1))
        self.project(tid, zip_file=self.zipfile_("v2.zip"))
        self.assertEqual([f["original_name"] for f in self.db("SELECT * FROM files WHERE kind='zip'")], ["v2.zip"])

    def test_submissions_wait_for_the_start_and_countdown_shows(self):
        hid = self.event(start_at=at(0.2), registration_deadline=at(0.1))
        tid = self.team(hid)
        self.assertIn(b"Submissions open when the hackathon starts", self.project(tid).data)
        page = self.c["p1"].get("/dashboard").data
        self.assertIn(b"Hackathon starts in", page)
        self.assertIn(b'class="countdown waiting"', page)
        h = self.db("SELECT start_at, submission_deadline FROM hackathons")[0]
        self.assertEqual(datetime.strptime(h["submission_deadline"], TIME_FMT) - datetime.strptime(h["start_at"], TIME_FMT),
                         timedelta(hours=24))
        self.run_sql("UPDATE hackathons SET start_at = ?, submission_deadline = ?", at(-0.1), at(0.9))
        self.assertIn(b'class="countdown running"', self.c["p1"].get(f"/teams/{tid}").data)
        self.assertIn(b"Time left to submit", self.c["p1"].get("/dashboard").data)

    def test_admin_messages_reach_team_email_addresses(self):
        hid = self.event()
        tid = self.team(hid)
        sent = []

        class Fake:
            def send_message(self, mail):
                sent.append(mail)

            def quit(self):
                pass
        from hackverse import mailer
        original = mailer._connect
        data = {"audience": f"h{hid}", "subject": "Welcome\nBcc: x@evil.test", "body": "Bring your laptop."}
        self.assertEqual(self.post("org", "/admin/email", data).status_code, 403)
        self.assertEqual(self.post("p1", "/admin/email", data).status_code, 403)
        # no email server set up: saved, honestly marked "Not sent", teams still notified on the site
        r = self.post("admin", "/admin/email", data)
        self.assertIn(b"email server is not set up", r.data)
        self.assertEqual({o["status"] for o in self.db("SELECT status FROM outbox")}, {"unsent"})
        self.assertIn(b"Message from the administrator", self.c["p1"].get("/notifications").data)
        # with a server, a retry delivers to all four member addresses
        self.app.config["SMTP"] = {"host": "smtp.test", "from": "hackverse@test.example"}
        mailer._connect = lambda cfg: Fake()
        try:
            mid = self.db("SELECT id FROM messages")[0]["id"]
            self.post("admin", f"/admin/email/{mid}/retry")
        finally:
            mailer._connect = original
        self.assertEqual(sorted(m["To"].split("<")[1].rstrip(">") for m in sent),
                         [f"p{i}@t.test" for i in range(1, 5)])
        self.assertEqual(sent[0]["Subject"], "Welcome Bcc: x@evil.test")
        self.assertIsNone(sent[0]["Bcc"])
        self.assertIn("Bring your laptop.", sent[0].get_content())
        self.assertEqual({o["status"] for o in self.db("SELECT status FROM outbox")}, {"sent"})
        self.assertEqual(self.c["admin"].get("/admin/email").status_code, 200)
        self.assertIn(b"Messages", self.c["admin"].get("/dashboard").data)
        self.assertNotIn(b"/admin/email", self.c["p1"].get("/dashboard").data)

    def test_registration_rules(self):
        hid = self.event(max_teams="2")
        anon = self.app.test_client()
        keys = ("new1", "new2", "new3", "new4")
        for over, message in (({"name4": ""}, b"Member 4 name is required"),
                              ({"email4": "new1@t.test"}, b"different email"),
                              ({"phone2": "123"}, b"valid phone number"),
                              ({"confirm_password": "Other1234"}, b"do not match"),
                              ({"password": "short", "confirm_password": "short"}, b"at least 8")):
            r = self.post(anon, "/register", self.form(hid, "New", keys, **over))
            self.assertIn(message, r.data)
        self.assertEqual(self.db("SELECT * FROM teams"), [])
        self.assertEqual(self.db("SELECT * FROM users WHERE email = 'new1@t.test'"), [])
        r = self.post(anon, "/register", self.form(hid, "New", keys, role="admin"))
        self.assertIn(b"Registration successful", r.data)
        self.assertIn(b"-G001", r.data)
        self.assertEqual(len(self.db("SELECT * FROM team_members")), 4)
        # only the leader gets an account, always as a participant
        self.assertEqual([u["role"] for u in self.db("SELECT role FROM users WHERE email LIKE 'new%'")],
                         ["participant"])
        self.assertEqual(anon.get("/dashboard").status_code, 200)
        again = self.app.test_client()
        r = self.post(again, "/register", self.form(hid, "Copy", ("x1", "new3", "x3", "x4")))
        self.assertIn(b"cannot be used", r.data)
        self.assertNotIn(b"New</", r.data)
        r = self.post(again, "/register", self.form(hid, "new", ("x1", "x2", "x3", "x4")))
        self.assertIn(b"team name is taken", r.data)
        # an existing account cannot be taken over through the form
        r = self.post(again, "/register", self.form(hid, "Steal", ("p1", "x2", "x3", "x4")))
        self.assertIn(b"log in first", r.data)
        self.assertEqual(again.get("/dashboard").status_code, 302)
        # a logged-in leader's email is fixed to their own account
        self.post("p5", "/register", self.form(hid, "Mine", ("p6", "x2", "x3", "x4")))
        self.assertEqual(self.db("SELECT email FROM team_members m JOIN teams t ON t.id = m.team_id "
                                 "WHERE t.name = 'Mine' AND position = 1")[0]["email"], "p5@t.test")
        r = self.post("p7", "/register", self.form(hid, "Third", ("p7", "y2", "y3", "y4")))
        self.assertIn(b"slots", r.data)

    def test_problem_statement_goes_to_one_team_only(self):
        hid = self.event()
        first = self.free(hid)
        self.team(hid)
        other = ("p5", "p6", "p7", "p8")
        page = self.c["p5"].get("/register").data
        self.assertIn(f'<option value="{first}" disabled>'.encode(), page)
        r = self.post("p5", "/register", self.form(hid, "Beta", other, statement_id=first))
        self.assertIn(b"already taken that problem statement", r.data)
        r = self.post("p5", "/register", self.form(hid, "Beta", other, statement_id=""))
        self.assertIn(b"Choose a problem statement.", r.data)
        elsewhere = self.event(title="Other")
        r = self.post("p5", "/register", self.form(hid, "Beta", other, statement_id=self.free(elsewhere)))
        self.assertIn(b"from the selected hackathon", r.data)
        self.assertEqual(len(self.db("SELECT * FROM teams")), 1)
        with self.assertRaises(Exception):  # the database itself refuses a duplicate
            self.run_sql("INSERT INTO teams (hackathon_id,name,leader_id,statement_id,created_at) "
                         "VALUES (?,?,?,?,?)", hid, "Dup", self.ids["p5"], first, at(0))
        tid = self.team(hid, "Beta", other)
        self.assertIn(b"Education problem 2", self.c["p5"].get(f"/teams/{tid}").data)
        self.assertNotIn(b"p1@t.test", self.c["p5"].get(f"/hackathons/{hid}").data)
        # deleting a team frees its statement
        alpha = self.db("SELECT id FROM teams WHERE name = 'Alpha'")[0]["id"]
        self.post("org", f"/teams/{alpha}/delete")
        self.assertEqual(self.free(hid), first)

    def test_topics_are_managed_by_the_organizer(self):
        hid = self.event()
        self.assertIn(b"already has a topic", self.topic(hid).data)
        r = self.post("org", f"/hackathons/{hid}/topics", {"topic": "Half", "statement1": "only one"})
        self.assertIn(b"Problem statement 2 is required", r.data)
        self.assertEqual(self.topic(hid, "Mine", "p1").status_code, 403)
        self.assertEqual(self.topic(hid, "Mine", "org2").status_code, 403)
        topic = self.db("SELECT id FROM topics")[0]["id"]
        self.assertEqual(self.post("org2", f"/topics/{topic}/delete").status_code, 403)
        self.team(hid)
        self.assertIn(b"cannot be deleted", self.post("org", f"/topics/{topic}/delete").data)
        self.topic(hid, "Spare")
        spare = self.db("SELECT id FROM topics WHERE title = 'Spare'")[0]["id"]
        self.post("org", f"/topics/{spare}/delete")
        self.assertEqual(len(self.db("SELECT * FROM statements")), 5)
        # no statement left to take: registration is not offered
        self.run_sql("DELETE FROM statements WHERE id NOT IN (SELECT statement_id FROM teams)")
        self.assertIn(b"No hackathon is open", self.c["p5"].get("/register").data)

    def test_certificate_link_hidden_for_judges_and_organizers(self):
        for who, shown in (("org", False), ("j1", False), ("p1", True), ("admin", True)):
            self.assertEqual(b"Verify certificate" in self.c[who].get("/dashboard").data, shown, who)

    def test_teams_are_private(self):
        hid = self.event()
        tid = self.team(hid)
        for who in ("p2", "p5"):
            self.assertEqual(self.c[who].get(f"/teams/{tid}").status_code, 403)
            self.assertEqual(self.c[who].get(f"/register/success/{tid}").status_code, 403)
            self.assertNotIn(b"p3@t.test", self.c[who].get(f"/hackathons/{hid}").data)

    def test_sign_up_offers_no_role_choice(self):
        self.event()
        anon = self.app.test_client()
        for url in ("/register", "/login"):
            page = anon.get(url).data.lower()
            for word in (b"account type", b'name="role"', b"organizer", b"judge", b"admin"):
                self.assertNotIn(word, page, f"{url} {word}")

    def test_deadlines(self):
        hid = self.event()
        tid = self.team(hid)
        self.project(tid)
        self.run_sql("UPDATE hackathons SET registration_deadline=?, submission_deadline=?",
                     at(-0.5), at(-0.1))
        r = self.post("p5", "/register", self.form(hid, "Late", ("p5", "p6", "p7", "p8")))
        self.assertIn(b"No hackathon is open", r.data)
        self.assertEqual(len(self.db("SELECT * FROM teams")), 1)
        r = self.post("p1", f"/teams/{tid}/submission", {})
        self.assertIn(b"submission deadline has passed", r.data)
        r = self.post("p1", f"/teams/{tid}/files", {"file": (io.BytesIO(b"x"), "a.txt")},
                      content_type="multipart/form-data")
        self.assertIn(b"submission deadline has passed", r.data)

    def test_bad_input_rejected(self):
        hid = self.event()
        tid = self.team(hid)
        self.project(tid)
        r = self.post("p1", f"/teams/{tid}/submission", {
            "title": "t", "summary": "s",
            "github_url": "javascript:alert(1)", "demo_url": "https://example.com"})
        self.assertIn(b"GitHub link must", r.data)
        r = self.post("p1", f"/teams/{tid}/files", {"file": (io.BytesIO(b"x"), "evil.html")},
                      content_type="multipart/form-data")
        self.assertIn(b"Allowed file types", r.data)
        self.post("org", f"/hackathons/{hid}/assign", {"judge_id": self.ids["j1"], "team_id": "all"})
        self.run_sql("UPDATE hackathons SET submission_deadline = ?", at(-0.01))
        for bad in ("11", "-1", "7.5", "²", ""):
            r = self.post("j1", f"/review/{tid}", {**self.MARKS, "impact": bad})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.db("SELECT * FROM evaluations"), [])

    def test_permissions_and_security(self):
        hid = self.event()
        tid = self.team(hid)
        self.assertEqual(self.c["p1"].get("/admin/users").status_code, 403)
        self.assertEqual(self.c["org"].get("/admin/reports").status_code, 403)
        self.assertEqual(self.c["p1"].get("/hackathons/new").status_code, 403)
        self.assertEqual(self.c["org2"].get(f"/hackathons/{hid}/manage").status_code, 403)
        self.assertEqual(self.c["p5"].get(f"/teams/{tid}").status_code, 403)
        self.assertEqual(self.c["j1"].get(f"/review/{tid}").status_code, 403)
        self.assertEqual(self.c["p1"].post("/logout", data={}).status_code, 400)
        self.post("admin", f"/admin/users/{self.ids['p2']}", {"action": "toggle"})
        self.assertEqual(self.c["p2"].get("/dashboard").status_code, 302)
        for _ in range(5):
            self.login("p3", "wrong")
        self.assertEqual(self.login("p3").get("/dashboard").status_code, 302)

    def test_every_page_renders_and_admin_tools_work(self):
        hid = self.event(live_leaderboard="1")
        tid = self.team(hid)
        self.project(tid)
        self.post("org", "/announcements", {"hackathon_id": hid, "title": "=HELLO", "body": "b"})
        self.post("org", f"/hackathons/{hid}/assign", {"judge_id": self.ids["j1"], "team_id": tid})
        pages = {"admin": ["/dashboard", "/admin/users", "/admin/reports", "/admin/activity",
                           "/admin/reports/summary.csv", f"/admin/reports/{hid}.csv",
                           f"/hackathons/{hid}/manage"],
                 "org": ["/dashboard", "/hackathons/new", f"/hackathons/{hid}/edit",
                         f"/hackathons/{hid}/manage", f"/hackathons/{hid}/leaderboard", "/announcements"],
                 "p1": ["/", "/dashboard", f"/hackathons/{hid}", f"/teams/{tid}", "/notifications",
                        "/profile", "/verify", "/register", f"/register/success/{tid}"],
                 "j1": ["/dashboard", f"/review/{tid}"]}
        for who, urls in pages.items():
            for url in urls:
                self.assertEqual(self.c[who].get(url).status_code, 200, f"{who} {url}")
        self.post("org", f"/teams/{tid}/unassign/{self.ids['j1']}")
        self.post("org", f"/teams/{tid}/delete")
        self.assertEqual(self.db("SELECT * FROM teams"), [])
        tid = self.team(hid, "Again")
        self.assertTrue(self.group(tid).endswith("G002"))  # numbers are never reused
        self.project(tid)
        self.post("admin", f"/admin/hackathons/{hid}/delete", {"confirm": "Test Hack"})
        self.assertEqual(self.db("SELECT * FROM hackathons"), [])
        self.assertEqual(self.db("PRAGMA foreign_key_check"), [])


if __name__ == "__main__":
    unittest.main()
