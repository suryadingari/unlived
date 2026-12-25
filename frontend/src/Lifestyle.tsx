import { useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Plus, X, ArrowRight } from "lucide-react";
import {
  api,
  get,
  optional,
  useData,
  useAction,
  values,
  toast,
  duration,
  today,
  type User,
  type S,
  type Commitment,
  type Pref,
  type Routine,
  type Progress,
} from "./api";
import { Field, Loading, Problem } from "./ui";
const days = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];
const steps = [
  "Profile",
  "Routines",
  "Commitments",
  "Productivity",
  "Motivation & autonomy",
  "Review",
];
const kinds = [
  "work",
  "college",
  "breakfast",
  "lunch",
  "dinner",
  "exercise",
  "leisure",
  "rest",
  "productive",
];
type Span = S["Interval"] & { kind?: string };
function Intervals({
  items,
  set,
  activity = false,
}: {
  items: Span[];
  set: (v: Span[]) => void;
  activity?: boolean;
}) {
  return (
    <>
      {items.map((v, i) => {
        function change(key: string, value: string) {
          set(items.map((a, j) => (i === j ? { ...a, [key]: value } : a)));
        }
        return (
          <div className="row wrap period" key={i}>
            {activity && (
              <label>
                Activity
                <select
                  value={v.kind}
                  onChange={(e) => change("kind", e.target.value)}
                >
                  {kinds.map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
              </label>
            )}
            {(["start", "end"] as const).map((k) => (
              <label key={k}>
                {k === "start" ? "Start" : "End"}
                <input
                  type="time"
                  required
                  value={v[k].slice(0, 5)}
                  onChange={(e) => change(k, e.target.value)}
                />
              </label>
            ))}
            <button
              type="button"
              aria-label="Remove interval"
              onClick={() => set(items.filter((_, j) => j !== i))}
            >
              <X />
            </button>
          </div>
        );
      })}
      <button
        type="button"
        onClick={() =>
          set([
            ...items,
            { start: "", end: "", ...(activity ? { kind: "work" } : {}) },
          ])
        }
      >
        <Plus />
        Add interval
      </button>
    </>
  );
}
async function read(s: AbortSignal) {
  const [profile, routines, events, prefs, progress] = await Promise.all([
    optional(get<S["ProfileView"]>("/profile", s)),
    get<Routine[]>("/routines", s),
    get<Commitment[]>("/commitments", s),
    get<Pref>("/preferences", s),
    get<Progress>("/onboarding/progress", s),
  ]);
  return { profile, routines, events, prefs, progress };
}
type Data = Awaited<ReturnType<typeof read>>;
type Props = { mode: string; user: User; theme: ReactNode };
export function Lifestyle(props: Props) {
  const [query, set] = useSearchParams(),
    { user, mode } = props;
  const { data, error, refresh } = useData("life", read);
  const [version, bump] = useState(0);
  const wizard = mode === "onboarding",
    resume = "setup-" + user.id;
  const step = Math.min(
    5,
    Math.max(
      0,
      Math.floor(
        Number(
          query.get("step") ??
            (wizard
              ? localStorage.getItem(resume)
              : mode === "settings"
                ? 4
                : 0),
        ) || 0,
      ),
    ),
  );
  function go(n: number) {
    if (wizard) localStorage.setItem(resume, String(n));
    set({ step: String(n) });
  }
  if (!data)
    return error ? <Problem error={error} retry={refresh} /> : <Loading />;
  return (
    <>
      <small className="eyebrow">
        {wizard ? "Step " + (step + 1) + " of 6" : "Personal workspace"}
      </small>
      <h1>
        {wizard
          ? "Set up your workspace"
          : mode === "profile"
            ? "My Profile"
            : "Settings"}
      </h1>
      {!wizard && (
        <div className="between panel">
          Switch light or dark theme {props.theme}
        </div>
      )}
      <div className="tabs">
        {steps.map((v, i) => (
          <button
            className={i === step ? "selected" : ""}
            key={v}
            onClick={() => go(i)}
          >
            {i + 1}. {v}
          </button>
        ))}
      </div>
      <Editor
        key={step + "-" + version}
        data={data}
        step={step}
        user={user}
        wizard={wizard}
        done={async (next = false) => {
          await refresh();
          bump((v) => v + 1);
          toast("Changes saved");
          if (next && wizard) go(step + 1);
        }}
      />
    </>
  );
}
function Editor({
  data,
  step,
  user,
  wizard,
  done,
}: {
  data: Data;
  step: number;
  user: User;
  wizard: boolean;
  done: (next?: boolean) => Promise<void>;
}) {
  const { profile: p, routines, events, prefs, progress } = data;
  const nav = useNavigate(),
    { busy, run, error } = useAction();
  const [weekday, choose] = useState(routines[0]?.weekday ?? 0);
  const routine = routines.find((r) => r.weekday === weekday);
  const [items, set] = useState<Span[]>(
    step === 3 ? (prefs.preferred_hours ?? []) : (routine?.intervals ?? []),
  );
  const [event, edit] = useState<Commitment>(),
    [once, one] = useState(false);
  const [autonomy, allow] = useState(prefs.autonomy || "manual");
  const [day, date] = useState(today(p?.timezone));
  const capacity = useData(
    day + JSON.stringify([routines, events, prefs, p]),
    (s) =>
      p
        ? get<S["Availability"]>("/availability?date=" + day, s)
        : Promise.resolve(null),
  );
  const notices = [
    "Upcoming tasks",
    "Deadline risks",
    "Missed tasks",
    "Recovery suggestions",
    "Milestones",
  ];
  async function remove(path: string) {
    if (window.confirm("Remove this saved item?")) {
      await api(path, "DELETE");
      await done();
    }
  }
  async function submit(form: HTMLFormElement) {
    const v = values(form);
    if (step === 0) await api("/profile", "PUT", v);
    if (step === 1) {
      const selected = [
        weekday,
        ...new FormData(form).getAll("copy").map(Number),
      ];
      if (
        selected.length > 1 &&
        selected.slice(1).some((d) => routines.some((r) => r.weekday === d)) &&
        !window.confirm("Replace routines for selected days?")
      )
        return;
      for (const d of selected) {
        const exists = routines.some((r) => r.weekday === d);
        try {
          await api(
            "/routines" + (exists ? "/" + d : ""),
            exists ? "PUT" : "POST",
            {
              weekday: d,
              wake_time: v.wake_time,
              sleep_time: v.sleep_time,
              intervals: items,
            },
          );
        } catch (e) {
          throw Error(
            days[d] +
              ": " +
              (e as Error).message +
              ". Earlier days may have saved. Reload to check.",
          );
        }
      }
      await done(false);
      return;
    }
    if (step === 2) {
      await api(
        "/commitments" + (event ? "/" + event.id : ""),
        event ? "PUT" : "POST",
        { ...v, ...(once ? {} : { weekday: Number(v.weekday) }) },
      );
      await done();
      return;
    }
    if (step === 3 || step === 4) {
      const payload: Pref =
        step === 3
          ? {
              ...prefs,
              focus_minutes: Number(v.focus_minutes),
              break_minutes: Number(v.break_minutes),
              distractions: v.distractions
                .split(",")
                .map((d) => d.trim())
                .filter(Boolean),
              preferred_hours: items,
            }
          : {
              ...prefs,
              autonomy,
              motivation_style: v.motivation_style,
              require_approval: autonomy !== "internal" || !!v.approve,
              notifications: {
                ...prefs.notifications,
                ...Object.fromEntries(notices.map((k) => [k, !!v[k]])),
              },
            };
      await api("/preferences", "PUT", payload);
    }
    if (step === 5) {
      await api("/onboarding/complete", "POST");
      localStorage.removeItem("setup-" + user.id);
      nav("/");
      toast("Onboarding complete");
      return;
    }
    await done(true);
  }
  return (
    <div className="columns">
      <section className="panel">
        <h2>{steps[step]}</h2>
        {step === 1 && (
          <div className="tabs">
            {days.map((d, i) => (
              <button
                key={d}
                className={weekday === i ? "selected" : ""}
                onClick={() => {
                  choose(i);
                  set(routines.find((r) => r.weekday === i)?.intervals ?? []);
                }}
              >
                {d.slice(0, 3)}
                {routines.some((r) => r.weekday === i) ? " +" : ""}
              </button>
            ))}
          </div>
        )}
        {step === 2 &&
          events.map((c) => (
            <div key={c.id} className="between line">
              <button
                onClick={() => {
                  edit(c);
                  one(!!c.on_date);
                }}
              >
                {c.title} / {c.on_date ?? days[c.weekday!]}{" "}
                {c.start_time.slice(0, 5)} - {c.end_time.slice(0, 5)}
              </button>
              <button
                aria-label="Delete commitment"
                onClick={() => run(() => remove("/commitments/" + c.id))}
              >
                <X />
              </button>
            </div>
          ))}
        <form
          key={weekday + "-" + event?.id}
          onSubmit={(e) => {
            e.preventDefault();
            const f = e.currentTarget;
            run(() => submit(f));
          }}
        >
          {step === 0 && (
            <>
              <p>
                {user.full_name} &middot; {user.email}
              </p>
              <Field
                name="occupation"
                label="Occupation"
                max={120}
                value={p?.occupation}
              />
              <Field
                name="timezone"
                label="Timezone (IANA)"
                value={
                  p?.timezone ||
                  Intl.DateTimeFormat().resolvedOptions().timeZone
                }
              />
              <Field
                name="preferred_language"
                label="Preferred language"
                value={p?.preferred_language ?? "English"}
              />
              <Field
                name="description"
                label="About you (optional)"
                type="area"
                optional
                value={p?.description}
              />
            </>
          )}
          {step === 1 && (
            <>
              <p>
                Earlier end times cross midnight. Keep intervals inside waking
                hours and avoid overlaps. Productive intervals restrict
                capacity. Other activities block it.
              </p>
              <div className="pair">
                <Field
                  name="wake_time"
                  type="time"
                  label="Wake up"
                  value={routine?.wake_time.slice(0, 5) ?? "07:00"}
                />
                <Field
                  name="sleep_time"
                  type="time"
                  label="Sleep"
                  value={routine?.sleep_time.slice(0, 5) ?? "23:00"}
                />
              </div>
              <Intervals items={items} set={set} activity />
              <h3>Also copy to</h3>
              <div className="row wrap">
                {days.map(
                  (d, i) =>
                    i !== weekday && (
                      <label key={d}>
                        <input type="checkbox" name="copy" value={i} />
                        {d.slice(0, 3)}
                      </label>
                    ),
                )}
              </div>
              {routine && (
                <button
                  type="button"
                  onClick={() => run(() => remove("/routines/" + weekday))}
                >
                  Remove {days[weekday]}
                </button>
              )}
            </>
          )}
          {step === 2 && (
            <>
              <h3>{event ? "Edit commitment" : "New commitment (optional)"}</h3>
              <Field
                name="title"
                label="Commitment title"
                max={150}
                value={event?.title}
              />
              <Field
                name="category"
                label="Category"
                max={80}
                value={event?.category}
              />
              <Field
                optional
                name="description"
                label="Description"
                value={event?.description}
              />
              <label>
                <input
                  type="checkbox"
                  checked={once}
                  onChange={(e) => one(e.target.checked)}
                />
                One-time event
              </label>
              {once ? (
                <Field
                  name="on_date"
                  label="Date"
                  type="date"
                  value={event?.on_date}
                />
              ) : (
                <label>
                  Weekly on
                  <select name="weekday" defaultValue={event?.weekday ?? 0}>
                    {days.map((d, i) => (
                      <option value={i} key={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <div className="pair">
                <Field
                  name="start_time"
                  label="Start"
                  type="time"
                  value={event?.start_time.slice(0, 5)}
                />
                <Field
                  name="end_time"
                  label="End"
                  type="time"
                  value={event?.end_time.slice(0, 5)}
                />
              </div>
            </>
          )}
          {step === 3 && (
            <>
              <div className="pair">
                <Field
                  label="Focus minutes"
                  name="focus_minutes"
                  type="number"
                  min={1}
                  max={240}
                  value={prefs.focus_minutes}
                />
                <Field
                  label="Break minutes"
                  name="break_minutes"
                  type="number"
                  min={1}
                  max={120}
                  value={prefs.break_minutes}
                />
              </div>
              <Field
                label="Distractions (comma separated)"
                name="distractions"
                optional
                value={prefs.distractions?.join(", ")}
              />
              <h3>Preferred working hours</h3>
              <Intervals items={items} set={set} />
            </>
          )}
          {step === 4 && (
            <>
              <Field
                label="Motivation style"
                name="motivation_style"
                max={80}
                value={prefs.motivation_style}
              />
              <label>
                Agent autonomy
                <select
                  value={autonomy}
                  onChange={(e) => allow(e.target.value as typeof autonomy)}
                >
                  <option value="manual">Manual</option>
                  <option value="suggest">Suggestions only</option>
                  <option value="internal">Internal actions</option>
                </select>
              </label>
              {autonomy === "internal" && (
                <label>
                  <input
                    name="approve"
                    type="checkbox"
                    defaultChecked={prefs.require_approval}
                  />
                  Require approval for internal actions
                </label>
              )}
              <p>
                External and sensitive actions always require approval. Agent
                execution is coming soon.
              </p>
              <h3>Notifications</h3>
              <p>Save preferences now. Delivery is coming soon.</p>
              {notices.map((k) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    name={k}
                    defaultChecked={prefs.notifications?.[k]}
                  />
                  {k}
                </label>
              ))}
            </>
          )}
          {step === 5 && (
            <>
              <h3>
                {progress.completed ? "Onboarding complete" : "Review setup"}
              </h3>
              <p>
                {p?.occupation} / {p?.timezone} / {p?.preferred_language}
              </p>
              {routines.map((r) => (
                <p key={r.weekday}>
                  {days[r.weekday]} {r.wake_time.slice(0, 5)} -{" "}
                  {r.sleep_time.slice(0, 5)}
                </p>
              ))}
              <p>
                {events.length} commitments &middot; {prefs.focus_minutes} min
                focus &middot; {prefs.break_minutes} min breaks
              </p>
              <p>
                {prefs.motivation_style} / {prefs.autonomy}
              </p>
              {!!progress.missing.length && (
                <p className="warn">
                  Still needed: {progress.missing.join(", ")}
                </p>
              )}
            </>
          )}
          <Problem error={error} />
          <div className="row wrap">
            <button
              className="primary"
              disabled={busy || (step === 5 && !!progress.missing.length)}
            >
              {busy
                ? "Saving..."
                : step === 5
                  ? "Complete onboarding"
                  : step === 1
                    ? "Save routine"
                    : step === 2
                      ? "Save commitment"
                      : wizard
                        ? "Save and continue"
                        : "Save changes"}
            </button>
            {wizard && (step === 1 || step === 2) && (
              <button
                type="button"
                disabled={busy || (step === 1 && !routines.length)}
                onClick={() => done(true)}
              >
                Continue
                <ArrowRight />
              </button>
            )}
          </div>
        </form>
      </section>
      <section className="panel">
        <h3>Productive capacity</h3>
        <label>
          Check date
          <input
            type="date"
            value={day}
            onChange={(e) => date(e.target.value)}
          />
        </label>
        <Problem error={capacity.error} />
        {capacity.data ? (
          <>
            <h1>{duration(capacity.data.total_minutes)}</h1>
            {capacity.data.windows.map((w) => (
              <p key={w.start}>
                {w.start.slice(11, 16)} - {w.end.slice(11, 16)}
              </p>
            ))}
            <p>
              {p?.timezone} / Based on saved routines and commitments. This is
              optional capacity.
            </p>
          </>
        ) : (
          <p>Save a profile and routine to see your available time.</p>
        )}
      </section>
    </div>
  );
}
