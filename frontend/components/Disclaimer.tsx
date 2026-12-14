"use client";

import { useSettings } from "./Providers";

export function Disclaimer({ compact = false }: { compact?: boolean }) {
  const { t } = useSettings();
  return (
    <p role="note" className={`text-muted ${compact ? "text-xs" : "text-sm"}`}>
      ⚠️ {t("footer.disclaimer")}
    </p>
  );
}
