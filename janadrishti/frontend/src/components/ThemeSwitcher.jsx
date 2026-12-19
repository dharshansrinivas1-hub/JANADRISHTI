import React, { useContext } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
import { ThemeContext } from './themeStore';

/**
 * Global 3-mode Theme Switcher (Light / Dark / System).
 * Accessible both via single-click cycling or explicit mode buttons.
 */
const ThemeSwitcher = ({ showModeLabels = false }) => {
  const { theme, resolvedTheme, setThemeMode, toggleTheme, ti } = useContext(ThemeContext);

  const modeLabel =
    theme === 'dark'
      ? ti('common.darkMode')
      : theme === 'system'
        ? ti('common.systemMode')
        : ti('common.lightMode');

  const nextHint =
    theme === 'light'
      ? ti('common.darkMode')
      : theme === 'dark'
        ? ti('common.systemMode')
        : ti('common.lightMode');

  if (showModeLabels) {
    return (
      <div
        className="inline-flex items-center rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-900 p-0.5 gap-0.5"
        role="group"
        aria-label={ti('common.themeModeLabel')}
      >
        {[
          { id: 'light', icon: Sun, label: ti('common.lightMode') },
          { id: 'dark', icon: Moon, label: ti('common.darkMode') },
          { id: 'system', icon: Monitor, label: ti('common.systemMode') },
        ].map((opt) => {
          const Icon = opt.icon;
          const active = theme === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => setThemeMode(opt.id)}
              title={opt.label}
              aria-label={opt.label}
              aria-pressed={active}
              className={`px-2 py-1.5 rounded-lg text-[11px] font-bold inline-flex items-center gap-1 transition-colors ${
                active
                  ? 'bg-white dark:bg-slate-800 text-amber-600 dark:text-amber-400 shadow-xs'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              <Icon size={13} />
              <span className="hidden xl:inline">{opt.label}</span>
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={toggleTheme}
      data-testid="theme-toggle-btn"
      data-theme-mode={theme}
      data-resolved-theme={resolvedTheme}
      title={`${modeLabel} — ${ti('common.switchTo')} ${nextHint}`}
      aria-label={`${ti('common.toggleTheme')}: ${modeLabel}`}
      className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 inline-flex items-center gap-1.5 text-xs font-semibold transition-colors"
    >
      {theme === 'dark' ? (
        <Moon size={16} className="text-amber-400" />
      ) : theme === 'system' ? (
        <Monitor size={16} className="text-indigo-500 dark:text-indigo-400" />
      ) : (
        <Sun size={16} className="text-amber-500" />
      )}
      <span className="hidden sm:inline">{modeLabel}</span>
    </button>
  );
};

export default ThemeSwitcher;
