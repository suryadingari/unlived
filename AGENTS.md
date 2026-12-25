# UNLIVED — Master Project Specification

## 1. Project identity

- Name: Unlived
- Branding: unlived.
- Tagline: Meet the life you could live.
- Technical title: A Consequence-Aware Agentic AI System for Procrastination Prevention and Autonomous Goal Achievement.

## 2. Problem statement

Individuals often fail to achieve their long-term goals due to procrastination, inconsistent execution, and a lack of awareness of the consequences of their daily inaction. Existing productivity tools lack intelligent mechanisms to predict these consequences, dynamically adapt plans, and autonomously execute tasks to keep users on track.

## 3. Core objective

Build an intelligent agentic AI system that understands users' goals, lifestyle, available time and behavioural patterns, predicts the consequences of missed activities, motivates users positively, and autonomously performs supported recovery actions to help them achieve their goals.

Unlived must not become a conventional to-do list, reminder application or simple chatbot.

## 4. Unique selling propositions

- Goal Digital Twin using a directed dependency graph.
- Deterministic consequence simulation.
- Procrastination Debt.
- Domino Effect analysis.
- Root cause identification.
- Autonomous AI Recovery Agent.
- Future Self simulation.
- Positive motivational reinforcement.
- Rescue Me functionality.
- Behavioural memory and intervention learning.
- Multilingual conversational voice assistant.
- Explainable agent decisions.

## 5. Complete functional requirements

### User authentication

- Registration.
- Login.
- Secure Argon2 password hashing.
- JWT authentication.
- Protected API endpoints.
- User-specific data isolation.
- Logout and session handling.

### User profile and lifestyle onboarding

Collect and persist:

- Name.
- Occupation.
- Timezone.
- Preferred language.
- Wake-up and sleeping times.
- College or working hours.
- Meal timings.
- Exercise timings.
- Leisure time.
- Fixed commitments.
- Available productive hours.
- Preferred working periods.
- Common distractions.
- Motivation preferences.
- Agent autonomy and approval preferences.

Allow users to update these details.

### Goal management

- Support multiple simultaneous goals.
- Goal title and description.
- Deadline.
- Priority.
- Current skill or progress level.
- Measurable success criteria.
- AI-generated milestones.
- AI-generated tasks.
- Estimated task effort.
- Task dependencies.
- User review and editing before confirmation.
- Goal progress tracking.

### Goal Digital Twin

Represent goals, milestones and tasks as a directed acyclic dependency graph.

Use NetworkX for:

- Dependency validation.
- Cycle detection.
- Topological sorting.
- Critical path analysis.
- Downstream impact analysis.
- Goal completion feasibility.
- Dependency visualization.

### Intelligent daily planner

Generate feasible daily schedules using:

- User availability.
- Lifestyle and fixed commitments.
- Task priorities.
- Deadlines.
- Estimated effort.
- Task dependencies.
- Rest periods.
- Existing workload.

Support dynamic rescheduling when tasks are missed or completed early.

### Activity tracking

- Manual activity logging.
- Natural language activity logging.
- Voice-based activity logging.
- Task completion and partial completion.
- Actual time spent.
- Planned versus actual activity comparison.
- Postponed and missed tasks.
- User confirmation for ambiguous updates.

### Procrastination detection

Analyze:

- Schedule adherence.
- Task completion rates.
- Repeated postponement.
- Workload deficits.
- Discretionary time deviations.
- Deadline risk.

Do not automatically classify illness, legitimate rest, external commitments or unrealistic schedules as procrastination.

### Root cause identification

Identify possible causes through contextual analysis and user interaction:

- Task confusion.
- Lack of knowledge.
- Missing resources.
- Overwhelming workload.
- Distractions.
- Low motivation.
- Unrealistic planning.
- External interruptions.

Do not invent psychological diagnoses.

### Procrastination Debt

Calculate accumulated unfinished workload using task effort and completion records.

Show:

- Daily workload debt.
- Accumulated debt.
- Debt trends.
- Recovery requirements.
- Impact on deadlines.

### Domino Effect

