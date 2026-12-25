# Intelligent Scheduler

The scheduler proposes time reservations. Only a confirmed proposal changes the active calendar. Time passing never completes a task.

## Data flow and storage

The authenticated schedules router uses Pydantic contracts in app/schemas/schedule.py. The schedules service owns transactions and review. schedule_context.py combines owner-scoped active goals, Digital Twin graphs, lifestyle availability and existing reservations. The pure planner in app/engines/scheduler/planner.py operates on elapsed minutes without database or provider calls.

Migration 7333a3982aa3 follows 1d95a8e5bcff. In PostgreSQL, daily_schedules stores one row per batch UUID and local date, with user, timezone, revision and draft/confirmed timestamps. Multiple confirmed batches can contribute to one day. Read the combined timeline. schedule_items stores timed task segments and breaks, source, lock, execution and supersession state. Use timestamps across batches because segment numbering is relative to remaining effort when planned.

Composite foreign keys bind each item to its schedule owner and each task allocation to an owned goal and its (goal_id, task_key). The goals owner key supports this constraint. Checks enforce positive duration, valid state, kind, source and execution. Calendar, owner/time, schedule and task indexes support retrieval. A partial GiST exclusion on user ID ranges and half-open timestamp ranges prevents overlapping active items per user, including breaks. Adjacent blocks are legal. Drafts can coexist.

## Allocation and validation

1. Resolve local dates with ZoneInfo and the lifestyle availability calculator, including overnight carry, sleep, meals, college, routines, leisure, preferred hours and recurring or dated commitments. Convert to a UTC minute timeline, round the current time up and subtract kept reservations once. DST changes actual capacity.
2. Skip completed work. Count in-progress estimates in full until reliable partial progress exists. Deduct ongoing and future retained assignments from outstanding effort. Elapsed reservations remain history. A child becomes eligible when every parent is complete or fully allocated with its last segment ending by the cursor.
3. Rank eligible work lexicographically by earliest inclusive deadline, fewest minutes allocated to the goal including reservations, least estimated slack, highest goal priority, critical path membership, lowest total float, highest affected count from Twin bottlenecks, in-progress first, highest task priority, then ascending goal UUID and task key. Slack approximates free capacity from the current day through the deadline less unreserved goal effort, before breaks. It includes the full current day bucket. Fairness applies within equal deadlines.
4. Allocate the minimum of unreserved effort, contiguous space and remaining focus budget. One minute is sufficient. Focus accumulates across task switches. A full break gap resets focus. Insert configured breaks when needed for further work, omit trailing automatic breaks and protect fixed sessions. Stop at each deadline.
5. Replay the timeline including retained blocks to check references, prerequisites, availability, focus, overlap, duration and effort. Reject incompatible edits or protected conflicts. No task status changes.

Available minutes equal new productive minutes plus new breaks plus retained minutes within availability plus unused minutes. Unscheduled work at horizon end can be reserved_later, outside_horizon, projection_limit, deadline_passed, dependency or deadline_capacity. A second pass estimates fit through the latest deadline within 366 local days from start. Only requested dates are persisted. Per-goal outlook reports remaining effort, deadline and projected_fit, projected_deficit or beyond_projection with unknown deficit beyond the limit. These are heuristic results, without guarantees of optimality, deadline success or impossibility.

## HTTP contracts and review

All paths below use /api/v1/schedules and bearer authentication. Planning requests take {"start":"2027-01-04","days":3} using a local start from today through 31 days ahead and 1-14 days.

