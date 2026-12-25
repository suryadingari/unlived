# Goal management

## Storage and ownership

Revision `1d95a8e5bcff` follows `58f6937b990c`. The goals table has a UUID
primary key, a users.id foreign key, a revision counter and a JSONB draft.
An index covers owner, status and deadline. Milestones and tasks use composite
primary keys (goal_id, key). Key strings are stable within their goal and
may repeat in unrelated goals. Tasks reference their milestone using both
columns. Both ends of task_dependencies use the same goal_id and reference
the composite task key. This enforces ownership transitively. A composite
primary key prevents repeat edges. Checks constrain self-links, dates,
priority, sequence, effort and state. Additional indexes cover milestone
lookups and reverse dependencies. All four tables have creation and update
timestamps. Existing tables were left intact.

## HTTP contract

Use a bearer JWT. All paths below begin with `/api/v1/goals`. Replace
`{gid}` with a goal UUID and `{key}` with a goal-local item key. A dash means
no body. GET includes archived records. All writes require ownership and
reject archived goals. PUT replaces editable fields. See /docs for the
generated OpenAPI schemas. Responses use HTTP 200 unless marked 201.

| Method | Suffix | JSON body | Response |
| --- | --- | --- | --- |
| POST | (base) | GoalInput | GoalView, 201 |
| GET | (base) | - | GoalView array |
| GET | /{gid} | - | Details |
| PUT | /{gid} | GoalInput | GoalView |
| POST | /{gid}/archive | - | GoalView |
| POST | /{gid}/decompose | - | Draft |
| GET | /{gid}/draft | - | Draft |
| PUT | /{gid}/draft | EditDraft | Draft |
| POST | /{gid}/confirm | Revision | Details |
| GET | /{gid}/progress | - | Progress |
| GET | /{gid}/feasibility | - | Capacity |
| POST | /{gid}/milestones | MilestoneInput | Details, 201 |
| PUT | /{gid}/milestones/{key} | MilestoneInput | Details |
| POST | /{gid}/tasks | TaskView | Details, 201 |
| PUT | /{gid}/tasks/{key} | TaskView | Details |
| PUT | /{gid}/tasks/{key}/dependencies | Dependencies | Details |

Missing credentials return 401. Inaccessible goals and missing items return
404. Stale revisions, duplicate keys and state conflicts return 409. Invalid
input or graphs return 422. Invalid provider plans, truncation and provider
failures return sanitized 502 or 503 errors. No plan is activated on failure.

### Schemas

All fields are required unless noted. Unknown input fields are rejected.
Dates are ISO calendar dates. Text is trimmed and nonempty, up to 1,200
characters unless otherwise stated. Key strings match [A-Za-z0-9_-]{1,48}.
Higher priority numbers mean higher priority.

- **GoalInput** contains title (160 characters), description, category (80),
  priority (integer 1-5), start_date, deadline, current_level, desired_outcome
  and success_criteria. Inclusive duration is 1-366 days.
- **Progress** contains estimated_minutes, completed_minutes and progress_percent.
  The percentage is completed task effort divided by all task effort times
  100, rounded to two decimals. Empty plans report zero. In-progress tasks
  retain their full estimated workload until completed.
- **GoalView** combines GoalInput and Progress with id, revision and status
  (draft, active, completed or archived).
- **MilestoneInput** contains key, title, description, sequence (1-10000)
  and completion_criteria. MilestoneView adds Progress and derived status.
- **Dependencies** contains requires, an array of up to 100 prerequisite task
  keys. Replace it with an empty array to clear prerequisites.
- **TaskInput** uses MilestoneInput's five fields plus milestone_key,
  estimated_minutes (integer 1-10080), priority (1-5) and requires.
  **TaskView** adds status (pending by default, in_progress or completed).
  On full replacement send the current status to preserve it.
- **Details** extends GoalView with arrays of milestones (MilestoneView),
  tasks (TaskView) and topological_order (keys). Before activation the
  normalized collections are empty. Read proposed items from /draft.
- **Plan** contains interpretation and success_criteria (text), milestones
  (1-30 MilestoneInput), tasks (1-100 TaskInput), assumptions and limitations
  (each an array of up to ten text items). This is the structured AI contract.
- **Revision** contains a positive integer revision. **EditDraft** adds plan.
  **Draft** adds topological_order and feasibility (Capacity) to EditDraft.
- **Capacity** returns integer remaining_days, available_minutes,
  other_active_minutes, reserved_minutes, free_minutes, allocated_minutes,
  remaining_minutes and deficit_minutes. It includes assessment (fits,
  insufficient or unknown), explanation and an array of limitations.

