import { useState } from "react";
import { Link } from "react-router-dom";
import {
  api,
  get,
  useAction,
  useData,
  values,
  duration,
  dateLabel,
  toast,
} from "./api";

type Task = {
  goal_id: string;
  task_key: string;
  title: string;
  available: boolean;
  debt: number;
  deadline: string;
  daily: number;
  overdue: boolean;
  signals: number;
  postponed: number;
  blocks: { id: string; start: string; day: string; minutes: number }[];
};
type Report = {
  today: string;
  tasks: Task[];
  completed: number;
  elapsed: number;
  logged: number;
  debt: number;
  causes: Record<string, number>;
  history: {
    day: string;
    title: string;
    planned: number | null;
    actual: number;
    credit: number;
    outcome: string;
    note: string;
    reason: string;
    signal: boolean;
  }[];
  trend: {
    day: string;
    planned: number;
    actual: number;
    variance: number;
    change: number;
    debt: number;
  }[];
};
const reasons = [
  "unspecified",
  "confusion",
  "knowledge gap",
  "missing resources",
  "overload",
  "distraction",
  "low motivation",
  "unrealistic plan",
  "external commitment",
  "interruption",
  "illness",
  "rest",
];
const signed = (n: number) => (n > 0 ? "+" : "") + n + " min";

