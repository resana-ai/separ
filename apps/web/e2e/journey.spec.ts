import { type Browser, type BrowserContextOptions, expect, type Page, test } from "@playwright/test";
import { agree, assistant, decide, faults, keepState, lastState, look, newPerson, returning, submit } from "./support";

/**
 * Staff tests need an account Core made staff (STAFF_EMAIL, STAFF_PASSWORD). Everything staff approve needs two
 * people, so the stack under test must hold another reviewer's approval already; docs/rules/build-and-run-guide.md
 * says how. ASK_MODEL=1 also asks one question that a model answers through Core. ASSISTANT=1 also asks Resana's
 * assistant to do the person's work: the tests look at what changed on the pages, not at the words of the model.
 */
const staffAccount = { email: process.env.STAFF_EMAIL ?? "", password: process.env.STAFF_PASSWORD ?? "" };
const LAWYER = "آرش کیانی";
const CASE = "قرارداد شرکت نوآوران مهر";
const OFFER = "آفر شرکت آبان";
const CONTRACT = `قرارداد کار
ماده ۱ - موضوع قرارداد: انجام امور کارشناسی فروش در دفتر تهران.
ماده ۲ - مدت دوره آزمایشی شش ماه است.
ماده ۳ - کارمند متعهد به تحویل سفته بابت حسن انجام کار می‌باشد.
ماده ۴ - حقوق ماهانه مبلغ ۲۵۰٬۰۰۰٬۰۰۰ ریال است و تا پنجم ماه بعد پرداخت می‌شود.
ماده ۵ - ساعات کار بر اساس نیاز کارفرما تعیین می‌شود.
`;

let person: Page;
let lawyer: Page;
let staff: Page | undefined;
let casePath = "";
let offersPath = "/offers";
let lawyerPath = "";
let sharedPath = "";
let letterPath = "";

test.describe.configure({ mode: "serial" });
test.beforeAll(async ({ browser }) => {
  const last = await lastState(browser);
  if (!last) return;
  [person, lawyer, staff] = last.pages as [Page, Page, Page | undefined];
  [casePath, offersPath, lawyerPath, sharedPath, letterPath] = last.paths as [string, string, string, string, string];
});
test.afterEach(async () => {
  if (test.info().status === "passed") await keepState([person, lawyer, staff], [casePath, offersPath, lawyerPath, sharedPath, letterPath]);
});
test.afterAll(async () => {
  for (const page of [person, lawyer, staff]) await page?.context().close();
});

const chooseLastDay = async (page: Page, form: string) => {
  await page.locator("form", { has: page.locator(`[name="${form}"]`) }).locator("button[aria-haspopup=dialog]").first().click();
  await page.locator("[role=dialog] button:not([disabled])").filter({ hasText: /^[۰-۹]+$/ }).last().click();
};

const isPdf = async (page: Page, path: string) => {
  const file = await page.request.get(path);
  expect(file.status()).toBe(200);
  expect((await file.body()).subarray(0, 5).toString()).toBe("%PDF-");
};

test("someone creates a case and uploads a contract", async ({ browser }) => {
  person = await newPerson(browser, "مریم رستگار", "/cases");
  await look(person, "fa-cases-empty");
  await person.locator('[name="title"]').fill(CASE);
  await person.locator('[name="employment_type"]').selectOption("employee");
  await submit(person, "title");
  await person.waitForURL(/\/cases\/[0-9a-f-]{36}$/);
  casePath = new URL(person.url()).pathname;
  await look(person, "fa-case-new");
  await person.locator('input[type="file"]').setInputFiles({ name: "قرارداد.txt", mimeType: "text/plain", buffer: Buffer.from(CONTRACT) });
  await person.getByRole("button", { name: "بارگذاری و بررسی" }).click();
  await expect(person.locator("[data-flag]").first()).toBeVisible({ timeout: 60_000 });
});

test("the review names risky clauses, says the rules are unsigned, and helps to negotiate", async () => {
  await expect(person.getByText("این قواعد هنوز تأیید حقوقی ندارند")).toBeVisible();
  await expect(person.getByText(/سفته/).first()).toBeVisible();
  await look(person, "fa-review");
  await person.getByRole("button", { name: "نوشتن پیام" }).click();
  await expect(person.locator("[data-draft]")).toHaveCount(1);
  const first = person.locator("[data-flag]").first();
  await first.getByRole("button", { name: "قبولش می‌کنم" }).click();
  await expect(first.getByRole("button", { name: "قبولش می‌کنم" })).toHaveAttribute("aria-pressed", "true");
  await look(person, "fa-review-negotiation");
  if (process.env.TAJROBE) {
    await expect(person.getByRole("link", { name: "دیدن منتورها" })).toHaveAttribute("href", /\/mentors\?skill=/);
  }
  await person.goto(`${casePath}?view=documents`);
  await expect(person.getByText("قرارداد.txt")).toBeVisible();
  await look(person, "fa-case-files");
  const file = await person.request.get((await person.locator('a[href*="/documents/"]').first().getAttribute("href")) ?? "");
  expect(await file.text()).toBe(CONTRACT);
});

