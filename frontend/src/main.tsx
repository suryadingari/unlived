import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  Navigate,
  useLocation,
} from "react-router-dom";
import {
  House,
  Target,
  CalendarDays,
  BookOpen,
  Network,
  Hourglass,
  Orbit,
  Telescope,
  Bot,
  ChartNoAxesCombined,
  Settings,
  UserRound,
  Sun,
  Moon,
  Menu,
  Mic,
  LifeBuoy,
  LogOut,
  ArrowRight,
  Plus,
  Clock3,
  Flag,
  Layers3,
  ChevronDown,
  Compass,
} from "lucide-react";
import {
  api,
  get,
  optional,
  signOut,
  token,
  values,
  useAction,
  useData,
  today,
  duration,
  dateLabel,
  type S,
  type User,
  type Progress,
  type Goal,
} from "./api";
import { Brand, Loading, Problem, GoalRow } from "./ui";
import { Scenery } from "./Scenery";
import { Lifestyle } from "./Lifestyle";
import { Goals, GoalPage, GoalForm } from "./Goals";
import "@fontsource-variable/manrope";
import { Journal } from "./Journal";
import "./style.css";
const upcoming = [
  ["planner", "Daily Planner", CalendarDays],
  ["twin", "Goal Digital Twin", Network],
  ["simulator", "Future Simulator", Orbit],
  ["future", "Future Self", Telescope],
  ["recovery", "AI Recovery Agent", Bot],
  ["analytics", "Behaviour Analytics", ChartNoAxesCombined],
] as const;
function Auth({ register }: { register: boolean }) {
  const { busy, error, run } = useAction();
  const [expired] = useState(() => !!sessionStorage.getItem("expired"));
  useEffect(() => {
    sessionStorage.removeItem("expired");
  }, []);
  return (
    <main className="auth">
      <section className="poster">
        <Scenery />
        <Brand />
        <h1>
          Meet the life
          <br />
          you <em>could</em> live.
        </h1>
        <div className="caption">
          <span>01 &nbsp; / &nbsp; The starting point</span>
          <Compass />
        </div>
      </section>
      <section className="login">
        <Brand />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const { email, password, full_name } = values(e.currentTarget);
            run(async () => {
              if (register && !password.trim())
                throw Error("Password cannot be blank");
              if (register)
                await api<User, S["Registration"]>("/auth/register", "POST", {
                  email,
                  password,
                  full_name,
                });
              const session = await api<S["AccessToken"], S["Login"]>(
                "/auth/login",
                "POST",
                { email, password },
              );
              sessionStorage.setItem("unlived.session", session.access_token);
              window.location.replace(register ? "/onboarding" : "/");
            });
          }}
        >
          <small className="eyebrow">
            {register ? "Start your journey" : "Personal workspace"}
          </small>
          <h1>{register ? "Create your account" : "Welcome back"}</h1>
          <p>
            {register
              ? "Make space for the goals that matter to you."
              : expired
                ? "Your session expired. Sign in to continue."
                : "Sign in to continue to your workspace."}
          </p>
          {register && (
            <label>
              Full name
              <input
                name="full_name"
                required
                maxLength={100}
                autoComplete="name"
              />
            </label>
          )}
          <label>
            Email address
            <input
              type="email"
              name="email"
              required
              placeholder="you@example.com"
              autoComplete="email"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              placeholder="Enter your password"
              autoComplete={register ? "new-password" : "current-password"}
              minLength={register ? 15 : 1}
              maxLength={128}
              required
            />
            {register && (
              <span>
                15-128 characters, including spaces. Cannot be all spaces.
              </span>
            )}
          </label>
          <Problem error={error} />
          <button className="primary" disabled={busy}>
            {busy ? "Please wait..." : register ? "Create account" : "Sign in"}
            <ArrowRight />
          </button>
          <p className="center">
            {register ? "Already registered?" : "New to unlived?"}{" "}
            <Link to={register ? "/login" : "/register"}>
              {register ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </form>
      </section>
    </main>
  );
}
function Dashboard({ user }: { user: User }) {
  const { data, error, refresh } = useData("home", async (s) => {
    const [profile, progress, goals] = await Promise.all([
      optional(get<S["ProfileView"]>("/profile", s)),
      get<Progress>("/onboarding/progress", s),
      get<Goal[]>("/goals", s),
    ]);
    const day = today(profile?.timezone);
    const active = goals
      .filter((g) => g.status === "active")
      .sort((a, b) => a.deadline.localeCompare(b.deadline));
    const [time, checks] = await Promise.all([
      profile ? get<S["Availability"]>("/availability?date=" + day, s) : null,
      Promise.all(
        active
          .slice(0, 5)
          .map((g) => get<S["Capacity"]>("/goals/" + g.id + "/feasibility", s)),
      ),
    ]);
    return { active, progress, time, checks, day, goals };
  });
  if (!data)
    return error ? <Problem error={error} retry={refresh} /> : <Loading />;
  const { active, progress, time, checks, day, goals } = data;
  return (
    <>
      <div className="between wrap">
        <div>
          <small className="eyebrow">{dateLabel(day)}</small>
          <h1>Hello, {user.full_name.split(" ")[0]}.</h1>
        </div>
        <Link className="primary" to="/goals/new">
          <Plus />
          New goal
        </Link>
      </div>
      <div className="hero">
        <Scenery />
        <div>
          <small>
            {progress.completed ? "Onboarding complete" : "Workspace setup"}
          </small>
          <h2>
            {progress.completed
              ? "Your day, at a glance"
              : "Build your weekly rhythm"}
          </h2>
          <p>
            {progress.completed
              ? "Your availability reflects your routine and fixed commitments."
              : "Set up your routines so unlived can calculate when you have time for your goals."}
          </p>
          <Link to={progress.completed ? "/profile?step=1" : "/onboarding"}>
            {progress.completed ? "View routines" : "Continue onboarding"}{" "}
            <ArrowRight />
          </Link>
        </div>
      </div>
      <div className="stats">
        {[
          [Target, "Active goals", active.length],
          [
            Clock3,
            "Available today",
            time ? duration(time.total_minutes) : "Set up profile",
          ],
          [
            Layers3,
            "Estimated work left",
            duration(
              active.reduce(
                (a, g) => a + g.estimated_minutes - g.completed_minutes,
                0,
              ),
            ),
          ],
        ].map(([Icon, l, v]) => {
          const I = Icon as typeof Target;
          return (
            <section className="panel" key={String(l)}>
              <span className="row">
                <I />
                {String(l)}
              </span>
              <h2>{String(v)}</h2>
            </section>
          );
        })}
      </div>
      <div className="columns">
        <section className="panel">
          <div className="between">
            <h2>Recent goals</h2>
            <Link to="/goals">View all</Link>
          </div>
          {goals.length ? (
            goals
              .slice(-5)
              .reverse()
              .map((g) => <GoalRow key={g.id} g={g} />)
          ) : (
            <div className="empty">
              <Target />
              <h3>No goals yet</h3>
              <Link to="/goals/new">Create your first goal</Link>
            </div>
          )}
        </section>
        <section className="panel">
          <h2>Deadlines &amp; capacity</h2>
          {!active.length && <p>Active goals will appear here.</p>}
          {active.slice(0, 5).map((g, i) => (
            <Link className="line" to={"/goals/" + g.id} key={g.id}>
              <Flag /> {g.title}
              <p>
                {g.deadline < day ? "Overdue / " : ""}
                {dateLabel(g.deadline)} &middot; {checks[i].assessment}
              </p>
            </Link>
          ))}
          <h3>Today's windows</h3>
          {time?.windows.length ? (
            time.windows.map((w) => (
              <p key={w.start}>
                {w.start.slice(11, 16)} - {w.end.slice(11, 16)} &middot;{" "}
                {time.timezone}
              </p>
            ))
          ) : (
            <p>No calculated windows today.</p>
          )}
        </section>
      </div>
    </>
  );
}
function Workspace({ user }: { user: User }) {
  const [menu, toggle] = useState(false),
    [account, open] = useState(false),
    [notice, notify] = useState("");
  const [light, switchMode] = useState(localStorage.theme === "light");
  const { pathname, search } = useLocation();
  useEffect(() => {
    toggle(false);
    open(false);
    window.scrollTo(0, 0);
  }, [pathname, search]);
  useEffect(() => {
    let id: number;
    function show(e: Event) {
      notify((e as CustomEvent).detail);
      clearTimeout(id);
      id = window.setTimeout(() => notify(""), 3500);
    }
    window.addEventListener("toast", show);
    return () => {
      clearTimeout(id);
      window.removeEventListener("toast", show);
    };
  }, []);
  const theme = (
    <button
      className="icon"
      aria-label="Switch theme"
      onClick={() => {
        localStorage.theme = light ? "dark" : "light";
        switchMode(!light);
      }}
    >
      {light ? <Moon /> : <Sun />}
    </button>
  );
  return (
    <div className={"workspace " + (light ? "light" : "")}>
      {menu && (
        <button
          className="veil"
          aria-label="Close navigation"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={menu ? "open" : ""} onClick={() => toggle(false)}>
        <Brand />
        <nav>
          <NavLink to="/">
            <House />
            Dashboard
          </NavLink>
          <NavLink to="/goals">
            <Target />
            My Goals
          </NavLink>
          <NavLink to="/journal">
            <BookOpen />
            Activity Journal
          </NavLink>
          <NavLink to="/debt">
            <Hourglass />
            Procrastination Debt
          </NavLink>
          <small>Coming soon</small>
          {upcoming.map(([path, label, Icon]) => (
            <NavLink key={path} to={"/" + path}>
              <Icon />
              {label}
            </NavLink>
          ))}
        </nav>
        <nav>
          <NavLink to="/profile">
            <UserRound />
            My Profile
          </NavLink>
          <NavLink to="/settings">
            <Settings />
            Settings
          </NavLink>
        </nav>
      </aside>
      <div className="surface">
        <header>
          <button
            aria-label="Open navigation"
            className="icon mobile"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <span className="desktop">Personal workspace</span>
          <div className="row">
            <span title="Voice and Rescue Me coming soon" className="future">
              <Mic />
              <LifeBuoy /> Soon
            </span>
            {theme}
            <button
              className="icon"
              aria-label="Account menu"
              onClick={() => open(!account)}
            >
              <b className="avatar">{user.full_name[0].toUpperCase()}</b>
              <ChevronDown />
            </button>
          </div>
          {account && (
            <section className="account panel">
              <h3>{user.full_name}</h3>
              <Link to="/profile">My profile</Link>
              <Link to="/settings">Settings</Link>
              <button onClick={() => signOut()}>
                <LogOut />
                Sign out
              </button>
            </section>
          )}
        </header>
        <main className="content">
          <Routes>
            <Route path="/" element={<Dashboard user={user} />} />
            {["onboarding", "profile", "settings"].map((mode) => (
              <Route
                key={mode}
                path={"/" + mode}
                element={
                  <Lifestyle key={mode} mode={mode} user={user} theme={theme} />
                }
              />
            ))}
            <Route path="/journal" element={<Journal />} />
            <Route path="/debt" element={<Journal debt />} />
            <Route path="/goals" element={<Goals />} />
            <Route path="/goals/new" element={<GoalForm />} />
            <Route path="/goals/:id" element={<GoalPage key={pathname} />} />
            {upcoming.map(([path, label, Icon]) => (
              <Route
                key={path}
                path={"/" + path}
                element={
                  <div className="panel empty">
                    <Icon />
                    <h1>{label}</h1>
                    <p>Coming soon</p>
                    <Link to="/">Back to dashboard</Link>
                  </div>
                }
              />
            ))}
            <Route path="*" element={<Navigate replace to="/" />} />
          </Routes>
        </main>
      </div>
      {notice && (
        <div role="status" className="toast">
          {notice}
        </div>
      )}
    </div>
  );
}
function App() {
  const [user, set] = useState<User | null>(null),
    [restoring, restore] = useState(!!token()),
    [error, fail] = useState(false);
  useEffect(() => {
    if (token())
      get<User>("/auth/me")
        .then(set)
        .catch(() => fail(true))
        .finally(() => restore(false));
  }, []);
  if (restoring) return <Loading />;
  if (error)
    return (
      <div className="empty">
        <Problem
          error="Could not restore session"
          retry={() => location.reload()}
        />
        <button onClick={() => signOut()}>Sign out</button>
      </div>
    );
  return user ? (
    <Workspace user={user} />
  ) : (
    <Routes>
      <Route path="/login" element={<Auth key="login" register={false} />} />
      <Route path="/register" element={<Auth key="register" register />} />
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
