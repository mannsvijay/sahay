"use client";

import { useMemo, useState } from "react";
import { useSettings } from "@/components/Providers";
import { adminSave, adminVerify, getScheme, listSchemes, type SchemeSummary } from "@/lib/api";

const READONLY_KEYS = ["eligibility_text", "document_names"];

export default function AdminPage() {
  const { t } = useSettings();
  const [token, setToken] = useState("");
  const [schemes, setSchemes] = useState<SchemeSummary[]>([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [json, setJson] = useState("");
  const [verifier, setVerifier] = useState("");
  const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const filtered = useMemo(
    () => schemes.filter((s) => `${s.id} ${s.name}`.toLowerCase().includes(query.toLowerCase())),
    [schemes, query],
  );

  async function load() {
    setBusy(true);
    try {
      setSchemes((await listSchemes("en")).schemes);
      setStatus(null);
    } catch (e) {
      setStatus({ ok: false, msg: String(e) });
    } finally {
      setBusy(false);
    }
  }

  async function open(id: string) {
    setSelected(id);
    const s = await getScheme(id);
    for (const k of READONLY_KEYS) delete s[k];
    setJson(JSON.stringify(s, null, 2));
    setStatus(null);
  }

  async function save(isNew: boolean) {
    setBusy(true);
    try {
      const parsed = JSON.parse(json) as Record<string, unknown>;
      const saved = await adminSave(token, parsed, isNew);
      setJson(JSON.stringify(saved, null, 2));
      setStatus({ ok: true, msg: t("admin.saved") });
      await load();
      setSelected(String(saved.id));
    } catch (e) {
      setStatus({ ok: false, msg: `${t("admin.error")}: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    if (!selected) return;
    setBusy(true);
    try {
      const saved = await adminVerify(token, selected, verifier);
      setJson(JSON.stringify(saved, null, 2));
      setStatus({ ok: true, msg: t("admin.saved") });
      await load();
    } catch (e) {
      setStatus({ ok: false, msg: `${t("admin.error")}: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">{t("admin.title")}</h1>
      <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
        <label className="grid gap-1 text-sm">
          <span className="font-semibold">{t("admin.token")}</span>
          <input type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} className="min-h-11 rounded-lg border border-line px-3" />
          <span className="text-xs text-muted">{t("admin.tokenHint")}</span>
        </label>
        <button type="button" onClick={load} disabled={busy} className="min-h-11 self-center rounded-lg bg-brand px-4 font-semibold text-white disabled:opacity-50">
          {t("admin.load")}
        </button>
      </div>
      {status && (
        <p role={status.ok ? "status" : "alert"} className={`rounded-lg p-3 text-sm ${status.ok ? "bg-ok-soft text-ok" : "bg-red-50 text-red-800"}`}>
          {status.msg}
        </p>
      )}
      {schemes.length > 0 && (
        <div className="grid gap-4 md:grid-cols-[260px_1fr]">
          <div className="flex flex-col gap-2">
            <label className="sr-only" htmlFor="admin-search">{t("admin.search")}</label>
            <input id="admin-search" placeholder={t("admin.search")} value={query} onChange={(e) => setQuery(e.target.value)} className="min-h-11 rounded-lg border border-line px-3" />
            <ul className="max-h-[60vh] overflow-y-auto rounded-lg border border-line bg-card">
              {filtered.map((s) => (
                <li key={s.id}>
                  <button type="button" onClick={() => open(s.id)} className={`w-full px-3 py-2 text-left text-sm ${selected === s.id ? "bg-brand-soft font-semibold" : "hover:bg-paper"}`}>
                    {s.name}
                    <span className="block text-xs text-muted">{s.id} · {s.last_verified} · {s.verified_by}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col gap-2">
            {!selected ? (
              <p className="text-muted">{t("admin.select")}</p>
            ) : (
              <>
                <label htmlFor="admin-json" className="font-semibold">{t("admin.edit")}</label>
                <textarea id="admin-json" value={json} onChange={(e) => setJson(e.target.value)} spellCheck={false} className="min-h-[50vh] rounded-lg border border-line p-3 font-mono text-xs" />
                <div className="flex flex-wrap gap-2">
                  <button type="button" disabled={busy || !token} onClick={() => save(false)} className="min-h-11 rounded-lg bg-brand px-4 font-semibold text-white disabled:opacity-50">
                    {t("admin.save")}
                  </button>
                  <button type="button" disabled={busy || !token} onClick={() => save(true)} className="min-h-11 rounded-lg border border-brand px-4 font-semibold text-brand-dark disabled:opacity-50">
                    {t("admin.create")}
                  </button>
                </div>
                <div className="flex flex-wrap items-end gap-2">
                  <label className="grid flex-1 gap-1 text-sm">
                    <span>{t("admin.verifiedBy")}</span>
                    <input value={verifier} onChange={(e) => setVerifier(e.target.value)} className="min-h-11 rounded-lg border border-line px-3" />
                  </label>
                  <button type="button" disabled={busy || !token || verifier.trim().length < 2} onClick={verify} className="min-h-11 rounded-lg bg-saffron px-4 font-semibold text-white disabled:opacity-50">
                    ✔ {t("admin.verify")}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
