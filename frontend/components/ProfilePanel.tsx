"use client";

import { useState } from "react";
import type { ProfileRow } from "@/lib/api";
import type { I18nKey } from "@/lib/i18n";
import { ENUM_OPTIONS, NUMBER_FIELDS, STATES, fieldKind } from "@/lib/profile";
import { useSettings } from "./Providers";

/** "Did I understand correctly?" — shows the extracted profile and lets the user correct it. */
export function ProfilePanel({ rows, profile, onPatch, disabled }: {
  rows: ProfileRow[];
  profile: Record<string, unknown>;
  onPatch: (patch: Record<string, unknown>) => void;
  disabled?: boolean;
}) {
  const { t, lang } = useSettings();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Record<string, unknown>>({});
  if (!rows.length) return null;

  function startEdit() {
    const d: Record<string, unknown> = {};
    rows.forEach((r) => (d[r.field] = profile[r.field]));
    setDraft(d);
    setEditing(true);
  }

  function save() {
    const patch: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(draft)) if (v !== profile[k] && v !== "" && v !== undefined) patch[k] = v;
    setEditing(false);
    if (Object.keys(patch).length) onPatch(patch);
  }

  return (
    <section className="rounded-2xl border border-line bg-card p-3" aria-label={t("profile.title")}>
      <div className="mb-2 flex items-center gap-2">
        <h2 className="flex-1 text-sm font-bold">{t("profile.title")}</h2>
        {!editing && (
          <button type="button" disabled={disabled} onClick={startEdit} className="min-h-11 rounded-lg border border-line px-3 text-sm font-semibold text-brand-dark">
            ✏️ {t("profile.edit")}
          </button>
        )}
      </div>
      {!editing ? (
        <ul className="flex flex-wrap gap-1.5 text-sm">
          {rows.map((r) => (
            <li key={r.field} className="rounded-full bg-brand-soft px-2.5 py-1">
              <span className="text-muted">{r.label}:</span> <span className="font-semibold">{r.value}</span>
            </li>
          ))}
        </ul>
      ) : (
        <form
          className="grid gap-2 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            save();
          }}
        >
          {rows.map((r) => {
            const kind = fieldKind(r.field);
            const id = `pf-${r.field}`;
            const val = draft[r.field];
            return (
              <label key={r.field} htmlFor={id} className="grid gap-1 text-sm">
                <span className="text-muted">{r.label}</span>
                {kind === "number" && (
                  <input
                    id={id}
                    type="number"
                    inputMode="decimal"
                    {...NUMBER_FIELDS[r.field]}
                    value={val === null || val === undefined ? "" : String(val)}
                    onChange={(e) => setDraft({ ...draft, [r.field]: e.target.value === "" ? "" : Number(e.target.value) })}
                    className="min-h-11 rounded-lg border border-line px-2"
                  />
                )}
                {kind === "bool" && (
                  <select id={id} value={val === true ? "yes" : val === false ? "no" : ""} onChange={(e) => setDraft({ ...draft, [r.field]: e.target.value === "yes" })} className="min-h-11 rounded-lg border border-line px-2">
                    <option value="yes">{t("opt.yes")}</option>
                    <option value="no">{t("opt.no")}</option>
                  </select>
                )}
                {kind === "enum" && (
                  <select id={id} value={String(val ?? "")} onChange={(e) => setDraft({ ...draft, [r.field]: e.target.value })} className="min-h-11 rounded-lg border border-line px-2">
                    {ENUM_OPTIONS[r.field].map((o) => (
                      <option key={o} value={o}>
                        {t(`opt.${r.field}.${o}` as I18nKey)}
                      </option>
                    ))}
                  </select>
                )}
                {kind === "state" && (
                  <select id={id} value={String(val ?? "")} onChange={(e) => setDraft({ ...draft, [r.field]: e.target.value })} className="min-h-11 rounded-lg border border-line px-2">
                    {STATES.map(([code, en, hi]) => (
                      <option key={code} value={code}>
                        {lang === "hi" ? hi : en}
                      </option>
                    ))}
                  </select>
                )}
              </label>
            );
          })}
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" className="min-h-11 flex-1 rounded-lg bg-brand px-4 font-semibold text-white">
              {t("profile.save")}
            </button>
            <button type="button" onClick={() => setEditing(false)} className="min-h-11 rounded-lg border border-line px-4">
              {t("profile.cancel")}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
