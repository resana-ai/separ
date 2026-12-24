"""Write the OpenAPI file, and build the web app's reference catalog and guide list from it, the manifest and the guides below.

Run after the API or the manifest changes: uv run python scripts/build_reference.py
"""

import json
from pathlib import Path

import yaml

from separ_api.main import create_app

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "apps/web"

# id: (title, before you start, steps, result and recovery) in English and Persian.
GUIDES: list[tuple[str, tuple[str, str, str, str], tuple[str, str, str, str]]] = [
    (
        "review-contract",
        (
            "Review a contract",
            "Sign in and keep the contract or offer at hand as a PDF, Word file, text or photo under 15 MB.",
            "Open Cases, create a case, choose the kind of work, then upload the file. The review starts by itself.",
            "Each finding shows the clause, the reason and the article of law. If a page could not be read, upload a "
            "clearer copy. Fixed rules make the review, and it is not legal advice.",
        ),
        (
            "بررسی قرارداد",
            "وارد شوید و فایل قرارداد یا آفر را آماده کنید: PDF، ‏Word، متن یا عکس، کمتر از ۱۵ مگابایت.",
            "در «پرونده‌ها» یک پرونده بسازید، نوع همکاری را انتخاب کنید و فایل را بارگذاری کنید. بررسی خودش شروع می‌شود.",
            "هر مورد بند، دلیل و مادهٔ قانونی را نشان می‌دهد. اگر صفحه‌ای خوانده نشد، نسخهٔ واضح‌تری بارگذاری کنید. "
            "بررسی با قواعد ثابت انجام می‌شود و مشاورهٔ حقوقی نیست.",
        ),
    ),
    (
        "negotiate",
        (
            "Write a negotiation message",
            "You need a finished review with at least one open finding.",
            "In the result, mark what you accept or have settled. Then choose “Write the message”.",
            "The text covers only open findings. Edit it before you use it; Separ sends it to no one.",
        ),
        (
            "نوشتن پیام مذاکره",
            "بررسی باید تمام شده باشد و حداقل یک مورد باز داشته باشد.",
            "در نتیجه، موردهایی را که می‌پذیرید یا حل شده مشخص کنید و «نوشتن پیام» را بزنید.",
            "پیام فقط دربارهٔ موردهای باز است. قبل از استفاده آن را ویرایش کنید. سپر آن را برای کسی نمی‌فرستد.",
        ),
    ),
    (
        "compare-offers",
        (
            "Compare two to four offers",
            "Create one case for each offer. A file is not needed for comparing pay.",
            "In each case open Terms and pay and enter what the offer says. In Compare offers, search by title. Pick two to four offers across pages.",
            "The table shows gross and net pay, hours, terms, findings and the next date. Net pay needs an approved table "
            "for the year. Reported pay comes from Shafaf with its number of people and date.",
        ),
        (
            "مقایسهٔ دو تا چهار آفر",
            "برای هر آفر یک پرونده بسازید. برای مقایسهٔ حقوق، فایل لازم نیست.",
            "در هر پرونده «شرایط و حقوق» را باز کنید و چیزی را که در آفر آمده بنویسید. در «مقایسهٔ آفرها» عنوان را جست‌وجو کنید. می‌توانید از چند صفحه آفر انتخاب کنید.",
            "جدول حقوق ناخالص و خالص، ساعت کار، شرایط، موردهای بررسی و نزدیک‌ترین تاریخ را نشان می‌دهد. خالص دریافتی به "
            "جدول تأییدشدهٔ سال نیاز دارد. حقوق گزارش‌شده با تعداد نفر و تاریخ از شفاف می‌آید.",
        ),
    ),
    (
        "ask-for-more",
        (
            "Ask for better pay",
            "Save the offer's terms in its case first, so your goal can be compared with them.",
            "Open Negotiate in the case. Enter the pay you want, the least you would accept and your reasons, then write the "
            "message from the template or with AI.",
            "The least you would accept is never put in the message. A text from AI with a figure that is not yours is "
            "refused. Edit the message and send it yourself.",
        ),
        (
            "درخواست حقوق بهتر",
            "اول شرایط آفر را در پروندهٔ آن ذخیره کنید تا هدف شما با آن مقایسه شود.",
            "در پرونده «مذاکره» را باز کنید. حقوق مورد نظر، کمترین رقمی که قبول می‌کنید و دلیل‌هایتان را بنویسید و پیام را با متن "
            "آماده یا هوش مصنوعی بنویسید.",
            "کمترین رقم هیچ‌وقت در پیام نمی‌آید. متنی از هوش مصنوعی که رقمی جز رقم‌های شما داشته باشد کنار گذاشته می‌شود. پیام را "
            "ویرایش کنید و خودتان بفرستید.",
        ),
    ),
    (
        "compare-versions",
        (
            "See what changed in a contract",
            "Upload the new file in the same case. Both versions must be reviewed.",
            "Open Files, choose two versions and inspect a finding to see the original clause. With two or more "
            "findings, you can ask AI which two to review first. Only public rule codes, risk levels "
            "and the direction of each change go to the model. A verified selection uses one question.",
            "Open either suggestion to read the exact clause and its version. Both versions remain visible if AI "
            "is unavailable. Choose a lawyer to review access before sharing. The rules await legal sign-off.",
        ),
        (
            "دیدن تغییرات قرارداد",
            "فایل تازه را در همان پرونده بارگذاری کنید. هر دو نسخه باید بررسی شده باشند.",
            "در «فایل‌ها» دو نسخه را انتخاب کنید. با باز کردن هر مورد، متن اصلی بند را می‌بینید. اگر دست‌کم دو مورد "
            "وجود دارد، می‌توانید اولویت‌بندی را به هوش مصنوعی بسپارید. فقط کد قاعده، سطح خطر و نوع تغییر "
            "فرستاده می‌شود. انتخاب موفق یک پرسش از سهمیه کم می‌کند.",
            "هر پیشنهاد، متن و نسخهٔ بند را باز می‌کند. اگر هوش مصنوعی در دسترس نباشد، هر دو نسخه را همچنان می‌بینید. "
            "برای بررسی حقوقی، وکیل را انتخاب کنید و قبل از اشتراک، دسترسی را ببینید. قواعد هنوز تأیید حقوقی ندارند.",
        ),
    ),
    (
        "letters",
        (
            "Draft a letter",
            "Sign in. The letter is written in Persian.",
            "Open Letters, choose a resignation, a request for a certificate or an objection, and fill in the fields. Search saved letters by employer, kind or wording.",
            "You get a draft with the article it rests on. A lawyer has not signed off the texts yet. Edit it, download "
            "the PDF or Word file, or check the recipient, reply address, subject and saved text before sending. "
            "If another tab changes the letter, reload and review it again. A queued message can still be awaiting delivery.",
        ),
        (
            "نوشتن نامه",
            "وارد شوید. متن نامه فارسی است.",
            "«نامه‌ها» را باز کنید، استعفا، درخواست گواهی یا اعتراض را انتخاب و فرم را پر کنید. برای یافتن نامه‌های قبلی، نام کارفرما، نوع یا متن نامه را جست‌وجو کنید.",
            "پیش‌نویس با مادهٔ قانونی آن ساخته می‌شود. این متن‌ها هنوز تأیید حقوقی ندارند. ویرایش کنید، فایل PDF یا "
            "Word بگیرید یا پس از بررسی گیرنده، نشانی پاسخ، موضوع و متن ذخیره‌شده، ایمیل بزنید. "
            "اگر متن در جای دیگری تغییر کرده، دوباره نسخهٔ ذخیره‌شده را بخوانید. قرار گرفتن در صف، تحویل به گیرنده را ثابت نمی‌کند.",
        ),
    ),
    (
        "reminders",
        (
            "Keep deadlines",
            "Sign in. A reminder can stand alone or belong to a case.",
            "Open Reminders, choose what it is for, the date and how many days before you want to be told. Find any open case by title or browse the pages before saving. Search reminders by topic, note, date or source.",
            "Select a due week (Saturday to Friday, Tehran time) to narrow the list. Open a case letter or reschedule an open deadline. "
            "Approve the new date to replace the reminder and preserve its prior dates in history. "
            "You get a notification in Resana. News from other Resana products, such as an application at the offer stage, "
            "is on the same page with its source and time.",
        ),
        (
            "یادآوری مهلت‌ها",
            "وارد شوید. یادآور می‌تواند جدا باشد یا به یک پرونده وصل شود.",
            "«یادآورها» را باز کنید و موضوع، تاریخ و اینکه چند روز قبل خبرتان کنیم را انتخاب کنید. قبل از ذخیره، پروندهٔ باز را با جست‌وجوی عنوان یا ورق‌زدن صفحه‌ها پیدا کنید. موضوع، یادداشت، تاریخ یا منبع یادآور را جست‌وجو کنید.",
            "هفتهٔ سررسید را از شنبه تا جمعه به وقت تهران انتخاب کنید. نامه‌های پرونده را باز کنید یا تاریخ را تغییر دهید. "
            "با تأیید تاریخ جدید، فقط یادآوری جدید فعال می‌ماند و تاریخ قبلی در سابقه ثبت می‌شود. "
            "در رسانا اعلان می‌گیرید. خبرهای محصولات دیگر رسانا، مثلاً رسیدن درخواست شغلی به مرحلهٔ پیشنهاد، با منبع و "
            "زمان در همین صفحه است.",
        ),
    ),
    (
        "calculate-pay",
        (
            "Calculate pay, severance and the bonus",
            "No sign-in is needed. Net pay and the bonus need an approved table for the year.",
            "Open Pay calculators, choose a calculation and enter the amount in toman.",
            "The result shows every step and the table it used. Sign in to save it. If there is no approved table, "
            "Separ says so and does not guess.",
        ),
        (
            "محاسبهٔ حقوق، سنوات و عیدی",
            "ورود لازم نیست. خالص دریافتی و عیدی به جدول تأییدشدهٔ همان سال نیاز دارد.",
            "«محاسبهٔ حقوق» را باز کنید، نوع محاسبه را انتخاب و مبلغ را به تومان وارد کنید.",
            "نتیجه همهٔ قدم‌ها و جدول استفاده‌شده را نشان می‌دهد. برای ذخیره وارد شوید. اگر جدول تأییدشده‌ای نباشد، "
            "سپر همین را می‌گوید و حدس نمی‌زند.",
        ),
    ),
    (
        "ask-question",
        (
            "Ask a labour-law question",
            "Sign in. Leave names and personal details out of the question.",
            "Open Questions, write one clear question and choose Ask. Search all questions to find earlier questions, answers or citations.",
            "AI writes the answer from approved legal texts and shows them. When no approved text fits, Separ does "
            "not answer. It is not legal advice.",
        ),
        (
            "سؤال حقوق کار",
            "وارد شوید و نام یا اطلاعات شخصی را در سؤال ننویسید.",
            "در «سؤال‌ها» یک سؤال روشن بنویسید و دکمهٔ پرسیدن را بزنید. برای یافتن سؤال‌ها، پاسخ‌ها یا منابع پیشین همهٔ سؤال‌ها را جست‌وجو کنید.",
            "هوش مصنوعی جواب را از متن‌های قانونی تأییدشده می‌نویسد و آن‌ها را نشان می‌دهد. اگر متن مناسبی نباشد، "
            "سپر جواب نمی‌دهد. این مشاورهٔ حقوقی نیست.",
        ),
    ),
    (
        "book-lawyer",
        (
            "Ask for a consultation",
            "Sign in and choose a verified lawyer.",
            "Open the lawyer’s page, choose a day and time, and add a case only if they should see all of it.",
            "The lawyer confirms or declines. In Consultations, search all bookings by lawyer name or date, filter the displayed page and cancel an upcoming visit. Payment is agreed with the lawyer.",
        ),
        (
            "درخواست مشاوره",
            "وارد شوید و یک وکیل تأییدشده انتخاب کنید.",
            "در صفحهٔ وکیل روز و ساعت را انتخاب کنید. پرونده را فقط وقتی اضافه کنید که وکیل باید همهٔ آن را ببیند.",
            "وکیل تأیید یا رد می‌کند. در «مشاوره‌ها» همهٔ نوبت‌ها را با نام وکیل یا تاریخ جست‌وجو کنید، صفحهٔ جاری را فیلتر کنید یا نوبت آینده را لغو کنید. دربارهٔ پرداخت با خود وکیل هماهنگ کنید.",
        ),
    ),
    (
        "share-case",
        (
            "Share a case with a lawyer",
            "The lawyer must have confirmed a consultation with you.",
            "Open the case, choose “Share with a lawyer”, then what they see, until when, and whether they may "
            "download.",
            "The access log shows each time the case was opened. End the access whenever you want.",
        ),
        (
            "اشتراک پرونده با وکیل",
            "وکیل باید مشاورهٔ شما را تأیید کرده باشد.",
            "در پرونده «اشتراک با وکیل» را باز کنید و مشخص کنید چه چیزی، تا چه روزی و با چه اجازه‌ای دیده شود.",
            "هر بار دیدن پرونده ثبت می‌شود. هر وقت بخواهید می‌توانید دسترسی را ببندید.",
        ),
    ),
    (
        "lawyer-desk",
        (
            "Work as a lawyer",
            "You need a lawyer’s licence.",
            "Open “Join as a lawyer” and send your details. Two staff members check the licence.",
            "Requests and shared cases appear on your desk. Before a case opens, you declare no conflict of interest.",
        ),
        (
            "کار با پنل وکیل",
            "پروانهٔ وکالت لازم است.",
            "«ثبت‌نام وکیل» را باز کنید و مشخصاتتان را بفرستید. دو نفر از تیم رسانا پروانه را بررسی می‌کنند.",
            "درخواست‌ها و پرونده‌های اشتراکی در پنل شما می‌آید. قبل از دیدن هر پرونده باید اعلام کنید که تعارض منافع ندارید.",
        ),
    ),
    (
        "approve-reference",
        (
            "Approve tables, texts and lawyers",
            "Staff only. Two different people must approve each item.",
            "Open the staff desk, compare the item with its official source, then approve, withdraw or reject it.",
            "Nothing is used or listed before the second approval. Editing a text makes it a draft again.",
        ),
        (
            "تأیید جدول، متن و وکیل",
            "فقط برای تیم رسانا. هر مورد را باید دو نفر متفاوت تأیید کنند.",
            "در پنل تیم رسانا هر مورد را با منبع رسمی مقایسه کنید و آن را تأیید کنید، کنار بگذارید یا رد کنید.",
            "تا نفر دوم تأیید نکند، چیزی استفاده یا نمایش داده نمی‌شود. اگر متن را ویرایش کنید، دوباره پیش‌نویس می‌شود.",
        ),
    ),
    (
        "your-data",
        (
            "Download or delete your data",
            "Sign in with the account whose data you want.",
            "Open Account, download the JSON file, or choose “Delete my data” and confirm.",
            "Deletion cannot be undone. Only this month’s usage count stays.",
        ),
        (
            "دانلود یا حذف اطلاعات",
            "با همان حسابی وارد شوید که اطلاعاتش را می‌خواهید.",
            "در «حساب» فایل JSON را دانلود کنید یا «حذف اطلاعات من» را بزنید و تأیید کنید.",
            "بعد از حذف چیزی برنمی‌گردد. فقط تعداد استفادهٔ این ماه می‌ماند.",
        ),
    ),
]

