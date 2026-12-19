import React, { useContext, useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';
import { ThemeContext } from './themeStore';
import { AuthContext } from '../context/authStore';
import GlobalLanguageSelector from './GlobalLanguageSelector';
import ThemeSwitcher from './ThemeSwitcher';

const SIDEBAR_STORAGE_KEY = 'janadrishti_sidebar_collapsed';

/**
 * Unified reusable responsive sidebar shell used across Citizen, Oversight Officer,
 * and System Admin portals.
 * - Desktop/Tablet: expandable (w-72) & collapsible (w-20 with accessible tooltips), persisted in localStorage.
 * - Mobile (<md): full overlay drawer with click-outside backdrop and Escape key dismissal.
 * - Full LTR & RTL (start/end logical properties) compatibility.
 */
const PortalSidebarLayout = ({
  children,
  homePath,
  portalBadgeKey,
  portalTheme = 'amber', // amber | indigo | rose
  navItems = [],
  userInitialFallback = 'U',
  showModuleCBadge = false,
}) => {
  const { ti } = useContext(ThemeContext);
  const { user, logout } = useContext(AuthContext);
  const navigate = useNavigate();
  const location = useLocation();

  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      // Ignore storage quota errors cleanly
    }
  }, [collapsed]);

  // Close mobile drawer on route change
  useEffect(() => {
    setMobileDrawerOpen(false);
  }, [location.pathname]);

  // Close mobile drawer cleanly via Escape key
  useEffect(() => {
    if (!mobileDrawerOpen) return undefined;
    const onKeyDown = (evt) => {
      if (evt.key === 'Escape') {
        setMobileDrawerOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileDrawerOpen]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleSidebarToggle = () => {
    const isMobile = typeof window !== 'undefined' && window.innerWidth < 768;
    if (isMobile) {
      setMobileDrawerOpen((prev) => !prev);
    } else {
      setCollapsed((prev) => !prev);
    }
  };

  const badgeColors =
    portalTheme === 'indigo'
      ? 'text-indigo-400'
      : portalTheme === 'rose'
        ? 'text-rose-400'
        : 'text-emerald-400';

  const headerPillColors =
    portalTheme === 'indigo'
      ? 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300'
      : portalTheme === 'rose'
        ? 'bg-rose-500/10 text-rose-700 dark:text-rose-300'
        : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300';

  const activeNavClasses =
    portalTheme === 'indigo'
      ? 'bg-indigo-600 text-white font-bold shadow-lg shadow-indigo-500/20'
      : 'bg-amber-500 text-slate-950 font-bold shadow-lg shadow-amber-500/15';

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 flex transition-colors duration-200 overflow-x-clip">
      <a href="#main-content" className="skip-link">
        {ti('common.skipToContent')}
      </a>

      {/* Mobile overlay backdrop */}
      {mobileDrawerOpen && (
        <div
          role="presentation"
          data-testid="mobile-sidebar-backdrop"
          onClick={() => setMobileDrawerOpen(false)}
          className="fixed inset-0 z-40 bg-slate-950/60 backdrop-blur-[1px] md:hidden"
        />
      )}

      {/* Responsive Sidebar */}
      <aside
        data-testid="portal-sidebar"
        data-collapsed={collapsed ? 'true' : 'false'}
        aria-label={ti(portalBadgeKey)}
        className={`fixed inset-y-0 start-0 z-50 flex flex-col bg-slate-950 text-slate-100 border-e border-slate-800 transition-all duration-200 ease-in-out ${
          mobileDrawerOpen ? 'translate-x-0' : '-translate-x-full rtl:translate-x-full'
        } md:translate-x-0 md:rtl:translate-x-0 md:sticky md:top-0 md:h-screen shrink-0 ${
          collapsed ? 'w-72 md:w-20' : 'w-72'
        }`}
      >
        {/* Brand bar */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800 bg-slate-950 shrink-0">
          <Link
            to={homePath}
            title={ti('common.appName')}
            className={`flex items-center gap-2.5 min-w-0 ${collapsed ? 'md:mx-auto' : ''}`}
          >
            <div className="w-9 h-9 rounded-lg bg-amber-500 flex items-center justify-center font-bold text-slate-950 shrink-0">
              ಜ
            </div>
            <div className={`min-w-0 ${collapsed ? 'md:hidden' : 'block'}`}>
              <span className="font-extrabold text-base tracking-wide text-amber-500 block leading-none truncate">
                {ti('common.appName')}
              </span>
              <span className={`text-[10px] font-bold uppercase tracking-widest block truncate mt-0.5 ${badgeColors}`}>
                {ti(portalBadgeKey)}
              </span>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileDrawerOpen(false)}
            className="md:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            aria-label={ti('common.closeSidebar')}
          >
            <X size={20} />
          </button>
        </div>

        {/* User badge */}
        {user && (
          <div
            className={`p-3.5 border-b border-slate-800 bg-slate-900/60 flex items-center gap-3 ${
              collapsed ? 'md:justify-center md:px-2' : ''
            }`}
          >
            <div
              title={collapsed ? `${user.name} (${user.role})` : undefined}
              className="w-9 h-9 rounded-full bg-slate-800 flex items-center justify-center text-amber-400 font-bold uppercase shrink-0"
            >
              {user.name?.[0] || userInitialFallback}
            </div>
            <div className={`min-w-0 ${collapsed ? 'md:hidden' : 'block'}`}>
              <p className="font-semibold text-sm truncate text-white">{user.name}</p>
              <div className="flex items-center gap-1.5 mt-0.5 flex-wrap">
                <span className={`text-[10px] font-bold px-2 py-0.5 bg-slate-800 rounded-full rtl-keep-ltr ${badgeColors}`}>
                  {user.role}
                </span>
                {showModuleCBadge && user.file_analytics_authorized && (
                  <span className="text-[9px] text-emerald-400 font-bold px-1.5 py-0.5 bg-emerald-500/10 rounded-full">
                    {ti('nav.moduleCBadge')}
                  </span>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Navigation Links */}
        <nav className="flex-1 px-2.5 py-3.5 space-y-1 overflow-y-auto overflow-x-visible" aria-label={ti('common.sidebarNavigation')}>
          {navItems.map((item) => {
            const Icon = item.icon;
            const label = item.key ? ti(item.key) : item.label;
            const isActive =
              location.pathname === item.path ||
              (item.aliases && item.aliases.includes(location.pathname));

            return (
              <div key={item.path} className="relative group">
                <Link
                  to={item.path}
                  onClick={() => setMobileDrawerOpen(false)}
                  title={collapsed ? label : undefined}
                  aria-label={label}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-xl font-medium text-xs transition-all ${
                    collapsed ? 'md:justify-center md:px-2' : ''
                  } ${
                    isActive
                      ? activeNavClasses
                      : 'text-slate-300 hover:text-white hover:bg-slate-800/70'
                  }`}
                >
                  <Icon size={17} className="shrink-0" />
                  <span className={`truncate ${collapsed ? 'md:hidden' : 'inline'}`}>{label}</span>
                </Link>

                {/* Accessible tooltip in collapsed desktop mode */}
                {collapsed && (
                  <span
                    role="tooltip"
                    className="hidden md:block pointer-events-none opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity fixed z-50 whitespace-nowrap rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1 text-[11px] font-bold text-white shadow-lg ms-14 -mt-8"
                  >
                    {label}
                  </span>
                )}
              </div>
            );
          })}
        </nav>

        {/* Logout Footer */}
        <div className="p-3 border-t border-slate-800 bg-slate-950 shrink-0">
          <button
            type="button"
            onClick={handleLogout}
            title={collapsed ? ti('nav.logout') : undefined}
            aria-label={ti('nav.logout')}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl border border-rose-500/30 text-rose-400 hover:text-white hover:bg-rose-500 transition-all font-semibold text-xs ${
              collapsed ? 'md:justify-center md:px-2' : 'justify-start'
            }`}
          >
            <LogOut size={16} className="shrink-0" />
            <span className={collapsed ? 'md:hidden' : 'inline'}>{ti('nav.logout')}</span>
          </button>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white dark:bg-slate-950 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3 px-4 md:px-6 sticky top-0 z-30 transition-colors">
          <div className="flex items-center gap-3">
            {/* Desktop + Mobile Unified Hamburger / Collapse Toggle */}
            <button
              type="button"
              onClick={handleSidebarToggle}
              data-testid="sidebar-toggle-btn"
              aria-label={ti('common.toggleSidebar')}
              aria-expanded={mobileDrawerOpen || !collapsed}
              title={ti('common.toggleSidebar')}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 inline-flex items-center justify-center transition-colors"
            >
              <Menu size={19} className="md:hidden" />
              {collapsed ? (
                <PanelLeftOpen size={19} className="hidden md:block rtl:rotate-180" />
              ) : (
                <PanelLeftClose size={19} className="hidden md:block rtl:rotate-180" />
              )}
            </button>

            <span className={`hidden sm:inline-flex items-center px-3 py-1 rounded-full text-xs font-bold ${headerPillColors}`}>
              {ti(portalBadgeKey)}
            </span>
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

export default PortalSidebarLayout;
