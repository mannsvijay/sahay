"use client";

import Link from "next/link";
import { Disclaimer } from "@/components/Disclaimer";
import { useSettings } from "@/components/Providers";

export default function Landing() {
  const { t } = useSettings();
  const examples = [t("landing.example1"), t("landing.example2"), t("landing.example3")];
  return (
    <div className="flex flex-col gap-6 pt-4">
      <section className="rounded-3xl bg-brand p-6 text-white shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-white/80">{t("app.name")} · सहाय</p>
        <h1 className="mt-1 text-2xl font-bold leading-snug sm:text-3xl">{t("landing.headline")}</h1>
        <p className="mt-2 text-lg font-semibold text-[#ffd9a0]">
          {t("app.tagline")} <span className="font-normal text-white/80">({t("app.taglineSub")})</span>
        </p>
        <p className="mt-3 text-white/90">{t("landing.body")}</p>
        <Link href="/chat" className="mt-5 inline-flex min-h-12 items-center rounded-xl bg-white px-6 text-lg font-bold text-brand-dark no-underline hover:bg-brand-soft">
          {t("landing.start")} →
        </Link>
      </section>

      <section aria-labelledby="ex-title">
        <h2 id="ex-title" className="mb-2 font-bold">{t("landing.examples")}</h2>
        <ul className="grid gap-2">
          {examples.map((ex) => (
            <li key={ex}>
              <Link href={`/chat?q=${encodeURIComponent(ex)}`} className="block rounded-xl border border-line bg-card p-3 text-ink no-underline hover:border-brand">
                💬 {ex}
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="grid gap-2 sm:grid-cols-3">
        {[t("landing.how1"), t("landing.how2"), t("landing.how3")].map((s, i) => (
          <div key={s} className="rounded-xl border border-line bg-card p-3">
            <span className="grid h-8 w-8 place-items-center rounded-full bg-saffron-soft font-bold text-saffron">{i + 1}</span>
            <p className="mt-1 font-semibold">{s}</p>
          </div>
        ))}
      </section>

      <p className="text-sm">🔒 {t("landing.privacy")}</p>
      <Disclaimer />
    </div>
  );
}
