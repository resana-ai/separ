import { Alert } from "@resana/ui/alert";
import { Button } from "@resana/ui/button";
import { Inbox, Save } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { call } from "@/lib/api/raw";
import { handoverRef, type Sender } from "@/lib/handover";
import { addOffer } from "@/lib/mutations";
import type { HandedOffer } from "@/lib/types";
import { ActionForm, SubmitButton } from "./action-form";
import { AppLink } from "./app-link";
import { DateField, TextField } from "./form-field";
import { Section } from "./parts";
import { TermsFields } from "./terms-fields";
import { Signed } from "@/components/signs";

/** An offer the person sent from Jooya or Jaryan. It is read here and stored only when they save the form. */
export async function Handover({ product, id }: { product: Sender; id: string }) {
  const t = await getTranslations("handover");
  const sender = t(`products.${product}`);
  const { data, response } = await call<HandedOffer>("POST", "/v1/offers/handover", { body: await handoverRef(product, id) });
  if (!data) {
    return (
      <Alert
        tone="warning"
        action={
          <Button asChild size="sm" variant="outline">
            <AppLink href="/cases?new=offer">
              <Signed>{t("byHand")}</Signed>
            </AppLink>
          </Button>
        }
      >
        {t(response.status === 404 ? "gone" : "unavailable", { product: sender })}
      </Alert>
    );
  }
  return (
    <Section icon={<Inbox />} title={t("title", { product: sender })} description={t("body")}>
      <ActionForm action={addOffer} className="grid items-start gap-4 sm:grid-cols-2">
        <input type="hidden" name="product" value={product} />
        <input type="hidden" name="handover" value={id} />
        <TextField name="title" label={t("name")} defaultValue={data.company ? `${data.title} · ${data.company}`.slice(0, 255) : data.title} required maxLength={255} />
        <DateField name="answer_by" label={t("answerBy")} hint={t("answerByHint")} defaultValue={data.answer_by} />
        <TermsFields terms={data} />
        <div className="flex flex-wrap gap-2 sm:col-span-2">
          <SubmitButton><Save aria-hidden /> {t("save")}</SubmitButton>
          <Button asChild variant="ghost">
            <AppLink href="/offers">
              <Signed>{t("drop")}</Signed>
            </AppLink>
          </Button>
        </div>
      </ActionForm>
    </Section>
  );
}
