import { useEffect, useState, useRef } from "react";
import type { components } from "./schema";
export type S = components["schemas"];
export type User = S["UserResponse"];
export type Goal = S["GoalView"];
export type Task = S["TaskView"];
export type Plan = S["Plan"];
export type Pref = S["Preferences"];
export type Routine = S["Routine"];
export type Commitment = S["CommitmentView"];
export type Progress = S["app__schemas__lifestyle__Progress"];
const base = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");
export const token = () => sessionStorage.getItem("unlived.session");
export function signOut(expired = false) {
  sessionStorage.removeItem("unlived.session");
  if (expired) sessionStorage.setItem("expired", "1");
  window.location.replace("/login");
}
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T, B = unknown>(
  path: string,
  method = "GET",
  body?: B,
  signal?: AbortSignal,
): Promise<T> {
  const jwt = token();
  const res = await fetch(base + path, {
    method,
    signal,
    redirect: "error",
    headers: {
      ...(jwt ? { Authorization: "Bearer " + jwt } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (
    res.status === 401 &&
    jwt &&
    jwt === token() &&
    !["/auth/login", "/auth/register"].includes(path)
  )
    signOut(true);
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const d = data?.detail;
    throw new ApiError(
      res.status,
      typeof d === "string"
        ? d
        : Array.isArray(d)
          ? d.map((e) => e.loc.slice(1).join(" ") + ": " + e.msg).join("; ")
          : d?.missing
            ? "Complete " + d.missing.join(", ")
            : "Request failed (" + res.status + "). Please try again.",
    );
  }
  if (data == null) throw Error("Unexpected server response.");
  return data;
}
export const get = <T>(path: string, s?: AbortSignal) =>
  api<T>(path, "GET", undefined, s);
export async function optional<T>(request: Promise<T>) {
  try {
    return await request;
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}
export function useData<T>(key: string, load: (s: AbortSignal) => Promise<T>) {
  const active = useRef<AbortController | null>(null);
  const [state, save] = useState<{ key: string; data?: T; error?: string }>({
    key,
  });
  async function refresh() {
    active.current?.abort();
    const controller = (active.current = new AbortController());
    try {
      const data = await load(controller.signal);
      if (!controller.signal.aborted) save({ key, data });
    } catch (e) {
      if (!controller.signal.aborted)
        save({ key, error: e instanceof Error ? e.message : "Unable to load" });
    }
  }
  useEffect(() => {
    refresh();
    return () => active.current?.abort();
  }, [key]);
  return { ...(state.key === key ? state : {}), refresh };
}
export function useAction() {
  const lock = useRef(false);
  const [error, fail] = useState(""),
    [busy, start] = useState(false);
  async function run(action: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    start(true);
    fail("");
    try {
      await action();
    } catch (e) {
      fail(e instanceof Error ? e.message : "Please try again.");
    } finally {
      start(false);
      lock.current = false;
    }
  }
  return { error, busy, run };
}
export const today = (zone?: string) =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: zone }).format(new Date());
export const duration = (m: number) =>
  m < 60
    ? m + "m"
    : Math.floor(m / 60) + "h" + (m % 60 ? " " + (m % 60) + "m" : "");
const generating = new Map<string, Promise<S["Draft"]>>();
export function generatePlan(path: string) {
  const current = generating.get(path);
  if (current) return current;
  const request = api<S["Draft"]>(path + "/decompose", "POST").finally(() =>
    generating.delete(path),
  );
  generating.set(path, request);
  return request;
}
export const dateLabel = (d: string) =>
  new Date(d + "T00:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
export const toast = (detail: string) =>
  window.dispatchEvent(new CustomEvent("toast", { detail }));
export const values = (form: HTMLFormElement) =>
  Object.fromEntries(new FormData(form)) as Record<string, string>;
