import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { localizeDepartment, localizeServiceName } from '../i18n/localizeHelpers';
import { formatLocaleNumber } from '../i18n/languages';
import apiClient from '../api/client';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  Globe, Search, ExternalLink, ShieldCheck, Landmark, Clock,
  FileWarning, HelpCircle, MessageSquare
} from 'lucide-react';

const CitizenServices = () => {
  const { lang, ti } = useContext(ThemeContext);
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState('portals');
  const [websites, setWebsites] = useState([]);
  const [services, setServices] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchAll = async () => {
      setLoading(true);
      try {
        const [webRes, svcRes] = await Promise.all([
          apiClient.get('/api/websites?official_only=true'),
          apiClient.get('/api/citizen/sakala/services'),
        ]);
        setWebsites(webRes.data || []);
        setServices(svcRes.data || []);
      } catch (err) {
        setError(err.response?.data?.detail || 'Failed to load verified services and websites.');
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, []);

  const departments = [
    ...new Set([
      ...websites.map((w) => w.department).filter(Boolean),
      ...services.map((s) => s.department).filter(Boolean),
    ]),
  ];

  const filteredWebsites = websites.filter((w) => {
    const q = searchTerm.trim().toLowerCase();
    const matchQ = !q ||
      w.website_name?.toLowerCase().includes(q) ||
      (w.kannada_names || []).some((k) => k.toLowerCase().includes(q)) ||
      (w.description || '').toLowerCase().includes(q) ||
      (w.available_services || []).some((s) => s.toLowerCase().includes(q));
    const matchDept = !deptFilter || w.department === deptFilter;
    return matchQ && matchDept;
  });

  const filteredServices = services.filter((s) => {
    const q = searchTerm.trim().toLowerCase();
    const matchQ = !q ||
      s.service_name?.toLowerCase().includes(q) ||
      (s.service_name_kn || '').toLowerCase().includes(q) ||
      (s.department || '').toLowerCase().includes(q);
    const matchDept = !deptFilter || s.department === deptFilter;
    return matchQ && matchDept;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Globe className="text-blue-600" size={26} />
            <span>{ti('nav.govtServices')}</span>
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            {ti('landing.heroSubtitle')}
          </p>
        </div>
        <button
          type="button"
          onClick={() => navigate('/citizen/assistant')}
          className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold flex items-center gap-2 self-start"
        >
          <MessageSquare size={16} /> {ti('landing.startAssistantBtn')}
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Tabs + Filters */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setActiveTab('portals')}
              className={`px-4 py-2 rounded-xl text-xs font-semibold transition-colors ${
                activeTab === 'portals'
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300'
              }`}
            >
              {ti('landing.statPortals')} ({formatLocaleNumber(filteredWebsites.length, lang)})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('sakala')}
              className={`px-4 py-2 rounded-xl text-xs font-semibold transition-colors ${
                activeTab === 'sakala'
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300'
              }`}
            >
              {ti('landing.statServices')} ({formatLocaleNumber(filteredServices.length, lang)})
            </button>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1 min-w-0">
            <Search className="absolute start-3 top-2.5 text-slate-400" size={16} />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder={ti('services.searchPlaceholder')}
              className="w-full ps-9 pe-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
            />
          </div>
          <select
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
          >
            <option value="">{ti('sakala.allDepartments')}</option>
            {departments.map((d) => (
              <option key={d} value={d}>{localizeDepartment(ti, d)}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <div className="p-10 text-center text-sm text-slate-500">{ti('common.loading')}</div>
      ) : activeTab === 'portals' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredWebsites.map((site) => (
            <div key={site.slug} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 flex flex-col justify-between shadow-sm">
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">{site.website_name}</h3>
                    {site.kannada_names?.length > 0 && (
                      <p className="text-xs text-slate-500 dark:text-slate-400">{site.kannada_names[0]}</p>
                    )}
                  </div>
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300 shrink-0">
                    <ShieldCheck size={11} /> {ti('status.officiallyVerified')}
                  </span>
                </div>
                <p className="text-xs font-medium text-blue-600 dark:text-blue-400 flex items-center gap-1">
                  <Landmark size={12} /> {localizeDepartment(ti, site.department, ti('nav.govtServices'))}
                </p>
                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                  {site.description}
                </p>
                {site.available_services?.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-1">
                    {site.available_services.slice(0, 4).map((svc, idx) => (
                      <span key={idx} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-[10px] text-slate-700 dark:text-slate-300">
                        {localizeServiceName(ti, svc, '', lang)}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="pt-4 mt-4 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between">
                <span className="text-[11px] text-slate-400">
                  {ti('status.officiallyVerified')}: {site.verification_date || '2026'}
                </span>
                {isSafeExternalUrl(site.verified_url) && (
                  <a
                    href={site.verified_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold flex items-center gap-1"
                  >
                    {ti('citizen.openOfficialPortal')} <ExternalLink size={12} />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredServices.map((svc) => (
            <div key={svc.service_code} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-3 shadow-sm">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    {localizeServiceName(ti, svc.service_name, svc.service_name_kn, lang)}
                  </h3>
                  {svc.service_name_kn && lang !== 'kn' && (
                    <p className="text-xs text-slate-500 dark:text-slate-400">{svc.service_name_kn}</p>
                  )}
                </div>
                <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-900/30 dark:text-indigo-300 shrink-0">
                  {formatLocaleNumber(svc.statutory_days, lang)} {ti('common.workingDays')}
                </span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                <strong>{ti('complaint.department')}:</strong> {localizeDepartment(ti, svc.department)} • <strong>{ti('sakala.designatedOfficer')}</strong> {svc.designated_officer || ti('sakala.verifyPortal')}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                <strong>{ti('sakala.escalationPath')}</strong> {svc.escalation_procedure || ti('sakala.verifyPortal')}
              </p>
              <div className="pt-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => navigate('/citizen/sakala')}
                  className="px-3 py-1.5 rounded-lg bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300 text-xs font-semibold flex items-center gap-1"
                >
                  <Clock size={12} /> {ti('citizen.checkDeadlineBtn')}
                </button>
                <button
                  type="button"
                  onClick={() => navigate('/citizen/complaint-draft', {
                    state: { prefill: { department: svc.department, service_name: svc.service_name } },
                  })}
                  className="px-3 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-900/30 text-amber-800 dark:text-amber-300 text-xs font-semibold flex items-center gap-1"
                >
                  <FileWarning size={12} /> {ti('citizen.generateComplaintBtn')}
                </button>
                <button
                  type="button"
                  onClick={() => navigate('/citizen/rti-draft', {
                    state: { prefill: { department: svc.department, subject: `Status & File Movement of ${svc.service_name}` } },
                  })}
                  className="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 text-xs font-semibold flex items-center gap-1"
                >
                  <HelpCircle size={12} /> {ti('citizen.generateRtiBtn')}
                </button>
                {svc.official_url && isSafeExternalUrl(svc.official_url) && (
                  <a
                    href={svc.official_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold text-blue-600 dark:text-blue-400 flex items-center gap-1"
                  >
                    {ti('citizen.openOfficialPortal')} <ExternalLink size={12} />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default CitizenServices;
