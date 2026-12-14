"use client";

import Link from "next/link";
import { useState } from "react";
import type { ChatResponse, SchemeCardData } from "@/lib/api";
import { useSettings } from "./Providers";
import { SchemeCard } from "./SchemeCard";
import { SchemeDrawer } from "./SchemeDrawer";

export function ResultBlock({ data }: { data: ChatResponse }) {
  const { t, simple } = useSettings();
  const [open, setOpen] = useState<SchemeCardData | null>(null);
  const eligible = data.results.eligible ?? [];
  const almost = data.results.almost ?? [];
  const unknown = data.results.unknown ?? [];
  if (!eligible.length && !almost.length && !unknown.length && !data.notes.length) return null;

  return (
    <div className="mt-3 space-y-4">
      {data.notes.length > 0 && (
        <div role="note" className="rounded-xl border border-saffron/40 bg-saffron-soft p-3 text-sm">
          <strong>{t("chat.notes")}:</strong> {data.notes.join(" ")}
        </div>
      )}
      {eligible.length > 0 && (
        <section aria-label={t("chat.eligibleTitle")}>
          <h3 className="mb-2 text-base font-bold">✅ {t("chat.eligibleTitle")} ({eligible.length})</h3>
          <div className="grid gap-3">
            {eligible.map((s) => (
              <SchemeCard key={s.id} scheme={s} onOpen={() => setOpen(s)} />
            ))}
          </div>
          <Link href="/checklist" className="mt-3 inline-flex min-h-11 items-center rounded-lg bg-saffron px-4 text-sm font-semibold text-white no-underline">
            📋 {t("chat.viewChecklist")}
          </Link>
        </section>
      )}
      {!simple && almost.length > 0 && (
        <section aria-label={t("chat.almostTitle")}>
          <h3 className="mb-2 text-base font-bold">🟡 {t("chat.almostTitle")} ({almost.length})</h3>
          <ul className="space-y-2">
            {almost.map((a) => (
              <li key={a.id} className="rounded-xl border border-line bg-card p-3">
                <p className="font-semibold">{a.name}</p>
                <p className="text-sm">
                  <span className="text-muted">{t("chat.almostHint")} </span>
                  {a.missing_condition}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
      {!simple && unknown.length > 0 && (
        <details className="rounded-xl border border-line bg-card p-3">
          <summary className="cursor-pointer font-semibold">
            ❔ {t("chat.unknownTitle")} ({unknown.length})
          </summary>
          <ul className="mt-2 space-y-1 text-sm">
            {unknown.map((u) => (
              <li key={u.id}>
                <span className="font-medium">{u.name}</span> — <span className="text-muted">{t("chat.unknownNeeds")}</span> {u.needs.join(", ")}
              </li>
            ))}
          </ul>
        </details>
      )}
      {open && <SchemeDrawer scheme={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
