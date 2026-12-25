# Goal Digital Twin backend

## Architecture

The twin is a read-only calculation over the existing goals, milestones,
tasks and task_dependencies tables. No graph tables, migration, cached
calculations, external service or LLM are involved. services/digital_twin.py
loads one owned goal and holds a shared goal-row lock while reading it.
Goal writes lock the same row for updates. Each request builds fresh results.
Compare goal_id and revision before combining different endpoints. Capacity
also depends on time, lifestyle data and other goals, which can change
independently of the goal revision.

The pure engine in app/engines/goal_graph/analysis.py takes Work records and
(prerequisite, dependent) pairs. It shares validated_dag with goal plan
validation. Invalid links, duplicate keys, self-edges, repeated edges, unknown
milestones and cycles fail closed. The full graph retains completed nodes
and links. The remaining-work graph omits completed nodes and incident
links. A completed prerequisite stays satisfied even if its own inputs
change later. The engine does not infer past activity or actual time spent.

## HTTP contract

All five GET operations require a bearer token and start at
/api/v1/goals/{gid}. Each typed response includes goal_id (UUID), revision
(integer) and calculated_at (UTC timestamp). See /docs or frontend/openapi.json
for complete field types.

| Suffix | Response | Contents |
| --- | --- | --- |
| /digital-twin | DigitalTwin | deadline, status, milestone/task counts, status and readiness counts, remaining_minutes, critical_path_minutes, critical_tasks, progress, feasibility, bottlenecks, assumptions |
| /graph | Graph | nodes, edges, milestones, topological_order |
| /critical-path | CriticalPath | duration_minutes, remaining_minutes, critical_tasks, critical_path, path_count, critical_edges, timings, interpretation |
| /readiness | ReadinessReport | tasks with direct relationships and unmet prerequisites, executable_tasks |
| /bottlenecks | Bottlenecks | ranked, critical_tasks, high_priority_ready, unmet by unfinished task |

401 denotes invalid or missing authentication. Other users' goals and absent
goals both return 404. Drafts and archived goals return 409. Read draft plans
through the existing draft endpoint. Invalid persisted graphs return 409
without modifying them. Invalid UUIDs return 422. Database failures during
analysis return a generic 503. Confirmed empty graphs have no paths and zero
effort. Completed goals remain inspectable.

### Visualization contract

- Node identity is (goal_id, key). Each node has title, milestone_key,
  priority, estimated_minutes, remaining_minutes, status, readiness,
  executable, prerequisites, successors, unmet, ancestors, descendants,
  level and critical. Relationships use task keys scoped to this goal.
- Edge fields are source (prerequisite), target (dependent), and critical
  (on at least one longest remaining chain). An edge between critical nodes
  can have slack and therefore be unhighlighted.
- Groups contain milestone key, title, sequence and task_keys. Levels use
  the full graph. Sources start at 0 and a child is one beyond its highest
  parent. Levels are layout hints, never calendar slots. No UI coordinates
  or rendering-library objects are stored.
- Order uses NetworkX lexicographical topological sorting. Direct and
  transitive key lists are sorted. The graph uses no cross-goal edges.

### Readiness

Completed status wins. Other tasks with an incomplete direct prerequisite
are blocked, including tasks whose stored status is in_progress. Otherwise,
in-progress tasks are resumable and pending tasks are ready. Both can execute
from a dependency perspective. Currently executable does not mean time is
available right now. No delayed or procrastinated status is inferred.

Status counts (pending, in progress, completed) are separate from readiness
counts. A blocked in-progress task contributes to both in_progress_tasks
and blocked_tasks. The ready_tasks count excludes resumable in-progress work.

## Critical Path Method

All times are relative minute offsets. The service uses no deadline as a
fictional latest finish. A completed node contributes zero remaining minutes
and has no remaining timing row. Other nodes retain their full estimate,
including in-progress tasks. Let w(v) be this weight.

Forward pass in topological order over unfinished nodes:

- ES(v) = max EF(p) across remaining parents, default 0.
- EF(v) = ES(v) + w(v).
- D = max EF(v) over all nodes, default 0.

Reverse pass with one virtual finish for all components:

- LF(v) = min LS(s) across remaining successors, default D.
- LS(v) = LF(v) - w(v).
- Total float = LS(v) - ES(v). Zero float marks a critical task.

Each timing row returns key, earliest_start, earliest_finish, latest_start,
latest_finish, total_float and critical. A critical link requires two critical
ends and EF(source) = ES(target). Count tied critical paths by summing counts
of tight critical successors in reverse order, starting at 1 for each
critical terminal. Sum across critical sources. Return the lexicographically
first path plus all critical nodes and links. The count avoids enumerating
exponentially many paths. Large counts may exceed JavaScript safe integers.

D is a dependency lower bound. Independent tasks can have the same ES without
being executable simultaneously by a single person. The total remaining
workload is the sum of all unfinished weights. The existing progress service
weights completed tasks by estimated effort. Preliminary capacity uses the
full workload through services/goal_capacity.assess. It retains the preliminary feasibility
limitations documented in GOAL_MANAGEMENT.md.

## Structural bottlenecks

Rank unfinished tasks with at least two distinct unfinished descendants or
zero float. Order by affected_count descending, downstream_minutes descending,
critical first, then key ascending. Descendants are counted once per source
even when several paths converge. Work excludes the source. Do not add rows
together because their affected sets can overlap. Critical leaves are included
even with no descendants. The separate high_priority_ready list uses priorities
4 and 5, highest first then key. These thresholds are reporting conventions.
A bottleneck is structural evidence only, not a predicted delay.

## Worked examples and checks

A (10) precedes B (30) and C (15). Both precede D (20). All are pending.

| Task | ES | EF | LS | LF | Float | Readiness |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | 0 | 10 | 0 | 10 | 0 | ready |
| B | 10 | 40 | 10 | 40 | 0 | blocked by A |
| C | 10 | 25 | 25 | 40 | 15 | blocked by A |
| D | 40 | 60 | 40 | 60 | 0 | blocked by B and C |

Expected and measured results agree. A-B-D takes 60 minutes, A-C-D takes
45, and serial effort totals 75. A affects three descendants with 65 minutes
of work. B affects D with 20 minutes. D is critical with no successors.

With four 10-minute tasks instead, A-B-D and A-C-D tie at 30 minutes. A
direct A-D shortcut is not critical. The engine returns path_count 2,
representative A-B-D and four critical nodes. With independent tasks of 30
and 60 minutes the bound is 60, effort 90, and the shorter task has 30 float.
The tests also compare 64 ordered edge subsets times 16 weight combinations
against direct path enumeration.

## Complexity and future use

For V tasks and E links, DAG validation is O(V+E). Deterministic topological
sorting adds heap and sorting work. Forward/backward timing and path counting
take O(V+E) arithmetic operations. Each node's reachability queries take
O(V+E) worst case. With sorted output, the combined analysis costs at most
O(V(V+E) + V^2 log V) time and O(V^2+E) space. Path counts use arbitrary
precision integers. Each route currently computes the full analysis.
Summary capacity adds date-window and competing workload calculations.

The [scheduler](INTELLIGENT_SCHEDULER.md) uses task effort and dependency edges
alongside actual capacity windows. A simulator can rerun the pure engine
on hypothetical copies and compare results without persisting mutations.
Scenario simulation, activity classification, debt, recovery and graph visualization remain planned.
