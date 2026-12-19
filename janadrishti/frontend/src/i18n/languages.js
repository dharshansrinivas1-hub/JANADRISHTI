// Centralized 25-language configuration for Janadrishti (ಜನದೃಷ್ಟಿ)
// Default language for first-time users: Kannada ('kn'), with English ('en') fallback.

export const DEFAULT_UI_LANGUAGE = 'kn';
export const FALLBACK_UI_LANGUAGE = 'en';

export const UI_LANGUAGES = [
  {
    code: 'kn',
    name: 'Kannada',
    nativeName: 'ಕನ್ನಡ',
    script: 'Kannada',
    dir: 'ltr',
    scriptConvention: 'Kannada Unicode (U+0C80–U+0CFF)',
    fontFamily: "'Noto Sans Kannada', 'Tunga', sans-serif",
    voiceLocale: 'kn-IN',
    rtl: false,
  },
  {
    code: 'en',
    name: 'English',
    nativeName: 'English',
    script: 'Latin',
    dir: 'ltr',
    scriptConvention: 'Latin (Indian Governance English)',
    fontFamily: "'Inter', system-ui, sans-serif",
    voiceLocale: 'en-IN',
    rtl: false,
  },
  {
    code: 'ta',
    name: 'Tamil',
    nativeName: 'தமிழ்',
    script: 'Tamil',
    dir: 'ltr',
    scriptConvention: 'Tamil Unicode (U+0B80–U+0BFF)',
    fontFamily: "'Noto Sans Tamil', sans-serif",
    voiceLocale: 'ta-IN',
    rtl: false,
  },
  {
    code: 'te',
    name: 'Telugu',
    nativeName: 'తెలుగు',
    script: 'Telugu',
    dir: 'ltr',
    scriptConvention: 'Telugu Unicode (U+0C00–U+0C7F)',
    fontFamily: "'Noto Sans Telugu', sans-serif",
    voiceLocale: 'te-IN',
    rtl: false,
  },
  {
    code: 'hi',
    name: 'Hindi',
    nativeName: 'हिन्दी',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode (U+0900–U+097F)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'hi-IN',
    rtl: false,
  },
  {
    code: 'ur',
    name: 'Urdu',
    nativeName: 'اردو',
    script: 'Perso-Arabic (Nastaliq)',
    dir: 'rtl',
    scriptConvention: 'Perso-Arabic / Naskh & Nastaliq (RTL)',
    fontFamily: "'Noto Naskh Arabic', 'Noto Nastaliq Urdu', serif",
    voiceLocale: 'ur-IN',
    rtl: true,
  },
  {
    code: 'ml',
    name: 'Malayalam',
    nativeName: 'മലയാളം',
    script: 'Malayalam',
    dir: 'ltr',
    scriptConvention: 'Malayalam Unicode (U+0D00–U+0D7F)',
    fontFamily: "'Noto Sans Malayalam', sans-serif",
    voiceLocale: 'ml-IN',
    rtl: false,
  },
  {
    code: 'mr',
    name: 'Marathi',
    nativeName: 'मराठी',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode (Balbodh)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'mr-IN',
    rtl: false,
  },
  {
    code: 'bn',
    name: 'Bengali',
    nativeName: 'বাংলা',
    script: 'Bengali',
    dir: 'ltr',
    scriptConvention: 'Bengali-Assamese Unicode (U+0980–U+09FF)',
    fontFamily: "'Noto Sans Bengali', sans-serif",
    voiceLocale: 'bn-IN',
    rtl: false,
  },
  {
    code: 'gu',
    name: 'Gujarati',
    nativeName: 'ગુજરાતી',
    script: 'Gujarati',
    dir: 'ltr',
    scriptConvention: 'Gujarati Unicode (U+0A80–U+0AFF)',
    fontFamily: "'Noto Sans Gujarati', sans-serif",
    voiceLocale: 'gu-IN',
    rtl: false,
  },
  {
    code: 'pa',
    name: 'Punjabi',
    nativeName: 'ਪੰਜਾਬੀ',
    script: 'Gurmukhi',
    dir: 'ltr',
    scriptConvention: 'Gurmukhi Unicode (U+0A00–U+0A7F)',
    fontFamily: "'Noto Sans Gurmukhi', sans-serif",
    voiceLocale: 'pa-IN',
    rtl: false,
  },
  {
    code: 'or',
    name: 'Odia',
    nativeName: 'ଓଡ଼ିଆ',
    script: 'Odia',
    dir: 'ltr',
    scriptConvention: 'Odia Unicode (U+0B00–U+0B7F)',
    fontFamily: "'Noto Sans Oriya', sans-serif",
    voiceLocale: 'or-IN',
    rtl: false,
  },
  {
    code: 'as',
    name: 'Assamese',
    nativeName: 'অসমীয়া',
    script: 'Bengali-Assamese',
    dir: 'ltr',
    scriptConvention: 'Eastern Nagari / Bengali-Assamese Unicode',
    fontFamily: "'Noto Sans Bengali', sans-serif",
    voiceLocale: 'as-IN',
    rtl: false,
  },
  {
    code: 'kok',
    name: 'Konkani',
    nativeName: 'कोंकणी',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari (official Konkani script; Kannada script variant also spoken in coastal Karnataka)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'kok-IN',
    rtl: false,
  },
  {
    code: 'tcy',
    name: 'Tulu',
    nativeName: 'ತುಳು',
    script: 'Kannada script',
    dir: 'ltr',
    scriptConvention: 'Kannada Unicode script (standard modern Tulu publishing convention in Karnataka)',
    fontFamily: "'Noto Sans Kannada', sans-serif",
    voiceLocale: 'kn-IN',
    rtl: false,
  },
  {
    code: 'kfa',
    name: 'Kodava',
    nativeName: 'ಕೊಡವ',
    script: 'Kannada script',
    dir: 'ltr',
    scriptConvention: 'Kannada Unicode script (standard Kodava Takk convention in Kodagu, Karnataka)',
    fontFamily: "'Noto Sans Kannada', sans-serif",
    voiceLocale: 'kn-IN',
    rtl: false,
  },
  {
    code: 'ne',
    name: 'Nepali',
    nativeName: 'नेपाली',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'ne-NP',
    rtl: false,
  },
  {
    code: 'sa',
    name: 'Sanskrit',
    nativeName: 'संस्कृतम्',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'sa-IN',
    rtl: false,
  },
  {
    code: 'sd',
    name: 'Sindhi',
    nativeName: 'सिन्धी',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode (Indian standard Sindhi script convention; LTR)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'sd-IN',
    rtl: false,
  },
  {
    code: 'ks',
    name: 'Kashmiri',
    nativeName: 'کٲشُر',
    script: 'Perso-Arabic',
    dir: 'rtl',
    scriptConvention: 'Perso-Arabic Kashmiri Unicode (RTL official convention)',
    fontFamily: "'Noto Naskh Arabic', serif",
    voiceLocale: 'ks-IN',
    rtl: true,
  },
  {
    code: 'mai',
    name: 'Maithili',
    nativeName: 'मैथिली',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode (modern Maithili publishing standard)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'mai-IN',
    rtl: false,
  },
  {
    code: 'doi',
    name: 'Dogri',
    nativeName: 'डोगरी',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode (official Dogri convention)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'doi-IN',
    rtl: false,
  },
  {
    code: 'brx',
    name: 'Bodo',
    nativeName: 'बड़ो',
    script: 'Devanagari',
    dir: 'ltr',
    scriptConvention: 'Devanagari Unicode (official Bodo publishing convention)',
    fontFamily: "'Noto Sans Devanagari', sans-serif",
    voiceLocale: 'brx-IN',
    rtl: false,
  },
  {
    code: 'sat',
    name: 'Santali',
    nativeName: 'ᱥᱟᱱᱛᱟᱲᱤ',
    script: 'Ol Chiki',
    dir: 'ltr',
    scriptConvention: 'Ol Chiki Unicode (U+1C50–U+1C7F official Santali script)',
    fontFamily: "'Noto Sans Ol Chiki', sans-serif",
    voiceLocale: 'sat-IN',
    rtl: false,
  },
  {
    code: 'mni',
    name: 'Manipuri',
    nativeName: 'ꯃꯩꯇꯩꯂꯣꯟ',
    script: 'Meitei Mayek',
    dir: 'ltr',
    scriptConvention: 'Meitei Mayek Unicode (U+ABC0–U+ABFF official Manipuri script)',
    fontFamily: "'Noto Sans Meetei Mayek', sans-serif",
    voiceLocale: 'mni-IN',
    rtl: false,
  },
];

