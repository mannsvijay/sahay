"use client";

import { useSettings } from "@/components/Providers";

export default function AboutPage() {
  const { t } = useSettings();
  const sections: [string, string][] = [
    [t("about.how"), t("about.howBody")],
    [t("about.data"), t("about.dataBody")],
    [t("about.privacy"), t("about.privacyBody")],
    [t("about.disclaimer"), t("footer.disclaimer")],
    [t("about.team"), t("about.teamBody")],
  ];
  return (
    <article className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">{t("about.title")}</h1>
      {sections.map(([h, b]) => (
        <section key={h} className="rounded-2xl border border-line bg-card p-4">
          <h2 className="mb-1 text-lg font-bold">{h}</h2>
          <p>{b}</p>
        </section>
      ))}
    </article>
  );
}
