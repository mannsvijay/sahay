import en from "@/i18n/en.json";
import hi from "@/i18n/hi.json";

export type UiLang = "en" | "hi";
export type I18nKey = keyof typeof en;

const TABLES: Record<UiLang, Record<string, string>> = { en, hi };

/** Translate a UI key. All UI text lives in i18n/en.json and i18n/hi.json. */
export function translate(lang: UiLang, key: I18nKey, vars?: Record<string, string | number>): string {
  let text = TABLES[lang][key] ?? TABLES.en[key] ?? key;
  if (vars) {
    for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, String(v));
  }
  return text;
}