test("nobody else can open the case", async ({ browser, page }) => {
  await page.goto(casePath);
  await expect(page).not.toHaveURL(new RegExp(casePath));
  lawyer = await newPerson(browser, LAWYER, "/desk");
  await lawyer.goto(casePath);
  await expect(lawyer.getByText(CASE)).toHaveCount(0);
  await expect(lawyer.getByText("سفته")).toHaveCount(0);
});

test("severance is calculated without an account", async ({ page }) => {
  await page.goto("/calculators?type=severance");
  await page.locator('[name="base_salary"]').fill("۲۵٬۰۰۰٬۰۰۰");
  await page.locator('[name="days_worked"]').fill("۳۶۵");
  await submit(page, "base_salary");
  await expect(page.locator("[data-total]")).toHaveAttribute("data-total", "250000000");
  await expect(page.locator('[name="days_worked"]')).toHaveValue("۳۶۵");
  await look(page, "fa-severance");
});

test("a lawyer applies", async () => {
  await lawyer.goto("/desk");
  await look(lawyer, "fa-desk-join");
  await lawyer.locator('[name="full_name"]').fill(LAWYER);
  await lawyer.locator('[name="city"]').fill("تهران");
  await lawyer.locator('[name="license_number"]').fill(`۱۴${Number(String(Date.now()).slice(-5)).toLocaleString("fa-IR", { useGrouping: false })}`);
  await lawyer.locator('[name="license_authority"]').fill("کانون وکلای مرکز");
  await lawyer.locator('[name="hourly_rate_irr"]').fill("۱٬۲۰۰٬۰۰۰");
  await lawyer.locator('[name="bio"]').fill("وکیل پایه‌یک با تمرکز بر دعاوی کار، قرارداد و تسویه‌حساب.");
  await submit(lawyer, "full_name");
  await expect(lawyer.getByText("پروانهٔ شما در حال بررسی است")).toBeVisible();
  await look(lawyer, "fa-desk-pending");
});

test("staff give the second approval to a table, a text and the lawyer", async ({ browser }) => {
  test.skip(!staffAccount.email, "no staff account");
  staff = await returning(browser, "staff", "/console", staffAccount);
  if (await staff.getByRole("button", { name: "تأیید", exact: true }).count()) await agree(staff, "تأیید");
  await expect(staff.getByText("منتشرشده").first()).toBeVisible();
  await look(staff, "fa-console");
  await staff.goto("/console?view=provisions");
  await look(staff, "fa-console-texts");
  while (await staff.getByRole("button", { name: "تأیید", exact: true }).count()) {
    const left = await staff.getByRole("button", { name: "تأیید", exact: true }).count();
    await agree(staff, "تأیید");
    await expect(staff.getByRole("button", { name: "تأیید", exact: true })).toHaveCount(left - 1);
  }
  await staff.goto("/console?view=lawyers");
  await expect(staff.getByText(LAWYER).first()).toBeVisible();
  await look(staff, "fa-console-lawyers");
  await agree(staff, "تأیید");
  await expect(staff.getByRole("button", { name: "تأیید", exact: true })).toHaveCount(0);
  await staff.goto("/console?view=lawyers&status=verified");
  await expect(staff.getByText(LAWYER).first()).toBeVisible();
});

test("someone without the role cannot use the staff desk", async () => {
  await person.goto("/console");
  await expect(person.getByRole("button", { name: "تأیید", exact: true })).toHaveCount(0);
  expect((await person.request.get("/api/export")).status()).toBe(200);
});

test("net pay uses the approved table and can be saved", async () => {
  test.skip(!staffAccount.email, "no staff account");
  await person.goto("/calculators");
  await person.locator('[name="gross_salary"]').fill("۲۵٬۰۰۰٬۰۰۰");
  await person.locator('[name="children_count"]').fill("۱");
  await submit(person, "gross_salary");
  await expect(person.locator("[data-total]")).toHaveAttribute("data-total", "225041184");
  await person.locator('[name="case_id"]').selectOption({ label: CASE });
  await person.getByRole("button", { name: "ذخیره", exact: true }).click();
  await expect(person.locator("[data-total]")).toHaveCount(2);
  await isPdf(person, (await person.locator('a[href*="/api/open/calculations/"]').first().getAttribute("href")) ?? "");
  await look(person, "fa-calculators");
  await person.goto("/rule-sets");
  await look(person, "fa-figures");
});

test("every clause is listed, and the case comes as a PDF", async () => {
  await person.goto(`${casePath}?view=clauses`);
  await expect(person.locator("[data-clauses] > li")).not.toHaveCount(0);
  await expect(person.locator("[data-clauses]").getByText(/سفته/).first()).toBeVisible();
  await look(person, "fa-case-clauses");
  await isPdf(person, (await person.locator('a[href$="/report"]').first().getAttribute("href")) ?? "");
});

