"use client";

import { Button } from "@resana/ui/button";
import { FileDrop } from "@resana/ui/file-drop";
import { toast } from "@resana/ui/toast";
import { Upload } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { useRouter } from "@/i18n/navigation";

const LIMIT = 15 * 1024 * 1024;
const TYPES = ".pdf,.docx,.txt,image/png,image/jpeg,image/webp";

/** A contract for one case. Nothing is sent until the person presses the button; sending it starts the review. */
export function ContractUpload({ caseId }: { caseId: string }) {
  const t = useTranslations("upload");
  const errors = useTranslations("errors");
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [pending, start] = useTransition();
  const send = () =>
    start(async () => {
      const body = new FormData();
      body.set("file", file!);
      const response = await fetch(`/api/uploads?case=${caseId}`, { method: "POST", body }).catch(() => null);
      if (response?.ok) {
        setFile(null);
        toast({ title: t("done"), tone: "success" });
        router.refresh();
        return;
      }
      const problem = (await response?.json().catch(() => null)) as { code?: string } | null;
      const code = `codes.${problem?.code}`;
      toast({ title: errors.has(code) ? errors(code) : t(response?.status === 413 ? "tooLarge" : "failed"), tone: "danger" });
    });
  return (
    <div className="grid gap-3">
      <FileDrop
        accept={TYPES}
        maxBytes={LIMIT}
        value={file}
        onChange={setFile}
        onReject={(reason) => toast({ title: t(reason === "size" ? "tooLarge" : "wrongType"), tone: "danger" })}
        label={t("label")}
        hint={t("types")}
        disabled={pending}
      />
      {file ? (
        <Button loading={pending} onClick={send} className="justify-self-start">
          <Upload aria-hidden /> {t("send")}
        </Button>
      ) : null}
    </div>
  );
}
