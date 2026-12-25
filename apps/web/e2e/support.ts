import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { type Browser, expect, type Page } from "@playwright/test";
import { toLatinDigits } from "@resana/ui/format";
import { violations } from "./axe";

export const CORE = process.env.CORE_URL ?? "http://localhost:8080";
const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8025";

const PERSON = { locale: "fa-IR", timezoneId: "Asia/Tehran", viewport: { width: 1440, height: 900 } };

/** Core localizes the plain-text message to the language chosen at sign-up. */
export function verificationCode(text: unknown): string {
  if (typeof text !== "string") return "";
  return /(?<![\p{L}\p{N}_])\d{6}(?![\p{L}\p{N}_])/u.exec(toLatinDigits(text))?.[0] ?? "";
}

/** The six-digit code Core mailed to an address. */
async function mailedCode(address: string): Promise<string> {
  let code = "";
  await expect
    .poll(
      async () => {
        const found = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${address}`)}`).then((r) => r.json());
        const id = found.messages?.[0]?.ID;
        if (!id) return "";
        const mail = await fetch(`${MAILPIT}/api/v1/message/${id}`).then((r) => r.json());
        code = verificationCode(mail.Text);
        return code;
      },
      { timeout: 20_000 },
    )
    .toMatch(/^\d{6}$/);
  return code;
}

/** Somebody new: signs up on Core from this app's own sign-in link and comes back signed in. */
export async function newPerson(browser: Browser, name: string, path: string, account?: { email: string; password: string }): Promise<Page> {
  const context = await browser.newContext(PERSON);
  const page = await context.newPage();
  page.on("pageerror", (error) => faults.push(`${name}: script error ${error.message}`));
  const email = account?.email ?? `p${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}@resana.test`;
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
  await page.locator('a[href^="/signup"]').first().click();
  await page.locator("#name").fill(name);
  await page.locator("#email").fill(email);
  await page.locator("#password").fill(account?.password ?? `Synthetic-${Math.random().toString(36).slice(2)}-9!`);
  await page.locator('input[name="accept"]').check();
  await page.locator('form[action="/signup"] button[type="submit"]').click();
  const boxes = page.locator(".code-inputs input");
  await expect(boxes.first()).toBeVisible();
  await boxes.first().click();
  await page.keyboard.type(await mailedCode(email), { delay: 30 });
  await page.waitForURL(`**${path}`);
  return page;
}

/** Somebody who already has an account on Core, such as a staff person. */
export async function returning(browser: Browser, name: string, path: string, account: { email: string; password: string }): Promise<Page> {
  const context = await browser.newContext(PERSON);
  const page = await context.newPage();
  page.on("pageerror", (error) => faults.push(`${name}: script error ${error.message}`));
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
  await page.locator("#email").fill(account.email);
  await page.locator("#password").fill(account.password);
  await page.locator('form[action="/signin"] button[type="submit"]').first().click();
  await page.waitForURL(`**${path}`);
  return page;
}

/** What was wrong on the pages seen so far; the last test of a journey expects it to be empty. */
export const faults: string[] = [];

type Saved = { faults: string[]; pages: (Kept | null)[]; paths: string[] };
type Kept = { url: string; storage: Awaited<ReturnType<ReturnType<Page["context"]>["storageState"]>> };

/** Keeps who is signed in, and where, after each step: with JOURNEY_STATE a long journey can go on in a new browser. */
export async function keepState(pages: (Page | undefined)[], paths: string[]) {
  const file = process.env.JOURNEY_STATE;
  if (!file) return;
  const kept = await Promise.all(pages.map(async (page) => (page ? { url: page.url(), storage: await page.context().storageState() } : null)));
  writeFileSync(file, JSON.stringify({ faults, pages: kept, paths } satisfies Saved), { mode: 0o600 });
}

export async function lastState(browser: Browser): Promise<{ pages: (Page | undefined)[]; paths: string[] } | null> {
  const file = process.env.JOURNEY_STATE;
  if (!file || !existsSync(file)) return null;
  const saved: Saved = JSON.parse(readFileSync(file, "utf8"));
  faults.push(...saved.faults);
  const pages: (Page | undefined)[] = [];
  for (const kept of saved.pages) {
    if (!kept) {
      pages.push(undefined);
      continue;
    }
    const page = await (await browser.newContext({ ...PERSON, storageState: kept.storage })).newPage();
    page.on("pageerror", (error) => faults.push(`script error ${error.message}`));
    await page.goto(kept.url);
    pages.push(page);
  }
  return { pages, paths: saved.paths };
}

