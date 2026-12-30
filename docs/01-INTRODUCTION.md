# 1. Introduction

## 1.1 Background
Hackathons provide an opportunity for students and developers to enhance their technical skills, creativity, teamwork, and problem-solving abilities by developing innovative solutions within a limited time. However, managing registrations, team details, problem statements, project submissions, judging, results, and certificates through manual methods can be time-consuming and difficult to coordinate.
HackVerse – Online Hackathon Management Platform is developed to simplify and centralize these activities through a single web-based application. It enables administrators and organizers to manage hackathon events, participants to register in teams and select problem statements, and judges to evaluate submitted projects using predefined criteria. The platform also supports project submissions, leaderboard publication, and certificate generation, ensuring a more organized, transparent, and efficient hackathon management process.


## 1.2 Purpose
The purpose of HackVerse is to let an organizing college run a hackathon with correct data and little manual work. The system makes sure that:
•	one team leader registers all four members in a single form;
•	each problem statement is taken by one team only;
•	every team submits a GitHub link and a project zip during a fixed 24-hour window that starts with a live countdown;
•	judges score only the teams assigned to them, using a fixed five-criterion rubric;
•	only the administrator publishes results, which freezes the leaderboard and creates certificates;
•	every certificate carries a unique code that anyone can verify online.

## 1.3 Overview of the system
HackVerse is a Flask (Python) web application with an SQLite database. It has four kinds of user: participant (team leader), organizer, judge and administrator. Organizers create hackathons and problem statements; participants register and submit; judges score; the administrator manages accounts, publishes results, sends messages to teams and views reports.
