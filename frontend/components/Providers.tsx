"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { translate, type I18nKey, type UiLang } from "@/lib/i18n";
import { readLocal, writeLocal } from "@/lib/storage";

interface Settings {
  lang: UiLang;
  simple: boolean;
  forOther: boolean;
  setLang: (l: UiLang) => void;
  setSimple: (v: boolean) => void;
  setForOther: (v: boolean) => void;
  t: (key: I18nKey, vars?: Record<string, string | number>) => string;
}

const Ctx = createContext<Settings | null>(null);

export function Providers({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<UiLang>("hi");
  const [simple, setSimpleState] = useState(false);
  const [forOther, setForOtherState] = useState(false);

  useEffect(() => {
    setLangState(readLocal<UiLang>("sahay.lang", "hi"));
    setSimpleState(readLocal<boolean>("sahay.simple", false));
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.classList.toggle("simple", simple);
  }, [lang, simple]);

  const setLang = useCallback((l: UiLang) => {
    setLangState(l);
    writeLocal("sahay.lang", l);
  }, []);
  const setSimple = useCallback((v: boolean) => {
    setSimpleState(v);
    writeLocal("sahay.simple", v);
  }, []);
  const setForOther = useCallback((v: boolean) => setForOtherState(v), []);
  const t = useCallback((key: I18nKey, vars?: Record<string, string | number>) => translate(lang, key, vars), [lang]);

  const value = useMemo(() => ({ lang, simple, forOther, setLang, setSimple, setForOther, t }), [lang, simple, forOther, setLang, setSimple, setForOther, t]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useSettings(): Settings {
  const v = useContext(Ctx);
  if (!v) throw new Error("useSettings must be used inside <Providers>");
  return v;
}
