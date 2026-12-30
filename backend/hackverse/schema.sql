CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('participant','organizer','judge','admin')),
  college TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  session_version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hackathons (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  organizer_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  venue TEXT NOT NULL DEFAULT 'Online',
  start_at TEXT NOT NULL,
  registration_deadline TEXT NOT NULL,
  submission_deadline TEXT NOT NULL,
  max_teams INTEGER NOT NULL DEFAULT 100,
  live_leaderboard INTEGER NOT NULL DEFAULT 0,
  results_published INTEGER NOT NULL DEFAULT 0,
  next_group INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
-- Each topic holds five problem statements. A statement can belong to only one team.
CREATE TABLE IF NOT EXISTS topics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  hackathon_id INTEGER NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
  title TEXT NOT NULL COLLATE NOCASE,
  UNIQUE (hackathon_id, title)
);
CREATE TABLE IF NOT EXISTS statements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teams (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  hackathon_id INTEGER NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
  name TEXT NOT NULL COLLATE NOCASE,
  leader_id INTEGER NOT NULL REFERENCES users(id),
  group_no TEXT UNIQUE,
  statement_id INTEGER NOT NULL UNIQUE REFERENCES statements(id),
  registered_at TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (hackathon_id, name)
);
-- All four people in a team. Only the leader (position 1) has a login account.
CREATE TABLE IF NOT EXISTS team_members (
  team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 4),
  name TEXT NOT NULL,
  email TEXT NOT NULL COLLATE NOCASE,
  phone TEXT NOT NULL,
  college TEXT NOT NULL,
  PRIMARY KEY (team_id, position),
  UNIQUE (team_id, email)
);
CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id INTEGER NOT NULL UNIQUE REFERENCES teams(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  summary TEXT NOT NULL,
  github_url TEXT NOT NULL,
  demo_url TEXT NOT NULL,
  submitted_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  uploaded_by INTEGER NOT NULL REFERENCES users(id),
  original_name TEXT NOT NULL,
  stored_name TEXT NOT NULL UNIQUE,
  size INTEGER NOT NULL,
  uploaded_at TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'extra'  -- 'zip' = the required project archive
);
CREATE TABLE IF NOT EXISTS assignments (
  judge_id INTEGER NOT NULL REFERENCES users(id),
  team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  PRIMARY KEY (judge_id, team_id)
);
CREATE TABLE IF NOT EXISTS evaluations (
  judge_id INTEGER NOT NULL,
  team_id INTEGER NOT NULL,
  innovation INTEGER NOT NULL CHECK (innovation BETWEEN 0 AND 10),
  technical INTEGER NOT NULL CHECK (technical BETWEEN 0 AND 10),
  impact INTEGER NOT NULL CHECK (impact BETWEEN 0 AND 10),
  design INTEGER NOT NULL CHECK (design BETWEEN 0 AND 10),
  presentation INTEGER NOT NULL CHECK (presentation BETWEEN 0 AND 10),
  total REAL NOT NULL,
  feedback TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (judge_id, team_id),
  FOREIGN KEY (judge_id, team_id) REFERENCES assignments(judge_id, team_id) ON DELETE CASCADE
);
-- Frozen snapshot written when results are published; certificates are made from it.
CREATE TABLE IF NOT EXISTS certificates (
  code TEXT PRIMARY KEY,
  hackathon_id INTEGER NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
  leader_id INTEGER NOT NULL REFERENCES users(id),
  member_email TEXT NOT NULL COLLATE NOCASE,
  recipient TEXT NOT NULL,
  team_name TEXT NOT NULL,
  group_no TEXT NOT NULL,
  position INTEGER NOT NULL,
  score REAL NOT NULL,
  issued_at TEXT NOT NULL,
  UNIQUE (hackathon_id, member_email)
);
CREATE TABLE IF NOT EXISTS announcements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  hackathon_id INTEGER REFERENCES hackathons(id) ON DELETE CASCADE,
  author_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  message TEXT NOT NULL,
  link TEXT NOT NULL DEFAULT '',
  is_read INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES users(id),
  action TEXT NOT NULL,
  created_at TEXT NOT NULL
);
-- Messages the administrator writes to teams, and one row per email address.
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  author_id INTEGER NOT NULL REFERENCES users(id),
  hackathon_id INTEGER REFERENCES hackathons(id) ON DELETE SET NULL,
  audience TEXT NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  to_name TEXT NOT NULL,
  to_email TEXT NOT NULL,
  team_name TEXT NOT NULL,
  group_no TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',  -- queued, sent, failed, unsent
  error TEXT NOT NULL DEFAULT '',
  sent_at TEXT
);
