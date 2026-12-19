import React, { useState, useEffect, useContext, useCallback } from 'react';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import apiClient from '../api/client';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  LineChart, Line
} from 'recharts';
import {
  BarChart2, Search, Send, AlertTriangle, Award, AlertCircle, Percent,
  ShieldCheck, Lock, Info
} from 'lucide-react';

const TransparencyDashboard = () => {
  const { t, lang } = useContext(ThemeContext);
  const [data, setData] = useState([]);
  const [explanation, setExplanation] = useState(null);
  const [fileAnalytics, setFileAnalytics] = useState([]);
  const [fileAccessDenied, setFileAccessDenied] = useState(false);
  const [loading, setLoading] = useState(true);
  const [officeFilter, setOfficeFilter] = useState('');
  const [serviceFilter, setServiceFilter] = useState('');

  // NLQ file movement query states
  const [nlQuery, setNlQuery] = useState('');
  const [nlResponse, setNlResponse] = useState(null);
  const [nlLoading, setNlLoading] = useState(false);
  const [nlError, setNlError] = useState('');

  const { user } = useContext(AuthContext);
  const role = user?.role;
  const isAuthorizedForInternalAnalytics =
    role === 'OFFICER' || (role === 'ADMIN' && Boolean(user?.file_analytics_authorized));

  const fetchScores = useCallback(async () => {
    setLoading(true);
    try {
      const [scoresRes, explainRes] = await Promise.all([
        apiClient.get('/api/analytics/transparency'),
        apiClient.get('/api/analytics/transparency/explain'),
      ]);
      setData(scoresRes.data || []);
      setExplanation(explainRes.data || null);

      if (isAuthorizedForInternalAnalytics) {
        try {
          const fmRes = await apiClient.get('/api/analytics/file-movement');
          setFileAnalytics(fmRes.data || []);
          setFileAccessDenied(false);
        } catch {
          setFileAccessDenied(true);
        }
      }
    } catch (err) {
      console.error('Failed to fetch transparency scores:', err);
    } finally {
      setLoading(false);
    }
  }, [isAuthorizedForInternalAnalytics]);

  useEffect(() => {
    fetchScores();
  }, [fetchScores]);

  const handleNlQuerySubmit = async (e) => {
    e.preventDefault();
    if (!nlQuery.trim()) return;

    setNlLoading(true);
    setNlError('');
    setNlResponse(null);

    try {
      const res = await apiClient.post('/api/analytics/query', {
        query: nlQuery,
      });
      setNlResponse(res.data);
    } catch (err) {
      console.error(err);
      setNlError(t('Failed to process query. Try asking "Which property applications exceeded 15 days?".', 'ವಿಶ್ಲೇಷಣೆ ವಿಫಲವಾಗಿದೆ. "exceeded 15 days" ಎಂದು ಪ್ರಯತ್ನಿಸಿ.'));
    } finally {
      setNlLoading(false);
    }
  };

  const uniqueServices = [...new Set(data.map((d) => d.service_name))];

  const filteredData = data.filter((item) => {
    const matchOffice = item.office_name.toLowerCase().includes(officeFilter.toLowerCase());
    const matchService = !serviceFilter || item.service_name === serviceFilter;
    return matchOffice && matchService;
  });

  const avgRisk = filteredData.length ? (filteredData.reduce((acc, c) => acc + c.risk_score, 0) / filteredData.length).toFixed(1) : 0;
  const avgBreach = filteredData.length ? (filteredData.reduce((acc, c) => acc + c.breach_rate, 0) / filteredData.length).toFixed(1) : 0;
  const avgComp = filteredData.length ? (filteredData.reduce((acc, c) => acc + c.complaint_density, 0) / filteredData.length).toFixed(0) : 0;
  const avgDig = filteredData.length ? (filteredData.reduce((acc, c) => acc + c.digitization_gap, 0) / filteredData.length).toFixed(1) : 0;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
              {t('Transparency Diagnostic Dashboard', 'ಪಾರದರ್ಶಕತೆ ವಿಶ್ಲೇಷಣೆ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್')}
            </h2>
            <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400 uppercase tracking-wider">
              {t('Demonstration / Seeded Dataset', 'ಪ್ರದರ್ಶನ ಡೇಟಾಸೆಟ್')}
            </span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {t('Identify delay bottlenecks, check breach rates, and evaluate Transparency Risk Indices without defaming individuals.', 'ವಿಳಂಬದ ಕೊರತೆಗಳನ್ನು ಗುರುತಿಸಿ, ಉಲ್ಲಂಘನೆ ದರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಅಪಾಯದ ಸೂಚ್ಯಂಕಗಳನ್ನು ಲೆಕ್ಕಹಾಕಿ.')}
          </p>
        </div>
        <button
          onClick={fetchScores}
          className="px-4 py-2 border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 text-sm font-semibold rounded-xl transition-all"
        >
          {t('Refresh Analytics', 'ರಿಫ್ರೆಶ್ ಮಾಡಿ')}
        </button>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-6">
        {[
          { labelEn: 'Avg Risk Index (0-100)', labelKn: 'ಸರಾಸರಿ ಅಪಾಯ ಸೂಚ್ಯಂಕ', value: avgRisk, color: 'text-rose-500', icon: AlertTriangle },
          { labelEn: 'Avg Delay Breach Rate', labelKn: 'ವಿಳಂಬ ಉಲ್ಲಂಘನೆ ದರ', value: `${avgBreach}%`, color: 'text-amber-500', icon: Percent },
          { labelEn: 'Avg Complaint Density', labelKn: 'ಕುಂದುಕೊರತೆ ಸಾಂದ್ರತೆ', value: `${avgComp}/1k`, color: 'text-indigo-500', icon: BarChart2 },
          { labelEn: 'Digitization Gap Rate', labelKn: 'ಡಿಜಿಟಲೀಕರಣದ ಕೊರತೆ', value: `${avgDig}%`, color: 'text-blue-500', icon: Award }
        ].map((item, i) => {
          const Icon = item.icon;
          return (
            <div key={i} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 p-6 rounded-2xl shadow-sm space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">{t(item.labelEn, item.labelKn)}</span>
                <Icon size={18} className={item.color} />
              </div>
              <p className="text-2xl md:text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">{item.value}</p>
            </div>
          );
        })}
      </div>

      {/* Grounded Score Explanation Card */}
      {explanation && (
        <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-extrabold text-sm uppercase tracking-wider text-slate-900 dark:text-white flex items-center gap-2">
              <Info size={16} className="text-amber-500" />
              <span>{t('Computed Ranking Explanation', 'ಶ್ರೇಯಾಂಕ ವಿಶ್ಲೇಷಣೆ ವಿವರಣೆ')}</span>
            </h3>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-900 text-slate-500 uppercase">
              Source: {explanation.data_source_label}
            </span>
          </div>
          <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">
            {lang === 'kn' ? explanation.summary_kn : explanation.summary_en}
          </p>
          {explanation.top_risk_offices?.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {explanation.top_risk_offices.map((o, idx) => (
                <div key={idx} className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                  <div className="font-bold text-slate-900 dark:text-white">{o.office_name}</div>
                  <div className="text-amber-600 dark:text-amber-400 font-semibold">{o.service_name}</div>
                  <p className="text-slate-500 dark:text-slate-400">{o.explanation}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Natural Language Query Section */}
      <section className="bg-slate-900 text-white rounded-3xl p-6 md:p-8 border border-slate-800 shadow-xl space-y-6">
        <div className="space-y-1">
          <h3 className="text-lg font-bold text-amber-500 tracking-wide uppercase">
            {t('File Movement Natural Language Search', 'ಕಡತ ಚಲನೆ ನ್ಯಾಚುರಲ್ ಲ್ಯಾಂಗ್ವೇಜ್ ಹುಡುಕಾಟ')}
          </h3>
          <p className="text-xs text-slate-400">
            {t('Ask questions in plain English (using clearly labeled demonstration records). Example: "Which property applications exceeded 15 days?"', 'ಪ್ರದರ್ಶನ ದಾಖಲೆಗಳನ್ನು ಹುಡುಕಲು ಪ್ರಶ್ನೆ ಕೇಳಿ. ಉದಾ: "Which property applications exceeded 15 days?"')}
          </p>
        </div>

        <form onSubmit={handleNlQuerySubmit} className="flex gap-2 bg-slate-950 p-1.5 rounded-2xl border border-slate-800">
          <input
            type="text"
            required
            value={nlQuery}
            onChange={(e) => setNlQuery(e.target.value)}
            placeholder='Ask e.g., "Which property applications exceeded 15 days?"'
            className="flex-1 bg-transparent px-4 py-2.5 text-sm focus:outline-none placeholder-slate-600"
          />
          <button
            type="submit"
            disabled={nlLoading}
            className="px-5 py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-xl flex items-center gap-1.5 transition-all text-sm"
          >
            {nlLoading ? t('Querying...', 'ಹುಡುಕಲಾಗುತ್ತಿದೆ...') : <><Send size={16} /><span>{t('Query', 'ಪ್ರಶ್ನಿಸಿ')}</span></>}
          </button>
        </form>

        {nlError && (
          <div className="flex items-center gap-2 text-rose-400 text-xs font-semibold">
            <AlertCircle size={14} />
            <span>{nlError}</span>
          </div>
        )}

        {nlResponse && (
          <div className="bg-slate-950/80 rounded-2xl border border-slate-800 p-6 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold text-amber-500 uppercase tracking-widest">{t('AI Answer Explanation', 'ಎಐ ವಿವರಣೆ')}</span>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">
                {nlResponse.data_source_label}
              </span>
            </div>
            <p className="text-slate-200 text-sm leading-relaxed font-semibold">
              {lang === 'kn' ? nlResponse.answer_kn : nlResponse.answer_en}
            </p>

            {nlResponse.results && nlResponse.results.length > 0 && (
              <div className="overflow-x-auto rounded-xl border border-slate-800">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-900 text-slate-400 font-bold border-b border-slate-800">
                    <tr>
                      <th className="px-4 py-3">App Number</th>
                      <th className="px-4 py-3">Service</th>
                      <th className="px-4 py-3">Office</th>
                      <th className="px-4 py-3">Elapsed Days</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800 bg-slate-950/40 text-slate-300 font-medium">
                    {nlResponse.results.map((res, i) => (
                      <tr key={i} className="hover:bg-slate-900/40">
                        <td className="px-4 py-3 font-mono">{res.application_number}</td>
                        <td className="px-4 py-3">{res.service_name_en}</td>
                        <td className="px-4 py-3">{res.office_name}</td>
                        <td className="px-4 py-3 text-amber-500 font-bold">{res.elapsed_days} days</td>
                        <td className="px-4 py-3">{res.status || 'DELAYED'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Module C: Authorized File-Movement & Official-Step Analytics */}
      <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-3">
          <h3 className="font-extrabold text-sm uppercase tracking-wider text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck size={17} className="text-amber-500" />
            <span>{t('Module C: Authorized File-Movement & Step Analytics', 'ಮಾಡ್ಯೂಲ್ ಸಿ: ಅಧಿಕೃತ ಕಡತ ಚಲನೆ ವಿಶ್ಲೇಷಣೆ')}</span>
          </h3>
          <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-indigo-500/10 text-indigo-500 uppercase">
            {t('ADMIN / OFFICER RBAC | Demonstration Dataset', 'ಅಧಿಕೃತ ಪ್ರದರ್ಶನ ಡೇಟಾಸೆಟ್')}
          </span>
        </div>

        {!isAuthorizedForInternalAnalytics || fileAccessDenied ? (
          <div className="p-5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center gap-3 text-xs text-slate-600 dark:text-slate-400">
            <Lock size={18} className="text-amber-500 shrink-0" />
            <span>
              {t(
                'Internal file-movement step timelines, officer dwell-time bottlenecks, and discretionary-step records are restricted to authorized OFFICER and ADMIN accounts.',
                'ಆಂತರಿಕ ಕಡತ ಚಲನೆ ಮತ್ತು ಅಧಿಕಾರಿ ಹಂತದ ವಿಶ್ಲೇಷಣೆಯು ಅಧಿಕೃತ OFFICER ಮತ್ತು ADMIN ಖಾತೆಗಳಿಗೆ ಮಾತ್ರ ಸೀಮಿತವಾಗಿದೆ.'
              )}
            </span>
          </div>
        ) : (
          <div className="space-y-3">
            {fileAnalytics.map((rec) => (
              <div key={rec.record_id} className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-slate-900 dark:text-white">{rec.application_number}</span>
                    <span className="font-semibold text-amber-600 dark:text-amber-400">{rec.service_name}</span>
                    <span className="text-slate-400">• {rec.office_name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    {rec.anomaly_type && (
                      <span className="px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-500 font-bold text-[10px]">
                        {rec.anomaly_type}
                      </span>
                    )}
                    <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-400 font-bold text-[10px]">
                      {rec.elapsed_days}d / SLA {rec.sla_days}d ({rec.status})
                    </span>
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {(rec.stages || []).map((st, idx) => (
                    <div
                      key={idx}
                      className={`p-2.5 rounded-xl border text-[11px] ${
                        st.status === 'BOTTLENECK' || st.status === 'HOLD' || st.status === 'SKIPPED' || st.status === 'REORDERED'
                          ? 'border-rose-500/40 bg-rose-500/5'
                          : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950'
                      }`}
                    >
                      <div className="font-bold text-slate-800 dark:text-slate-200">{st.stage}</div>
                      <div className="text-slate-400">{st.officer_role}</div>
                      <div className="mt-1 flex items-center justify-between">
                        <span>Dwell: <strong>{st.dwell_days}d</strong> (exp {st.expected_days}d)</span>
                        {st.is_discretionary && (
                          <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-600 dark:text-amber-400 font-bold">
                            Discretionary
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Visualizations Row */}
      {loading ? (
        <div className="h-64 flex items-center justify-center text-slate-400 text-sm gap-2">
          <span className="w-6 h-6 border-2 border-amber-500 border-t-transparent rounded-full animate-spin"></span>
          <span>{t('Compiling regional graphics...', 'ಚಾರ್ಟ್ ಗಳನ್ನು ರಚಿಸಲಾಗುತ್ತಿದೆ...')}</span>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 p-6 rounded-3xl shadow-sm space-y-4">
            <h4 className="font-extrabold text-sm tracking-wider uppercase border-l-4 border-amber-500 pl-2 text-slate-900 dark:text-white">
              {t('Office Risk Index Comparison', 'ಕಚೇರಿ ಅಪಾಯ ಸೂಚ್ಯಂಕ ಹೋಲಿಕೆ')}
            </h4>
            <div className="h-72 w-full text-xs">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={filteredData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#cbd5e1" className="opacity-30" />
                  <XAxis dataKey="office_name" tickLine={false} axisLine={false} />
                  <YAxis tickLine={false} axisLine={false} />
                  <Tooltip cursor={{ fill: 'rgba(0,0,0,0.02)' }} />
                  <Legend />
                  <Bar dataKey="risk_score" name="Risk Index (0-100)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 p-6 rounded-3xl shadow-sm space-y-4">
            <h4 className="font-extrabold text-sm tracking-wider uppercase border-l-4 border-amber-500 pl-2 text-slate-900 dark:text-white">
              {t('Delay Rate & Digitization Discrepancies', 'ವಿಳಂಬ ದರ ಮತ್ತು ಡಿಜಿಟಲೀಕರಣ ವ್ಯತ್ಯಾಸಗಳು')}
            </h4>
            <div className="h-72 w-full text-xs">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={filteredData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#cbd5e1" className="opacity-30" />
                  <XAxis dataKey="office_name" tickLine={false} axisLine={false} />
                  <YAxis tickLine={false} axisLine={false} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="breach_rate" name="Breach Rate %" stroke="#ef4444" strokeWidth={2.5} activeDot={{ r: 6 }} />
                  <Line type="monotone" dataKey="digitization_gap" name="Digitization Gap %" stroke="#3b82f6" strokeWidth={2.5} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Structured data table */}
      <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl overflow-hidden shadow-sm">
        <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <h4 className="font-extrabold text-sm tracking-wider uppercase text-slate-900 dark:text-white">
            {t('Transparency Registry & Rankings', 'ಪಾರದರ್ಶಕತೆ ದಾಖಲಾತಿ ಮತ್ತು ಶ್ರೇಯಾಂಕಗಳು')}
          </h4>
          <div className="flex flex-wrap gap-3">
            <select
              value={serviceFilter}
              onChange={(e) => setServiceFilter(e.target.value)}
              className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900"
            >
              <option value="">{t('All Services', 'ಎಲ್ಲಾ ಸೇವೆಗಳು')}</option>
              {uniqueServices.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
            <div className="relative max-w-xs w-full sm:w-56">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={officeFilter}
                onChange={(e) => setOfficeFilter(e.target.value)}
                placeholder={t('Search by office name...', 'ಕಚೇರಿ ಹೆಸರಿನಿಂದ ಹುಡುಕಿ...')}
                className="w-full pl-9 pr-4 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 focus:outline-none focus:border-amber-500"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-900 text-slate-500 dark:text-slate-400 font-bold border-b border-slate-100 dark:border-slate-800 uppercase tracking-wider">
              <tr>
                <th className="px-6 py-4">{t('Office Name', 'ಕಚೇರಿ ಹೆಸರು')}</th>
                <th className="px-6 py-4">{t('Service Name', 'ಸೇವೆ ಹೆಸರು')}</th>
                <th className="px-6 py-4">{t('Breach Rate %', 'ವಿಳಂಬ ದರ %')}</th>
                <th className="px-6 py-4">{t('Complaint Density', 'ದೂರು ಸಾಂದ್ರತೆ')}</th>
                <th className="px-6 py-4">{t('Digitization Gap', 'ಡಿಜಿಟಲೀಕರಣದ ಕೊರತೆ')}</th>
                <th className="px-6 py-4 text-center">{t('Risk Score', 'ಅಪಾಯ ಸ್ಕೋರ್')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
              {filteredData.length === 0 ? (
                <tr>
                  <td colSpan="6" className="px-6 py-8 text-center text-slate-400 italic">
                    {t('No office matches this filter criteria.', 'ಯಾವುದೇ ಹೊಂದಾಣಿಕೆಯಾಗುವ ಕಚೇರಿ ಕಂಡುಬಂದಿಲ್ಲ.')}
                  </td>
                </tr>
              ) : (
                filteredData.map((row, i) => (
                  <tr key={i} className="hover:bg-slate-50/50 dark:hover:bg-slate-900/10 transition-colors">
                    <td className="px-6 py-4 font-semibold">{row.office_name}</td>
                    <td className="px-6 py-4">{row.service_name}</td>
                    <td className="px-6 py-4 text-rose-500 font-semibold">{row.breach_rate}%</td>
                    <td className="px-6 py-4">{row.complaint_density} / 1000</td>
                    <td className="px-6 py-4 text-blue-500 font-semibold">{row.digitization_gap}%</td>
                    <td className="px-6 py-4 text-center">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-extrabold ${
                        row.risk_score > 40 ? 'bg-rose-500/10 text-rose-500' :
                        row.risk_score > 20 ? 'bg-amber-500/10 text-amber-500' : 'bg-emerald-500/10 text-emerald-500'
                      }`}>
                        {row.risk_score}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};

export default TransparencyDashboard;
