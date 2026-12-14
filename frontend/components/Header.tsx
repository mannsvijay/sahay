"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSettings } from "./Providers";

const LINKS = [
  { href: "/chat", key: "nav.chat" },
  { href: "/checklist", key: "nav.checklist" },
  { href: "/about", key: "nav.about" },
] as const;

export function Header() {
  const { t, lang, setLang } = useSettings();
  const path = usePathname();
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-paper/95 backdrop-blur">
      <a href="#main" className="sr-only-focusable absolute left-2 top-2 rounded bg-brand px-3 py-2 text-white">
        {t("a11y.skip")}
      </a>
      <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-2.5">
        <Link href="/" className="flex items-center gap-2 no-underline" aria-label={t("nav.home")}>
          <span aria-hidden className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-lg font-bold text-white">स</span>
          <span className="text-lg font-bold text-ink">{t("app.name")}</span>
        </Link>
        <nav className="ml-auto flex items-center gap-1 text-sm" aria-label="Main">
          {LINKS.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              aria-current={path === l.href ? "page" : undefined}
              className={`hidden rounded-lg px-2.5 py-2 no-underline sm:inline-block ${path === l.href ? "bg-brand-soft font-semibold text-brand-dark" : "text-muted hover:text-ink"}`}
            >
              {t(l.key)}
            </Link>
          ))}
          <button
            type="button"
            onClick={() => setLang(lang === "hi" ? "en" : "hi")}
            aria-label={t("lang.toggleLabel")}
            className="min-h-11 rounded-lg border border-line bg-card px-3 font-semibold text-brand-dark hover:border-brand"
          >
            {t("lang.toggle")}
          </button>
        </nav>
      </div>
      <nav className="mx-auto flex max-w-3xl gap-1 px-3 pb-2 text-sm sm:hidden" aria-label="Main mobile">
        {LINKS.map((l) => (
          <Link
            key={l.href}
            href={l.href}
            aria-current={path === l.href ? "page" : undefined}
            className={`flex-1 rounded-lg px-2 py-2 text-center no-underline ${path === l.href ? "bg-brand-soft font-semibold text-brand-dark" : "text-muted"}`}
          >
            {t(l.key)}
          </Link>
        ))}
      </nav>
    </header>
  );
}