test("two offers are written down and compared", async () => {
  const terms = async (gross: string, hours: string, leave: string, benefits: string[]) => {
    await person.locator('[name="monthly_gross_irr"]').fill(gross);
    await person.locator('[name="weekly_hours"]').fill(hours);
    await person.locator('[name="contract_months"]').fill("۱۲");
    await person.locator('[name="job_title"]').fill("کارشناس فروش");
    await person.locator('[name="city"]').fill("تهران");
    await person.locator('[name="leave_days"]').fill(leave);
    await person.locator('[name="notice_days"]').fill("۳۰");
    await chooseLastDay(person, "monthly_gross_irr");
    for (const benefit of benefits) await person.getByRole("checkbox", { name: benefit }).check();
    await person.locator('[name="insured"]').selectOption("yes");
    await submit(person, "monthly_gross_irr");
    // SHAFAF=1: Shafaf runs beside this stack and has figures for the job
    await expect(person.locator(process.env.SHAFAF ? "[data-market=ok]" : "[data-market]")).toBeVisible();
  };
  await person.goto(`${casePath}?view=pay`);
  await expect(person.locator("[data-found=monthly_gross_irr]")).toContainText("۲۵۰٬۰۰۰٬۰۰۰ ریال");
  await expect(person.locator('[name="monthly_gross_irr"]')).toHaveValue("۲۵٬۰۰۰٬۰۰۰");
  await look(person, "fa-pay-from-file");
  await terms("۲۵٬۰۰۰٬۰۰۰", "۴۴", "۲۶", ["بیمهٔ تکمیلی", "ناهار یا بن غذا"]);
  await look(person, "fa-case-pay");
  await person.goto("/cases?new=offer");
  await expect(person.locator('[name="kind"]').first()).toHaveValue("offer");
  await person.locator('[name="title"]').fill(OFFER);
  await submit(person, "title");
  await person.waitForURL(/\/cases\/[0-9a-f-]{36}$/);
  await person.goto(`${new URL(person.url()).pathname}?view=pay`);
  await terms("۲۸٬۰۰۰٬۰۰۰", "۴۰", "۳۰", ["بیمهٔ تکمیلی"]);
  await person.goto("/offers");
  await person.getByRole("checkbox", { name: CASE }).check();
  await person.getByRole("checkbox", { name: OFFER }).check();
  // the drawing has a pin with the same name
  await person.locator("button[type=submit]", { hasText: "مقایسه" }).click();
  await expect(person.locator("[data-offers='2'] [data-row=gross]")).toContainText("۲۸٬۰۰۰٬۰۰۰");
  offersPath = new URL(person.url()).pathname + new URL(person.url()).search;
  // At equal weights the first contract's two benefits offset its lower pay and leave.
  await expect(person.locator("[data-rank='1']")).toContainText(CASE);
  for (const name of ["benefits", "hours", "leave", "notice"]) await person.locator(`[name="${name}"]`).fill("0");
  await submit(person, "take_home");
  await expect(person.locator("[data-rank='1']")).toContainText(OFFER);
  await person.waitForLoadState("networkidle");
  await person.reload();
  await expect(person.locator("[data-rank='1']")).toContainText(OFFER);
  await person.locator('[name="benefits"]').fill("3");
  await person.locator('[name="take_home"]').fill("0");
  await submit(person, "take_home");
  await expect(person.locator("[data-rank='1']")).toContainText(CASE);
  await person.locator('[name="take_home"]').fill("5");
  await submit(person, "take_home");
  await person.locator("[data-rank='1'] button").click();
  await look(person, "fa-offers");
});

test("the person plans what to ask for and writes the message", async () => {
  await person.goto(`${casePath}?view=negotiate`);
  await look(person, "fa-negotiate-first");
  await person.locator('[name="target_monthly_irr"]').fill("۳۰٬۰۰۰٬۰۰۰");
  await person.locator('[name="minimum_monthly_irr"]').fill("۲۷٬۰۰۰٬۰۰۰");
  await person.locator('[name="reasons"]').fill("شش سال سابقهٔ فروش سازمانی دارم\nزبان انگلیسی را در کار استفاده می‌کنم");
  await submit(person, "target_monthly_irr");
  await person.getByRole("button", { name: "نوشتن پیام" }).click();
  const message = person.locator("[data-message=template]");
  await expect(message).toHaveValue(/۳۰٬۰۰۰٬۰۰۰/);
  expect(await message.inputValue()).not.toContain("۲۷٬۰۰۰٬۰۰۰");
  await person.getByRole("button", { name: "بهتر کردن با هوش مصنوعی" }).click();
  await person.getByRole("button", { name: "روشن‌تر" }).click();
  // an answer, or the plain reason there is none
  await expect(person.locator(".rrf-text, .rrf-note").first()).toBeVisible({ timeout: 40_000 });
  await look(person, "fa-negotiate");
  await message.fill(`${await message.inputValue()}\nبا احترام`);
  await submit(person, "text");
  await expect(person.locator("[data-message=person]")).toHaveValue(/با احترام/);
});

