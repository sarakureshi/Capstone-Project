# 14. Conclusion and Future Scope

## 14.1 Conclusion
HackVerse replaces scattered forms and chat messages with one system for running a hackathon. It enforces the rules that matter (four members, one team per problem, submissions only inside the 24-hour window, admin-only publishing) and issues certificates that can be verified.

## 14.2 Testing
|Test|Result|
|---|---|
|Automated tests (python -m unittest discover tests)|14 tests pass|
|Registration of four members, unique group number, one team per statement|Pass|
|Submission window and required files|Pass|
|Judge access limited to assigned teams; scoring and leaderboard|Pass|
|Admin-only publishing and certificate creation|Pass|
|Login lockout and CSRF checks|Pass|
|Run from the backend/ and frontend/ folder layout of this repository|Pass|

## 14.3 Limitations
- SQLite suits one college event, not thousands of simultaneous users.
- Emails need an SMTP account to be set up by the owner.
- Team members other than the leader cannot log in.
- No ML or automatic plagiarism detection.

## 14.4 Future scope
- Individual logins for all four members.
- Physical attendance with QR check-in.
- GitHub link validation and repository checks.
- Move to PostgreSQL or MySQL for larger events.
- College coordinator portal and multi-college dashboards.
- Mobile app for judges.
