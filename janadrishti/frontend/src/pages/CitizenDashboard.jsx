import React, { useEffect, useState, useContext } from 'react';
import { Link } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import { formatLocaleNumber } from '../i18n/languages';
import apiClient from '../api/client';
import {
  MessageSquare, Compass, Clock, FileWarning, Scale, SearchCheck,
  FolderHeart, FileCheck2, ArrowRight, BarChart3, ShieldCheck, Bell, Check, X
} from 'lucide-react';

const CitizenDashboard = () => {
  const { lang, ti } = useContext(ThemeContext);
  const { user } = useContext(AuthContext);
  const [summary, setSummary] = useState(null);
  const [grievancesCount, setGrievancesCount] = useState(0);
  const [rtiCount, setRtiCount] = useState(0);
  const [portalsCount, setPortalsCount] = useState(22);

  const loadSummary = async () => {
    try {
      const [dashRes, gRes, rRes, wRes] = await Promise.all([
        apiClient.get('/api/citizen/dashboard-summary').catch(() => ({ data: null })),
        apiClient.get('/api/grievances'),
        apiClient.get('/api/rti'),
        apiClient.get('/api/websites?official_only=true'),
      ]);
      setSummary(dashRes.data || null);
      setGrievancesCount((gRes.data || []).length);
      setRtiCount((rRes.data || []).length);
      setPortalsCount((wRes.data || []).length);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadSummary();
  }, []);

  const handleDismissReminder = async (id) => {
    try {
      await apiClient.post(`/api/citizen/reminders/${id}/dismiss`);
      loadSummary();
    } catch (err) {
      console.error(err);
    }
  };

  const handleCompleteReminder = async (id) => {
    try {
      await apiClient.post(`/api/citizen/reminders/${id}/complete`);
      loadSummary();
    } catch (err) {
      console.error(err);
    }
  };

  const cards = [
    {
      title: ti('nav.aiAssistant'),
      desc: ti('citizen.askAnythingPlaceholder'),
      to: '/citizen/assistant',
      icon: MessageSquare,
      color: 'text-amber-500 bg-amber-500/10',
    },
    {
      title: ti('nav.govtServices'),
      desc: ti('landing.statPortals'),
      to: '/citizen/services',
      icon: Compass,
      color: 'text-emerald-500 bg-emerald-500/10',
    },
    {
      title: ti('nav.sakalaChecker'),
      desc: ti('citizen.sakalaSubtitle'),
      to: '/citizen/sakala',
      icon: Clock,
      color: 'text-blue-500 bg-blue-500/10',
    },
    {
      title: ti('nav.complaintGenerator'),
      desc: ti('citizen.uploadSubmissionHint'),
      to: '/citizen/complaint-draft',
      icon: FileWarning,
      color: 'text-rose-500 bg-rose-500/10',
    },
    {
      title: ti('nav.rtiGenerator'),
      desc: ti('citizen.rtiVsComplaintHint'),
      to: '/citizen/rti-draft',
      icon: Scale,
      color: 'text-indigo-500 bg-indigo-500/10',
    },
    {
      title: ti('nav.applicationTracker'),
      desc: ti('common.liveApiDisclaimer'),
      to: '/citizen/applications',
      icon: SearchCheck,
      color: 'text-cyan-500 bg-cyan-500/10',
    },
    {
      title: ti('nav.myRtiApplications'),
      desc: ti('citizen.rtiVsComplaintHint'),
      to: '/citizen/rti-history',
      icon: FileCheck2,
      color: 'text-violet-500 bg-violet-500/10',
    },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-emerald-500">
            {ti('nav.citizenPortal')}
          </span>
          <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white">
            {ti('citizen.welcome')}, {user?.name || 'Citizen'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {ti('citizen.dashboardSubtitle')}
          </p>
        </div>
        <Link
          to="/citizen/transparency"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 text-xs font-bold"
        >
          <BarChart3 size={15} className="text-amber-500" />
          <span>{ti('nav.transparencyView')}</span>
        </Link>
      </div>

      {/* Live Citizen Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <Link to="/citizen/applications" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 flex items-center justify-between transition-colors">
          <div>
            <span className="text-xs font-bold uppercase text-slate-400">{ti('nav.applicationTracker')}</span>
            <p className="text-3xl font-extrabold mt-1">{formatLocaleNumber(summary?.applications?.active ?? 0, lang)}</p>
            {summary && (
              <p className="text-[11px] text-slate-500 mt-1">
                Overdue: <strong className="text-rose-500">{summary.applications?.overdue ?? 0}</strong> • Done: {summary.applications?.completed ?? 0}
              </p>
            )}
          </div>
          <SearchCheck size={24} className="text-cyan-500" />
        </Link>
        <Link to="/citizen/grievances" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 flex items-center justify-between transition-colors">
          <div>
            <span className="text-xs font-bold uppercase text-slate-400">{ti('nav.myGrievances')}</span>
            <p className="text-3xl font-extrabold mt-1">{formatLocaleNumber(summary?.grievances?.total ?? grievancesCount, lang)}</p>
            {summary && (
              <p className="text-[11px] text-slate-500 mt-1">
                Drafts: {summary.grievances?.drafts ?? 0} • Submitted: {summary.grievances?.submitted_reported ?? 0}
              </p>
            )}
          </div>
          <FolderHeart size={24} className="text-amber-500" />
        </Link>
        <Link to="/citizen/rti-history" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 flex items-center justify-between transition-colors">
          <div>
            <span className="text-xs font-bold uppercase text-slate-400">{ti('nav.myRtiApplications')}</span>
            <p className="text-3xl font-extrabold mt-1">{formatLocaleNumber(summary?.rti_requests?.total ?? rtiCount, lang)}</p>
            {summary && (
              <p className="text-[11px] text-slate-500 mt-1">
                Drafts: {summary.rti_requests?.drafts ?? 0} • Active: {summary.rti_requests?.active ?? 0}
              </p>
            )}
          </div>
          <Scale size={24} className="text-indigo-500" />
        </Link>
        <Link to="/citizen/services" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 flex items-center justify-between transition-colors">
          <div>
            <span className="text-xs font-bold uppercase text-slate-400">{ti('landing.statPortals')}</span>
            <p className="text-3xl font-extrabold mt-1">{formatLocaleNumber(portalsCount, lang)}</p>
            <p className="text-[11px] text-slate-500 mt-1">
              Consent: <strong className={summary?.consent_active ? 'text-emerald-500' : 'text-slate-400'}>{summary?.consent_active ? 'Granted' : 'Optional'}</strong>
            </p>
          </div>
          <ShieldCheck size={24} className="text-emerald-500" />
        </Link>
      </div>

      {/* In-App Deadlines & Follow-up Reminders */}
      {summary?.reminders && summary.reminders.length > 0 && (
        <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-extrabold uppercase tracking-wider flex items-center gap-2">
              <Bell size={16} className="text-amber-500" />
              <span>Active Deadlines &amp; In-App Reminders ({summary.reminders_count})</span>
            </h2>
            <span className="text-[11px] text-slate-400">In-app only (no SMS/email)</span>
          </div>
          <div className="space-y-2">
            {summary.reminders.map((rem) => (
              <div key={rem.reminder_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="space-y-0.5">
                  <div className="font-bold flex items-center gap-2">
                    <span>{rem.title}</span>
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${rem.is_statutory_deadline ? 'bg-amber-500/15 text-amber-600' : 'bg-blue-500/15 text-blue-600'}`}>
                      {rem.reminder_scope_label}
                    </span>
                  </div>
                  <p className="text-slate-500">{rem.message}</p>
                </div>
                <div className="flex items-center gap-1.5">
                  <button type="button" onClick={() => handleCompleteReminder(rem.reminder_id)} className="px-2 py-1 rounded-lg bg-emerald-600 text-white font-bold inline-flex items-center gap-1">
                    <Check size={12} /> Done
                  </button>
                  <button type="button" onClick={() => handleDismissReminder(rem.reminder_id)} className="px-2 py-1 rounded-lg bg-slate-200 dark:bg-slate-800 font-bold inline-flex items-center gap-1">
                    <X size={12} /> Dismiss
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Quick Citizen Workflows */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {cards.map((card, i) => {
          const Icon = card.icon;
          return (
            <Link
              key={i}
              to={card.to}
              className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 space-y-3 hover:border-amber-500 transition-all shadow-sm group"
            >
              <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${card.color}`}>
                <Icon size={22} />
              </div>
              <h3 className="font-bold text-base text-slate-900 dark:text-white">{card.title}</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed line-clamp-2">{card.desc}</p>
              <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-600 dark:text-amber-400 pt-1">
                <span>{ti('common.view')}</span>
                <ArrowRight size={13} className="rtl:rotate-180 group-hover:translate-x-1 transition-transform" />
              </span>
            </Link>
          );
        })}
      </div>
    </div>
  );
};

export default CitizenDashboard;
