import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { CopyButton } from "@resana/ui/copy-button";
import { PageHeader } from "@resana/ui/page-header";
import { BookOpenText, Download, PenLine, Save, Trash2 } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { AppLink } from "@/components/app-link";
import { AreaField } from "@/components/form-field";
import { Section } from "@/components/parts";
import { RefineHere } from "@/components/refine-here";
import { SendLetter } from "@/components/send-letter";
import { call } from "@/lib/api/raw";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { deleteLetter, saveLetter } from "@/lib/mutations";
import { pageLocale, recordId, type RecordProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";
import type { Letter } from "@/lib/types";

export const generateMetadata = titled("letters");

/** One letter: the text the person edits, and the file they send themselves. */
export default async function LetterPage({ params }: RecordProps) {
  await pageLocale(params);
  const id = await recordId(params);
  const t = await getTranslations("letters");
  const f = formatter(await getLocale());
  const letter = unwrap(await call<Letter>("GET", `/v1/letters/${id}`));
  return (
    <>
      <PageHeader
        breadcrumbs={[{ label: t("title"), href: "/letters" }, { label: t(`kinds.${letter.kind}`) }]}
        renderLink={(crumb, children) => <AppLink href={crumb.href}>{children}</AppLink>}
        title={t(`kinds.${letter.kind}`)}
        description={
          <>
            <bdi>{letter.fields.employer}</bdi> · {f.date(letter.created_at)}
          </>
        }
        actions={
          <>
            <Button asChild variant="outline">
              <a href={`/api/open/letters/${id}/report`}>
                <Download aria-hidden /> {t("pdf")}
              </a>
            </Button>
            <Button asChild variant="outline">
              <a href={`/api/open/letters/${id}/docx`}>
                <Download aria-hidden /> {t("word")}
              </a>
            </Button>
            <ActionButton action={deleteLetter} fields={{ id }} variant="ghost" confirm={{ title: t("delete"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}>
              <Trash2 aria-hidden /> {t("delete")}
            </ActionButton>
          </>
        }
      />
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Section icon={<PenLine />} title={t("draft")} description={t("draftBody")}>
          <ActionForm key={letter.text} action={saveLetter} success={t("saved")} className="grid gap-4">
            <input type="hidden" name="id" value={id} />
            <AreaField name="text" label={t("text")} defaultValue={letter.text} rows={18} required maxLength={8000} lang="fa" dir="rtl" data-letter={letter.kind} />
            <RefineHere target="text" surface={`letters.${letter.kind}`} field={`Formal letter to an employer: ${letter.kind}`} />
            <div className="flex flex-wrap gap-2">
              <SubmitButton><Save aria-hidden /> {t("save")}</SubmitButton>
              <CopyButton text={letter.text} />
            </div>
          </ActionForm>
        </Section>
        <div className="grid gap-5">
          <SendLetter letter={letter} email={(await getMe())?.email} />
          {letter.basis ? (
            <Section icon={<BookOpenText />} title={t("basis")}>
              <div lang="fa" dir="rtl" className="grid gap-1 text-sm">
                <h3 className="font-medium">{letter.basis.citation}</h3>
                <p>{letter.basis.note}</p>
              </div>
              {letter.signed_off ? null : <Alert tone="warning">{t("unsignedShort")}</Alert>}
            </Section>
          ) : null}
        </div>
      </div>
    </>
  );
}