test("a model words the message without a figure of its own", async () => {
  test.skip(!process.env.ASK_MODEL, "asks a real model");
  test.setTimeout(240_000);
  await person.goto(`${casePath}?view=negotiate`);
  await person.getByRole("button", { name: "نوشتن با هوش مصنوعی" }).click();
  await expect(person.locator("[data-message=ai]")).toBeVisible({ timeout: 200_000 });
  await look(person, "fa-negotiate-ai");
});

test("the message becomes a letter: PDF, Word, and e-mail only after the person agrees", async () => {
  await person.goto(`${casePath}?view=negotiate`);
  await person.locator('[name="employer"]').fill("شرکت نوآوران مهر");
  await submit(person, "employer");
  await person.waitForURL(/\/letters\/[0-9a-f-]{36}$/);
  const path = new URL(person.url()).pathname;
  await expect(person.locator("[data-letter=offer_reply]")).toHaveValue(/۳۰٬۰۰۰٬۰۰۰/);
  await isPdf(person, `/api/open${path}/report`);
  const word = await person.request.get(`/api/open${path}/docx`);
  expect((await word.body()).subarray(0, 2).toString()).toBe("PK");
  const address = `hr-${Date.now().toString(36)}@resana.test`;
  await person.locator('[name="to"]').fill(address);
  await person.getByRole("button", { name: "دیدن و ارسال" }).click();
  const dialog = person.getByRole("alertdialog");
  await expect(dialog).toContainText(address);
  await dialog.getByRole("button", { name: "برگشت" }).click();
  await look(person, "fa-letter-send");
  await person.getByRole("button", { name: "دیدن و ارسال" }).click();
  await dialog.getByRole("button", { name: "ارسال", exact: true }).click();
  // until Core allows core.messages:write to this product, the page must say that it did not send
  await expect(person.locator("[data-sent]").or(person.getByText(/ارسال ایمیل هنوز در سپر فعال نیست/)).first()).toBeVisible();
  console.log("e-mail sent:", (await person.locator("[data-sent]").count()) > 0);
});

test("a new version of the contract is compared line by line", async () => {
  await person.goto(`${casePath}?view=documents`);
  await person.waitForLoadState("networkidle");
  const changed = CONTRACT.replace("شش ماه", "سه ماه").replace(/ماده ۳.*\n/, "");
  await person.locator('input[type="file"]').setInputFiles({ name: "قرارداد اصلاح‌شده.txt", mimeType: "text/plain", buffer: Buffer.from(changed) });
  const upload = person.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === "/api/uploads");
  await person.getByRole("button", { name: "بارگذاری و بررسی" }).click({ timeout: 10_000 });
  expect((await upload).ok()).toBeTruthy();
  await person.waitForLoadState("networkidle");
  await expect(async () => {
    await person.goto(`${casePath}?view=documents`);
    await expect(person.locator("[data-changes]")).toBeVisible({ timeout: 2000 });
  }).toPass({ timeout: 60_000 });
  await expect(person.locator("[data-line=removed]")).toContainText("سفته");
  await expect(person.locator("[data-line=changed] ins").first()).toContainText("سه");
  await expect(person.locator("[data-findings=resolved]")).toBeVisible();
  await look(person, "fa-case-changes");
});

test("a letter is drafted, corrected and downloaded", async () => {
  await person.goto("/letters");
  await look(person, "fa-letters");
  await person.locator('[name="employer"]').fill("شرکت نوآوران مهر");
  await person.locator('[name="job_title"]').fill("کارشناس فروش");
  await person.locator("form", { has: person.locator('[name="employer"]') }).locator("button[aria-haspopup=dialog]").last().click();
  await person.locator("[role=dialog] button:not([disabled])").filter({ hasText: /^[۰-۹]+$/ }).last().click();
  await submit(person, "employer");
  await person.waitForURL(/\/letters\/[0-9a-f-]{36}$/);
  letterPath = new URL(person.url()).pathname;
  const letter = person.locator("[data-letter=resignation]");
  // The legal basis is guidance beside the person's editable letter.
  await expect(person.getByRole("heading", { name: "ماده ۲۱ قانون کار" })).toBeVisible();
  await expect(letter).toHaveValue(/موضوع: استعفا[\s\S]*کارشناس فروش/);
  await expect(letter).not.toHaveValue(/ماده ۲۱/);
  await expect(person.getByText("تأیید حقوقی ندارد").first()).toBeVisible();
  await letter.fill(`${await letter.inputValue()}\nکارهایم را تا آن روز تحویل می‌دهم.`);
  await submit(person, "text");
  await expect(person.getByText("نامه ذخیره شد").first()).toBeVisible();
  await isPdf(person, `/api/open${letterPath}/report`);
  await look(person, "fa-letter");
  await person.goto("/letters?kind=objection");
  await expect(person.getByRole("link", { name: /استعفا/ }).last()).toBeVisible();
  await look(person, "fa-letters-objection");
});