export const UI_LANGUAGE_CODES = UI_LANGUAGES.map((l) => l.code);

export const getLanguageMeta = (code) => {
  if (!code) return UI_LANGUAGES[0];
  const clean = String(code).split('-')[0].toLowerCase();
  return UI_LANGUAGES.find((l) => l.code === clean) || UI_LANGUAGES.find((l) => l.code === FALLBACK_UI_LANGUAGE);
};

export const formatLocaleDate = (value, langCode = DEFAULT_UI_LANGUAGE) => {
  if (!value) return '—';
  try {
    const dt = value instanceof Date ? value : new Date(value);
    if (Number.isNaN(dt.getTime())) return String(value);
    const meta = getLanguageMeta(langCode);
    const intlLocale = meta.voiceLocale || `${meta.code}-IN`;
    return new Intl.DateTimeFormat(intlLocale, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    }).format(dt);
  } catch {
    return String(value);
  }
};

export const formatLocaleNumber = (value, langCode = DEFAULT_UI_LANGUAGE, options = {}) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  try {
    const meta = getLanguageMeta(langCode);
    const intlLocale = meta.voiceLocale || `${meta.code}-IN`;
    return new Intl.NumberFormat(intlLocale, options).format(Number(value));
  } catch {
    return String(value);
  }
};
