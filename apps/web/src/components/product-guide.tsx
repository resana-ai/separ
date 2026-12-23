import { ArrowLeft, FileSearch, MessagesSquare, Plus, Upload } from "lucide-react";
import { Link } from "@/i18n/navigation";

export function ProductGuide({ fa }: { fa: boolean }) {
  const steps = [
    {
      Icon: Upload,
      title: fa ? "قرارداد را بارگذاری کنید" : "Upload the contract",
      description: fa
        ? "PDF، Word، متن یا عکس تا ۱۵ مگابایت. کارفرما آن را نمی‌بیند."
        : "A PDF, Word file, text or photo up to 15 MB. What you upload is not shown to your employer.",
    },
    {
      Icon: FileSearch,
      title: fa ? "نتیجه را بخوانید" : "Read the result",
      description: fa
        ? "هر مورد بند قرارداد، توضیح و مادهٔ قانونی را نشان می‌دهد. بندهایی هم که در قرارداد نیست فهرست می‌شود."
        : "Each finding shows the clause, an explanation and the article of law. Missing clauses are listed too.",
    },
    {
      Icon: MessagesSquare,
      title: fa ? "مذاکره کنید یا وکیل بگیرید" : "Negotiate or ask a lawyer",
      description: fa
        ? "دربارهٔ موردهای باز یک پیام بنویسید و خودتان بفرستید، یا پرونده را با وکیل به اشتراک بگذارید."
        : "Draft a message from the open findings and send it yourself, or share the case with a lawyer.",
    },
  ];
  return (
    <section className="product-guide" aria-labelledby="guide-title">
      <div>
        <h2 id="guide-title">{fa ? "بررسی قرارداد" : "Contract review"}</h2>
        <p>
          {fa
            ? "برای بررسی قرارداد با حساب رسانا وارد شوید. محاسبهٔ حقوق و فهرست وکلا به ورود نیاز ندارد."
            : "Sign in with Resana to review a contract. The calculators and the list of lawyers need no account."}
        </p>
        <Link href="/cases">
          {fa ? "ساختن پرونده" : "Create a case"}
          <ArrowLeft aria-hidden className="size-5 ltr:rotate-180" />
        </Link>
      </div>
      <div>
        {steps.map(({ Icon, title, description }, index) => (
          <details key={title} open={index === 0}>
            <summary>
              <Icon aria-hidden />
              {title}
              <Plus aria-hidden />
            </summary>
            <p>{description}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
