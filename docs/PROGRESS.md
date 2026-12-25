# Unlived development progress

[Master specification](../AGENTS.md) | [Product roadmap](../README.md#product-roadmap)

Checked items reflect verified work. Roadmap entries summarize the detailed tasks below. Commit and push only with explicit approval.

## Verified foundation

- [x] Project directory structure.
- [x] Python virtual environment.
- [x] Backend dependencies.
- [x] FastAPI configuration.
- [x] PostgreSQL connection.
- [x] SQLAlchemy engine and sessions.
- [x] User model.
- [x] Alembic configuration.
- [x] Initial users-table migration, revision 001babc148a1.
- [x] JWT secret generation.
- [x] VS Code interpreter configuration.
- [x] Git initialization and secret exclusions.
- [x] Successful HTTP tests for root and health endpoints.

## Platform readiness

- [x] Implement and test registration, login and current-user authorization.
- [ ] Revoke the exposed Sarvam API key and replace it privately.
- [ ] Rotate the PostgreSQL application password and verify connectivity.
- [x] Configure Sarvam API access on the backend.
- [x] Establish the automated test suite.
- [x] Initialize the frontend.
- [x] Document module security checks, tests and approval requirements for Git publication.

## Complete functional requirements

### User authentication

- [x] Registration.
- [x] Login.
- [x] Secure Argon2 password hashing.
- [x] JWT authentication.
- [x] Protected API endpoints.
- [x] User-specific data isolation.
- [ ] Logout and session handling.
- [ ] JWT revocation and login rate limiting.
- [ ] Concurrent registration stress test.
- [ ] Configure pytest-asyncio fixture scope persistently.
- [ ] Verify ownership separately for each future module.

Verified with the backend virtual environment on 2026-12-25. The full suite passed
24 tests with zero failures using transaction-scoped PostgreSQL temporary tables.
Swagger and OpenAPI expose registration, login and bearer-protected current-user
retrieval under `/api/v1/auth`. Isolation was verified for `/me`. Duplicate
registrations returned 409 and the session remained usable. Concurrent requests
were not separately load-tested. Alembic reported no drift at `001babc148a1`.

### User profile and lifestyle onboarding

Collect and persist:

- [x] Name.
- [x] Occupation.
- [x] Timezone.
- [x] Preferred language.
- [x] Wake-up and sleeping times.
- [x] College or working hours.
- [x] Meal timings.
- [x] Exercise timings.
- [x] Leisure time.
- [x] Fixed commitments.
- [x] Available productive hours.
- [x] Preferred working periods.
- [x] Common distractions.
- [x] Motivation preferences.
- [x] Agent autonomy and approval preferences.

- [x] Update lifestyle details. Name and email remain read-only account fields.


Verified on 2026-12-25 with revision `58f6937b990c` at head and no Alembic drift.
The full backend suite passed 47 tests with zero failures (24 existing, 23 new).
All 17 [lifestyle operations](LIFESTYLE.md) require authentication. Tests covered
ownership, completion, validation, overnight carryover, DST and overlapping blocks.
Approval policy is implemented for preferences. Execution workflows remain pending.

### Goal management

- [x] Support multiple simultaneous goals.
- [x] Goal title and description.
- [x] Deadline.
- [x] Priority.
- [x] Current skill or progress level.
- [x] Measurable success criteria.
- [x] AI-generated milestones.
- [x] AI-generated tasks.
- [x] Estimated task effort.
- [x] Task dependencies.
- [x] User review and editing before confirmation.
- [x] Goal progress tracking.

[Backend contract and live demonstration](GOAL_MANAGEMENT.md)

- [x] Review versioned drafts, reject stale confirmation and verify atomic rollback.
- [x] Validate goal-local dependencies and topological order with NetworkX.
- [x] Compare outstanding effort with shared preliminary capacity.
- [x] Confirm a synthetic live Sarvam draft in isolated PostgreSQL tables.

Goal management was verified at revision `1d95a8e5bcff`. All 106 tests passed (77 existing and
29 goal tests). One live generation used 1,864 tokens in 4,378.6 ms. Nine
tasks totaled 1,020 minutes against 3,600 available. Review generated prose
for inconsistent totals and overly demanding criteria. Visualization and consequence analysis remain pending.

### Goal Digital Twin

- [x] Represent goals, milestones and tasks as a directed acyclic dependency graph.

Use NetworkX for:

- [x] Dependency validation.
- [x] Cycle detection.
- [x] Topological sorting.
- [x] Critical path analysis.
- [x] Identify descendants and remaining downstream effort.
- [ ] Simulate downstream delays.
- [ ] Goal completion feasibility.
- [ ] Dependency visualization.

### Intelligent daily planner

Generate feasible daily schedules using:

- [x] User availability.
- [x] Lifestyle and fixed commitments.
- [x] Task priorities.
- [x] Deadlines.
- [x] Estimated effort.
- [x] Task dependencies.
- [x] Rest periods.
- [x] Existing workload.

- [x] Draft review, revision, confirmation, locking and explicit regeneration.

[Scheduler implementation and worked example](INTELLIGENT_SCHEDULER.md)
verified against Unlived at Alembic head 7333a3982aa3 with no schema drift.
The isolated three-goal scenario allocated 450 of 600 work minutes and
preserved history and locked work during regeneration. Backend tests passed
166/166 (132 existing and 34 new). All 33 earlier OpenAPI paths were preserved.
Frontend lint, type checking and production build passed. The unchanged
browser suite passed 6/6 on rerun after an initial timeout.

- [ ] Support dynamic rescheduling when tasks are missed or completed early.

### Activity tracking

Verification on 2026-12-26

- PostgreSQL upgraded from 7333a3982aa3 to 50b0757dac02. Alembic check
  reported no changes and current confirmed head. Downgrade was not run.
- Backend suite passed 175 tests. After adding typed report responses and
  linked block minutes, all nine activity tests passed again.
- Chrome passed seven tests including delay, debt and recovery. Temporary
  servers required manual shutdown. TypeScript, Vite and ESLint passed.
- Publication replay passed all nine activity tests, including the scheduled
  two-delay scenario with one possible signal and full recovery.
- Initial failures exposed an ambiguous owner filter, an incorrect test
  response path and an outdated protected route count. All were corrected.

[Manual logging and debt demonstration](ACTIVITY.md) covers the API and web
workflow. Detection uses explicit reasons and counts repeated delays. Root
causes are user selections, not inferred diagnoses. Schedule adherence here
covers elapsed minutes and logging coverage. Deadline feasibility and
discretionary time analysis remain open. Activity records supply completion,
signal and workload history without separate derived tables.

- [x] Manual activity logging.
- [ ] Natural language activity logging.
- [ ] Voice-based activity logging.
- [x] Task completion and partial completion.
- [x] Actual time spent.
- [x] Planned versus actual activity comparison.
- [x] Postponed and missed tasks.
- [ ] User confirmation for ambiguous updates.

### Procrastination detection

Analyze:

- [x] Schedule adherence.
- [x] Task completion rates.
- [x] Repeated postponement.
- [x] Workload deficits.
- [ ] Discretionary time deviations.
- [ ] Deadline risk.

- [x] Do not automatically classify illness, legitimate rest, external commitments or unrealistic schedules as procrastination.

### Root cause identification

Identify possible causes through contextual analysis and user interaction:

- [x] Task confusion.
- [x] Lack of knowledge.
- [x] Missing resources.
- [x] Overwhelming workload.
- [x] Distractions.
- [x] Low motivation.
- [x] Unrealistic planning.
- [x] External interruptions.

- [x] Do not invent psychological diagnoses.

### Procrastination Debt

- [x] Calculate accumulated unfinished workload using task effort and completion records.

Show:

- [x] Daily workload debt.
- [x] Accumulated debt.
- [x] Debt trends.
- [x] Recovery requirements.
- [ ] Impact on deadlines.

### Domino Effect

When a task is delayed, calculate its impact on:

- [ ] Dependent tasks.
- [ ] Milestones.
- [ ] Critical paths.
- [ ] Goal deadlines.
- [ ] Other scheduled activities.

- [ ] Explain the affected dependency chain visually.

### Consequence simulator

Generate three scenarios:

- [ ] Original planned execution.
- [ ] Continuation of observed current behaviour.
- [ ] Recovery strategy execution.

- [ ] Calculate projected completion dates, workload deficits, required effort and deadline feasibility using deterministic scheduling and graph algorithms.

- [ ] The LLM explains calculated results but must not fabricate probabilities or numerical forecasts.

### Future Self

Present hypothetical future outcomes based on calculated scenarios:

- [ ] Future Self following the current behaviour.
- [ ] Future Self following the recovery plan.

- [ ] Use constructive explanations and motivational voice output. Clearly identify projections as hypothetical, not guaranteed predictions.

### Positive motivation engine

- [ ] Recognize completed tasks.
- [ ] Celebrate milestones.
- [ ] Reinforce consistency.
- [ ] Recognize improvement.
- [ ] Encourage realistic recovery.
- [ ] Recommend rest when workload is excessive.
- [ ] Avoid shame, fear manipulation and excessive pressure.

### Autonomous AI Recovery Agent

Implement a LangGraph-based orchestration workflow:

- [ ] Observe → Analyze → Reason → Plan → Select tools → Execute → Verify → Learn.

- [ ] The agent must perform supported actions rather than only provide suggestions.

Supported capabilities:

- [ ] Break difficult tasks into smaller tasks.
- [ ] Find relevant learning resources.
- [ ] Generate practice exercises.
- [ ] Prepare study materials.
- [ ] Optimize schedules.
- [ ] Reschedule missed tasks.
- [ ] Update goal and task information.
- [ ] Generate personalized recovery plans.
- [ ] Verify whether actions succeeded.

- [ ] External or sensitive actions require appropriate user approval.

- [ ] Use bounded retries and structured execution logs.

### Agent tools

Implement tools with validated inputs, structured outputs and authorization checks:

- [ ] get_goal_state
- [ ] analyze_activity
- [ ] simulate_consequence
- [ ] decompose_task
- [ ] search_resources
- [ ] generate_practice
- [ ] optimize_schedule
- [ ] update_schedule
- [ ] create_calendar_event
- [ ] verify_action

- [ ] External integrations such as calendar synchronization may be implemented as stretch features. Never pretend an external action succeeded when it was not executed.

### Rescue Me

- [ ] Provide a readily accessible floating Rescue Me button.

When activated:

- [ ] Understand the user's immediate difficulty.
- [ ] Identify the obstacle.
- [ ] Suggest and execute supported recovery actions.
- [ ] Provide an achievable next step.
- [ ] Update the schedule when appropriate.
- [ ] Verify the action.

### Behavioural memory

Persist structured information about:

- [ ] Task completion history.
- [ ] Productive working periods.
- [ ] Repeated postponements.
- [ ] Common obstacles.
- [ ] Previous interventions.
- [ ] Intervention outcomes.
- [ ] User preferences.

- [ ] Use explainable statistical patterns. Do not claim personalized machine learning accuracy without sufficient data.

### Multilingual voice assistant

Build a conversational voice assistant capable of:

- [ ] Understanding spoken commands.
- [ ] Creating and updating goals.
- [ ] Marking tasks completed.
- [ ] Logging activities.
- [ ] Rescheduling tasks.
- [ ] Explaining progress.
- [ ] Explaining consequences.
- [ ] Activating recovery actions.
- [ ] Providing motivational responses.
- [ ] Maintaining conversational context.

- [ ] Use Sarvam Saaras for speech-to-text, Sarvam LLM for reasoning and tool selection, and Sarvam Bulbul for text-to-speech.

- [ ] Voice commands must trigger actual authorized backend operations.

- [ ] Real-time streaming and wake-word detection are stretch features.

### Notifications

- [ ] Upcoming tasks.
- [ ] Deadline risks.
- [ ] Missed tasks.
- [ ] Recovery suggestions.
- [ ] Positive milestone notifications.
- [ ] User-configurable notification preferences.

## Sarvam AI integrations

[Token Factory integration notes](SARVAM_INTEGRATION.md)

- [x] Verify the official V2 LLM contract and implement the backend HTTPX client.
- [x] Test typed JSON responses, usage, retries, timeouts and redacted errors.
- [x] Verify live authentication and account access with a private backend key.
- [x] Validate a live structured reply from `sarvam-105b` with Pydantic.
- [x] Diagnose the text response envelope and verify text generation with usage.
- [x] Classify reasoning-budget cutoffs and preserve usage without exposing reasoning.

The full suite passed 77 tests (47 existing backend tests and 30 mocked Sarvam
tests). Three live V2 calls returned HTTP 200. The diagnostic reproduced a
16-token cutoff. Text returned OK in 286.5 ms and structured JSON validated in
231.5 ms. These three calls consumed 93 tokens. See the integration notes.

Implement three genuine integrations:

- [x] Sarvam LLM through the supported Token Factory API.
- [ ] Saaras speech-to-text.
- [ ] Bulbul text-to-speech.

- [ ] Verify current official API endpoints, supported model identifiers, request schemas and response schemas before implementation.

- [ ] Keep API credentials exclusively on the backend.

- [ ] Implement timeout handling, error handling, response validation and appropriate retry limits.

- [ ] Do not use OpenAI or Anthropic APIs as substitutes for the application's planned Sarvam AI functionality.

## Technology stack

Frontend:

- [x] React.
- [x] TypeScript.
- [x] Vite.
- [x] Tailwind CSS.
- [ ] Recharts.
- [ ] React Flow.

Backend:

- [ ] Python 3.11.
- [ ] FastAPI.
- [ ] SQLAlchemy.
- [ ] PostgreSQL.
- [ ] Alembic.
- [ ] Pydantic.
- [ ] LangGraph.
- [ ] NetworkX.
- [ ] APScheduler.
- [ ] HTTPX.
- [ ] PyJWT.
- [ ] Argon2 through pwdlib.
- [ ] Pytest.

- [ ] Use a modular monolith architecture.

- [ ] Keep business logic, database models, API routes, agent orchestration, tools and external integrations separated.

## Database architecture

Plan database models for:

- [x] users (revision `001babc148a1`)
- [x] user_profiles
- [x] user_preferences
- [x] daily_routines
- [x] fixed_commitments
- [x] goals
- [x] milestones
- [x] tasks
- [x] task_dependencies
- [x] daily_schedules
- [x] schedule_items
- [x] activity_logs
- [ ] task_completions
- [ ] procrastination_events
- [ ] workload_debt
- [ ] consequence_forecasts
- [ ] future_scenarios
- [ ] agent_runs
- [ ] tool_executions
- [ ] action_approvals
- [ ] interventions
- [ ] behaviour_memory
- [ ] motivational_feedback
- [ ] notifications

- [ ] Review relationships, ownership, constraints and indexes before implementing migrations. Avoid unnecessary duplication.

## Frontend pages

[Frontend guide and screenshots](FRONTEND.md)

Verified 6 Chrome browser tests and 106 backend tests with zero failures.
Strict TypeScript compilation, the Vite production build and ESLint passed.
The browser suite exercised the backend with isolated synthetic accounts
and mocked Sarvam generation. No live generation or publication took place.
Client logout is local only. Server revocation and security work remain open.
Future modules are navigation placeholders. Charts and React Flow are deferred.

- [x] Login and registration.
- [x] My Profile and onboarding.
- [x] Dashboard.
- [x] My Goals.
- [ ] Daily Planner.
- [x] Activity Journal.
- [ ] Future Simulator.
- [ ] Goal Digital Twin.
- [x] Procrastination Debt.
- [ ] Future Self.
- [ ] AI Recovery Agent.
- [ ] Behaviour Analytics.
- [x] Settings.
- [ ] Globally accessible Rescue Me button and voice assistant.

- [x] Build a polished, modern, responsive interface with consistent branding and reusable components.

- [ ] Avoid mock functionality being presented as completed functionality.

## Feature milestones

### Core platform and planning

- [x] Backend environment setup.
- [x] Backend foundation.
- [x] Initial users-table migration.
- [ ] Further migrations as features are implemented.
- [x] Authentication.
- [x] User profile and lifestyle onboarding.
- [x] Sarvam LLM integration.
- [x] Intelligent goal decomposition.
- [x] Frontend foundation.
- [ ] Run regression tests and complete the approved Git workflow for each module.

### Graph analysis, scheduling and activity

- [x] Goal Digital Twin backend and five protected read endpoints.
- [x] Dependency graph, milestone groups and topological levels.
- [x] Remaining-effort CPM, tied paths, readiness and structural bottlenecks.
- [ ] Frontend graph visualization.

[Goal Digital Twin backend](GOAL_DIGITAL_TWIN.md) verified with 132 backend
tests (106 existing and 26 new) and six Chrome regressions. Frontend lint,
TypeScript and production build passed with regenerated contracts. No schema
change was needed at Alembic head `1d95a8e5bcff`. The dependency bound is
separate from shared capacity and actual scheduling.

- [x] Intelligent scheduling.
- [x] Manual activity tracking.
- [ ] Natural language and voice activity tracking.
- [x] Planned versus actual analysis.
- [x] Procrastination detection.
- [x] Root cause identification.
- [x] Procrastination Debt.
- [ ] Domino Effect.

### Consequence analysis and recovery

- [ ] Consequence simulator.
- [ ] Future Self.
- [ ] Positive motivation.
- [ ] LangGraph Recovery Agent.
- [ ] Agent tools.
- [ ] Rescue Me.
- [ ] Approval and verification workflows.
- [ ] Behavioural memory.

### Voice, visualizations and integrations

- [ ] Saaras integration.
- [ ] Bulbul integration.
- [ ] Multilingual voice assistant.
- [ ] Voice-driven database updates.
- [ ] Conversational context.
- [ ] Dashboard.
- [ ] Analytics.
- [ ] Graph visualizations.
- [ ] Notifications.
- [ ] End-to-end integration.

### Quality and deployment

- [ ] Automated testing.
- [ ] Agent evaluation.
- [ ] Security review.
- [ ] Bug fixes.
- [ ] Deployment.
- [x] README and architecture documentation for the current product.
- [ ] Refresh documentation for the next release.
- [ ] Demo preparation.

- [ ] Prioritize working end-to-end core features before stretch features.

## Evaluation requirements

Evaluate using reproducible synthetic scenarios and automated tests:

- [x] Goal decomposition validity.
- [x] Dependency correctness.
- [x] Scheduling feasibility.
- [x] Procrastination detection.
- [ ] Consequence forecast correctness.
- [ ] Agent tool execution success.
- [ ] Projected workload deficit reduction.
- [ ] Authorization and user isolation.
- [ ] Voice command execution.
- [ ] API latency and cost.

- [ ] Do not fabricate evaluation results or claim real-world effectiveness without evidence.
