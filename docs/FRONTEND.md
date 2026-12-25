# Unlived frontend

## Run locally

Use PowerShell in two terminals. The backend expects its existing private
configuration and the migrated Unlived database. The frontend was installed
with Node 24.11.1 and npm 11.6.2 using strict peer and engine checks.

```powershell
Set-Location C:\unlived\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
Set-Location C:\unlived\frontend
npm.cmd run dev -- --host 127.0.0.1
```

Open http://127.0.0.1:5173. Dependencies are installed in this workspace.
For a fresh checkout run `npm.cmd ci` in frontend first. Vite requires the
configured port. The existing backend permits the two local Vite origins.

## Environment and API

The browser uses http://127.0.0.1:8000/api/v1 by default. Override only with
a trusted backend URL including /api/v1 using VITE_API_BASE_URL in
frontend/.env.local. Restart Vite after changes. All VITE variables are public.
Never copy backend/.env or any provider key into the frontend.

The OpenAPI snapshot comes from app.main.app.openapi(). Regenerate from
frontend when contracts change.

```powershell
Push-Location ..\backend
.\.venv\Scripts\python.exe -B -c "from app.main import app; import json,pathlib; pathlib.Path('../frontend/openapi.json').write_text(json.dumps(app.openapi()))"
Pop-Location
.\node_modules\.bin\openapi-typescript.cmd openapi.json -o src/schema.d.ts --default-non-nullable false
```

src/api.ts wraps fetch with generated schema types, bearer authorization,
redirect rejection, form validation messages, cancellation on read changes
and centralized 401 handling. A per-goal in-flight request map prevents
duplicate generation in the same page. Reloading or using a second tab
resets this protection. Requests are never automatically retried in the UI.

## Pages and design

React, TypeScript, Vite, Tailwind CSS, React Router and Lucide power the app.
Manrope is bundled locally. src/style.css defines charcoal, sage and lime
tokens, light mode, focus rings, reduced motion, and responsive breakpoints.
src/Scenery.tsx draws an original seeded SVG mountain landscape.
src/ui.tsx holds shared inputs, dialogs, status messages and goal summaries.
Simple progress bars cover current data. Recharts and React Flow are deferred
until chart and graph features have data.

- /login and /register support account creation, login and a 15-128 character
  registration policy. The backend remains authoritative.
- / displays the authenticated dashboard. It shows the five most recent goals,
  nearest five active deadlines with capacity checks, and totals across active
  goals. Today's windows are whole-day capacity in the profile timezone.
- /onboarding, /profile and /settings share src/Lifestyle.tsx. Six tabs cover
  profile, weekly routines, commitments, productivity, motivation and review.
  Save each routine before continuing. An earlier end crosses midnight.
  Copying submits one request per day. If a later day conflicts, earlier
  successes remain saved. Reload before retrying. Saved data is server-side.
  The last onboarding step is a local per-user hint. Unsaved inputs do not
  persist. The theme preference applies to the signed-in workspace.
- /goals, /goals/new and /goals/:id use src/Goals.tsx. Search by text and
  filter by status. Enter a goal, then define success and dates. Save first.
  Generate with Sarvam invokes only the backend and can spend provider credits.
  A manual plan is also possible. Review estimates, assumptions, limitations,
  prerequisites and preliminary capacity. Edit items with the pencil buttons,
  save the reviewed draft and confirm activation in a separate dialog.
  A stale revision requires reloading and reviewing the current draft. Unsaved
  changes are not merged. Active tasks support status, criteria, estimates,
  milestone assignment and prerequisite edits. Archives are read-only.
- [Activity Journal and Procrastination Debt](ACTIVITY.md) share the authenticated
  activity report. Manual entries update the goal and the debt view.
- Planner, digital twin, simulator, future self, recovery and
  analytics are marked coming soon. Voice and rescue controls reserve space.
  Notification and autonomy settings persist, but there is no delivery or
  autonomous execution. No synthetic activity or predictions are shown.

## Authentication limitations

Only the access token is stored in sessionStorage for reloads in the same
tab. Startup verifies it with /auth/me. A protected 401 clears it and returns
to login. Logout removes the local session only. A stolen token remains usable
until expiry. Same-origin scripts can read sessionStorage, so an XSS flaw can
expose the token. Consider an HttpOnly cookie design with CSRF protection,
server-side revocation, HTTPS and CSP before deployment. No refresh tokens
or server-side logout were added.

## Build and verification

From frontend, run the following with port 5173 free for Playwright.

```powershell
npm.cmd run lint
npm.cmd run build
npm.cmd test
```

The production build runs strict TypeScript checks and emits dist/. Serve
with SPA history fallback to index.html and configure the backend origin
before deploying. The frontend is not published.

Playwright uses installed Chrome on desktop and a 390 x 844 mobile viewport.
It starts Vite on 5173 and a loopback-only test server on 8179. The harness
uses the backend test fixtures, a temporary signing key, PostgreSQL temporary
tables and a mock Sarvam transport. It requires the existing migrated local
unlived database. No live AI generation is part of npm test. Run backend
tests from backend with the following command.

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -o asyncio_default_fixture_loop_scope=function
```

Verified 6 browser tests and 166 backend tests passed. TypeScript, ESLint
and production build passed. The browser suite covers protected navigation,
registration, session restoration, logout and invalid sessions, onboarding
resume, weekday copying, commitments, profile and theme persistence, draft
review, editing, explicit activation, task progress, archival, a generation
error, a stale revision and mobile layout. The frontend snapshot matched the
running application schema. A source and bundle scan found no configured
backend credentials. Live generation, cross-browser and physical-device
testing, production hosting and a full accessibility audit remain unverified.

## Screenshots

Synthetic test accounts only. The goal example uses a mocked plan.

[Sign in](../frontend/screenshots/login.png) / [Dashboard](../frontend/screenshots/dashboard.png) /
[Mobile sign in](../frontend/screenshots/mobile-login.png) /
[Mobile dashboard](../frontend/screenshots/mobile-dashboard.png) /
[Light profile](../frontend/screenshots/profile-light.png) /
[Goal details](../frontend/screenshots/goal.png)