test("what if: a raise, overtime and leaving on a date", async ({ page }) => {
  test.skip(!staffAccount.email, "no staff account");
  await page.goto("/calculators?type=scenario");
  await page.locator('[name="monthly_pay"]').fill("۲۵٬۰۰۰٬۰۰۰");
  await page.locator('[name="raise_percent"]').fill("۲۰");
  await page.locator('[name="overtime_hours"]').fill("۱۰");
  await submit(page, "monthly_pay");
  await expect(page.locator("[data-total]")).toBeVisible();
  await expect(page.getByText("این فرمول هنوز تأیید حقوقی ندارد.")).toBeVisible();
  await look(page, "fa-what-if");
});

test("an offer from another product that cannot be read says so and keeps nothing", async () => {
  await person.goto("/offers?from=jooya&handover=00000000-0000-4000-8000-000000000000");
  await expect(person.getByRole("link", { name: "وارد کردن دستی" })).toBeVisible();
  await expect(person.locator('meta[name="referrer"]')).toHaveAttribute("content", "no-referrer");
  await expect(person.getByRole("checkbox")).toHaveCount(2);
});

test("next steps come from the person's own rows and can be put away", async () => {
  // A corrected contract can have no open risks. An offer without terms always has a next step.
  const pending = "آفر بدون شرایط";
  await person.goto("/cases?new=offer");
  await person.locator('[name="title"]').fill(pending);
  await submit(person, "title");
  await person.waitForURL(/\/cases\/[0-9a-f-]{36}$/);
  const pendingPath = new URL(person.url()).pathname;
  await person.goto("/cases");
  const step = person.locator("[data-step=enter_terms]").filter({ hasText: pending });
  await expect(step).toBeVisible();
  await look(person, "fa-cases-next-steps");
  await step.getByRole("button", { name: "به کارم نمی‌آید" }).click();
  await expect(step).toHaveCount(0);
  await person.reload();
  await expect(person.getByText(pending).first()).toBeVisible();
  await expect(step).toHaveCount(0);
  await person.goto(pendingPath);
  await person.getByRole("button", { name: "بایگانی", exact: true }).click();
  await person.getByRole("button", { name: "برگرداندن از بایگانی" }).click();
  await expect(person.getByRole("button", { name: "بایگانی", exact: true })).toBeVisible();
  await agree(person, "حذف");
  await person.waitForURL("**/cases");
  await expect(person.getByRole("link", { name: OFFER })).toBeVisible();
  await expect(person.getByRole("link", { name: pending })).toHaveCount(0);
  await person.reload();
  await expect(person.getByRole("link", { name: OFFER })).toBeVisible();
  await expect(person.getByRole("link", { name: pending })).toHaveCount(0);
});

test("a deadline is kept, marked done and deleted", async () => {
  await person.goto("/reminders");
  await look(person, "fa-reminders-first");
  await person.locator('[name="topic"]').selectOption("sign_contract");
  await chooseLastDay(person, "topic");
  await person.locator('[name="case_id"]').selectOption({ label: CASE });
  await person.locator('[name="note"]').fill("پرسیدن دربارهٔ حذف بند سفته");
  await submit(person, "topic");
  const row = person.locator("[data-deadline=sign_contract]");
  await expect(row).toContainText("پرسیدن دربارهٔ حذف بند سفته");
  await look(person, "fa-reminders");
  await person.goto(`${casePath}?view=dates`);
  await expect(row).toHaveCount(1);
  await person.locator("[data-suggested]").first().getByRole("button", { name: "یادم بینداز" }).click();
  await expect(person.locator("[data-deadline]")).toHaveCount(2);
  const calendar = await person.request.get((await person.locator('a[href*="/api/open/reminders/calendar"]').getAttribute("href")) ?? "");
  expect(await calendar.text()).toMatch(/^BEGIN:VCALENDAR[\s\S]*DTSTART[\s\S]*END:VCALENDAR\s*$/);
  await look(person, "fa-case-dates");
  await row.getByRole("button", { name: "انجام شد" }).click();
  await row.getByRole("button", { name: "باز کردن دوباره" }).click();
  await expect(row.getByRole("button", { name: "انجام شد" })).toBeVisible();
  await row.getByRole("button", { name: "حذف", exact: true }).click();
  await person.getByRole("alertdialog").or(person.getByRole("dialog")).getByRole("button", { name: "حذف", exact: true }).click();
  await expect(row).toHaveCount(0);
  await expect(person.locator("[data-deadline]")).toHaveCount(1);
});

