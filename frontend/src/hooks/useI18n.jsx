import { createContext, useContext, useEffect, useState } from "react";
import { SUPPORTED_LANGUAGES, TRANSLATIONS } from "../i18n/translations";

const I18nContext = createContext(null);

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    try {
      const saved = localStorage.getItem("medigraph_lang");
      if (saved && TRANSLATIONS[saved]) return saved;
    } catch {
      // ignore storage access issues in test environments
    }
    return "en";
  });

  useEffect(() => {
    try {
      localStorage.setItem("medigraph_lang", lang);
      if (typeof document !== "undefined") {
        document.documentElement.lang = lang;
      }
    } catch {
      // ignore
    }
  }, [lang]);

  function setLang(next) {
    if (TRANSLATIONS[next]) {
      setLangState(next);
    }
  }

  function t(key) {
    return TRANSLATIONS[lang]?.[key] || TRANSLATIONS.en[key] || key;
  }

  return (
    <I18nContext.Provider value={{ lang, setLang, t, languages: SUPPORTED_LANGUAGES }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  return useContext(I18nContext);
}