When a task is delayed, calculate its impact on:

- Dependent tasks.
- Milestones.
- Critical paths.
- Goal deadlines.
- Other scheduled activities.

Explain the affected dependency chain visually.

### Consequence simulator

Generate three scenarios:

1. Original planned execution.
2. Continuation of observed current behaviour.
3. Recovery strategy execution.

Calculate projected completion dates, workload deficits, required effort and deadline feasibility using deterministic scheduling and graph algorithms.

The LLM explains calculated results but must not fabricate probabilities or numerical forecasts.

### Future Self

Present hypothetical future outcomes based on calculated scenarios:

- Future Self following the current behaviour.
- Future Self following the recovery plan.

Use constructive explanations and motivational voice output. Clearly identify projections as hypothetical, not guaranteed predictions.

### Positive motivation engine

- Recognize completed tasks.
- Celebrate milestones.
- Reinforce consistency.
- Recognize improvement.
- Encourage realistic recovery.
- Recommend rest when workload is excessive.
- Avoid shame, fear manipulation and excessive pressure.

### Autonomous AI Recovery Agent

Implement a LangGraph-based orchestration workflow:

Observe → Analyze → Reason → Plan → Select tools → Execute → Verify → Learn.

The agent must perform supported actions rather than only provide suggestions.

Supported capabilities:

- Break difficult tasks into smaller tasks.
- Find relevant learning resources.
- Generate practice exercises.
- Prepare study materials.
- Optimize schedules.
- Reschedule missed tasks.
- Update goal and task information.
- Generate personalized recovery plans.
- Verify whether actions succeeded.

External or sensitive actions require appropriate user approval.

Use bounded retries and structured execution logs.

### Agent tools

Implement tools with validated inputs, structured outputs and authorization checks:

- get_goal_state
- analyze_activity
- simulate_consequence
- decompose_task
- search_resources
- generate_practice
- optimize_schedule
- update_schedule
- create_calendar_event
- verify_action

External integrations such as calendar synchronization may be implemented as stretch features. Never pretend an external action succeeded when it was not executed.

### Rescue Me

Provide a readily accessible floating Rescue Me button.

When activated:

- Understand the user's immediate difficulty.
- Identify the obstacle.
- Suggest and execute supported recovery actions.
- Provide an achievable next step.
- Update the schedule when appropriate.
- Verify the action.

### Behavioural memory

Persist structured information about:

- Task completion history.
- Productive working periods.
- Repeated postponements.
- Common obstacles.
- Previous interventions.
- Intervention outcomes.
- User preferences.

Use explainable statistical patterns. Do not claim personalized machine learning accuracy without sufficient data.

### Multilingual voice assistant

Build a conversational voice assistant capable of:

- Understanding spoken commands.
- Creating and updating goals.
- Marking tasks completed.
- Logging activities.
- Rescheduling tasks.
- Explaining progress.
- Explaining consequences.
- Activating recovery actions.
- Providing motivational responses.
- Maintaining conversational context.

Use Sarvam Saaras for speech-to-text, Sarvam LLM for reasoning and tool selection, and Sarvam Bulbul for text-to-speech.

Voice commands must trigger actual authorized backend operations.

Real-time streaming and wake-word detection are stretch features.

### Notifications

- Upcoming tasks.
- Deadline risks.
- Missed tasks.
- Recovery suggestions.
- Positive milestone notifications.
- User-configurable notification preferences.

## 6. Sarvam AI integrations

Implement three genuine integrations:

1. Sarvam LLM through the supported Token Factory API.
2. Saaras speech-to-text.
3. Bulbul text-to-speech.

Verify current official API endpoints, supported model identifiers, request schemas and response schemas before implementation.

Keep API credentials exclusively on the backend.

Implement timeout handling, error handling, response validation and appropriate retry limits.

Do not use OpenAI or Anthropic APIs as substitutes for the application's planned Sarvam AI functionality.

## 7. Technology stack

Frontend:

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- Recharts.
- React Flow.

Backend:

