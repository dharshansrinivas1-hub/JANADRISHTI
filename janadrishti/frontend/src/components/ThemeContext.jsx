import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { ThemeContext } from './themeStore';
import i18n, {
  getInitialLanguage,
  loadLanguageBundle,
  applyDocumentDirectionAndFont,
  applyCustomOverrides,
} from '../i18n';
import { UI_LANGUAGES, UI_LANGUAGE_CODES, getLanguageMeta } from '../i18n/languages';
import apiClient from '../api/client';
import {
  DISABLED_LANGS_CACHE_KEY,
  OVERRIDES_CACHE_KEY,
  loadCachedDisabledLanguages,
  loadCachedOverrides,
  saveCachedDisabledLanguages,
  saveCachedOverrides,
} from '../i18n/overrideCache';

import enCanonical from '../i18n/locales/en/translation.json';

const LEGACY_TEXT_TO_KEY = Object.entries(enCanonical.legacyUi || {}).reduce((acc, [k, text]) => {
  if (typeof text === 'string' && text.trim()) {
    acc[text] = `legacyUi.${k}`;
  }
  return acc;
}, {});

const VALID_THEMES = new Set(['light', 'dark', 'system']);

const getSystemPrefersDark = () => {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
};

export const ThemeProvider = ({ children }) => {
  const { t: i18nTranslate } = useTranslation();
  const [theme, setThemeState] = useState(() => {
    const saved = localStorage.getItem('theme');
    return VALID_THEMES.has(saved) ? saved : 'light';
  });
  const [systemPrefersDark, setSystemPrefersDark] = useState(getSystemPrefersDark);
  const [lang, setLangState] = useState(() => getInitialLanguage());
  const [disabledCodes, setDisabledCodes] = useState(() => loadCachedDisabledLanguages());
  const [overrideRevision, setOverrideRevision] = useState(0);

  // Independent language preferences (UI, AI response, Document generation, Voice Input, Voice Output)
  const [aiLang, setAiLangState] = useState(() => localStorage.getItem('janadrishti_ai_lang') || '');
  const [docLang, setDocLangState] = useState(() => localStorage.getItem('janadrishti_doc_lang') || '');
  const [voiceInLang, setVoiceInLangState] = useState(() => localStorage.getItem('janadrishti_voice_in_lang') || '');
  const [voiceOutLang, setVoiceOutLangState] = useState(() => localStorage.getItem('janadrishti_voice_out_lang') || '');

  const resolvedTheme = theme === 'system' ? (systemPrefersDark ? 'dark' : 'light') : theme;

  // Listen to OS system theme changes dynamically when theme === 'system'
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return undefined;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = (e) => setSystemPrefersDark(Boolean(e.matches));
    setSystemPrefersDark(Boolean(mq.matches));
    if (mq.addEventListener) {
      mq.addEventListener('change', onChange);
      return () => mq.removeEventListener('change', onChange);
    }
    mq.addListener(onChange);
    return () => mq.removeListener(onChange);
  }, []);

  // Apply resolved dark/light class + semantic tokens synchronously
  useEffect(() => {
    const root = window.document.documentElement;
    if (resolvedTheme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    root.dataset.theme = resolvedTheme;
    root.dataset.themeMode = theme;
    root.style.colorScheme = resolvedTheme;
    localStorage.setItem('theme', theme);
  }, [theme, resolvedTheme]);

  const setThemeMode = useCallback((nextMode) => {
    if (VALID_THEMES.has(nextMode)) {
      setThemeState(nextMode);
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => (prev === 'light' ? 'dark' : prev === 'dark' ? 'system' : 'light'));
  }, []);

  const setAiLang = useCallback((code) => {
    const val = code ? getLanguageMeta(code).code : '';
    if (val) localStorage.setItem('janadrishti_ai_lang', val);
    else localStorage.removeItem('janadrishti_ai_lang');
    setAiLangState(val);
  }, []);

  const setDocLang = useCallback((langName) => {
    const val = (langName || '').trim();
    if (val) localStorage.setItem('janadrishti_doc_lang', val);
    else localStorage.removeItem('janadrishti_doc_lang');
    setDocLangState(val);
  }, []);

  const setVoiceInLang = useCallback((code) => {
    const val = code ? getLanguageMeta(code).code : '';
    if (val) localStorage.setItem('janadrishti_voice_in_lang', val);
    else localStorage.removeItem('janadrishti_voice_in_lang');
    setVoiceInLangState(val);
  }, []);

  const setVoiceOutLang = useCallback((code) => {
    const val = code ? getLanguageMeta(code).code : '';
    if (val) localStorage.setItem('janadrishti_voice_out_lang', val);
    else localStorage.removeItem('janadrishti_voice_out_lang');
    setVoiceOutLangState(val);
  }, []);

  const setLang = useCallback(async (requestedCode) => {
    const clean = getLanguageMeta(requestedCode).code;
    if (!UI_LANGUAGE_CODES.includes(clean)) return;

    localStorage.setItem('lang', clean);
    applyDocumentDirectionAndFont(clean);
    await loadLanguageBundle(clean);
    await i18n.changeLanguage(clean);
    setLangState(clean);
  }, []);

  const refreshLanguageCatalog = useCallback(async () => {
    try {
      const res = await apiClient.get('/api/translations/public');
      if (res?.data) {
        const disabled = res.data.disabled_codes || [];
        setDisabledCodes(disabled);
        saveCachedDisabledLanguages(disabled);
        if (res.data.overrides) {
          const cleanOverrides = saveCachedOverrides(res.data.overrides);
          applyCustomOverrides(cleanOverrides);
          i18n.emit('languageChanged', i18n.language);
          setOverrideRevision((rev) => rev + 1);
        }
      }
    } catch {
      // Offline / test environments fall back cleanly to built-in 25 packs
    }
  }, []);

  useEffect(() => {
    const cachedOverrides = loadCachedOverrides();
    if (cachedOverrides && Object.keys(cachedOverrides).length > 0) {
      applyCustomOverrides(cachedOverrides);
      i18n.emit('languageChanged', i18n.language);
    }
    const handleStorageSync = (evt) => {
      if (evt.key === OVERRIDES_CACHE_KEY) {
        const synced = loadCachedOverrides();
        applyCustomOverrides(synced);
        i18n.emit('languageChanged', i18n.language);
        setOverrideRevision((rev) => rev + 1);
      } else if (evt.key === DISABLED_LANGS_CACHE_KEY) {
        setDisabledCodes(loadCachedDisabledLanguages());
      } else if (evt.key === 'theme' && VALID_THEMES.has(evt.newValue)) {
        setThemeState(evt.newValue);
      } else if (evt.key === 'lang' && evt.newValue && UI_LANGUAGE_CODES.includes(evt.newValue)) {
        setLang(evt.newValue);
      }
    };
    window.addEventListener('storage', handleStorageSync);
    refreshLanguageCatalog();
    return () => window.removeEventListener('storage', handleStorageSync);
  }, [refreshLanguageCatalog, setLang]);

  const didSyncRef = useRef(false);
  useEffect(() => {
    if (didSyncRef.current) return;
    didSyncRef.current = true;
    const initCode = getInitialLanguage();
    loadLanguageBundle(initCode).then(() => {
      if (i18n.language !== initCode) {
        i18n.changeLanguage(initCode);
      }
      applyDocumentDirectionAndFont(initCode);
    });
  }, []);

  // Full 25-language translation accessor
  const ti = useCallback(
    (key, options) => i18nTranslate(key, options),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [i18nTranslate, lang, overrideRevision]
  );

  // Backward-compatible helper supporting i18n key lookup or all-25-language mapped legacy calls
  const t = useCallback(
    (enOrKey, knText = '') => {
      if (typeof enOrKey === 'string' && !knText && i18n.exists(enOrKey)) {
        return i18nTranslate(enOrKey);
      }
      const mappedKey = LEGACY_TEXT_TO_KEY[enOrKey];
      if (mappedKey && i18n.exists(mappedKey)) {
        return i18nTranslate(mappedKey);
      }
      return lang === 'kn' && knText ? knText : enOrKey;
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [i18nTranslate, lang, overrideRevision]
  );

  const langMeta = getLanguageMeta(lang);
  const enabledLanguages = UI_LANGUAGES.filter((l) => !disabledCodes.includes(l.code));

  // Effective defaults when independent preferences are not explicitly set
  const effectiveDocLang = docLang || langMeta.name;
  const effectiveAiLang = aiLang || lang;
  const effectiveVoiceInLang = voiceInLang || lang;
  const effectiveVoiceOutLang = voiceOutLang || lang;

  return (
    <ThemeContext.Provider
      value={{
        theme,
        resolvedTheme,
        setThemeMode,
        toggleTheme,
        lang,
        setLang,
        aiLang,
        setAiLang,
        docLang,
        setDocLang,
        voiceInLang,
        setVoiceInLang,
        voiceOutLang,
        setVoiceOutLang,
        effectiveDocLang,
        effectiveAiLang,
        effectiveVoiceInLang,
        effectiveVoiceOutLang,
        dir: langMeta.dir,
        langMeta,
        enabledLanguages,
        disabledCodes,
        overrideRevision,
        refreshLanguageCatalog,
        t,
        ti,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
};
