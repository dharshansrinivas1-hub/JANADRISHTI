import React, { useState, useContext, useRef, useEffect } from 'react';
import { Globe, Search, Check, ChevronDown } from 'lucide-react';
import { ThemeContext } from './themeStore';
import { AuthContext } from '../context/authStore';
import apiClient from '../api/client';

const GlobalLanguageSelector = ({ compact = false, darkHeader = false }) => {
  const { lang, setLang, langMeta, enabledLanguages, ti } = useContext(ThemeContext);
  const { token, user, refreshProfile } = useContext(AuthContext);
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const containerRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const filtered = enabledLanguages.filter((item) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      item.name.toLowerCase().includes(q) ||
      item.nativeName.toLowerCase().includes(q) ||
      item.code.toLowerCase().includes(q) ||
      item.script.toLowerCase().includes(q)
    );
  });

  const handleSelect = async (code) => {
    setOpen(false);
    setSearch('');
    await setLang(code);
    if (token && user) {
      try {
        await apiClient.put('/api/auth/profile', { language_preference: code });
        refreshProfile(null, { silent: true });
      } catch {
        // Local persistence already updated cleanly even if profile sync fails offline
      }
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        data-testid="global-lang-btn"
        aria-haspopup="dialog"
        aria-label={ti('common.selectLanguage')}
        aria-expanded={open}
        className={`flex items-center gap-1.5 rounded-xl border text-xs font-semibold transition-colors ${
          compact ? 'px-2.5 py-1.5' : 'px-3 py-2'
        } ${
          darkHeader
            ? 'border-slate-700 bg-slate-900 text-slate-100 hover:bg-slate-800'
            : 'border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-800'
        }`}
      >
        <Globe size={14} className="text-amber-500 shrink-0" />
        <span className="truncate max-w-[110px]">{langMeta.nativeName}</span>
        {langMeta.rtl && (
          <span className="text-[9px] px-1 py-0.5 rounded bg-indigo-500/20 text-indigo-500 font-bold">
            RTL
          </span>
        )}
        <ChevronDown size={13} className="opacity-70 shrink-0" />
      </button>

      {open && (
        <div
          className="absolute right-0 rtl:right-auto rtl:left-0 mt-2 w-72 sm:w-80 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl z-50 overflow-hidden"
          role="dialog"
          aria-label={ti('common.selectLanguage')}
        >
          <div className="p-2.5 border-b border-slate-100 dark:border-slate-800">
            <div className="relative">
              <Search size={14} className="absolute left-2.5 top-2.5 text-slate-400" />
              <input
                type="text"
                autoFocus
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={ti('common.searchLanguages')}
                className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs text-slate-900 dark:text-white focus:outline-none focus:border-amber-500"
              />
            </div>
          </div>

          <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-900">
            {filtered.length === 0 ? (
              <p className="p-4 text-center text-xs text-slate-500">{ti('common.noData')}</p>
            ) : (
              filtered.map((item) => {
                const active = item.code === lang;
                return (
                  <button
                    key={item.code}
                    type="button"
                    data-lang-code={item.code}
                    onClick={() => handleSelect(item.code)}
                    className={`w-full px-3.5 py-2.5 text-left rtl:text-right flex items-center justify-between gap-2 text-xs transition-colors ${
                      active
                        ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 font-bold'
                        : 'hover:bg-slate-50 dark:hover:bg-slate-900 text-slate-800 dark:text-slate-200'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="text-sm font-semibold">{item.nativeName}</span>
                        {item.rtl && (
                          <span className="text-[9px] px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 font-bold">
                            RTL
                          </span>
                        )}
                      </div>
                      <span className="text-[11px] text-slate-500 dark:text-slate-400 block truncate">
                        {item.name} • {item.script}
                      </span>
                    </div>
                    {active && <Check size={14} className="text-amber-500 shrink-0" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default GlobalLanguageSelector;