## Review and confirmation

1. Create a goal. It starts in draft state at revision 1.
2. Request decomposition or PUT a complete manual plan with the current
   revision. The latest accepted plan replaces the previous proposal.
3. Inspect the proposal, assumptions, feasibility and dependencies. Edit
   the full proposal with its revision. Revising goal metadata increments
   the revision but keeps the plan. Recheck it or regenerate after changes.
4. Explicitly POST the reviewed revision to /confirm. For example, send
   `{"revision":2}` if 2 is still the revision you reviewed.
5. The backend locks the owner-filtered goal row, checks state and version,
   revalidates the plan, inserts milestones, tasks and edges, adopts reviewed
   success criteria, clears the proposal and activates the goal in one
   transaction. Failures roll back. A second confirmation returns 409.

For confirmed goals use the individual item endpoints. Task completion drives
milestone status. Completing every task marks the goal completed. Adding
unfinished work reopens it. Archive preserves history. There is no hard-delete
endpoint or permanent version history of AI commentary.

## Sarvam and graph validation

The provider receives title, current level, target outcome, success criteria,
priority, deadline and derived workload and working-pattern data. The
availability service accounts for routine blocks and commitments locally.
Names, email fields, identities, credential fields, private descriptions,
event text and other goal titles are excluded. A filter rejects common
credential patterns. Keep free text free of personal or secret information.
Pattern detection cannot recognize every possible sensitive value.

The existing Sarvam structured service requests a strict schema with a
4,096-token ceiling and at most one validation correction. Normal HTTP
retries follow backend settings. No tools, SQL, callbacks or generated
actions are executed. Pydantic validates types, bounds and forbidden fields.
Each milestone must have tasks. NetworkX checks unique nodes, valid references,
self-links, duplicate edges and cycles before producing a deterministic
topological order. Sequence is display order. The scheduler respects dependencies when planning. Actual
execution remains under user control. An older generation cannot overwrite a newer revision.

## Preliminary feasibility

The service uses local dates and excludes elapsed minutes today. Within
each date it consumes available minutes once for active goals ordered by
earliest deadline, higher priority and UUID. Finished work, archived goals,
other drafts and overdue competing goals do not reserve capacity. Earlier
days can absorb competing work before the target starts. A proposed draft
uses the residual without reserving it. Recheck after confirmation because
active ranking can change which goal receives the minutes.

Free minutes equal target-window capacity less other goals' reservations.
Allocated minutes are the smaller of free minutes and outstanding effort.
Only allocations count as consumed capacity. Do not sum free minutes across
alternative drafts. Deficit is outstanding effort less free minutes, floored
at zero. Missing profile, routines or an unplanned draft return unknown.
Users can shorten scope, extend the deadline or change availability.
No dates change automatically. This estimate does not schedule task blocks,
pack breaks, model critical paths or provide success probabilities.

## Live demonstration

A synthetic beginner had 120 productive minutes per day over 30 days,
no other goals and a target of passing a junior Python interview. One
sarvam-105b V2 call returned HTTP 200 in 4,378.6 ms with 375 input tokens,
1,489 output tokens and zero reported reasoning tokens. No retries or
corrections were needed. All data was in PostgreSQL temporary tables.
The draft was retrieved, checked as inactive, explicitly confirmed once
and rejected on duplicate confirmation. The outer transaction rolled back.

| Milestone | Actual generated tasks | Estimated minutes |
| --- | --- | ---: |
| Core Python Fundamentals | T1 syntax and types, T2 control structures, T3 functions and scope | 360 |
| Data Structures and Algorithms | T4 data structures, T5 algorithms, T6 timed challenges | 360 |
| System Design and Mock Interview | T7 system design review, T8 mock interview, T9 two timed problems | 300 |

The nine prerequisite edges were T1 to T3, T1 and T2 to T4, T4 to T5,
T5 to T6, T6 to T7 and T8, and T7 and T8 to T9. T1 through T9 was a valid
order. The server summed 1,020 estimated minutes against 3,600 available,
leaving 2,580 minutes and no deficit.

The model proposed observable outputs including five simple programs and an
80% mock interview score. Human review is still required. Its narrative
claimed 1,200 minutes, associated T1-T6 with the second milestone and proposed
15 problems in one hour for a beginner. The persisted task associations
and calculated totals were correct. The prompt was subsequently tightened
to discourage totals, key ranges and arbitrary speed targets. This refinement
was covered by mocked workflow tests only. No second live call was made.
