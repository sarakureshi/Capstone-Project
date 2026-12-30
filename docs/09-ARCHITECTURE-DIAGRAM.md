# 9. Architecture Diagram

## 9.1 System architecture
HackVerse is a three-tier web application. The browser sends requests to Flask. A security layer checks the session, CSRF token and security headers. Blueprints handle the routes of each role and call shared business rules in core.py. Data is stored in one SQLite file and uploaded zips in a folder beside it. The only optional external service is an SMTP server for team messages.

![Figure 9.1: System architecture|diagrams/architecture.png|0.8](x)

## 9.2 Machine-learning pipeline
There is no ML pipeline in this project.

## 9.3 Design decisions
- **SQLite and raw SQL** keep the project easy to install and to read.
- **Blueprints per role** keep permissions simple and testable.
- **Fixed 24-hour window** calculated from the start time, so no separate end date can be wrong.
- **Admin-only publishing** so that results are never released before every score is in.
- **Strict CSP, no inline scripts**, so every script is a static file.
- **Messages saved before sending**, so nothing is lost if mail is not configured.
