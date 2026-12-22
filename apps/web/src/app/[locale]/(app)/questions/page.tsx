import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Card } from "@resana/ui/card";
import { EmptyState } from "@resana/ui/empty-state";
import { PageHeader } from "@resana/ui/page-header";
import { CircleX, LoaderCircle, MessageCircleQuestion, RefreshCw, Scale, Send, Trash2 } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { ReviewLink } from "@/components/copilot-review";
import { copilotContext } from "@/lib/copilot";
import { AreaField } from "@/components/form-field";
import { Refresh } from "@/components/live";
import { Pager, param } from "@/components/pager";
import { Section } from "@/components/parts";
import { PrivateHistory } from "@/components/private-history";
import { ProductFigure } from "@/components/product-figure";
import { UsageLine } from "@/components/usage";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { BRAND_ID } from "@/lib/constants";
import { formatter } from "@/lib/format";
import { askAgain, askQuestion, deleteQuestion } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import type { List, Question, Usage } from "@/lib/types";

export const generateMetadata = titled("questions");

export default async function QuestionsPage({ params, searchParams }: PageProps) {
  await pageLocale(params);
  const sp = await searchParams;
  const t = await getTranslations("questions");
  const f = formatter(await getLocale());
  const [questions, usage, me] = await Promise.all([
    call<List<Question>>("GET", "/v1/questions", { query: { cursor: param(sp, "cursor") } }).then(unwrap),
    call<Usage>("GET", "/v1/usage").then(unwrap),
    getMe(),
  ]);
  const { used, limit } = usage.questions_per_month;
  return (
    <>
      <div className="workspace-intro">
        <PageHeader title={t("title")} description={t("description")} />
        <ProductFigure panel scene="questions" />
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <Section icon={<MessageCircleQuestion />} title={t("ask")} description={t("askBody")}>
          {limit === null || used < limit ? (
            <ActionForm action={askQuestion} reset className="grid gap-4">
              <AreaField name="text" label={t("text")} hint={t("textHint")} required minLength={3} maxLength={1000} rows={5} />
              <SubmitButton className="justify-self-start"><Send aria-hidden /> {t("submit")}</SubmitButton>
            </ActionForm>
          ) : null}
          <UsageLine used={used} limit={limit} kind="questions" />
          {limit === null || used < limit ? (
            <ReviewLink locale={f.locale} context={copilotContext(me?.org_id, me?.orgs)} topic="separ_rights" />
          ) : null}
        </Section>
        <PrivateHistory
          key={me?.id}
          label={f.locale === "fa" ? "جست‌وجو در همهٔ سؤال‌ها" : "Search all questions"}
          hint={f.locale === "fa" ? "متن سؤال، پاسخ یا منبع" : "Question, answer or citation"}
          searchAction={searchQuestions}
        >
          {questions.items.length ? (
            <QuestionRows items={questions.items} />
          ) : (
            <Card>
              <EmptyState art="inbox" product={BRAND_ID} locale={f.locale} title={t("empty")} description={t("emptyBody")} />
            </Card>
          )}
          <Pager path="/questions" params={{ cursor: param(sp, "cursor") }} next={questions.next_cursor} />
        </PrivateHistory>
      </div>
    </>
  );
}

async function searchQuestions(words: string, cursor: string | null) {
  "use server";
  if (typeof words !== "string" || words.length > 200 || (cursor !== null && typeof cursor !== "string")) return null;
  const { data } = await call<List<Question>>("POST", "/v1/questions/search", {
    personal: true,
    body: { q: words, cursor },
  });
  if (!data) return null;
  return {
    count: data.items.length,
    next: data.next_cursor,
    content: data.items.length ? <QuestionRows items={data.items} /> : null,
  };
}

async function QuestionRows({ items }: { items: Question[] }) {
  const t = await getTranslations("questions");
  const f = formatter(await getLocale());
  const waits = (question: Question) => question.status === "queued" || question.status === "running";
  return (
    <div className="grid min-w-0 gap-4">
      {items.some(waits) ? <Refresh /> : null}
      {items.map((question) => (
        <Section
          key={question.id}
          title={<span dir="auto">{question.text}</span>}
          description={f.dateTime(question.created_at)}
          actions={
            waits(question) ? (
              <ActionButton action={deleteQuestion} fields={{ id: question.id }} variant="ghost" size="sm">
                <CircleX aria-hidden /> {t("stop")}
              </ActionButton>
            ) : (
              <ActionButton
                action={deleteQuestion}
                fields={{ id: question.id }}
                variant="ghost"
                size="sm"
                confirm={{ title: t("deleteTitle"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
              >
                <Trash2 aria-hidden /> {t("delete")}
              </ActionButton>
            )
          }
        >
          {question.status === "answered" ? (
            <>
              <ul className="grid gap-4" data-answer>
                {question.claims.map((claim, index) => (
                  <li key={index} className="grid gap-1">
                    <p dir="auto">{claim.text}</p>
                    <p dir="auto" className="text-sm text-muted">
                      {f.list(claim.citations)}
                    </p>
                  </li>
                ))}
              </ul>
              <p className="text-sm text-muted">{t("written")}</p>
            </>
          ) : waits(question) ? (
            <p role="status" className="flex items-center gap-2 text-sm text-muted">
              <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" /> {t("working")}
            </p>
          ) : (
            <>
              <Alert tone={question.status === "failed" ? "warning" : "info"}>{t(question.status === "failed" ? "failed" : "noAnswer")}</Alert>
              <div className="flex flex-wrap gap-2">
                {question.status === "failed" ? (
                  <ActionButton action={askAgain} fields={{ id: question.id }} variant="outline" size="sm">
                    <RefreshCw aria-hidden /> {t("again")}
                  </ActionButton>
                ) : null}
                <Button asChild variant="outline" size="sm">
                  <AppLink href="/lawyers">
                    <Scale aria-hidden /> {t("lawyer")}
                  </AppLink>
                </Button>
              </div>
            </>
          )}
        </Section>
      ))}
    </div>
  );
}
