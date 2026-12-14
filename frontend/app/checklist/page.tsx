"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { useSettings } from "@/components/Providers";
import { checklistPdfUrl, getChecklist, type ChecklistItem } from "@/lib/api";
import { readSession, writeSession } from "@/lib/storage";

type SchemeLink = { id: string; name: string; benefit: string; apply_url: string; last_verified: string };

export default function ChecklistPage() {
  const { t, lang } = useSettings();
  const [sid, setSid] = useState<string | null>(null);
  const [items, setItems] = useState<ChecklistItem[]>([]);
  const [schemes, setSchemes] = useState<SchemeLink[]>([]);
  const [done, setDone] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const s = readSession<string | null>("sahay.sid", null);
    setSid(s);
    setDone(readSession<Record<string, boolean>>("sahay.checked", {}));
    if (!s) {
      setLoading(false);
      return;
    }
    setLoading(true);
    getChecklist(s, lang)
      .then((r) => {
        setItems(r.checklist);
        setSchemes(r.schemes);
        setError(null);
      })
      .catch(() => setError(t("chat.error")))
      .finally(() => setLoading(false));
  }, [lang, t]);

  function toggle(id: string) {
    const next = { ...done, [id]: !done[id] };
    setDone(next);
    writeSession("sahay.checked", next);
  }

  const doneCount = items.filter((i) => done[i.id]).length;
  const shareText = useMemo(() => {
    const lines = [`*${t("checklist.shareHeader")}*`, ...items.map((i) => `${done[i.id] ? "✅" : "⬜"} ${i.name}`)];
    if (schemes.length) lines.push("", ...schemes.map((s) => `• ${s.name}: ${s.apply_url}`));
    lines.push("", t("footer.disclaimer"));
    return lines.join("\n");
  }, [items, schemes, done, t]);

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">{t("checklist.title")}</h1>
      {loading && <p role="status">…</p>}
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
      {!loading && !items.length && !error && (
        <div className="rounded-2xl border border-line bg-card p-4">
          <p>{t("checklist.empty")}</p>
          <Link href="/chat" className="mt-3 inline-flex min-h-11 items-center rounded-lg bg-brand px-4 font-semibold text-white no-underline">
            {t("checklist.goChat")}
          </Link>
        </div>
      )}
      {items.length > 0 && (
        <>
          <p>{t("checklist.intro")}</p>
          <p className="font-semibold" role="status">{t("checklist.progress", { done: doneCount, total: items.length })}</p>
          <ul className="grid gap-2">
            {items.map((i) => (
              <li key={i.id}>
                <label className={`flex cursor-pointer gap-3 rounded-xl border p-3 ${done[i.id] ? "border-ok bg-ok-soft" : "border-line bg-card"}`}>
                  <input type="checkbox" checked={!!done[i.id]} onChange={() => toggle(i.id)} className="mt-1 h-6 w-6 shrink-0 accent-[var(--color-ok)]" />
                  <span>
                    <span className="block font-semibold">{i.name}</span>
                    {i.tip && <span className="block text-sm">{i.tip}</span>}
                    <span className="block text-xs text-muted">
                      {t("checklist.neededFor")}: {i.schemes.join(", ")}
                    </span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2">
            {sid && (
              <a href={checklistPdfUrl(sid, lang)} className="inline-flex min-h-12 items-center rounded-xl bg-brand px-5 font-semibold text-white no-underline" download>
                ⬇️ {t("checklist.download")}
              </a>
            )}
            <a
              href={`https://wa.me/?text=${encodeURIComponent(shareText)}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-12 items-center rounded-xl bg-[#1f7a43] px-5 font-semibold text-white no-underline"
            >
              💬 {t("checklist.share")}
            </a>
          </div>
        </>
      )}
      <Disclaimer />
    </div>
  );
}
