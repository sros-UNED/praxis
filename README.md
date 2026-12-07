# Praxis (TeacherAI)

TeacherAI is an open-source tutor for second-language writing in English. An LLM first corrects the student's text and then proposes practice targeted at the student's most frequent kinds of error; deterministic rules decide what is practised and when the student moves on. The evaluation materials for the EDUCON 2027 paper are in [sros-UNED/teacherAI_eval](https://github.com/sros-UNED/teacherAI_eval).

# Deployment

## Backend

  Create and activate a virtual environment:
  ```
  python -m venv .venv
  .venv/Scripts/Activate.ps1        # Windows (PowerShell)
  source .venv/bin/activate         # macOS / Linux
  python -m pip install --upgrade pip setuptools wheel
  ```
  Install the requirements:
  ```
  cd backend
  pip install -r requirements.txt
  ```
  Put a `.env` file with the OpenAI key in the `backend` directory:
  ```
  OPENAI_API_KEY=your_secret_key_here
  ```
  Start the backend:
  ```
  python hello.py
  ```

## Database and migrations

The schema is managed with Alembic. **After every `git pull` that brings migrations, and
before starting the application:**

```
cd backend
alembic upgrade head
```

If this is not done, the application **refuses to start** and reports which revision the
database is at and which one the code expects. This is deliberate: serving with an old
schema seems to work until someone touches the missing column, and by then there is a
student in front of the screen.

A new database (first start, or the tests) is created by the application itself and
stamped with the current revision, so nothing needs to be done in that case.

To change the schema, edit the models in `models/database.py` and then run

```
alembic revision --autogenerate -m "what changes, in one line"
```

ALWAYS reviewing the generated file before applying it: autogenerate gets the columns
right but not always the types or the indexes. Data migrations, such as filling in missing
enrolments, are written by hand with `alembic revision -m "..."` and in SQL, not with the
models: a migration must still work a year from now, when the models have changed.

The database URL comes from `models.database.DATABASE_URL` (the same one the application
uses, honouring `DATABASE_URL` from the environment), so it does not need to be set in
`alembic.ini`. To migrate another database once:
`alembic -x url=sqlite:////path/other.db upgrade head`.

Related variables: `DATABASE_URL` (SQLite in `backend/instance/` by default) and
`SEED_DEMO_COURSE`, which creates a demo course («Curso Demo») at start-up and should be
set to `false` in production, so that a course nobody created does not appear in the
teacher's panel.

## Deployment with Docker

```
docker compose -f compose_praxis.yml up --build
```

The `-f` is not optional: Docker does not look for this file name by itself, and it is
named this way to avoid confusion with the inherited `docker-compose.yml`, which deploys
third-party images with the code from September 2025.

When the container starts, it applies pending migrations and only then starts gunicorn.
This is done there and not inside the application because gunicorn starts four workers,
and four processes must not touch the schema at the same time. If a migration fails, the
container stops: that is better than serving on a half-migrated schema.

Direct dependencies are pinned in `backend/requirements.txt`;
`backend/requirements.lock.txt` keeps the full environment so it can be reproduced if
something breaks.

## Operation

`GET /api/health` checks that the database responds and which schema revision it is at,
without requiring a token. The compose healthcheck uses it, so a container that starts but
does not serve is not reported as healthy. It returns `200` if everything works and `503`
if the database does not respond or the schema is behind the migrations. It distinguishes
the three cases on purpose (the database fails, the schema is old, the revision is
unknown) because they are different problems and each one requires looking at a different
log.

Logging goes to standard output, as it should in a container: Docker handles rotation,
which is why the compose file sets `max-size`. Outside a container, `LOG_FILE` asks for a
file with its own rotation. In neither case is the student's text logged: an essay is
personal data and a log is not the place to keep it. For each call to the model, the cost
is logged, not the content.

`CORS_ORIGINS` no longer defaults to `*` but to the local frontend. The wildcard is still
possible, but it has to be requested explicitly and a warning is written to the log.

## Usage limits and model cost

Each correction is a paid call to a language model. Without a limit, a retry loop or a
forgotten browser tab could spend in one afternoon the budget for a whole term, so the six
routes that call the model are rate-limited.

There are two limits, and they are not the same:

- The **daily** limit (`LLM_LIMIT_PER_DAY`, 60 by default) is counted on the `llm_usage`
  table, which is shared by all processes, so it is exact. This is the one that protects
  the budget.
- The **hourly** limit (`LLM_LIMIT_PER_HOUR`, 30) is handled by Flask-Limiter and lives in
  the memory of each gunicorn worker, of which there are four: the effective limit can be
  up to four times the configured one. It is meant to stop bursts. To make it exact, point
  `RATELIMIT_STORAGE_URI` to a shared Redis.

Both are counted **per user, not per IP address**: in a classroom, sixty students share
the school's IP address, and a per-IP limit would leave them without service within ten
minutes. When a limit is exceeded the response is `429`. `LLM_LIMIT_ENABLED=false`
disables limiting entirely.

The `llm_usage` table stores one row per call with the route, provider, model, tokens and
time taken (no student text), so that the question "how much does a group of 60 cost in a
term?" can be answered with data rather than an estimate.
`services.uso_service.resumen_de_gasto(db)` summarises it.

## The student report for the teacher

When the teacher clicks on a student, they see a five-panel report drawn on the server,
the student's essays with the errors underlined, and a button to download it as a PDF.

    GET /api/students/<id>/dashboard        the figures as JSON
    GET /api/students/<id>/dashboard.png    the same report as an image
    GET /api/students/<id>/report.pdf       the report and the full essays
    GET /api/students/<id>/essays           the essays with their errors

All four accept `?min_alumnos=N` (between 2 and 200, 10 by default) and all four require
the person asking to be one of the student's teachers.

The drawing is done on the server with matplotlib (hence the dependency) so that the
screen and the PDF cannot show different things. If matplotlib is not installed,
`dashboard.png` and `report.pdf` return 503 with a clear message and the rest of the system
keeps working.

What is drawn and why:

1. **Improvement by type of error.** The core of the report. It compares the first half of
   the student's essays with the second half, for each class of error. It is not a cut at
   a fixed date, so a student who submitted a lot in October and little in November is not
   penalised by the calendar.
2. **Distribution of the exercises the student has received.** To check whether what the
   system asks the student to practise is related to what the student gets wrong.
3. **Context: errors per 100 words, together with the length of each essay.** The two
   always go together, on purpose: a rate that falls while the text gets shorter is not an
   improvement, it is a student writing less. The rate per 100 words is context, not the
   core of the report.
4. **The student's position in the class**, as an anonymous scatter plot.
5. **The student's progress compared with the class median.**

Panels 4 and 5 are only drawn if the group reaches the minimum number of students chosen
by the teacher and the student has at least three essays; otherwise the panel shows a
frame with the reason written inside, rather than being left blank.

**The report does not show reliability by class of error.** This is a deliberate decision.
What the reader should know is that the automatic correction detects around nine in ten
spelling mistakes, but fewer than half of the grammar errors and fewer than a quarter of
the connector errors. A falling panel may mean a student who is improving or a detector
that is missing errors. That is why the essays are shown alongside, to be read.

No PNG or PDF is stored: they are generated on request from `essays`, `detected_errors`
and `session_exercises`. There are no snapshots to keep in sync or that could become
outdated.

## What students see of their own progress

    GET /api/me/progress

There is no identifier in the route, on purpose: each student sees their own progress. A
`/students/<id>/...` route would have to be protected against a student entering another
student's number, and the way not to get that check wrong is not to need it.

This is not a reduced version of the teacher's report. The two readers have opposite
needs: the teacher needs to know which of thirty students to pay attention to, and the
student needs to know what to do tomorrow. Hence three differences:

- **The core is the student's own improvement, not their level.** Comparing students with
  themselves in September rewards effort; comparing them with the best in the class rewards
  the starting point, which they did not choose.
- **There is a streak**, which does not exist in the teacher's report. It measures
  consistency rather than results, and it is the one thing every student can raise,
  whatever their starting level.
- **The comparison with the class is based on how much each student has improved**, shown
  as anonymous points, with no order and no positions.

**Why there is no leaderboard.** It was considered as a way to increase engagement and
rejected for good reasons. A ranking by errors per 100 words would order students by how
many of their errors the system can see (nine in ten spelling mistakes, fewer than half of
the grammar errors) and not by how well they write. Worse, errors per 100 words is a rate,
so it improves by writing less and more simply, which is the opposite of what is wanted.
And a competition introduced at the same time as the tool would make it impossible to know
afterwards whether any improvement came from the feedback or from the competition. A test
checks that the comparison shows no positions or names; if it is ever sorted and
numbered, it is no longer this feature.

**The streak** (`services/racha.py`) counts weeks, Monday to Sunday. A week counts if the
student submitted an essay or answered exercises: `created_at` is when the student
submitted and `updated_at` is when the session was last touched.
`session_exercises.created_at` is not used, because it is when the exercises were
generated and coincides to the minute with the correction.

Three details that are not obvious:

- Dates are converted to the classroom's time zone before assigning the week. They are
  stored in UTC, and a submission on Sunday at 23:30 in Spain is already Monday in UTC: it
  would split a streak that the student did not break.
- The current week does not break the streak until it has ended.
- **Holidays do break it.** This is a deliberate decision: students can practise at
  Christmas.

## Frontend

  Install nodeenv to deploy the frontend:
  ```
  pip install nodeenv
  nodeenv -p --node=20
  ```
  Activate the virtual environment:
  ```
  cd <path-to-the-repository>
  .venv/Scripts/Activate.ps1        # Windows (PowerShell)
  source .venv/bin/activate         # macOS / Linux
  cd frontend
  ```
  Install the dependencies:
  ```
  npm install
  ```
  Run the frontend:
  ```
  npm run dev
  ```
The application will be available on port 8080: http://localhost:8080
