import { Calculator, Columns3, FileSearch, MailPlus, MessageCircleQuestion, Scale } from "lucide-react";

export function features(fa: boolean) {
  return [
    {
      href: "/cases",
      Icon: FileSearch,
      device: "contract" as const,
      label: fa ? "بررسی قرارداد" : "Contract review",
      instructions: fa
        ? "یک پرونده بسازید و قرارداد یا آفر را بارگذاری کنید. سپر بندها را با قواعد حقوق کار مقایسه می‌کند و می‌گوید کدام بند پرخطر است و چه چیزی نوشته نشده. از روی نتیجه می‌توانید پیام مذاکره بنویسید."
        : "Create a case and upload the contract or offer. Separ checks its clauses against labour-law rules, then shows which are risky and what is missing. You can draft a negotiation message from the result.",
    },
    {
      href: "/offers",
      Icon: Columns3,
      device: "compare" as const,
      label: fa ? "مقایسه و مذاکره" : "Compare and negotiate",
      instructions: fa
        ? "شرایط هر آفر را در پروندهٔ آن بنویسید، بعد دو تا چهار آفر را کنار هم بگذارید و بگویید چه چیزی برایتان مهم‌تر است. در بخش «مذاکره» هدف و دلیل‌هایتان را وارد کنید و پیام را بنویسید. پیام را خودتان می‌فرستید."
        : "Enter the terms of each offer in its case, then put two to four side by side and say what matters more to you. Under Negotiate, enter your target and reasons and write the message. You send it yourself.",
    },
    {
      href: "/letters",
      Icon: MailPlus,
      device: "mail" as const,
      label: fa ? "نامه‌ها" : "Letters",
      instructions: fa
        ? "استعفا، درخواست گواهی یا اعتراض را انتخاب و فرم را پر کنید. متن پیش‌نویس است؛ آن را ویرایش کنید و PDF بگیرید. نامه فقط وقتی با ایمیل فرستاده می‌شود که خودتان آدرس را ببینید و تأیید کنید."
        : "Choose a resignation, a certificate request or an objection and fill in the fields. The text is a draft: edit it and download the PDF. Separ sends it to nobody.",
    },
    {
      href: "/calculators",
      Icon: Calculator,
      device: "calculator" as const,
      label: fa ? "محاسبهٔ حقوق" : "Pay calculators",
      instructions: fa
        ? "خالص دریافتی، سنوات یا عیدی را انتخاب کنید و مبلغ را به تومان بنویسید. برای محاسبه ورود لازم نیست؛ اگر وارد شوید می‌توانید نتیجه را ذخیره کنید."
        : "Choose net pay, severance or the year-end bonus and enter the amount in toman. No account is needed. Sign in to keep a result.",
    },
    {
      href: "/questions",
      Icon: MessageCircleQuestion,
      device: "journal" as const,
      label: fa ? "سؤال حقوق کار" : "Labour-law questions",
      instructions: fa
        ? "سؤالتان را بدون نام و اطلاعات شخصی بنویسید. جواب فقط از متن‌های قانونی تأییدشده نوشته می‌شود و منبع هر جمله کنار آن است. اگر منبعی نباشد، سپر همین را می‌گوید."
        : "Write your question without names or personal details. The answer uses only approved legal texts and cites the source of each statement. If there is no source, Separ says so.",
    },
    {
      href: "/lawyers",
      Icon: Scale,
      device: "balance" as const,
      label: fa ? "مشاوره با وکیل" : "Talk to a lawyer",
      instructions: fa
        ? "وکیل را انتخاب کنید و زمان بخواهید. بعد از تأیید وکیل می‌توانید پرونده را با او به اشتراک بگذارید و هر زمان خواستید دسترسی را ببندید."
        : "Choose a lawyer and ask for a time. Once they confirm, you can share a case with them and end their access whenever you want.",
    },
  ] as const;
}
