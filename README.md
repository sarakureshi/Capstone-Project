# HackVerse — Online Hackathon Management Platform

HackVerse is a web-based hackathon management platform that streamlines the complete hackathon lifecycle, from team registration and problem statement allocation to project submissions, judging, results, and certificate generation. It provides role-based access for administrators, organizers, judges, and participants, enabling centralized event management, structured project evaluation, leaderboard publication, and efficient communication.


## Tech Stack

| **Layer** | **Technology** |
|---|---|
| Frontend (web) | React, TypeScript, Tailwind CSS |
| Backend | Node.js, Express.js, TypeScript |
| Database | PostgreSQL |
| Authentication | JWT, Role-Based Access Control |
| Project Submission | GitHub Repository Links, ZIP File Upload |
| Evaluation | Five-Criterion Judging and Scoring System |
| Certificates | PDF Certificate Generation |
| Communication | Email Notifications and Announcements |
| Deployment | Localhost (`http://127.0.0.1:5000/`) |

## Repository Structure
hackverse/
├── README.md
├── .gitignore
│
├── docs/
│   ├── 01-INTRODUCTION.md
│   ├── 02-PROJECT-DEFINITION.md
│   ├── 03-PROJECT-PROFILE.md
│   ├── 04-TOOLS-AND-TECHNOLOGY.md
│   ├── 05-FEASIBILITY-STUDY.md
│   ├── 06-MODULES-OF-THE-SYSTEM.md
│   ├── 07-FEATURES-OF-THE-SYSTEM.md
│   ├── 08-USERS-OF-THE-SYSTEM.md
│   ├── 09-ARCHITECTURE-DIAGRAM.md
│   ├── 10-UML-DIAGRAMS.md
│   ├── 11-DATABASE-DESIGN.md
│   ├── 12-GUI-DESIGN.md
│   ├── 13-MIS-REPORTS-DESIGN.md
│   ├── 14-CONCLUSION-AND-FUTURE-SCOPE.md
│   ├── openapi.yaml
│   │
│   ├── diagrams/
│   │   ├── architecture.png
│   │   ├── use-case-diagram.png
│   │   ├── activity-diagram.png
│   │   ├── class-diagram.png
│   │   └── er-diagram.png
│   │
│   ├── screens/
│   │   ├── home-page.png
│   │   ├── login-page.png
│   │   ├── participant-dashboard.png
│   │   ├── organizer-dashboard.png
│   │   ├── judge-dashboard.png
│   │   └── admin-dashboard.png
│   │
│   └── certificates/
│       └── sample-certificate.pdf
│
├── frontend/
│   └── web/
│       ├── public/
│       │   ├── images/
│       │   ├── icons/
│       │   └── assets/
│       │
│       ├── src/
│       │   ├── components/
│       │   │   ├── common/
│       │   │   ├── auth/
│       │   │   ├── hackathon/
│       │   │   ├── teams/
│       │   │   ├── submissions/
│       │   │   ├── judging/
│       │   │   ├── leaderboard/
│       │   │   └── certificates/
│       │   │
│       │   ├── pages/
│       │   │   ├── Home/
│       │   │   ├── Login/
│       │   │   ├── Register/
│       │   │   ├── Participant/
│       │   │   ├── Organizer/
│       │   │   ├── Judge/
│       │   │   ├── Admin/
│       │   │   ├── Hackathons/
│       │   │   ├── Submissions/
│       │   │   ├── Leaderboard/
│       │   │   └── Certificates/
│       │   │
│       │   ├── services/
│       │   ├── context/
│       │   ├── hooks/
│       │   ├── routes/
│       │   ├── utils/
│       │   ├── App.tsx
│       │   └── main.tsx
│       │
│       ├── .env.example
│       ├── package.json
│       └── tsconfig.json
│
├── backend/
│   ├── src/
│   │   ├── config/
│   │   │   ├── database.ts
│   │   │   └── email.ts
│   │   │
│   │   ├── controllers/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── middleware/
│   │   ├── services/
│   │   ├── utils/
│   │   └── validators/
│   │
│   ├── uploads/
│   ├── logs/
│   ├── .env.example
│   ├── package.json
│   └── tsconfig.json
│
└── database/
    ├── schema.sql
    ├── seed.sql
    └── migrations/
