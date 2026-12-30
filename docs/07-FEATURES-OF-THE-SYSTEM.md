# 7. Features of the System

## 7.1 Features by role
**Participant (team leader)**
- Register a team of four in one form; receive a registration number.
- Choose one problem statement that no other team has taken.
- See a live countdown to the start, then the 24 hours left.
- Submit a GitHub link and a project zip (demo link optional); see judges' scores and feedback after results.
- Download certificates for all four members.

**Organizer**
- Create and edit hackathons; set registration deadline, start time and maximum teams.
- Add topics, each with five problem statements.
- Assign judges to teams; open GitHub links and zips; see the leaderboard.

**Judge**
- See only assigned teams; open the GitHub link and zip; score innovation (25%), technical execution (30%), real-world impact (20%), UI/UX (15%) and presentation (10%), each from 0 to 10; leave feedback.

**Administrator**
- Create organizer, judge and admin accounts; activate, disable and reset passwords.
- Publish results after all scores are in; this freezes the leaderboard and creates certificates.
- Send messages to one team or all teams; view reports and activity.

## 7.2 Validation features
- Four members required with name, email, phone and college.
- One team per problem statement; unique registration number.
- Submission accepted only inside the 24-hour window.
- Final score is a weighted average of judges' scores.

## 7.3 Security features
- Passwords hashed; sessions are invalidated on password reset.
- CSRF token on every form; Content Security Policy blocks inline scripts.
- Login lockout after five failed attempts.
- Role checks on every route; judges can reach only assigned teams.
- Uploads limited in size; stored under names that cannot be guessed.
- Activity log of important actions.
