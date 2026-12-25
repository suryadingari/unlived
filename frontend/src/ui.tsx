import { useEffect, useRef, type ReactNode } from "react";
import { LoaderCircle, X, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { dateLabel, duration, type Goal } from "./api";
export function Field({
  label,
  name,
  value = "",
  type = "text",
  optional = false,
  min,
  max,
  options,
  placeholder,
}: {
  label: string;
  name: string;
  value?: string | number | null;
  type?: string;
  optional?: boolean;
  min?: number | string;
  max?: number | string;
  options?: string[];
  placeholder?: string;
}) {
  const props = { name, defaultValue: value ?? "", required: !optional };
  return (
    <label>
      {label}
      {options ? (
        <select {...props}>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      ) : type === "area" ? (
        <textarea
          {...props}
          maxLength={Number(max || 1200)}
          placeholder={placeholder}
        />
      ) : (
        <input
          {...props}
          type={type}
          min={min}
          max={max}
          placeholder={placeholder}
          maxLength={type === "text" ? Number(max || 1200) : undefined}
        />
      )}
    </label>
  );
}
export function Loading({
  message = "Loading your workspace",
}: {
  message?: string;
}) {
  return (
    <p className="row" role="status">
      <LoaderCircle className="spin" />
      {message}
    </p>
  );
}
export function Problem({
  error,
  retry,
}: {
  error?: string;
  retry?: () => void;
}) {
  return error ? (
    <div role="alert" className="warn">
      {error}{" "}
      {retry && (
        <button className="link" onClick={retry}>
          Retry
        </button>
      )}
    </div>
  ) : null;
}
export function Dialog({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-label={title}>
      <div className="between">
        <h2>{title}</h2>
        <button aria-label="Close" className="icon" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function Bar({ value }: { value: number }) {
  return (
    <div className="bar">
      <i style={{ width: value + "%" }} />
    </div>
  );
}
export function GoalRow({ g }: { g: Goal }) {
  return (
    <Link className="goalrow" to={"/goals/" + g.id}>
      <div>
        <small>
          {g.category} / P{g.priority} / {g.status}
        </small>
        <h3>{g.title}</h3>
        <p>
          Due {dateLabel(g.deadline)} &middot;{" "}
          {duration(g.estimated_minutes - g.completed_minutes)} estimated left
        </p>
      </div>
      <div>
        {g.progress_percent}%<Bar value={g.progress_percent} />
      </div>
      <ArrowUpRight />
    </Link>
  );
}
export function Brand() {
  return (
    <div className="brand">
      <svg viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <path
          stroke="currentColor"
          strokeWidth="6"
          d="M6 6v15a13 13 0 0 0 26 0V6M19 5v19"
        />
      </svg>
      unlived<span>.</span>
    </div>
  );
}