# Core Career Copilot playbooks that include Separ.
WORKFLOWS = [
    {
        "id": "separ_cases",
        "agent": "resana.talent_copilot",
        "model": False,
        "guidance": True,
        "title": {"en": "Review my offer and contract cases", "fa": "مرور پیشنهادهای همکاری و قراردادهای من"},
        "inputs": [],
        "steps": ["separ.list_my_cases"],
    },
    {
        "id": "offer_review",
        "agent": "resana.talent_copilot",
        "model": False,
        "guidance": True,
        "title": {"en": "Compare an offer with the market", "fa": "مقایسهٔ پیشنهاد همکاری با بازار"},
        "inputs": ["job"],
        "steps": ["separ.list_my_cases", "shafaf.get_salary_benchmark"],
    },
    {
        "id": "separ_rights",
        "agent": "resana.talent_copilot",
        "model": True,
        "guidance": False,
        "title": {"en": "Ask about pay or workplace rights", "fa": "پرسش دربارهٔ دستمزد یا حقوق کار"},
        "inputs": ["question"],
        "steps": ["separ.ask_labor_law"],
    },
]


def main() -> None:
    manifest = yaml.safe_load((ROOT / "deploy/resana/product.yaml").read_text())
    doc = create_app().openapi()
    (ROOT / "apps/api/openapi.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    doc.pop("servers", None)
    meta = {key: manifest[key] for key in ("id", "name", "summary", "scopes", "events", "tools")}
    meta["workflows"] = WORKFLOWS
    meta["handbook"] = [{"id": key, "en": en, "fa": fa} for key, en, fa in GUIDES]
    catalog = json.dumps({"meta": meta, "doc": doc}, ensure_ascii=False, separators=(",", ":"))
    (WEB / "public/reference/catalog.js").write_text(f"window.ResanaReference({catalog});\n")
    chapters = [{"id": key, "en": en[0], "fa": fa[0]} for key, en, fa in GUIDES]
    (WEB / "src/components/feature-chapters.ts").write_text(
        "// Generated by scripts/build_reference.py. Edit the guides there.\n"
        f"export const chapters = {json.dumps(chapters, ensure_ascii=False, indent=2)} as const;\n"
    )


if __name__ == "__main__":
    main()
