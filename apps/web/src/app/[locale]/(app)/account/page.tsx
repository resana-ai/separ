import { Button } from "@resana/ui/button";
import { PageHeader } from "@resana/ui/page-header";
import { Building2, Download, Save, Trash2 } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { ActionButton, ActionForm, SubmitButton } from "@/components/action-form";
import { SelectField } from "@/components/form-field";
import { Section } from "@/components/parts";
import { chooseWorkspace, deleteMyData } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";
import { getMe } from "@/lib/session";

export const generateMetadata = titled("account");

export default async function AccountPage({ params }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("account");
  const common = await getTranslations("common");
  const me = await getMe();
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("title")} description={t("description")} />
      <div className="grid gap-5">
        <Section icon={<Building2 />} title={t("workspace")} description={me?.orgs.length ? t("workspaceBody") : t("none")}>
          {me?.orgs.length ? (
            <ActionForm action={chooseWorkspace} success={common("saved")} className="flex flex-wrap items-end gap-3">
              <SelectField
                name="org_id"
                label={t("workspace")}
                defaultValue={me.org_id ?? undefined}
                options={me.orgs.map((org) => ({ value: org.id, label: org.name }))}
                className="min-w-56 flex-1"
              />
              <SubmitButton variant="outline"><Save aria-hidden /> {common("save")}</SubmitButton>
            </ActionForm>
          ) : null}
        </Section>
        <Section icon={<Download />} title={t("export")} description={t("exportBody")}>
          <Button asChild variant="outline" className="justify-self-start">
            {/* a download from the route handler, not a page */}
            <a href="/api/export" download>
              <Download aria-hidden /> {t("export")}
            </a>
          </Button>
        </Section>
        <Section icon={<Trash2 />} title={t("delete")} description={t("deleteBody")}>
          <ActionButton
            action={deleteMyData}
            variant="danger"
            className="justify-self-start"
            success={t("deleteDone")}
            confirm={{ title: t("delete"), description: t("deleteBody"), label: t("delete"), tone: "danger" }}
          >
            <Trash2 aria-hidden /> {t("delete")}
          </ActionButton>
        </Section>
      </div>
    </div>
  );
}