| Method and suffix | Behavior |
| --- | --- |
| POST /feasibility | Calculate assessment without saving |
| POST /drafts | Fill gaps around retained reservations |
| POST /regenerate | Propose replacement of eligible future planned unlocked blocks within the dates |
| POST /revise | Copy eligible blocks for manual edits |
| GET /drafts/{bid} | Review batch, revision, days, items, retained reservations, replacement IDs and assessment |
| PUT /drafts/{bid}/items/{item_id} | Move or resize, e.g. {"revision":1,"start_at":"2027-01-04T09:00:00Z","duration_minutes":20}. Use aware times, 1-240 minutes and configured break length |
| DELETE /drafts/{bid}/items/{item_id}?revision=1 | Retire a draft item |
| POST /drafts/{bid}/confirm | Apply reviewed batch with {"revision":1} using latest revision |
| PUT /items/{item_id}/lock | Use confirmed day revision, e.g. {"revision":2,"locked":true}. False unlocks |
| GET /daily/{day} | Confirmed calendar for local date |
| GET ?start=2027-01-04&days=3 | Confirmed range, 1-31 days, default 7. Use history=true for superseded records |

Review the returned revision after each edit. Regeneration preserves historical, ongoing, locked and execution-protected blocks. Confirmation supersedes eligible originals and activates reviewed items in one transaction. Failures roll back. Manual changes to confirmed work go through revise, edit and confirm. Incompatible protected blocks can require explicit unlocking or a new plan.

Writes use a per-user PostgreSQL transaction advisory lock, user row lock and shared goal locks. Revisions and a fingerprint over lifestyle inputs, timezone, active goal revisions and reservation/replacement state protect review against changes. Review, editing and confirmation recheck current context. On conflict refresh and regenerate. Errors include 401 for authentication, 404 for inaccessible records, 409 for contention or stale/conflicting plans, 422 for invalid input and 503 for service failures.

## Reproducible example

backend/tests/test_scheduler.py::test_three_goals uses isolated PostgreSQL data at 06:00 UTC on Monday 2027-01-04. Awake 07:00-22:00, breakfast 07:30-08:00, college 10:00-12:00, lunch 12:00-13:00 and dinner 19:00-20:00. Preferred windows are 08:00-10:00 and 18:00-19:00 UTC. Focus is 50 minutes with 10 minutes rest.

Exams (E, priority 5, due Monday) has T1 80 then T2 50. Python (P, priority 4, due Tuesday) has T1 140 then T2 80. Portfolio (F, priority 2, due Wednesday) has independent T1 100 and T2 80 before T3 70. Cells give start and minutes.

| Date | Morning | Evening |
| --- | --- | --- |
| Jan 4 | 08:00 E1 50, 08:50 break 10, 09:00 E1 30, 09:30 E2 20 | 18:00 E2 30, 18:30 P1 20 |
| Jan 5 | 08:00 P1 50, 08:50 break 10, 09:00 P1 50 | 18:00 P1 20, 18:20 P2 30 |
| Jan 6 | 08:00 F1 50, 08:50 break 10, 09:00 F1 50 | 18:00 F2 50 |

600 minutes requested. 540 available = 450 productive + 30 breaks + 0 retained + 60 unused. The last ten minutes of each window cannot accommodate rest followed by more work. Deficits are 0, 50 and 100 respectively. Portfolio T2 lacks 30 minutes, blocking all 70 of T3. In a separate 61-minute window with 90 minutes of work, the planner fits 50 work, 10 rest and 1 work.

The test reviewed and confirmed the draft, locked Tuesday 08:00 Python, then advanced to Tuesday 06:00. Regeneration replaced eight eligible blocks with eight, retaining Monday and the locked UUID. Actual tasks remained pending.

## Bounds and future use

With V tasks and E edges per goal, Twin reachability can take O(V(V+E) + V^2 log V) time and quadratic space. For J unfinished jobs, summed edges G, B allocation steps, R reservations, W windows and D projected days, allow O(R log R + RW + B(J+G) + WD^2) planning work plus local availability computation and chronological validation sorting. Limits include 40 active goals, 500 unfinished tasks, 500 commitments, 10,000 reservations, 2,500 draft blocks and 20,000 computed blocks.

A future Activity Journal can reconcile item IDs and actual minutes against confirmed history. Consequence simulation can compare read-only assessments on alternate inputs. Neither actual execution inference nor automatic missed-work recovery is included. Contention checks cover separate transactions, stale drafts, exclusion and rollback, without load testing simultaneous confirmations.
