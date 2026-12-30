# 11. Database Design

## 11.1 ER diagram
The database has 16 tables.

![Figure 11.1: Entity-relationship diagram|diagrams/er-diagram.png|0.95](x)

## 11.2 Data dictionary
PK = primary key, FK = foreign key, NN = not null, UQ = unique.

### Table: users

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|name|TEXT|NN|
|email|TEXT|NN, UQ|
|password_hash|TEXT|NN|
|role|TEXT|NN, checked|
|college|TEXT|NN, default ''|
|active|INTEGER|NN, default 1|
|session_version|INTEGER|NN, default 1|
|created_at|TEXT|NN|

### Table: hackathons

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|organizer_id|INTEGER|NN, FK to users|
|title|TEXT|NN|
|description|TEXT|NN|
|venue|TEXT|NN, default 'Online'|
|start_at|TEXT|NN|
|registration_deadline|TEXT|NN|
|submission_deadline|TEXT|NN|
|max_teams|INTEGER|NN, default 100|
|live_leaderboard|INTEGER|NN, default 0|
|results_published|INTEGER|NN, default 0|
|next_group|INTEGER|NN, default 1|
|created_at|TEXT|NN|

### Table: topics

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|hackathon_id|INTEGER|NN, FK to hackathons|
|title|TEXT|NN|

Table rules: UNIQUE (hackathon_id, title)


### Table: statements

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|topic_id|INTEGER|NN, FK to topics|
|body|TEXT|NN|

### Table: teams

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|hackathon_id|INTEGER|NN, FK to hackathons|
|name|TEXT|NN|
|leader_id|INTEGER|NN, FK to users|
|group_no|TEXT|UQ|
|statement_id|INTEGER|NN, UQ, FK to statements|
|registered_at|TEXT||
|created_at|TEXT|NN|

Table rules: UNIQUE (hackathon_id, name)


### Table: team_members

|Column|Type|Constraints|
|---|---|---|
|team_id|INTEGER|NN, FK to teams|
|position|INTEGER|NN, checked|
|name|TEXT|NN|
|email|TEXT|NN|
|phone|TEXT|NN|
|college|TEXT|NN|

Table rules: PRIMARY KEY (team_id, position); UNIQUE (team_id, email)


### Table: submissions

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|team_id|INTEGER|NN, UQ, FK to teams|
|title|TEXT|NN|
|summary|TEXT|NN|
|github_url|TEXT|NN|
|demo_url|TEXT|NN|
|submitted_at|TEXT|NN|

### Table: files

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|team_id|INTEGER|NN, FK to teams|
|uploaded_by|INTEGER|NN, FK to users|
|original_name|TEXT|NN|
|stored_name|TEXT|NN, UQ|
|size|INTEGER|NN|
|uploaded_at|TEXT|NN|
|kind|TEXT|NN, default 'extra'|

### Table: assignments

|Column|Type|Constraints|
|---|---|---|
|judge_id|INTEGER|NN, FK to users|
|team_id|INTEGER|NN, FK to teams|

Table rules: PRIMARY KEY (judge_id, team_id)


### Table: evaluations

|Column|Type|Constraints|
|---|---|---|
|judge_id|INTEGER|NN|
|team_id|INTEGER|NN|
|innovation|INTEGER|NN, checked|
|technical|INTEGER|NN, checked|
|impact|INTEGER|NN, checked|
|design|INTEGER|NN, checked|
|presentation|INTEGER|NN, checked|
|total|REAL|NN|
|feedback|TEXT|NN|
|updated_at|TEXT|NN|

Table rules: PRIMARY KEY (judge_id, team_id); FOREIGN KEY (judge_id, team_id) REFERENCES assignments(judge_id, team_id) ON DELETE CASCADE


### Table: certificates

|Column|Type|Constraints|
|---|---|---|
|code|TEXT|PK|
|hackathon_id|INTEGER|NN, FK to hackathons|
|leader_id|INTEGER|NN, FK to users|
|member_email|TEXT|NN|
|recipient|TEXT|NN|
|team_name|TEXT|NN|
|group_no|TEXT|NN|
|position|INTEGER|NN|
|score|REAL|NN|
|issued_at|TEXT|NN|

Table rules: UNIQUE (hackathon_id, member_email)


### Table: announcements

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|hackathon_id|INTEGER|FK to hackathons|
|author_id|INTEGER|NN, FK to users|
|title|TEXT|NN|
|body|TEXT|NN|
|created_at|TEXT|NN|

### Table: notifications

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|user_id|INTEGER|NN, FK to users|
|message|TEXT|NN|
|link|TEXT|NN, default ''|
|is_read|INTEGER|NN, default 0|
|created_at|TEXT|NN|

### Table: activity

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|user_id|INTEGER|FK to users|
|action|TEXT|NN|
|created_at|TEXT|NN|

### Table: messages

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|author_id|INTEGER|NN, FK to users|
|hackathon_id|INTEGER|FK to hackathons|
|audience|TEXT|NN|
|subject|TEXT|NN|
|body|TEXT|NN|
|created_at|TEXT|NN|

### Table: outbox

|Column|Type|Constraints|
|---|---|---|
|id|INTEGER|PK|
|message_id|INTEGER|NN, FK to messages|
|to_name|TEXT|NN|
|to_email|TEXT|NN|
|team_name|TEXT|NN|
|group_no|TEXT|NN|
|status|TEXT|NN, default 'queued',|
|error|TEXT|NN, default ''|
|sent_at|TEXT||