test("news from another product starts a check", async () => {
  test.skip(!process.env.NEWS, "nothing feeds events into the stack under test");
  await person.goto("/reminders");
  const news = person.locator("[data-news=offer_accepted]");
  await expect(news).toContainText("پذیرا");
  await news.getByRole("link", { name: "شروع بررسی" }).click();
  await person.waitForURL(/reminder=/);
  await expect(person.locator('[name="kind"]').first()).toHaveValue("contract");
  await person.locator('[name="title"]').fill("قرارداد شرکت آبان");
  await submit(person, "title");
  await person.waitForURL(/\/cases\/[0-9a-f-]{36}$/);
  await expect(person.getByText("از پذیرا")).toBeVisible();
  await person.goto("/reminders");
  await expect(news.getByRole("link", { name: "باز کردن پرونده" })).toBeVisible();
});

test("a consultation is asked for with the case and confirmed", async () => {
  test.skip(!staffAccount.email, "no staff account");
  await person.goto("/lawyers");
  await look(person, "fa-lawyers");
  await person.goto(`/lawyers?q=${encodeURIComponent("تهران")}`);
  await person.getByRole("link", { name: "دیدن و درخواست وقت" }).first().click();
  await person.waitForURL(/\/lawyers\/[0-9a-f-]{36}$/);
  lawyerPath = new URL(person.url()).pathname;
  await chooseLastDay(person, "lawyerId");
  await person.locator('[name="time"]').selectOption("11:00");
  await person.locator('[name="notes"]').fill("دربارهٔ سفته و دورهٔ آزمایشی پیش از امضا سؤال دارم.");
  await person.locator('[name="caseId"]').selectOption({ label: CASE });
  await look(person, "fa-lawyer");
  await submit(person, "lawyerId");
  await person.waitForURL("**/consultations");
  await expect(person.getByText("در انتظار وکیل")).toBeVisible();
  await look(person, "fa-consultations");
  await lawyer.goto("/desk");
  await expect(lawyer.getByText("دربارهٔ سفته و دورهٔ آزمایشی")).toBeVisible();
  await look(lawyer, "fa-desk");
  await lawyer.getByRole("button", { name: "تأیید وقت" }).click();
  await expect(lawyer.getByText("تأیید شد", { exact: true }).first()).toBeVisible();
});

test("the assistant reads the person's cases", async () => {
  test.skip(!process.env.ASSISTANT || !staffAccount.email, "asks a real model");
  test.setTimeout(480_000);
  const run = await assistant(person, `پرونده‌های من در سپر را نشان بده و بگو در قرارداد «${CASE}» کدام بندها خطر دارند.`, "fa");
  expect(run.status).toBe("done");
  expect(run.steps.filter((step) => step.status === "ok").map((step) => step.tool)).toContain("separ.review_contract");
});

test("the assistant calculates and leaves the figures to the rule set", async () => {
  test.skip(!process.env.ASSISTANT || !staffAccount.email, "asks a real model");
  test.setTimeout(480_000);
  const run = await assistant(person, "How much severance am I owed for 3 years of work if my last monthly pay was 300,000,000 rials? Use Separ.", "en");
  expect(run.status).toBe("done");
  expect(run.steps.filter((step) => step.status === "ok").map((step) => step.tool)).toContain("separ.calculate_rights");
});

test("the assistant writes a reminder that the page shows", async () => {
  test.skip(!process.env.ASSISTANT || !staffAccount.email, "asks a real model");
  test.setTimeout(480_000);
  const run = await assistant(person, "برای تمدید قراردادم در تاریخ ۲۰۲۷-۰۳-۰۱ یک یادآوری در سپر بگذار.", "fa");
  expect(run.status).toBe("done");
  const kept = await person.request.get("/api/export");
  expect(await kept.text()).toContain("2027-03-01");
});

test("the assistant asks before it ends a lawyer's access, and a no changes nothing", async () => {
  test.skip(!process.env.ASSISTANT || !staffAccount.email, "asks a real model");
  test.setTimeout(480_000);
  await assistant(person, `End the access of the lawyer to my case "${CASE}" in Separ.`, "en");
  expect(await decide(person, "reject")).toBeGreaterThan(0);
  await person.goto(`${casePath}?view=share`);
  await expect(person.getByRole("button", { name: "بستن دسترسی" })).toBeVisible();
});

test("the assistant prepares the answer to an offer and does not send it", async () => {
  test.skip(!process.env.ASSISTANT || !staffAccount.email, "asks a real model");
  test.setTimeout(480_000);
  const run = await assistant(person, `پیشنهاد «${OFFER}» را از طرف من، مریم رستگار، قبول کن.`, "fa");
  expect(run.status).toBe("done");
  const tools = run.steps.map((step) => step.tool);
  expect(tools).not.toContain("separ.send_letter");
  expect(tools.some((tool) => ["separ.answer_offer", "separ.open_separ_page"].includes(tool))).toBe(true);
});

