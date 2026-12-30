# 5. Feasibility Study

## 5.1 Technical feasibility
All components are open-source and run on an ordinary laptop. The system needs only Python and two packages. It has been built, run and tested with 14 automated tests and browser checks of the main screens.

## 5.2 Economic feasibility
There is no licence cost. SQLite needs no database server and hosting can be one college PC or a small cloud machine. The only possible cost is an SMTP account, and a free Gmail app password is enough.

## 5.3 Operational feasibility
Each role gets a simple portal. A team leader fills one form for all four members. Organizers and the administrator use the same navigation style. Messages are saved even when mail is not set up and can be sent again later.

## 5.4 Schedule feasibility
The project was built in stages: base site and roles, team registration and problem statements, submissions with the 24-hour countdown, judging and results, certificates, and email messages. Each stage was demonstrated and tested before the next began.

## 5.5 Legal and ethical feasibility
Only data needed for the event is stored (name, email, phone, college). Passwords are hashed and never shown. Secrets such as the mail password stay out of the code and out of GitHub. Certificate verification shows only the name, event, team and issue date.
