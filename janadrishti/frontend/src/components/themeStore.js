import { createContext } from 'react';
import { DEFAULT_UI_LANGUAGE, UI_LANGUAGES, getLanguageMeta } from '../i18n/languages';

export const ThemeContext = createContext({
  theme: 'light',
  toggleTheme: () => {},
  lang: DEFAULT_UI_LANGUAGE,
  setLang: () => {},
  dir: 'ltr',
  langMeta: getLanguageMeta(DEFAULT_UI_LANGUAGE),
  enabledLanguages: UI_LANGUAGES,
  disabledCodes: [],
  refreshLanguageCatalog: async () => {},
  t: (enText, knText) => knText || enText,
  ti: (key, options) => (typeof options === 'string' ? options : key),
});