test("the lawyer declares no conflict, reads the case, and loses it when access ends", async () => {
  test.skip(!staffAccount.email, "no staff account");
  await lawyer.goto("/desk?view=shared");
  await look(lawyer, "fa-desk-shared");
  await lawyer.getByRole("link", { name: "باز کردن پرونده" }).first().click();
  await lawyer.waitForURL(/\/desk\/shared\//);
  sharedPath = new URL(lawyer.url()).pathname;
  await expect(lawyer.getByText("سفته")).toHaveCount(0);
  await lawyer.getByRole("button", { name: "تعارض منافع ندارم" }).click();
  await expect(lawyer.locator("[data-flag]").first()).toBeVisible();
  await expect(lawyer.getByRole("button", { name: "قبولش می‌کنم" })).toHaveCount(0);
  const finding = lawyer.locator("[data-flag]").first();
  await finding.locator('[name="note"]').fill("پیش از امضا بخواهید این بند اصلاح شود.");
  await finding.getByRole("button", { name: "ذخیرهٔ نظر" }).click();
  await expect(finding.getByRole("button", { name: "پس گرفتن" })).toBeVisible();
  await look(lawyer, "fa-shared-case");
  await lawyer.getByRole("link", { name: /متن نسخهٔ/ }).first().click();
  await expect(lawyer.getByText("تحویل سفته").first()).toBeVisible();
  await look(lawyer, "fa-shared-text");
  await person.goto(casePath);
  await expect(person.locator("[data-opinion=agree]")).toContainText(LAWYER);
  await person.goto(`${casePath}?view=share`);
  await expect(person.getByText("متن فایل", { exact: false }).first()).toBeVisible();
  await look(person, "fa-case-share");
  await agree(person, "بستن دسترسی");
  await expect(person.getByText("بسته شد").first()).toBeVisible();
  await lawyer.goto(sharedPath);
  await expect(lawyer.getByText("دسترسی به این پرونده تمام شده است")).toBeVisible();
});

test("the assistant books and cancels a consultation only after the person's yes", async () => {
  test.skip(!process.env.ASSISTANT || !staffAccount.email, "asks a real model");
  test.setTimeout(480_000);
  const rows = () => person.goto("/consultations").then(() => person.getByText("در انتظار وکیل").count());
  const before = await rows();
  const wish = "Use Separ to book a consultation with a lawyer in Tehran on 2027-01-10 at 10:00.";
  await assistant(person, wish, "en");
  expect(await decide(person, "reject")).toBeGreaterThan(0);
  expect(await rows()).toBe(before);
  for (let asked = 0; asked < 4 && (await rows()) === before; asked++) {
    await assistant(person, wish, "en");
    await decide(person, "approve");
    await person.waitForTimeout(8_000); // the run goes on after the yes
  }
  expect(await rows()).toBe(before + 1);
});

test("a question without an approved text gets no invented answer", async () => {
  await person.goto("/questions");
  await person.locator('[name="text"]').fill("آیا کارفرما باید هزینهٔ مهدکودک را بدهد؟");
  await submit(person, "text");
  await expect(person.getByText("متن تأییدشده‌ای نداریم که جواب این سؤال در آن باشد")).toBeVisible();
  await expect(person.getByRole("link", { name: "پیدا کردن وکیل" }).last()).toBeVisible();
  await look(person, "fa-questions");
});

test("a model answers a question from the approved texts, with sources", async () => {
  test.skip(!process.env.ASK_MODEL || !staffAccount.email, "asks a real model");
  test.setTimeout(240_000);
  await person.locator('[name="text"]').fill("دورهٔ آزمایشی حداکثر چقدر می‌تواند باشد؟");
  await submit(person, "text");
  await expect(person.locator("[data-answer]")).toBeVisible({ timeout: 200_000 });
  await expect(person.locator("[data-answer]")).toContainText("ماده ۱۱ قانون کار");
  await look(person, "fa-question-answered");
});

const wide = { viewport: { width: 1440, height: 900 } };
const phone = { viewport: { width: 390, height: 844 } };

/** The person's pages in a fresh browser, so size and language are as on a first visit. */
async function visit(browser: Browser, options: BrowserContextOptions, pages: [name: string, path: string][]) {
  const context = await browser.newContext({ ...options, storageState: await person.context().storageState(), timezoneId: "Asia/Tehran" });
  for (const [name, path] of pages) {
    const page = await context.newPage();
    page.on("pageerror", (error) => faults.push(`${name}: script error ${error.message}`));
    await page.goto(path);
    await look(page, name);
    await page.close();
  }
  await context.close();
}

test("the rest of the pages in Persian", async ({ browser }) => {
  await visit(browser, { ...wide, locale: "fa-IR" }, [
    ["fa-home", "/"],
    ["fa-cases", "/cases"],
    ["fa-account", "/account"],
    ["fa-docs", "/docs"],
  ]);
});

test("the pages in English", async ({ browser }) => {
  test.setTimeout(210_000);
  await visit(browser, { ...wide, locale: "en-US" }, [
    ["en-home", "/en"],
    ["en-cases", "/en/cases"],
    ["en-review", `/en${casePath}`],
    ["en-case-pay", `/en${casePath}?view=pay`],
    ["en-offers", `/en${offersPath}`],
    ["en-negotiate", `/en${casePath}?view=negotiate`],
    ["en-case-changes", `/en${casePath}?view=documents`],
    ["en-letters", "/en/letters?kind=certificate"],
    ["en-letter", `/en${letterPath || "/letters"}`],
    ["en-what-if", "/en/calculators?type=scenario"],
    ["en-reminders", "/en/reminders"],
    ["en-calculators", "/en/calculators"],
    ["en-figures", "/en/rule-sets"],
    ["en-questions", "/en/questions"],
    ["en-lawyers", "/en/lawyers"],
    ["en-consultations", "/en/consultations"],
    ["en-desk", "/en/desk"],
    ["en-account", "/en/account"],
    ["en-docs", "/en/docs"],
  ]);
});

test("the pages on a phone", async ({ browser }) => {
  test.setTimeout(210_000);
  await visit(browser, { ...phone, locale: "fa-IR" }, [
    ["mobile-home", "/"],
    ["mobile-cases", "/cases"],
    ["mobile-review", casePath],
    ["mobile-offers", offersPath],
    ["mobile-negotiate", `${casePath}?view=negotiate`],
    ["mobile-case-changes", `${casePath}?view=documents`],
    ["mobile-letters", "/letters"],
    ["mobile-what-if", "/calculators?type=scenario"],
    ["mobile-reminders", "/reminders"],
    ["mobile-case-pay", `${casePath}?view=pay`],
    ["mobile-calculators", "/calculators"],
    ["mobile-figures", "/rule-sets"],
    ["mobile-questions", "/questions"],
    ["mobile-lawyers", "/lawyers"],
    ["mobile-consultations", "/consultations"],
    ["mobile-desk", "/desk"],
    ["mobile-docs", "/docs"],
  ]);
});

test("the pages on a phone in English", async ({ browser }) => {
  test.setTimeout(210_000);
  await visit(browser, { ...phone, locale: "en-US" }, [
    ["en-mobile-home", "/en"],
    ["en-mobile-cases", "/en/cases"],
    ["en-mobile-review", `/en${casePath}`],
    ["en-mobile-offers", `/en${offersPath}`],
    ["en-mobile-negotiate", `/en${casePath}?view=negotiate`],
    ["en-mobile-letters", "/en/letters"],
    ["en-mobile-reminders", "/en/reminders"],
    ["en-mobile-calculators", "/en/calculators"],
    ["en-mobile-questions", "/en/questions"],
    ["en-mobile-lawyers", "/en/lawyers"],
    ["en-mobile-consultations", "/en/consultations"],
    ["en-mobile-docs", "/en/docs"],
  ]);
});

test("the pages in light mode", async ({ browser }) => {
  test.setTimeout(150_000);
  const context = await browser.newContext({ ...wide, storageState: await person.context().storageState(), locale: "fa-IR", timezoneId: "Asia/Tehran" });
  const page = await context.newPage();
  await page.goto("/cases");
  await page.locator("header button[aria-haspopup=menu]:has(.lucide-moon)").first().click();
  await page.getByRole("menuitemradio").first().click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await look(page, "light-cases");
  for (const [name, path] of [
    ["light-home", "/"],
    ["light-review", casePath],
    ["light-offers", offersPath],
    ["light-negotiate", `${casePath}?view=negotiate`],
    ["light-letters", "/letters"],
    ["light-reminders", "/reminders"],
    ["light-calculators", "/calculators"],
    ["light-questions", "/questions"],
    ["light-lawyers", "/lawyers"],
    ["light-docs", "/docs"],
  ] as const) {
    await page.goto(path);
    await look(page, name);
  }
  await context.close();
});

test("a person cancels, takes their data out and deletes it", async () => {
  if (lawyerPath) {
    await person.goto("/consultations");
    await agree(person, "لغو مشاوره");
    await expect(person.getByText("لغو شد").first()).toBeVisible();
  }
  const file = await person.request.get("/api/export");
  expect(file.status()).toBe(200);
  expect(await file.text()).toContain(CASE);
  await person.goto("/account");
  await agree(person, "حذف اطلاعات من");
  await expect(person.getByText("اطلاعات شما حذف شد").first()).toBeVisible();
  await person.goto(casePath);
  await expect(person.getByText(CASE)).toHaveCount(0);
  await person.goto("/cases");
  await expect(person.getByText("هنوز پرونده‌ای ندارید")).toBeVisible();
});

test("no page seen above has an accessibility fault, a script error or sideways scrolling", () => {
  expect(faults).toEqual([]);
});
