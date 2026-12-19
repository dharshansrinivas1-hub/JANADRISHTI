import React, { useContext, useState } from 'react';
import { Globe, Search } from 'lucide-react';
import { ThemeContext } from './themeStore';

const DOCUMENT_LANGUAGES = [
  { name: 'English', code: 'en', native: 'English' },
  { name: 'Kannada', code: 'kn', native: 'ಕನ್ನಡ' },
  { name: 'Hindi', code: 'hi', native: 'हिन्दी' },
  { name: 'Tamil', code: 'ta', native: 'தமிழ்' },
  { name: 'Telugu', code: 'te', native: 'తెలుగు' },
  { name: 'Malayalam', code: 'ml', native: 'മലയാളം' },
  { name: 'Marathi', code: 'mr', native: 'मराठी' },
  { name: 'Urdu', code: 'ur', native: 'اردو' },
  { name: 'Bengali', code: 'bn', native: 'বাংলা' },
  { name: 'Gujarati', code: 'gu', native: 'ગુજરાતી' },
  { name: 'Punjabi', code: 'pa', native: 'ਪੰਜਾਬੀ' },
  { name: 'Odia', code: 'or', native: 'ଓଡ଼ିଆ' },
  { name: 'Assamese', code: 'as', native: 'অসমীয়া' },
  { name: 'Sanskrit', code: 'sa', native: 'संस्कृतम्' },
];

const DOCUMENT_LANGUAGE_NAMES = DOCUMENT_LANGUAGES.map((l) => l.name);

const LanguageSelector = ({ value, onChange, label }) => {
  const { lang, setLang, ti } = useContext(ThemeContext);
  const [search, setSearch] = useState('');
  const isCustom = value && !DOCUMENT_LANGUAGE_NAMES.includes(value);
  const [useCustom, setUseCustom] = useState(isCustom);
  const resolvedLabel = label || ti('docLang.preferredLabel');

  const filtered = DOCUMENT_LANGUAGES.filter(
    (l) =>
      l.name.toLowerCase().includes(search.trim().toLowerCase()) ||
      l.native.toLowerCase().includes(search.trim().toLowerCase())
  );

  const selectedEntry = DOCUMENT_LANGUAGES.find(
    (l) => l.name.toLowerCase() === (value || '').trim().toLowerCase()
  );

  return (
    <div className="space-y-2">
      <label className="text-[11px] font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
        <Globe size={13} className="text-amber-500" />
        <span>{resolvedLabel}</span>
      </label>

      <div className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[160px]">
          <Search size={13} className="absolute start-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={ti('docLang.filterPlaceholder')}
            className="w-full ps-8 pe-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
          />
        </div>
        <select
          aria-label={resolvedLabel}
          value={useCustom ? '__OTHER__' : value}
          onChange={(e) => {
            const v = e.target.value;
            if (v === '__OTHER__') {
              setUseCustom(true);
              if (DOCUMENT_LANGUAGE_NAMES.includes(value)) onChange('');
            } else {
              setUseCustom(false);
              onChange(v);
            }
          }}
          className="flex-1 min-w-[160px] px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
        >
          {filtered.map((item) => (
            <option key={item.name} value={item.name}>
              {item.native === item.name ? item.name : `${item.native} — ${item.name}`}
            </option>
          ))}
          <option value="__OTHER__">{ti('docLang.otherManualOption')}</option>
        </select>
      </div>

      {selectedEntry && selectedEntry.code !== lang && (
        <button
          type="button"
          onClick={() => setLang(selectedEntry.code)}
          className="text-[11px] font-bold text-indigo-600 dark:text-indigo-400 hover:underline"
        >
          {ti('common.interfaceLanguage')}: {ti('common.switchTo')} {selectedEntry.native}
        </button>
      )}

      {useCustom && (
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={ti('docLang.manualPlaceholder')}
          className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
        />
      )}
    </div>
  );
};

export default LanguageSelector;
