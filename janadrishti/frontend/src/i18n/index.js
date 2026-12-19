import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import knTranslation from './locales/kn/translation.json';
import enTranslation from './locales/en/translation.json';
import {
  DEFAULT_UI_LANGUAGE,
  FALLBACK_UI_LANGUAGE,
  UI_LANGUAGE_CODES,
  getLanguageMeta,
} from './languages';

// Lazy-loadable Vite bundle map for all 25 supported languages
const localeModules = import.meta.glob('./locales/*/translation.json');

const loadedCache = new Set(['kn', 'en']);
const missingKeyLog = new Set();
let customOverrides = {};

export const getInitialLanguage = () => {
  if (typeof window === 'undefined') return DEFAULT_UI_LANGUAGE;
  const saved = window.localStorage.getItem('lang');
  if (saved && UI_LANGUAGE_CODES.includes(saved)) {
    return saved;
  }
  return DEFAULT_UI_LANGUAGE;
};

export const applyDocumentDirectionAndFont = (code) => {
  if (typeof document === 'undefined') return;
  const meta = getLanguageMeta(code);
  const root = document.documentElement;
  root.setAttribute('dir', meta.dir || 'ltr');
  root.setAttribute('lang', meta.code);
  root.style.setProperty('--janadrishti-font', meta.fontFamily || "'Inter', sans-serif");
};

export const loadLanguageBundle = async (code) => {
  const clean = getLanguageMeta(code).code;
  if (!loadedCache.has(clean)) {
    const loaderKey = `./locales/${clean}/translation.json`;
    const loader = localeModules[loaderKey];
    if (loader) {
      try {
        const mod = await loader();
        const bundle = mod.default || mod;
        i18n.addResourceBundle(clean, 'translation', bundle, true, true);
        loadedCache.add(clean);
      } catch (err) {
        console.warn(`Failed to lazy-load locale '${clean}':`, err);
      }
    }
  }
  // Apply any admin-configured translation overrides for this language
  if (customOverrides[clean]) {
    i18n.addResourceBundle(clean, 'translation', customOverrides[clean], true, true);
  }
  return clean;
};

export const applyCustomOverrides = (overridesByLang = {}) => {
  customOverrides = overridesByLang || {};
  Object.entries(customOverrides).forEach(([code, map]) => {
    if (loadedCache.has(code) && map && typeof map === 'object') {
      i18n.addResourceBundle(code, 'translation', map, true, true);
    }
  });
};

export const getMissingTranslationKeysLog = () => Array.from(missingKeyLog);

if (!i18n.isInitialized) {
  i18n
    .use(initReactI18next)
    .init({
      resources: {
        kn: { translation: knTranslation },
        en: { translation: enTranslation },
      },
      lng: getInitialLanguage(),
      fallbackLng: [FALLBACK_UI_LANGUAGE, DEFAULT_UI_LANGUAGE],
      supportedLngs: UI_LANGUAGE_CODES,
      interpolation: {
        escapeValue: false,
      },
      saveMissing: true,
      missingKeyHandler: (lngs, ns, key) => {
        missingKeyLog.add(`${lngs?.[0] || 'unknown'}:${key}`);
      },
    });
}

applyDocumentDirectionAndFont(i18n.language || getInitialLanguage());

export default i18n;