/** The page as people get it: a heading, no sideways scrolling, no accessibility violation; a picture when SHOTS is set. */
export async function look(page: Page, name: string) {
  await expect(page.locator("h1").first()).toBeVisible();
  // a message of the last action would lie over the page in the picture
  if (process.env.SHOTS) await expect(page.locator("li[data-swipe-direction]")).toHaveCount(0, { timeout: 8000 });
  await page.waitForTimeout(250); // entry transitions change contrast while they run
  for (const violation of await violations(page)) faults.push(`${name}: ${violation}`);
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (wide > 0) faults.push(`${name}: scrolls sideways by ${wide}px`);
  if (!process.env.SHOTS) return;
  // the shell scrolls inside itself, so the picture starts at the top, in a window as tall as the page
  const size = page.viewportSize()!;
  const extra = await page.evaluate(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    window.scrollTo(0, 0);
    let most = 0;
    for (let at = document.querySelector("h1")?.parentElement ?? null; at && at !== document.body; at = at.parentElement)
      if (/auto|scroll/.test(getComputedStyle(at).overflowY)) {
        at.scrollTop = 0;
        most = Math.max(most, at.scrollHeight - at.clientHeight);
      }
    return most;
  });
  if (extra) await page.setViewportSize({ ...size, height: Math.min(4000, size.height + extra) });
  await page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true });
  if (extra) await page.setViewportSize(size);
}

/** Presses a button that asks first, then agrees in the dialog. */
export async function agree(page: Page, name: string) {
  await page.getByRole("button", { name, exact: true }).first().click();
  await page.getByRole("alertdialog").or(page.getByRole("dialog")).getByRole("button", { name, exact: true }).click();
}

/** Presses the submit button of the form that holds a field. */
export const submit = (page: Page, field: string) => page.locator("form", { has: page.locator(`[name="${field}"]`) }).locator('button[type="submit"]').last().click();

type Run = { id: string; status: string; answer: string; reason: string | null; steps: { tool: string; status: string }[]; pending_approval_id: string | null };

/** What was asked of the assistant and what it did, word for word; written to ASSISTANT_LOG. */
const told: object[] = [];

/** Asks Resana's assistant from the person's own page, as its panel does, and waits until it stops or needs the person. */
export async function assistant(page: Page, goal: string, locale: "fa" | "en"): Promise<Run> {
  const send = (path: string, body?: object) =>
    page.evaluate(
      async ([to, sent]) => {
        const answer = await fetch(to, sent ? { method: "POST", headers: { "Content-Type": "application/json" }, body: sent } : undefined);
        if (!answer.ok) throw new Error(`${to}: ${answer.status} ${await answer.text()}`);
        return answer.json();
      },
      [`/api/copilot/${path}`, body ? JSON.stringify(body) : ""] as const,
    );
  let run: Run = await send("runs", { goal, locale });
  const started = Date.now();
  while (run.status === "running" && Date.now() - started < 200_000) {
    await page.waitForTimeout(2_000);
    run = await send(`runs/${run.id}`);
  }
  told.push({ goal, seconds: Math.round((Date.now() - started) / 1000), status: run.status, reason: run.reason, steps: run.steps, answer: run.answer });
  if (process.env.ASSISTANT_LOG) writeFileSync(process.env.ASSISTANT_LOG, JSON.stringify(told, null, 1));
  return run;
}

/** Everything that waits for the person on Core's own page, answered there with the button. Returns how many there were. */
export async function decide(page: Page, decision: "approve" | "reject"): Promise<number> {
  const core = await page.context().newPage();
  await core.goto(`${CORE}/copilot`);
  await core.locator("#cp-waiting").click();
  await expect(core.locator("#cp-approvals > *").first()).toBeVisible();
  let count = 0;
  for (const button = core.locator(`#cp-approvals button[data-decision=${decision}]`); (await button.count()) > 0; count++) {
    const left = await button.count();
    if (process.env.SHOTS && count === 0) await core.screenshot({ path: `${process.env.SHOTS}/core-approval-${Date.now()}.png` });
    told.push({ approval: await core.locator("#cp-approvals > *").first().innerText(), decision });
    await button.first().click();
    await expect.poll(() => button.count()).toBeLessThan(left);
  }
  await core.close();
  return count;
}