- Python 3.11.
- FastAPI.
- SQLAlchemy.
- PostgreSQL.
- Alembic.
- Pydantic.
- LangGraph.
- NetworkX.
- APScheduler.
- HTTPX.
- PyJWT.
- Argon2 through pwdlib.
- Pytest.

Use a modular monolith architecture.

Keep business logic, database models, API routes, agent orchestration, tools and external integrations separated.

## 8. Database architecture

Plan database models for:

- users
- user_profiles
- user_preferences
- daily_routines
- fixed_commitments
- goals
- milestones
- tasks
- task_dependencies
- daily_schedules
- schedule_items
- activity_logs
- task_completions
- procrastination_events
- workload_debt
- consequence_forecasts
- future_scenarios
- agent_runs
- tool_executions
- action_approvals
- interventions
- behaviour_memory
- motivational_feedback
- notifications

Review relationships, ownership, constraints and indexes before implementing migrations. Avoid unnecessary duplication.

## 9. Frontend pages

- Login and registration.
- My Profile and onboarding.
- Dashboard.
- My Goals.
- Daily Planner.
- Activity Journal.
- Future Simulator.
- Goal Digital Twin.
- Procrastination Debt.
- Future Self.
- AI Recovery Agent.
- Behaviour Analytics.
- Settings.
- Globally accessible Rescue Me button and voice assistant.

Build a polished, modern, responsive interface with consistent branding and reusable components.

Avoid mock functionality being presented as completed functionality.

## 10. Product roadmap and documentation standards

Use the [product roadmap](README.md#product-roadmap) and [implementation checklist](docs/PROGRESS.md) to track feature areas. Prioritize working end-to-end core features before stretch features.

- Present Unlived as an independent AI software product across the UI, README and technical documentation. Explain the user problem, capabilities, architecture, trade-offs and reproducible demonstrations.
- Separate verified behavior from planned features, including API versus UI availability. Preserve functional requirements, test evidence, architecture decisions and known limitations.
- Organize public milestones by capability. Keep internal schedules, event logistics and submission drafts in the ignored .internal/ directory. Limit event attribution to a brief README acknowledgment. Keep event branding out of the application.
- Use Conventional Commits with a concise, specific description. Follow the approval and verification rules below.

## 11. Evaluation requirements

Evaluate using reproducible synthetic scenarios and automated tests:

- Goal decomposition validity.
- Dependency correctness.
- Scheduling feasibility.
- Procrastination detection.
- Consequence forecast correctness.
- Agent tool execution success.
- Projected workload deficit reduction.
- Authorization and user isolation.
- Voice command execution.
- API latency and cost.

Do not fabricate evaluation results or claim real-world effectiveness without evidence.

## 12. Development rules

- Preserve existing working code.
- Use the backend virtual environment explicitly.
- Never access unrelated projects or databases.
- Never expose passwords, JWT secrets or API keys.
- Keep .env files excluded from Git.
- Use Alembic for schema changes.
- Validate user input.
- Enforce authorization at the backend.
- Test each completed module.
- Avoid unnecessary dependencies.
- Never perform destructive operations without approval.
- Never commit or push without user approval.
- After each successfully completed module, run relevant automated tests and record the results in docs/PROGRESS.md. Review the proposed changes, stage only approved files and check the actual staged contents for credentials, personal data and private artifacts. Stop on any sensitive finding or failed check.
- With explicit user approval for that module, create a meaningful Git commit and push it to the approved remote branch without force. Verify the remote commit matches the local commit and report the working tree status. If approval is pending, pause before committing or pushing.
- Report changed files, tests, failures and remaining work.
- Maintain docs/PROGRESS.md as a persistent development checklist.
- Do not silently remove planned features or change architecture.
- Ask for approval before major architectural changes.

## 13. Current project state

Project root: C:\unlived

Correct interpreter: C:\unlived\backend\.venv\Scripts\python.exe

PostgreSQL database: unlived, port 5432.

See [development progress](docs/PROGRESS.md) for verified modules, security items and pending work. The feature lists above describe the target system.

Continue from the existing implementation. Do not restart the project.

# END OF SPECIFICATION
