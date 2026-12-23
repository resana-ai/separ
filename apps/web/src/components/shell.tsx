"use client";

import { FeatureMenu } from "@/components/feature-menu";
import type { copilotContext } from "@/lib/copilot";
import { AssistantLauncher, launcherHref, useAssistantLauncher } from "./assistant-launcher";
import { AppShell, type NavSection } from "@resana/ui/app-shell";
import { Avatar } from "@resana/ui/avatar";
import { Button } from "@resana/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@resana/ui/dropdown-menu";
import { LocaleSwitcher } from "@resana/ui/locale-switcher";
import { ThemeToggle } from "@resana/ui/theme";
import {
  BellRing,
  Briefcase,
  Calculator,
  CalendarClock,
  Columns3,
  FileSearch,
  LogOut,
  MailPlus,
  MessageCircleQuestion,
  Scale,
  Stamp,
  Table2,
  UserRound,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { ComponentProps, ReactNode } from "react";
import {
  CommandField,
  CommandPalette,
  copilotLabel,
} from "@/components/command-palette";
import { Link, usePathname, useRouter } from "@/i18n/navigation";

function ShellLink({ href, ...props }: Omit<ComponentProps<typeof Link>, "href"> & { href: string }) {
  return <Link href={href as ComponentProps<typeof Link>["href"]} {...props} />;
}

export interface ShellAccess {
  /** The person has a lawyer's profile. */
  lawyer: boolean;
  /** Separ staff: legal texts, yearly tables and lawyers. */
  staff: boolean;
}

/** One shell for people, lawyers and staff; sections appear by what the person may do. */
export function Shell({
  brand,
  drawerBrand,
  userName,
  access,
  copilot = null,
  copilotBase = null,
  children,
}: {
  brand: ReactNode;
  drawerBrand?: ReactNode;
  userName: string;
  access: ShellAccess;
  /** Core's copilot when Separ runs with Resana Core; the command menu then also asks Resana Copilot. */
  copilot?: ReturnType<typeof copilotContext>;
  copilotBase?: string | null;
  children: ReactNode;
}) {
  const t = useTranslations("shell");
  const locale = useLocale();
  const pathname = usePathname();
  const assistant = useAssistantLauncher(copilot?.org);
  const entry = copilot ?? (copilotBase ? { url: copilotBase, signedIn: true } : null);
  const router = useRouter();
  const nav: NavSection[] = [
    {
      title: t("mine"),
      items: [
        { href: "/cases", label: t("cases"), icon: <FileSearch /> },
        { href: "/offers", label: t("offers"), icon: <Columns3 /> },
        { href: "/letters", label: t("letters"), icon: <MailPlus /> },
        { href: "/reminders", label: t("reminders"), icon: <BellRing /> },
        { href: "/questions", label: t("questions"), icon: <MessageCircleQuestion /> },
        { href: "/consultations", label: t("consultations"), icon: <CalendarClock /> },
      ],
    },
    {
      title: t("tools"),
      items: [
        { href: "/calculators", label: t("calculators"), icon: <Calculator /> },
        { href: "/rule-sets", label: t("figures"), icon: <Table2 /> },
        { href: "/lawyers", label: t("lawyers"), icon: <Scale /> },
      ],
    },
    {
      title: t("more"),
      items: [
        { href: "/desk", label: access.lawyer ? t("desk") : t("join"), icon: <Briefcase /> },
        { href: "/account", label: t("account"), icon: <UserRound /> },
      ],
    },
  ];
  if (access.staff) {
    nav.push({ title: t("staff"), items: [{ href: "/console", label: t("console"), icon: <Stamp /> }] });
  }
  const pages = nav.flatMap((section) => section.items.map((item) => ({ href: item.href, label: item.label })));
  return (
    <>
      <AppShell
        brand={brand}
        drawerBrand={drawerBrand}
        nav={nav}
        pathname={pathname}
        linkComponent={ShellLink}
        navLabel={t("navigation")}
        topbarStart={<CommandField locale={locale} copilot={Boolean(copilot)} product="separ" pathname={pathname} />}
        copilot={
          entry
            ? {
                href: launcherHref(entry, locale, pathname),
                label: copilotLabel(locale),
                onOpen: assistant.open,
              }
            : undefined
        }
        topbarEnd={
          <>
            <CommandField locale={locale} copilot={Boolean(copilot)} compact />
            <FeatureMenu />
            <LocaleSwitcher
              options={[
                { locale: "fa", href: pathname === "/" ? "/" : pathname },
                { locale: "en", href: `/en${pathname === "/" ? "" : pathname}` },
              ]}
            />
            <ThemeToggle />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon">
                  <span className="sr-only">{t("account")}</span>
                  <span aria-hidden>
                    <Avatar name={userName} size="sm" />
                  </span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent collisionPadding={8} className="max-w-[min(22rem,calc(100vw-1.5rem))]">
                <DropdownMenuLabel dir="auto" className="whitespace-normal wrap-anywhere">{userName}</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <form action="/api/auth/logout" method="post">
                  <DropdownMenuItem asChild>
                    <button type="submit" className="min-h-[44px] w-full">
                      <LogOut /> {t("signOut")}
                    </button>
                  </DropdownMenuItem>
                </form>
              </DropdownMenuContent>
            </DropdownMenu>
          </>
        }
      >
        {children}
      </AppShell>
      {entry ? <AssistantLauncher {...assistant} context={entry} locale={locale} pathname={pathname} /> : null}
      <CommandPalette
        url={copilot?.url ?? null}
        org={copilot?.org ?? null}
        product="separ"
        pathname={pathname}
        locale={locale}
        links={pages}
        onNavigate={(href) => router.push(href as Parameters<typeof router.push>[0])}
      />
    </>
  );
}
