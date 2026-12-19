import React, { useContext } from 'react';
import { Link } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { formatLocaleNumber } from '../i18n/languages';
import {
  FileText, ShieldCheck, Scale, BarChart3, ArrowRight,
  Layers, Award, HelpCircle
} from 'lucide-react';

const LandingPage = () => {
  const { lang, ti } = useContext(ThemeContext);

  const stats = [
    { value: formatLocaleNumber(11, lang), labelKey: 'landing.statServices', icon: FileText, color: 'text-blue-500' },
    { value: `${formatLocaleNumber(22, lang)}+`, labelKey: 'landing.statPortals', icon: ShieldCheck, color: 'text-emerald-500' },
    { value: formatLocaleNumber(25, lang), labelKey: 'landing.statRti', icon: Scale, color: 'text-amber-500' },
    { value: formatLocaleNumber(3, lang), labelKey: 'landing.statDelay', icon: Layers, color: 'text-indigo-500' },
  ];

  const features = [
    {
      titleKey: 'landing.moduleATitle',
      descKey: 'citizen.sakalaSubtitle',
      link: '/citizen/assistant',
      icon: HelpCircle,
      color: 'bg-blue-500/10 text-blue-600 dark:text-blue-400',
    },
    {
      titleKey: 'landing.moduleBTitle',
      descKey: 'oversight.diagnosticSubtitle',
      link: '/oversight/transparency-diagnostic',
      icon: Scale,
      color: 'bg-amber-500/10 text-amber-600 dark:text-amber-400',
    },
    {
      titleKey: 'landing.moduleCTitle',
      descKey: 'oversight.fileTimelineTitle',
      link: '/oversight/file-analytics',
      icon: BarChart3,
      color: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
    },
  ];

  return (
    <div className="space-y-12">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-3xl bg-slate-900 text-white p-8 md:p-16 border border-slate-800 shadow-2xl">
        <div className="absolute top-0 end-0 w-96 h-96 bg-amber-500/10 rounded-full blur-3xl -me-20 -mt-20" />
        <div className="absolute bottom-0 start-0 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl -ms-20 -mb-20" />

        <div className="relative max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-800 border border-slate-700 text-amber-400 text-xs font-semibold">
            <Award size={14} />
            <span>{ti('landing.heroBadge')}</span>
          </div>

          <h1 className="text-3xl md:text-5xl font-extrabold tracking-tight leading-tight">
            {ti('landing.heroTitle')}
          </h1>

          <p className="text-slate-300 text-base md:text-lg leading-relaxed max-w-2xl">
            {ti('landing.heroSubtitle')}
          </p>

          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to="/citizen/assistant"
              className="px-6 py-3 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-sm inline-flex items-center gap-2 shadow-lg"
            >
              <span>{ti('landing.startAssistantBtn')}</span>
              <ArrowRight size={16} className="rtl:rotate-180" />
            </Link>
            <Link
              to="/login"
              className="px-6 py-3 rounded-xl border border-slate-600 hover:border-amber-400 text-white font-semibold text-sm inline-flex items-center gap-2"
            >
              <span>{ti('landing.viewTransparencyBtn')}</span>
            </Link>
          </div>
        </div>
      </section>

      {/* Stats Grid */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((st, idx) => {
          const Icon = st.icon;
          return (
            <div key={idx} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500">{ti(st.labelKey)}</span>
                <Icon size={18} className={st.color} />
              </div>
              <p className="text-3xl font-extrabold mt-2 text-slate-900 dark:text-white">{st.value}</p>
            </div>
          );
        })}
      </section>

      {/* Modules Showcase */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {features.map((feat, idx) => {
          const Icon = feat.icon;
          return (
            <Link
              key={idx}
              to={feat.link}
              className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-3xl p-6 space-y-3 transition-all shadow-sm group"
            >
              <div className={`w-12 h-12 rounded-2xl flex items-center justify-center ${feat.color}`}>
                <Icon size={24} />
              </div>
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white group-hover:text-amber-500 transition-colors">
                {ti(feat.titleKey)}
              </h2>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                {ti(feat.descKey)}
              </p>
            </Link>
          );
        })}
      </section>

      <div className="rounded-2xl bg-slate-900/5 dark:bg-slate-800/40 border border-slate-200 dark:border-slate-800 p-4 text-xs text-slate-600 dark:text-slate-300 text-center">
        {ti('landing.privacyBanner')}
      </div>
    </div>
  );
};

export default LandingPage;
