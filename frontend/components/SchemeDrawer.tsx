"use client";

import { useEffect, useRef } from "react";
import type { SchemeCardData } from "@/lib/api";
import { useSettings } from "./Providers";

export function SchemeDrawer({ scheme, onClose }: { scheme: SchemeCardData; onClose: () => void }) {
  const { t } = useSettings();
  const closeRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && panelRef.current) {
        const items = panelRef.current.querySelectorAll<HTMLElement>("a[href], button");
        if (!items.length) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      prev?.focus();
    };
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 sm:items-center" onClick={onClose}>
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-title"
        className="max-h-[88dvh] w-full max-w-xl overflow-y-auto rounded-t-2xl bg-card p-5 shadow-xl sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-start gap-3">
          <div className="flex-1">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">{scheme.level === "central" ? t("card.central") : t("card.state")}</p>
            <h2 id="drawer-title" className="text-xl font-bold leading-snug">{scheme.name}</h2>
          </div>
          <button ref={closeRef} type="button" onClick={onClose} className="min-h-11 min-w-11 rounded-lg border border-line px-3 text-sm" aria-label={t("card.close")}>
            ✕
          </button>
        </div>
        <section className="mb-4 rounded-xl bg-ok-soft p-3">
          <h3 className="text-sm font-semibold text-ok">{t("card.benefit")}</h3>
          <p className="font-semibold">{scheme.benefit}</p>
        </section>
        {scheme.why && (
          <section className="mb-4">
            <h3 className="text-sm font-semibold text-muted">{t("card.why")}</h3>
            <p>{scheme.why}</p>
          </section>
        )}
        <section className="mb-4">
          <h3 className="text-sm font-semibold text-muted">{t("card.documents")}</h3>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {scheme.documents.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </section>
        <section className="mb-5">
          <h3 className="text-sm font-semibold text-muted">{t("card.steps")}</h3>
          <ol className="mt-1 list-decimal space-y-1 pl-5">
            {scheme.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </section>
        <a
          href={scheme.apply_url}
          target="_blank"
          rel="noopener noreferrer"
          className="flex min-h-12 items-center justify-center rounded-xl bg-brand px-4 font-semibold text-white no-underline hover:bg-brand-dark"
        >
          {t("card.apply")} ↗
        </a>
        <p className="mt-3 text-xs text-muted">
          {t("card.lastVerified")}: {scheme.last_verified} ·{" "}
          <a href={scheme.source_url} target="_blank" rel="noopener noreferrer" className="underline">
            source
          </a>
        </p>
      </div>
    </div>
  );
}
