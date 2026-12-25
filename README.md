# Unlived

**Meet the life you could live.**

Unlived is an AI planning application that turns goals into editable task graphs and checks whether the work fits into a shared calendar.

[Architecture](#architecture) | [Local setup](#local-setup) | [Verification](#verification) | [Product roadmap](#product-roadmap)

## The problem

Three goals can each look achievable when you check them separately. If each plan assumes the same two free hours after work, the conflict may only become obvious when a deadline slips.

## How Unlived plans across goals

1. **Model the week.** Set sleep, meals, classes, work and preferred focus periods. Unlived derives available windows in your time zone.
2. **Review the AI proposal.** Sarvam suggests milestones, task estimates and prerequisites. Edit the draft or build a plan manually before activating it.
3. **Find dependencies that matter.** The Goal Digital Twin detects cycles and computes critical paths, slack and downstream impact. The critical path gives a lower bound on duration before calendar constraints.
4. **Check the calendar.** The scheduler shares time across active goals, reserves breaks and reports deficits. Review the proposal before confirmation. Regeneration protects locked sessions and history.

## Demonstration

In a [reproducible three-goal example](docs/INTELLIGENT_SCHEDULER.md#reproducible-example), exams, Python and a portfolio require **600 minutes**. Of 540 available minutes, 450 fit as work, 30 go to breaks and 60 remain in gaps too short for rest plus another session. The planner flags a **150-minute shortfall**, including a portfolio task blocked by an unfinished prerequisite. This is a synthetic test case.

## Implemented capabilities

| Surface | Implemented |
| --- | --- |
| Web and API | Registration, sign-in, profile, routines, preferences, commitments, goal creation, manual or AI-assisted plans, draft editing, activation, progress and archival |
| Web and API | [Activity Journal and debt](docs/ACTIVITY.md), task progress, planned versus actual time, self-reported obstacles and recovery targets |
| Web | Dashboard foundation, theme switching and responsive layouts |
| API | Goal Digital Twin, cycle checks, topological order, critical paths, float and downstream impact |
| API | Multi-goal scheduling, feasibility, focus sessions, breaks, draft review, edits, locks, confirmation and regeneration |

Use the authenticated API for scheduling and Digital Twin analysis. Their web views are planned.

### Screenshots

Synthetic accounts from the Chrome tests. The goal screenshot uses a mocked plan.

| Dashboard | Goal details |
| --- | --- |
| ![Dashboard with a synthetic account](frontend/screenshots/dashboard.png) | ![Reviewed Python goal with milestones](frontend/screenshots/goal.png) |

[Sign in](frontend/screenshots/login.png) · [Mobile dashboard](frontend/screenshots/mobile-dashboard.png) · [More views](docs/FRONTEND.md#screenshots)

## Architecture

The language model drafts a plan. Python services validate its structure, calculate dependencies and allocate time. This keeps deadline calculations reproducible for fixed inputs and lets manual planning work without provider access.

~~~mermaid
flowchart TD
    UI[React web app] --> API[FastAPI and bearer authentication]
    Docs[Swagger UI] --> API
    API --> Life[Lifestyle and availability]
    API --> Goals[Goal review and activation]
    Goals --> Client[Sarvam client and Pydantic validation]
    Client --> LLM[Sarvam Token Factory / sarvam-105b]
    API --> Twin[NetworkX Goal Digital Twin]
    API --> Plan[Deterministic scheduler]
    Life --> Plan
    Twin --> Plan
    Goals --> Store[SQLAlchemy and psycopg]
    Life --> Store
    Plan --> Store
    Twin --> Store
    Store --> DB[(PostgreSQL)]
~~~

### Technology stack

- **Web** uses React 19, TypeScript, Vite, Tailwind CSS and generated OpenAPI types.
- **Backend** uses Python, FastAPI, Pydantic, Argon2 via pwdlib, PyJWT, NetworkX and HTTPX.
- **AI** uses [Sarvam Token Factory](docs/SARVAM_INTEGRATION.md) V2 chat completions with `sarvam-105b`. Text, structured JSON and goal decomposition were verified live during development. Automated tests mock generation. Saaras and Bulbul are planned.
- **Storage** uses PostgreSQL, SQLAlchemy and Alembic. Users own profiles, preferences, routines and commitments. Goals contain milestones, tasks and dependency edges. Daily schedules group proposed and confirmed task sessions and breaks. Composite foreign keys enforce ownership. A partial GiST exclusion constraint prevents overlapping active reservations per user.

## Local setup

These PowerShell commands start from the repository root. Use Python 3.11, Node.js 24 with npm 11, PostgreSQL with psql, and installed Google Chrome for browser tests. The development environment used Python 3.11.9 and Node 24.11.1.

### 1. Prepare PostgreSQL

Use a dedicated local database named `unlived` on port 5432. For a fresh installation, have a local administrator run the following inside psql once. Skip creation for an existing installation.

~~~sql
CREATE ROLE unlived_app LOGIN;
\password unlived_app
CREATE DATABASE unlived OWNER unlived_app;
~~~

The role needs schema creation privileges for migrations and temporary table privileges for tests. No extra PostgreSQL extensions are required. The scheduler uses built-in range types and GiST. Never point this setup at a shared production database.

### 2. Configure the backend

~~~powershell
Set-Location backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
~~~

Edit the private file locally before running the app.

| Setting | Local value |
| --- | --- |
| DB_HOST, DB_PORT, DB_NAME | localhost, 5432, unlived |
| DB_USER, DB_PASSWORD | Dedicated login and its private password |
| JWT_SECRET_KEY | Unique random secret generated locally with a password manager, at least 32 random bytes |
| JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES | HS256, 60 |
| SARVAM_API_KEY | Leave empty for manual plans and tests. Set privately for live generation, which can spend credits |
| SARVAM_LLM_BASE_URL, SARVAM_LLM_MODEL | https://api.sarvam.ai/v2 and sarvam-105b |
| SARVAM_REQUEST_TIMEOUT, SARVAM_MAX_RETRIES | 30 seconds and 2 retries |

Use plain UTF-8 and quote values containing dotenv special characters. Shell environment variables may override the file. Keep all credentials exclusively on the backend.

### 3. Migrate and run

From backend, verify the database target first.

~~~powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
~~~

Expected revision is `7333a3982aa3`. Check [API health](http://127.0.0.1:8000/health), [database health](http://127.0.0.1:8000/health/db) and [Swagger UI](http://127.0.0.1:8000/docs).

### 4. Start the web app

In another terminal from the repository root, run

~~~powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
~~~

Open [Unlived](http://127.0.0.1:5173). The default API URL is http://127.0.0.1:8000/api/v1. For a trusted alternative, copy [frontend/.env.example](frontend/.env.example) to frontend/.env.local and edit VITE_API_BASE_URL. All VITE variables are public.

Register a synthetic account, complete your weekly routine and create a goal. Choose manual planning to avoid provider calls. Review and activate the plan. Use Swagger with your local bearer token to explore the graph and schedule APIs.

## Verification

From the root, with the migrated local database available and ports 5173 and 8179 free, run

~~~powershell
Push-Location backend
.\.venv\Scripts\python.exe -B -m pytest -q -o asyncio_default_fixture_loop_scope=function
Pop-Location
Push-Location frontend
npm.cmd run lint
npm.cmd run build
npm.cmd test
Pop-Location
~~~

The Playwright suite starts its own servers and regenerates synthetic screenshots. Tests use temporary PostgreSQL tables. The latest full regression run passed **166 backend tests and 6 Chrome tests**, with zero failures. ESLint, strict TypeScript and the production build passed.

To reproduce the three-goal demonstration, run this isolated test from backend with the migrated development database available.

~~~powershell
.\.venv\Scripts\python.exe -B -m pytest -q -s tests/test_scheduler.py::test_three_goals
~~~

## Product roadmap

The following capabilities are planned. The [implementation checklist](docs/PROGRESS.md) tracks individual requirements and verification history.

| Area | Planned capabilities |
| --- | --- |
| Planning workspace | Interactive dependency graph, critical path visualization and calendar review in the web app |
| Activity and adherence | Natural language and voice logging, discretionary time analysis and guided root cause review |
| Consequence analysis | Domino Effect, scenario comparisons and hypothetical Future Self projections |
| Recovery | Approval-aware LangGraph Recovery Agent, verified tools, Rescue Me, behavioral memory and constructive feedback |
| Voice and insights | Saaras transcription, Bulbul speech synthesis, multilingual commands, analytics and notifications |
| Production readiness | Session hardening, accessibility, broader browser coverage, agent evaluation and deployment |

## Limits and security

- Generated estimates and success criteria need human review. Deadline projections are heuristic. A scheduled session is never evidence that work occurred.
- Access tokens live in sessionStorage. Logout clears the local session. Server revocation, production HTTPS and CSP hardening, cross-browser checks and a full accessibility review remain open.
- Keep private environment files, backups, traces and logs out of Git. Rotate exposed credentials at their source. Review screenshots and generated contracts before publishing updates.
- Use synthetic data for demos. Live generation sends goal context to Sarvam. Avoid sensitive personal information.

See [progress](docs/PROGRESS.md), [lifestyle](docs/LIFESTYLE.md), [goal management](docs/GOAL_MANAGEMENT.md), [Digital Twin](docs/GOAL_DIGITAL_TWIN.md), [scheduler](docs/INTELLIGENT_SCHEDULER.md) and [frontend](docs/FRONTEND.md) for details.

## Acknowledgment

Unlived participated in the Stop Procrastinating track of the Sarvam AI Year-End Hackathon.
