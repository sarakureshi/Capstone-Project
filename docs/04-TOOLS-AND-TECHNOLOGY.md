# 4. Tools and Technology

## 4.1 Technology stack and justification
|Layer|Choice|Why it was chosen|
|---|---|---|
|Language|Python 3|Easy to read, widely taught, rich libraries|
|Web framework|Flask 3|Small and clear; blueprints keep each role separate|
|Database|SQLite via sqlite3|No server to install; one file; enough for a college event; foreign keys and constraints supported|
|Templates|Jinja2|Automatic HTML escaping protects against script injection|
|Front end|HTML, CSS, vanilla JS|No build step; works under a strict Content Security Policy|
|PDF|reportlab|Pure Python; produces the certificates|
|Mail|smtplib (optional)|Sends administrator messages to team members using a Gmail app password|

## 4.2 Development tools
- Visual Studio Code or any editor; Python venv for dependencies.
- unittest for automated tests (14 tests).
- Playwright and Graphviz were used to capture the screenshots and draw the diagrams in this report.

## 4.3 Deployment
The app runs locally with `python run.py` on port 5000. For a real event it can be placed on a college server behind a production WSGI server and HTTPS. Mail credentials are kept in a private `instance/mail.json` (or HV_SMTP_* environment variables) and are never committed to GitHub.
