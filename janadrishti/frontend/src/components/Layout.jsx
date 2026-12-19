import React, { useContext, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ThemeContext } from './themeStore';
import { AuthContext } from '../context/authStore';
import GlobalLanguageSelector from './GlobalLanguageSelector';
import ThemeSwitcher from './ThemeSwitcher';
import {
  LogOut, Menu, X, Home, ArrowRight, ShieldCheck, PanelLeftClose, PanelLeftOpen
} from 'lucide-react';

const SIDEBAR_STORAGE_KEY = 'janadrishti_sidebar_collapsed';

const Layout = ({ children }) => {
  const { ti } = useContext(ThemeContext);
  const { user, logout } = useContext(AuthContext);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const navigate = useNavigate();

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      // Ignore storage failures cleanly
    }
  }, [collapsed]);

  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen]);

  const portalHome = user
    ? user.role === 'CITIZEN'
      ? '/citizen/dashboard'
      : user.role === 'ADMIN'
        ? '/admin/dashboard'
        : '/oversight/dashboard'
    : '/login';

  const portalLabel = user
    ? user.role === 'CITIZEN'
      ? ti('nav.openCitizenPortal')
      : user.role === 'ADMIN'
        ? ti('nav.openAdminPortal')
        : ti('nav.openOversightPortal')
    : ti('nav.loginRegister');

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleToggle = () => {
    const isMobile = typeof window !== 'undefined' && window.innerWidth < 768;
    if (isMobile) setMobileOpen((p) => !p);
    else setCollapsed((p) => !p);
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 flex transition-colors duration-200 overflow-x-clip">
      <a href="#main-content" className="skip-link">{ti('common.skipToContent')}</a>

      {mobileOpen && (
        <div
          role="presentation"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-slate-950/60 md:hidden"
        />
      )}

      <aside
        data-testid="public-sidebar"
        data-collapsed={collapsed ? 'true' : 'false'}
        className={`fixed inset-y-0 start-0 z-50 bg-slate-950 text-slate-100 flex flex-col border-e border-slate-800 transition-all duration-200 shrink-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full rtl:translate-x-full'
        } md:translate-x-0 md:rtl:translate-x-0 md:static ${collapsed ? 'w-64 md:w-20' : 'w-64'}`}
      >
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800 bg-slate-950">
          <div className={`flex items-center gap-2.5 ${collapsed ? 'md:mx-auto' : ''}`}>
            <div className="w-8 h-8 rounded-lg bg-amber-500 flex items-center justify-center font-bold text-slate-950 shrink-0">ಜ</div>
            <span className={`font-extrabold text-lg tracking-wider text-amber-500 truncate ${collapsed ? 'md:hidden' : 'inline'}`}>
              {ti('common.appName')}
            </span>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="md:hidden text-slate-400 hover:text-white"
            aria-label={ti('common.closeSidebar')}
          >
            <X size={20} />
          </button>
        </div>

        <nav className="flex-1 px-3 py-5 space-y-2">
          <Link
            to="/"
            onClick={() => setMobileOpen(false)}
            title={collapsed ? ti('nav.home') : undefined}
            className={`flex items-center gap-3 px-3.5 py-3 rounded-xl font-bold text-sm bg-amber-500 text-slate-950 shadow-lg ${
              collapsed ? 'md:justify-center md:px-2' : ''
            }`}
          >
            <Home size={18} className="shrink-0" />
            <span className={collapsed ? 'md:hidden' : 'inline'}>{ti('nav.home')}</span>
          </Link>

          {user && (
            <Link
              to={portalHome}
              onClick={() => setMobileOpen(false)}
              title={collapsed ? portalLabel : undefined}
              className={`flex items-center justify-between gap-2 px-3.5 py-3 rounded-xl font-semibold text-sm text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 hover:bg-emerald-500/20 ${
                collapsed ? 'md:justify-center md:px-2' : ''
              }`}
            >
              <span className={collapsed ? 'md:hidden' : 'inline'}>{portalLabel}</span>
              <ArrowRight size={15} className="rtl:rotate-180 shrink-0" />
            </Link>
          )}
        </nav>

        <div className="p-3 border-t border-slate-800 bg-slate-950 space-y-2">
          {user ? (
            <button
              type="button"
              onClick={handleLogout}
              title={collapsed ? ti('nav.logout') : undefined}
              className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl border border-rose-500/30 text-rose-400 hover:text-white hover:bg-rose-500 transition-all font-semibold text-sm"
            >
              <LogOut size={16} className="shrink-0" />
              <span className={collapsed ? 'md:hidden' : 'inline'}>{ti('nav.logout')}</span>
            </button>
          ) : (
            <Link
              to="/login"
              title={collapsed ? ti('nav.loginRegister') : undefined}
              className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl bg-amber-500 text-slate-950 hover:bg-amber-400 transition-all font-bold text-sm text-center"
            >
              <ShieldCheck size={16} className="shrink-0" />
              <span className={collapsed ? 'md:hidden' : 'inline'}>{ti('nav.loginRegister')}</span>
            </Link>
          )}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white dark:bg-slate-950 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3 px-4 md:px-6 sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleToggle}
              data-testid="sidebar-toggle-btn"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label={ti('common.toggleSidebar')}
            >
              <Menu size={19} className="md:hidden" />
              {collapsed ? (
                <PanelLeftOpen size={19} className="hidden md:block rtl:rotate-180" />
              ) : (
                <PanelLeftClose size={19} className="hidden md:block rtl:rotate-180" />
              )}
            </button>

            <div className="hidden sm:flex items-center gap-3 text-xs font-semibold text-slate-600 dark:text-slate-300">
              <span className="px-3 py-1.5 bg-slate-100 dark:bg-slate-900 rounded-full">
                {ti('common.tagline')}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 ms-auto">
            <GlobalLanguageSelector compact />
            <ThemeSwitcher />
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 p-4 md:p-8 overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  );
};

export default Layout;
