# 6. Modules of the System

## 6.1 Modules
|Module|Purpose|
|---|---|
|Authentication|Login and logout, public sign-up (participants only), lockout after 5 wrong passwords for 5 minutes, profile and password change|
|Team registration|One form for a leader plus three members, registration number, one team per problem statement|
|Hackathon management|Organizer creates events, deadlines, topics (five statements each), and sees teams|
|Submission|GitHub link and project zip during the 24-hour window, countdown, extra files|
|Judging|Judge assignment, five-criterion rubric, live or final leaderboard|
|Results and certificates|Admin-only publishing, PDF certificates with unique codes, public verification|
|Messaging|Admin messages emailed to team members, outbox with Send again|
|Announcements and notifications|Public announcements and per-user notifications|
|Reports and activity|Summary and per-hackathon CSV, activity log|

## 6.2 Main routes (API endpoints)
|Area|Path|Method|Use|
|---|---|---|---|
|Public|/ , /hackathons/<id>|GET|Home and hackathon details|
|Public|/login , /register|GET, POST|Sign-in and team sign-up|
|Public|/verify , /verify/<code>|GET|Certificate check|
|Public|/hackathons/<id>/leaderboard , .json|GET|Leaderboard and live data|
|Participant|/dashboard , /teams/<id>|GET, POST|Team page, submission|
|Organizer|/hackathons/new , /<id>/edit , /<id>/manage|GET, POST|Events, statements, judge assignment|
|Judge|/review/<team id>|GET, POST|Scoring|
|Admin|/admin/users , /reports , /activity|GET, POST|Accounts, reports, activity|
|Admin|/admin/email , /email/<id>|GET, POST|Messages to teams|
|Shared|/files/<id> , /certificates/<code>.pdf|GET|Downloads|
|Shared|/announcements , /notifications , /profile|GET, POST|Notices and profile|

## 6.3 Machine-learning module
HackVerse does not use machine learning. Scoring is done by human judges against a rubric. The ml/ folder of the repository therefore holds only a note saying so.
