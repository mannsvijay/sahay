"use client";

import type { SchemeCardData } from "@/lib/api";
import { useSettings } from "./Providers";

export function SchemeCard({ scheme, onOpen }: { scheme: SchemeCardData; onOpen: () => void }) {
  const { t, simple } = useSettings();
  return (
    <article className="rounded-2xl border border-line bg-card p-4 shadow-sm">
      <div className="flex items-start gap-2">
        <h3 className="flex-1 font-bold leading-snug">{scheme.name}</h3>
        <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ${scheme.level === "central" ? "bg-brand-soft text-brand-dark" : "bg-saffron-soft text-saffron"}`}>
          {scheme.level === "central" ? "भारत / India" : scheme.state}
        </span>
      </div>
      <p className="mt-1 font-semibold text-ok">{scheme.benefit}</p>
      {!simple && scheme.why && <p className="mt-1 text-sm text-muted">{scheme.why}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" onClick={onOpen} className="min-h-11 rounded-lg border border-brand px-4 text-sm font-semibold text-brand-dark hover:bg-brand-soft">
          {t("card.details")}
        </button>
        <a
          href={scheme.apply_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-11 items-center rounded-lg bg-brand px-4 text-sm font-semibold text-white no-underline hover:bg-brand-dark"
        >
          {t("card.apply")} ↗
        </a>
      </div>
      <p className="mt-2 text-xs text-muted">
        {t("card.lastVerified")}: {scheme.last_verified}
      </p>
    </article>
  );
}
