# Activity Journal and workload debt

## Reproduce the workflow

Apply Alembic head and start the API and web client as described in the README. Use a synthetic account. Set the profile timezone and activate a goal starting today with one 60-minute task and no prerequisites.

1. Open Activity Journal. Choose the task outside a block, select Postponed and choose distraction. Save. The debt view shows 60 minutes and the journal explains the possible signal.
2. Postpone the same task for rest. The postponement count reaches two. The signal count stays at one and debt stays at 60 minutes.
3. Record 20 minutes of partial work. Check for 40 minutes outstanding and 33.33% progress in My Goals.
4. Finish the task in another 15 minutes. The journal shows 35 minutes spent today. The task earns the remaining 40 minutes of estimated effort and debt reaches zero.

For a schedule comparison without waiting for real time, run this synthetic API demonstration from backend with the local test database migrated.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q -s tests/test_activity.py::test_replay
~~~

This test uses the actual planner, confirmation endpoint and temporary PostgreSQL tables. It advances a controlled clock past 130 scheduled minutes. Two postponements demonstrate how distraction triggers one possible signal while rest adds none. A 20-minute entry leaves 110 minutes outstanding. Finishing the first task the next day clears 60 minutes, then finishing its dependent clears 50. The browser test uses a mocked decomposition provider and real journal endpoints.

## Contract and interpretation

Authenticated GET /api/v1/activity returns the owner's active and completed goals, eligible elapsed blocks, journal, cause counts and daily balances. POST to the same path with a fresh UUID id, goal_id, task_key, outcome and integer actual minutes. Optional fields include item_id, reason and note. See /docs for accepted values. Duplicate IDs or a second entry against a block return a conflict. Progress requires completed prerequisites. A task may have additional entries outside a block.

- Planned time sums elapsed active task blocks on their original schedule date. Breaks, drafts, future and superseded blocks contribute nothing. Actual time belongs to the entry date in the profile timezone (UTC fallback). Variance equals actual minus planned. Logging coverage counts linked blocks, not successful completion.
- Per task, due effort is cumulative elapsed planned minutes capped at the estimate. Explicitly postponing or missing a task outside a block declares the whole remaining task due. Credit accumulates minute for minute for partial work, reserving at least one minute until completion. Completing early earns the remaining estimate. Debt sums positive due effort minus credit per task. Extra work on one task cannot erase another's deficit.
- Daily change is the closing balance minus the previous recorded balance. Recovery divides outstanding effort by calendar days through the deadline, rounded up. This assumes available capacity. It does not reschedule anything or forecast feasibility.
- Only explicit delays attributed to distraction or low motivation produce a possible signal. Counts reflect self-reports. Two postponements surface a repeated pattern regardless of reason. Unknown context and protected reasons never imply procrastination. Missing logs can inflate debt.
- The journal is append-only and records work at submission time. Reports use current task titles, estimates and deadlines. Direct goal edits reconcile the latest balance on the report date. Archiving removes a goal from analysis. Historical views are recalculated and are unsuitable for auditing previous plan versions. Reports currently read the full history.
- Voice, natural language input, discretionary time tracking, automatic rescheduling and causal inference remain planned.
