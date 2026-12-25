import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  Plus,
  ArrowRight,
  Sparkles,
  Pencil,
  Check,
  Archive,
} from "lucide-react";
import {
  generatePlan,
  api,
  get,
  optional,
  values,
  today,
  duration,
  toast,
  dateLabel,
  useAction,
  useData,
  type S,
  type Goal,
  type Plan,
  type Task,
} from "./api";
import { Loading, Problem, Dialog, Field, GoalRow, Bar } from "./ui";

export function Goals() {
  const { data, error, refresh } = useData("goals", (s) =>
    get<Goal[]>("/goals", s),
  );
  const [filter, set] = useState("all"),
    [q, search] = useState("");
  const visible = data?.filter(
    (g) =>
      (filter === "all" || g.status === filter) &&
      [g.title, g.category, g.description]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  return (
    <>
      <div className="between wrap">
        <h1>My Goals</h1>
        <Link to="/goals/new" className="primary">
          <Plus />
          New goal
        </Link>
      </div>
      <div className="toolbar">
        <input
          type="search"
          placeholder="Search goals"
          aria-label="Search goals"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select aria-label="Filter goals" onChange={(e) => set(e.target.value)}>
          {["all", "active", "draft", "completed", "archived"].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </div>
      <Problem error={error} retry={refresh} />
      {!data && !error ? (
        <Loading />
      ) : (
        <section className="panel">
          {visible?.length ? (
            visible.map((g) => <GoalRow g={g} key={g.id} />)
          ) : (
            <div className="empty">
              {data?.length
                ? "No matching goals"
                : "Create a goal to start planning."}
            </div>
          )}
        </section>
      )}
    </>
  );
}
export function GoalForm({ goal, done }: { goal?: Goal; done?: () => void }) {
  const [next, set] = useState(!!goal),
    action = useAction(),
    nav = useNavigate();
  return (
    <form
      className="panel narrow"
      onSubmit={(e) => {
        e.preventDefault();
        if (!next) {
          set(true);
          return;
        }
        const v = values(e.currentTarget);
        action.run(async () => {
          const g = await api<Goal>(
            goal ? "/goals/" + goal.id : "/goals",
            goal ? "PUT" : "POST",
            { ...v, priority: Number(v.priority) },
          );
          toast(goal ? "Goal updated" : "Draft goal saved");
          if (done) done();
          else nav("/goals/" + g.id);
        });
      }}
    >
      <small className="eyebrow">
        {goal
          ? "Goal settings"
          : next
            ? "02 / Define success"
            : "01 / Set a direction"}
      </small>
      <h2>
        {goal
          ? "Edit goal"
          : next
            ? "What does success look like?"
            : "Describe your goal"}
      </h2>
      <div hidden={next && !goal}>
        <Field
          label="Goal title"
          name="title"
          max={160}
          value={goal?.title}
          placeholder="What would you like to achieve?"
        />
        <Field
          type="area"
          name="description"
          label="Description"
          value={goal?.description}
        />
        <div className="pair">
          <Field
            label="Category"
            name="category"
            max={80}
            value={goal?.category}
          />
          <Field
            label="Priority (5 highest)"
            type="number"
            min={1}
            max={5}
            name="priority"
            value={goal?.priority ?? 3}
          />
        </div>
      </div>
      {next && (
        <>
          <Field
            label="Current level"
            name="current_level"
            value={goal?.current_level}
          />
          <Field
            label="Desired outcome"
            name="desired_outcome"
            value={goal?.desired_outcome}
          />
          <Field
            label="Measurable success criteria"
            name="success_criteria"
            type="area"
            value={goal?.success_criteria}
          />
          <div className="pair">
            <Field
              name="start_date"
              label="Start date"
              type="date"
              value={goal?.start_date ?? today()}
            />
            <Field
              name="deadline"
              label="Deadline"
              type="date"
              value={goal?.deadline}
            />
          </div>
          <p>
            Choose up to 366 days. Keep sensitive details out of fields used in
            AI planning.
          </p>
        </>
      )}
      <Problem error={action.error} />
      <div className="row">
        {next && !goal && (
          <button type="button" onClick={() => set(false)}>
            Back
          </button>
        )}
        <button className="primary" disabled={action.busy}>
          {goal ? "Save changes" : next ? "Save draft goal" : "Continue"}
          <ArrowRight />
        </button>
      </div>
    </form>
  );
}
type M = S["MilestoneInput"];
type Edit = { kind: "tasks" | "milestones"; item?: M | Task };
function ItemEditor({
  edit,
  milestones,
  tasks,
  live,
  submit,
  busy,
}: {
  edit: Edit;
  milestones: M[];
  tasks: Task[];
  live: boolean;
  submit: (x: M | Task) => void;
  busy: boolean;
}) {
  const isTask = edit.kind === "tasks",
    m = edit.item,
    t = m as Task | undefined;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const f = e.currentTarget,
          v = values(f);
        const base = {
          key: v.key,
          title: v.title,
          description: v.description,
          sequence: +v.sequence,
          completion_criteria: v.completion_criteria,
        };
        submit(
          isTask
            ? {
                ...base,
                requires: new FormData(f).getAll("deps").map(String),
                priority: +v.priority,
                estimated_minutes: +v.estimated_minutes,
                milestone_key: v.milestone_key,
                ...(live ? { status: v.status as Task["status"] } : {}),
              }
            : base,
        );
      }}
    >
      <div className="pair">
        <label>
          Key
          <input
            name="key"
            required
            pattern="[A-Za-z0-9_\-]{1,48}"
            readOnly={!!m}
            defaultValue={m?.key}
          />
        </label>
        <Field
          name="sequence"
          type="number"
          label="Sequence"
          min={1}
          max={10000}
          value={m?.sequence ?? (isTask ? tasks : milestones).length + 1}
        />
      </div>
      <Field name="title" label="Title" value={m?.title} />
      <Field name="description" label="Description" value={m?.description} />
      <Field
        name="completion_criteria"
        label="Completion criteria"
        value={m?.completion_criteria}
      />
      {isTask && (
        <>
          <label>
            Milestone
            <select
              name="milestone_key"
              required
              defaultValue={t?.milestone_key}
            >
              {milestones.map((a) => (
                <option key={a.key} value={a.key}>
                  {a.title}
                </option>
              ))}
            </select>
          </label>
          <div className="pair">
            <Field
              type="number"
              name="estimated_minutes"
              label="Estimated minutes"
              min={1}
              max={10080}
              value={t?.estimated_minutes ?? 30}
            />
            <Field
              name="priority"
              label="Priority"
              type="number"
              min={1}
              max={5}
              value={t?.priority ?? 3}
            />
          </div>
          {live && (
            <Field
              name="status"
              label="Status"
              options={["pending", "in_progress", "completed"]}
              value={t?.status}
            />
          )}
          <h3>Prerequisites</h3>
          {tasks
            .filter((x) => x.key !== t?.key)
            .map((x) => (
              <label key={x.key}>
                <input
                  name="deps"
                  type="checkbox"
                  defaultChecked={t?.requires.includes(x.key)}
                  value={x.key}
                />
                {x.key} / {x.title}
              </label>
            ))}
        </>
      )}
      <button className="primary" disabled={busy}>
        Save item
      </button>
    </form>
  );
}
function Capacity({ c }: { c: S["Capacity"] }) {
  return (
    <section className="panel">
      <small>Preliminary feasibility</small>
      <h2>
        {c.assessment === "fits"
          ? "Fits available time"
          : c.assessment === "unknown"
            ? "Capacity unknown"
            : "Short by " + duration(c.deficit_minutes)}
      </h2>
      <p>{c.explanation}</p>
      {Object.entries({
        "Remaining days": c.remaining_days,
        "Available time": duration(c.available_minutes),
        "Other work reserved": duration(c.reserved_minutes),
        "Free capacity": duration(c.free_minutes),
        "Estimated work": duration(c.remaining_minutes),
      }).map(([k, v]) => (
        <div className="between line" key={k}>
          {k}
          <strong>{v}</strong>
        </div>
      ))}
      <p>
        Calculated from saved routines and workloads. No session scheduling or
        success prediction.
      </p>
    </section>
  );
}
const blank: Plan = {
  interpretation: "",
  success_criteria: "",
  tasks: [],
  milestones: [],
  assumptions: [],
  limitations: [],
};
export function GoalPage() {
  const { id } = useParams(),
    path = "/goals/" + id;
  const { data, error, refresh } = useData(path, async (s) => {
    const g = await get<S["Details"]>(path, s);
    const draft =
      g.status === "draft"
        ? await optional(get<S["Draft"]>(path + "/draft", s))
        : null;
    const cap =
      draft?.feasibility ??
      (await get<S["Capacity"]>(path + "/feasibility", s));
    return { g, draft, cap };
  });
  const [modal, show] = useState(""),
    [edit, change] = useState<Edit>(),
    [local, modify] = useState<Plan>(),
    [generating, generate] = useState(false);
  const a = useAction();
  if (!data)
    return error ? <Problem error={error} retry={refresh} /> : <Loading />;
  const { g, draft, cap } = data,
    live = g.status !== "draft",
    archived = g.status === "archived",
    plan = local ?? draft?.plan;
  const ms = plan?.milestones ?? g.milestones,
    tasks: Task[] = plan?.tasks ?? g.tasks;
  function close() {
    show("");
    change(undefined);
  }
  async function saved() {
    await refresh();
    close();
    modify(undefined);
    toast("Changes saved");
  }
  function write(suffix: string, method = "POST", body?: unknown) {
    a.run(async () => {
      await api(path + suffix, method, body);
      await saved();
    });
  }
  function item(x: M | Task) {
    if (!edit) return;
    if (live) {
      write(
        "/" + edit.kind + (edit.item ? "/" + x.key : ""),
        edit.item ? "PUT" : "POST",
        x,
      );
      return;
    }
    if (!plan) return;
    const list = plan[edit.kind];
    if (!edit.item && list.some((y) => y.key === x.key)) {
      a.run(async () => {
        throw Error("Choose a unique key");
      });
      return;
    }
    modify({
      ...plan,
      [edit.kind]: edit.item
        ? list.map((y) => (y.key === x.key ? x : y))
        : [...list, x],
    });
    close();
  }
  const problem = (
    <Problem error={a.error} retry={() => window.location.reload()} />
  );
  return (
    <>
      <Link to="/goals">My Goals / {g.status}</Link>
      <div className="between wrap">
        <h1>{g.title}</h1>
        {!local && !generating && !archived && (
          <div className="row">
            <button onClick={() => show("edit")}>
              <Pencil />
              Edit goal
            </button>
            <button onClick={() => show("archive")}>
              <Archive />
              Archive
            </button>
          </div>
        )}
      </div>
      <div className="columns">
        <div className="stack">
          <section className="panel">
            <small>
              {g.category} / Priority {g.priority}
            </small>
            <h3>
              {dateLabel(g.start_date)} &rarr; {dateLabel(g.deadline)}
            </h3>
            <p>{g.description}</p>
            <p>Starting level: {g.current_level}</p>
            <h3>{g.desired_outcome}</h3>
            <p>{g.success_criteria}</p>
            <div className="between">
              {g.progress_percent}% complete{" "}
              <b>{duration(g.estimated_minutes)} estimated</b>
            </div>
            <Bar value={g.progress_percent} />
          </section>
          {!live && !plan && (
            <section className="panel">
              <small className="eyebrow">03 / Build your plan</small>
              <h2>Turn this goal into milestones</h2>
              <p>
                Send your goal, skill level and availability summary to Sarvam.
                Generation uses credits. You review all estimates before
                activation.
              </p>
              {generating ? (
                <Loading message="Generating and checking your plan..." />
              ) : (
                <div className="row wrap">
                  <button
                    disabled={a.busy}
                    className="primary"
                    onClick={() =>
                      a.run(async () => {
                        generate(true);
                        try {
                          const r = await generatePlan(path);
                          if (
                            !r.plan?.tasks?.length ||
                            !r.plan.milestones?.length ||
                            !r.feasibility
                          )
                            throw Error(
                              "Invalid plan. Reload to check your draft.",
                            );
                          await refresh();
                          toast("Draft ready for review");
                        } finally {
                          generate(false);
                        }
                      })
                    }
                  >
                    <Sparkles />
                    Generate with Sarvam
                  </button>
                  <button
                    onClick={() =>
                      modify({
                        ...blank,
                        interpretation: g.desired_outcome,
                        success_criteria: g.success_criteria,
                      })
                    }
                  >
                    Plan manually
                  </button>
                </div>
              )}
            </section>
          )}
          {plan && (
            <section className="panel">
              <small className="eyebrow">Review draft / Not active</small>
              <h2>Plan overview</h2>
              <p>
                AI estimates need review. Capacity and progress are calculated
                by the backend.
              </p>
              {local ? (
                <>
                  {(
                    [
                      "interpretation",
                      "success_criteria",
                      "assumptions",
                      "limitations",
                    ] as const
                  ).map((k) => (
                    <label key={k}>
                      {k.replace("_", " ")}
                      <textarea
                        value={
                          Array.isArray(local[k])
                            ? (local[k] as string[]).join("\n")
                            : String(local[k])
                        }
                        onChange={(e) =>
                          modify({
                            ...local,
                            [k]: Array.isArray(local[k])
                              ? e.target.value.split("\n")
                              : e.target.value,
                          })
                        }
                      />
                    </label>
                  ))}
                </>
              ) : (
                <>
                  <p>{plan.interpretation}</p>
                  <h3>Success criteria</h3>
                  <p>{plan.success_criteria}</p>
                  <details>
                    <summary>Assumptions and limitations</summary>
                    {[...plan.assumptions, ...plan.limitations].map((v, i) => (
                      <p key={i}>{v}</p>
                    ))}
                  </details>
                </>
              )}
            </section>
          )}
          {(live || plan) && (
            <section className="panel">
              <div className="between wrap">
                <h2>Milestones &amp; tasks</h2>
                {!archived && (
                  <div className="row wrap">
                    <button onClick={() => change({ kind: "milestones" })}>
                      <Plus />
                      Milestone
                    </button>
                    <button
                      disabled={!ms.length}
                      onClick={() => change({ kind: "tasks" })}
                    >
                      <Plus />
                      Task
                    </button>
                  </div>
                )}
              </div>
              {ms.map((m) => (
                <article key={m.key}>
                  <div className="between">
                    <h3>
                      {m.key} / {m.title}
                    </h3>
                    {!archived && (
                      <button
                        aria-label={"Edit " + m.key}
                        onClick={() => change({ kind: "milestones", item: m })}
                      >
                        <Pencil />
                      </button>
                    )}
                  </div>
                  <p>{m.description}</p>
                  <p>Complete when: {m.completion_criteria}</p>
                  {g.milestones.find((x) => x.key === m.key) && (
                    <p>
                      {
                        g.milestones.find((x) => x.key === m.key)
                          ?.progress_percent
                      }
                      % complete
                    </p>
                  )}
                  {tasks
                    .filter((t) => t.milestone_key === m.key)
                    .map((t) => (
                      <div className="line" key={t.key}>
                        <div className="between">
                          <strong>
                            {t.key} / {t.title}
                          </strong>
                          {!archived && (
                            <button
                              aria-label={"Edit " + t.key}
                              onClick={() => change({ kind: "tasks", item: t })}
                            >
                              <Pencil />
                            </button>
                          )}
                        </div>
                        <small>
                          {duration(t.estimated_minutes)} / P{t.priority} /{" "}
                          {t.status ?? "Proposed"}
                        </small>
                        <p>{t.description}</p>
                        <p>Done when: {t.completion_criteria}</p>
                        <p>Requires: {t.requires.join(", ") || "None"}</p>
                      </div>
                    ))}
                </article>
              ))}
            </section>
          )}
        </div>
        <div className="stack">
          {local ? (
            <div className="panel">
              <h3>Unsaved draft edits</h3>
              <p>Use the pencil buttons to edit tasks and milestones.</p>
              <p>Save to validate dependencies and recalculate feasibility.</p>
              <button
                className="primary"
                disabled={a.busy}
                onClick={() =>
                  write("/draft", "PUT", {
                    revision: draft?.revision ?? g.revision,
                    plan: local,
                  })
                }
              >
                Save draft
              </button>
              <button onClick={() => modify(undefined)}>Discard changes</button>
            </div>
          ) : (
            <Capacity c={cap} />
          )}
          {draft && !local && (
            <button
              className="primary"
              disabled={a.busy}
              onClick={() => show("confirm")}
            >
              <Check />
              Confirm plan
            </button>
          )}
          {draft && !local && (
            <button onClick={() => modify(draft.plan)}>Edit draft</button>
          )}
          {!modal && !edit && problem}
        </div>
      </div>
      {modal === "edit" && (
        <Dialog title="Goal details" close={close}>
          <GoalForm goal={g} done={saved} />
        </Dialog>
      )}
      {edit && (
        <Dialog
          title={edit.kind === "tasks" ? "Task details" : "Milestone details"}
          close={close}
        >
          <ItemEditor
            {...{
              edit,
              milestones: ms,
              tasks,
              live,
              submit: item,
              busy: a.busy,
            }}
          />
          {problem}
        </Dialog>
      )}
      {["confirm", "archive"].includes(modal) && (
        <Dialog
          title={
            modal === "confirm"
              ? "Activate reviewed plan?"
              : "Archive this goal?"
          }
          close={close}
        >
          <p>
            {modal === "confirm"
              ? cap.explanation
              : "Archived goals are read-only."}
          </p>
          {problem}
          <button
            className="primary"
            disabled={a.busy}
            onClick={() =>
              modal === "confirm"
                ? write("/confirm", "POST", { revision: draft?.revision })
                : write("/archive")
            }
          >
            {modal === "confirm" ? "Activate goal" : "Archive goal"}
          </button>
        </Dialog>
      )}
    </>
  );
}
