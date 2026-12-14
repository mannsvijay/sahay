"use client";

import { useSettings } from "./Providers";

function Toggle({ checked, onChange, label, hint, id }: { checked: boolean; onChange: (v: boolean) => void; label: string; hint: string; id: string }) {
  return (
    <label htmlFor={id} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-line bg-card px-3 py-1.5 text-sm">
      <input id={id} type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="h-5 w-5 accent-[var(--color-brand)]" />
      <span>
        <span className="font-semibold">{label}</span>
        <span className="block text-xs text-muted">{hint}</span>
      </span>
    </label>
  );
}

export function ModeToggles() {
  const { t, simple, setSimple, forOther, setForOther } = useSettings();
  return (
    <div className="flex flex-wrap gap-2">
      <Toggle id="simple-mode" checked={simple} onChange={setSimple} label={t("mode.simple")} hint={t("mode.simpleHint")} />
      <Toggle id="other-mode" checked={forOther} onChange={setForOther} label={t("mode.other")} hint={t("mode.otherHint")} />
    </div>
  );
}