function Log({
  tasks,
  refresh,
}: {
  tasks: Task[];
  refresh: () => Promise<void>;
}) {
  const [index, pick] = useState(0),
    [outcome, choose] = useState("partial");
  const { run, error, busy } = useAction();
  const task = tasks[index] ?? tasks[0];
  const working = ["partial", "completed"].includes(outcome);
  if (!task)
    return (
      <section className="panel">
        No active tasks for today. <Link to="/goals">Review goals</Link>
      </section>
    );
  return (
    <form
      className="panel"
      onSubmit={(e) => {
        e.preventDefault();
        const form = e.currentTarget,
          v = values(form);
        run(async () => {
          await api("/activity", "POST", {
            id: crypto.randomUUID(),
            goal_id: task.goal_id,
            task_key: task.task_key,
            item_id: v.block || null,
            outcome,
            actual: Number(v.actual || 0),
            reason: v.reason,
            note: v.note,
          });
          form.reset();
          pick(0);
          choose("partial");
          toast(
            outcome === "completed"
              ? "Task complete. Well done!"
              : "Activity saved",
          );
          await refresh();
        });
      }}
    >
      <h2>Log activity</h2>
      <label>
        Task
        <select
          value={tasks.indexOf(task)}
          onChange={(e) => pick(Number(e.target.value))}
        >
          {tasks.map((t, i) => (
            <option key={i} value={i}>
              {t.task_key} · {t.title}
            </option>
          ))}
        </select>
      </label>
      <label>
        Schedule block
        <select name="block" key={task.goal_id + task.task_key}>
          <option value="">Outside a block</option>
          {task.blocks.map((b) => (
            <option key={b.id} value={b.id}>
              {b.day} · {new Date(b.start).toISOString().slice(11, 16)} UTC ·{" "}
              {duration(b.minutes)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Outcome
        <select value={outcome} onChange={(e) => choose(e.target.value)}>
          <option value="partial">Partial progress</option>
          <option value="completed">Entire task completed</option>
          <option value="postponed">Postponed</option>
          <option value="missed">Missed</option>
        </select>
      </label>
      {working && (
        <label>
          Actual minutes
          <input required type="number" min="1" max="1440" name="actual" />
        </label>
      )}
      <label>
        What got in the way?
        <select name="reason">
          {reasons.map((r) => (
            <option key={r}>{r}</option>
          ))}
        </select>
      </label>
      <label>
        Notes (optional)
        <input name="note" maxLength={500} />
      </label>
      <p>
        Entries are final. A delay outside a block adds the task’s remaining
        estimate to debt.
      </p>
      {error && <p role="alert">{error}</p>}
      <button className="primary" disabled={busy}>
        Save activity
      </button>
    </form>
  );
}

export function Journal({ debt = false }: { debt?: boolean }) {
  const {
    data: d,
    error,
    refresh,
  } = useData("activity", (s) => get<Report>("/activity", s));
  if (!d) return <p role="status">{error || "Loading activity…"}</p>;
  return (
    <div className="journal">
      <div className="between wrap">
        <h1>{debt ? "Procrastination Debt" : "Activity Journal"}</h1>
        <Link to={debt ? "/journal" : "/debt"}>
          {debt ? "Log activity" : "Review debt"} →
        </Link>
      </div>
      <section className="panel between wrap">
        <div>
          <small>Outstanding effort</small>
          <h2>{duration(d.debt)}</h2>
        </div>
        <div>
          <small>Tasks complete</small>
          <h2>
            {d.completed} / {d.tasks.length}
          </h2>
        </div>
        <div>
          <small>Elapsed blocks logged</small>
          <h2>
            {d.logged} / {d.elapsed}
          </h2>
        </div>
      </section>
      <div className="journalGrid">
        {debt ? (
          <section className="panel">
            <h2>Recovery by task</h2>
            <p>
              Debt counts elapsed planned effort without recorded progress.
              Missing logs may overstate it. Rest and interruptions carry no
              judgment.
            </p>
            {!d.debt && <strong>No outstanding effort recorded.</strong>}
            {d.tasks
              .filter((t) => t.debt)
              .map((t, i) => (
                <article key={i}>
                  <strong>
                    {t.title} · {duration(t.debt)}
                  </strong>
                  <p>
                    {dateLabel(t.deadline)} ·{" "}
                    {t.overdue
                      ? "Past deadline. Review your goal."
                      : duration(t.daily) +
                        " extra per day through deadline, if capacity allows."}
                  </p>
                </article>
              ))}
          </section>
        ) : (
          <Log tasks={d.tasks.filter((t) => t.available)} refresh={refresh} />
        )}
        <div>
          <section className="panel">
            <h2>Planned vs actual</h2>
            <p>
              Work logged on {dateLabel(d.today)} counts today, including
              catch-up work.
            </p>
            {!d.trend.length && (
              <p>Log a task or wait for a confirmed block to end.</p>
            )}
            {d.trend.map((r) => (
              <article key={r.day}>
                <strong>
                  {dateLabel(r.day)} · {duration(r.debt)} debt (
                  {signed(r.change)})
                </strong>
                <p>
                  {duration(r.planned)} planned · {duration(r.actual)} actual ·{" "}
                  {signed(r.variance)}
                </p>
              </article>
            ))}
          </section>
          <section className="panel">
            <h2>Patterns</h2>
            <p>
              Only missed or postponed work linked to distraction or low
              motivation suggests possible procrastination.
            </p>
            {Object.entries(d.causes).map(([k, v]) => (
              <div className="between" key={k}>
                {k}
                <strong>{v}</strong>
              </div>
            ))}
            {d.tasks
              .filter((t) => t.postponed >= 2 || t.signals)
              .map((t, i) => (
                <article key={i}>
                  {t.title} · {t.postponed} postponements · {t.signals} possible
                  signals
                </article>
              ))}
          </section>
        </div>
      </div>
      {!debt && (
        <section className="panel">
          <h2>Journal history</h2>
          {!d.history.length && <p>Your saved entries will appear here.</p>}
          {d.history.map((h, i) => (
            <article key={i}>
              <strong>
                {h.title} · {h.outcome}
              </strong>
              <p>
                {dateLabel(h.day)} ·{" "}
                {h.planned !== null && duration(h.planned) + " planned / "}
                {duration(h.actual)} spent · {duration(h.credit)} credited ·{" "}
                {h.reason}
                {h.signal ? " · Possible procrastination" : ""}
              </p>
              {h.note}
            </article>
          ))}
        </section>
      )}
    </div>
  );
}
