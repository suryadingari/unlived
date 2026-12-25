import { test, expect, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";
const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const shot = async (p: Page, name: string) => {
  await expect(p.locator("h1").first()).toBeVisible();
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({
    path: "screenshots/" + name + ".png",
    animations: "disabled",
    fullPage: true,
  });
};
async function register(p: Page) {
  await p.goto("/register");
  const email = randomUUID() + "@example.com",
    password = randomUUID();
  await p.getByLabel("Full name").fill("Alex River");
  await p.getByLabel("Email address").fill(email);
  await p.locator("[name=password]").fill(password);
  await btn(p, "Create account").click();
  await expect(p.getByLabel("Occupation")).toBeVisible();
  return { email, password };
}
test("protected routes, sign in, session and expiration", async ({
  page: p,
}) => {
  await p.goto("/goals");
  await expect(p).toHaveURL(/login/);
  await shot(p, "login");
  const { email, password } = await register(p);
  await btn(p, "Account menu").click();
  await btn(p, "Sign out").click();
  await p.getByLabel("Email address").fill(email);
  await p.getByLabel("Password").fill(password);
  await btn(p, "Sign in").click();
  await expect(p.getByText("Hello, Alex.")).toBeVisible();
  await p.reload();
  await expect(p.getByText("Hello, Alex.")).toBeVisible();
  await p.evaluate(() => sessionStorage.setItem("unlived.session", "expired"));
  await p.reload();
  await expect(p.getByText(/session expired/i)).toBeVisible();
});
test("onboarding, weekly copy, saved profile and theme", async ({
  page: p,
}) => {
  await register(p);
  await p.getByLabel("Occupation").fill("Student");
  await btn(p, "Save and continue").click();
  await expect(p.getByLabel("Wake up")).toBeVisible();
  await p.reload();
  await p.getByLabel("Tue", { exact: true }).check();
  await btn(p, "Save routine").click();
  await expect(btn(p, "Tue +")).toBeVisible();
  await btn(p, "Continue").click();
  await p.getByLabel("Commitment title").fill("Practice");
  await p.getByLabel("Category").fill("Skills");
  await p.getByLabel("Start", { exact: true }).fill("10:00");
  await p.getByLabel("End", { exact: true }).fill("11:00");
  await btn(p, "Save commitment").click();
  await expect(p.getByText(/Practice \/ Monday/)).toBeVisible();
  await btn(p, "Continue").click();
  await p.getByLabel("Focus minutes").fill("45");
  await btn(p, "Save and continue").click();
  await p.getByLabel("Deadline risks").check();
  await btn(p, "Save and continue").click();
  await expect(p.getByText(/45 min focus/)).toBeVisible();
  await btn(p, "Complete onboarding").click();
  await expect(p.getByText("Your day, at a glance")).toBeVisible();
  await expect(p.getByRole("status")).toHaveCount(0);
  await shot(p, "dashboard");
  await btn(p, "Switch theme").click();
  await p.goto("/profile");
  await expect(p.locator(".workspace")).toHaveClass(/light/);
  await p.getByLabel("Occupation").fill("Developer");
  await btn(p, "Save changes").click();
  await expect(p.getByText("Changes saved")).toBeVisible();
  await p.reload();
  await expect(p.getByLabel("Occupation")).toHaveValue("Developer");
  await shot(p, "profile-light");
  await p.goto("/settings");
  await expect(p.getByLabel("Deadline risks")).toBeChecked();
});
async function goal(p: Page) {
  await register(p);
  await p.goto("/goals/new");
  await p.getByLabel("Goal title").fill("Learn Python");
  await p.getByLabel("Description").fill("Build a useful tool");
  await p.getByLabel("Category").fill("Skills");
  await btn(p, "Continue").click();
  await p.getByLabel("Current level").fill("Beginner");
  await p.getByLabel("Desired outcome").fill("Build a CLI");
  await p.getByLabel("Measurable success criteria").fill("Pass three tests");
  await p
    .getByLabel("Deadline")
    .fill(new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10));
  await btn(p, "Save draft goal").click();
  await expect(btn(p, "Generate with Sarvam")).toBeVisible();
}
test("mocked generation, review, activation, task progress and archive", async ({
  page: p,
}) => {
  await goal(p);
  await btn(p, "Generate with Sarvam").click();
  await expect(btn(p, "Confirm plan")).toBeVisible();
  await btn(p, "Edit T1").click();
  await p.getByLabel("Title", { exact: true }).fill("Write three programs");
  await btn(p, "Save item").click();
  await btn(p, "Save draft").click();
  await expect(btn(p, "Confirm plan")).toBeVisible();
  await p.reload();
  await expect(p.getByText(/Write three programs/)).toBeVisible();
  await btn(p, "Confirm plan").click();
  await btn(p, "Activate goal").click();
  await expect(p.getByText("My Goals / active")).toBeVisible();
  await btn(p, "Edit T1").click();
  await p.getByRole("combobox", { name: "Status" }).selectOption("completed");
  await btn(p, "Save item").click();
  await expect(p.getByText(/33.33% complete/).first()).toBeVisible();
  await expect(p.getByRole("status")).toHaveCount(0);
  await shot(p, "goal");
  await btn(p, "Archive").click();
  await btn(p, "Archive goal").click();
  await expect(p.getByText("My Goals / archived")).toBeVisible();
});
test("failed generation is recoverable and drafts are never auto-activated", async ({
  page: p,
}) => {
  await goal(p);
  await p.route("**/decompose", (r) =>
    r.fulfill({ status: 502, json: { detail: "No valid draft returned" } }),
  );
  await btn(p, "Generate with Sarvam").click();
  await expect(p.getByRole("alert")).toContainText("No valid draft");
  await expect(btn(p, "Generate with Sarvam")).toBeEnabled();
  await expect(btn(p, "Confirm plan")).toHaveCount(0);
});
test("stale confirmation leaves a draft for review", async ({ page: p }) => {
  await goal(p);
  await btn(p, "Generate with Sarvam").click();
  await btn(p, "Confirm plan").click();
  await p.route("**/confirm", (r) =>
    r.fulfill({ status: 409, json: { detail: "Stale draft" } }),
  );
  await btn(p, "Activate goal").click();
  await expect(p.getByRole("dialog").getByRole("alert")).toContainText(
    "Stale draft",
  );
  await p.reload();
  await expect(btn(p, "Confirm plan")).toBeVisible();
});
test("mobile navigation and responsive forms", async ({ page: p }) => {
  await p.setViewportSize({ width: 390, height: 844 });
  await p.goto("/login");
  await shot(p, "mobile-login");
  await register(p);
  await btn(p, "Open navigation").click();
  await p.getByRole("link", { name: "Dashboard" }).click();
  await expect(p.getByText("Hello, Alex.")).toBeVisible();
  await shot(p, "mobile-dashboard");
  for (const path of [
    "/",
    "/goals/new",
    "/profile?step=1",
    "/settings",
    "/journal",
    "/debt",
    "/planner",
  ]) {
    await p.goto(path);
    await expect(p.locator(".content")).toBeVisible();
    await expect(p.getByText("Loading your workspace")).toHaveCount(0);
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
  }
  await expect(p.locator("main").getByText("Coming soon")).toBeVisible();
});

test("journal saves a delay, shows debt and credits recovery", async ({
  page: p,
}) => {
  await goal(p);
  await btn(p, "Generate with Sarvam").click();
  await btn(p, "Confirm plan").click();
  await btn(p, "Activate goal").click();
  await expect(p.getByText("My Goals / active")).toBeVisible();
  await p.goto("/journal");
  await p.getByLabel("Outcome").selectOption("postponed");
  await p.getByLabel("What got in the way?").selectOption("distraction");
  await btn(p, "Save activity").click();
  await expect(p.getByText(/Possible procrastination/)).toBeVisible();
  await p.goto("/debt");
  await expect(p.getByText(/extra per day/)).toBeVisible();
  await p.goto("/journal");
  await p.getByLabel("Outcome").selectOption("completed");
  await p.getByLabel("Actual minutes").fill("20");
  await btn(p, "Save activity").click();
  await expect(p.getByText(/20m spent/)).toBeVisible();
  await p.goto("/debt");
  await expect(p.getByText("No outstanding effort recorded.")).toBeVisible();
});
