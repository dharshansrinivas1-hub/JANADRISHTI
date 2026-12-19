import React, { useState, useEffect, useContext } from 'react';
import { ThemeContext } from '../components/themeStore';
import apiClient from '../api/client';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
  LineChart, Line, Legend
} from 'recharts';
import {
  Scale, Sliders, Download, AlertCircle, BookOpen, CheckCircle2, HelpCircle
} from 'lucide-react';

const DEFAULT_WEIGHTS_PCT = {
  breach_rate: 30,
  complaint_density: 25,
  rti_pattern: 15,
  digitization_gap: 15,
  processing_variance: 15,
};

const TransparencyIndexPage = () => {
  const { ti } = useContext(ThemeContext);

  const [period, setPeriod] = useState('2026-Q4');
  const [sourceScope, setSourceScope] = useState('SYNTHETIC_DEMONSTRATION');
  const [weights, setWeights] = useState(DEFAULT_WEIGHTS_PCT);
  const [activeScope, setActiveScope] = useState('by_office');
  const [report, setReport] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [loading, setLoading] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [recomputingRaw, setRecomputingRaw] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const weightSum = Object.values(weights).reduce((acc, v) => acc + Number(v || 0), 0);

  const loadIndex = async (selectedPeriod = period, selectedSource = sourceScope) => {
    setLoading(true);
    setError('');
    try {
      const qs = `period=${encodeURIComponent(selectedPeriod)}&source_classification=${encodeURIComponent(selectedSource)}`;
      const prevP = selectedPeriod === '2026-Q4' ? '2026-Q3' : '2026-Q2';
      const [res, compRes] = await Promise.all([
        apiClient.get(`/api/analytics/index?${qs}`),
        apiClient.get(`/api/analytics/index/compare?${qs}&previous_period=${encodeURIComponent(prevP)}`).catch(() => ({ data: null })),
      ]);
      setReport(res.data);
      setComparison(compRes?.data || null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to compute Transparency Index.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIndex('2026-Q4', 'SYNTHETIC_DEMONSTRATION');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRawRecalculate = async () => {
    setRecomputingRaw(true);
    setError('');
    setNotice('');
    try {
      const res = await apiClient.post('/api/analytics/recalculate', {
        period_label: period,
        source_classification: sourceScope,
        force: true,
      });
      setNotice(
        `Raw pipeline (${res.data.status}): evaluated ${res.data.records_evaluated || 0} records across ${res.data.groups_computed || 0} Office × Service groups.`
      );
      await loadIndex(period, sourceScope);
    } catch (err) {
      setError(err.response?.data?.detail || 'Raw indicator recalculation failed.');
    } finally {
      setRecomputingRaw(false);
    }
  };

  const handleRecalculate = async (persistSnapshot = false) => {
    setError('');
    setNotice('');
    if (Math.abs(weightSum - 100) > 0.1) {
      setError(`Indicator weights must sum to 100%. Current sum is ${weightSum}%.`);
      return;
    }
    setCalculating(true);
    try {
      const res = await apiClient.post('/api/analytics/index/calculate', {
        weights,
        period,
        source_classification: sourceScope,
        persist_snapshot: persistSnapshot,
      });
      setReport(res.data);
      if (persistSnapshot) {
        setNotice(`Snapshot calculated and saved for ${period}.`);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Index calculation failed.');
    } finally {
      setCalculating(false);
    }
  };

  const handleExport = async (fmt) => {
    try {
      const res = await apiClient.get(
        `/api/analytics/index/export?format=${fmt}&period=${encodeURIComponent(period)}`,
        { responseType: 'blob' }
      );
      const blob = new Blob([res.data], { type: res.headers['content-type'] || 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Janadrishti_Transparency_Index_${period}.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || `Failed to export ${fmt.toUpperCase()}.`);
    }
  };

  const getBandBadge = (band) => {
    if (!band || band === 'Insufficient data') return 'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-300';
    if (band.includes('Critical')) return 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300';
    if (band.includes('High')) return 'bg-orange-100 text-orange-800 dark:bg-orange-900/40 dark:text-orange-300';
    if (band.includes('Elevated')) return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300';
    if (band.includes('Moderate')) return 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300';
    return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300';
  };

  const scopeRows = report ? (report[activeScope] || []) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Scale className="text-blue-600" size={26} />
            <span>{ti('oversight.indexTitle')}</span>
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            {ti('oversight.indexSubtitle')}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Data source classification"
            value={sourceScope}
            onChange={(e) => {
              setSourceScope(e.target.value);
              loadIndex(period, e.target.value);
            }}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-semibold"
          >
            <option value="SYNTHETIC_DEMONSTRATION">Scope: Synthetic Demo Data</option>
            <option value="VERIFIED_PUBLIC_GOVERNMENT">Scope: Verified Public Govt</option>
            <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Scope: Authorized Internal</option>
            <option value="CONSENTED_CITIZEN_DATA">Scope: Consented Citizen Data</option>
          </select>
          <select
            aria-label="Reporting period"
            value={period}
            onChange={(e) => {
              setPeriod(e.target.value);
              loadIndex(e.target.value, sourceScope);
            }}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-semibold"
          >
            <option value="2026-Q4">Period: 2026-Q4</option>
            <option value="2026-Q3">Period: 2026-Q3</option>
            <option value="2026">Annual: 2026</option>
            {(report?.available_periods || [])
              .filter((p) => !['2026-Q4', '2026-Q3', '2026'].includes(p))
              .map((p) => (
                <option key={p} value={p}>Period: {p}</option>
              ))}
          </select>
          <button
            type="button"
            disabled={recomputingRaw}
            onClick={handleRawRecalculate}
            className="px-3 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-bold disabled:opacity-50"
          >
            {recomputingRaw ? 'Recalculating...' : 'Run Raw Pipeline'}
          </button>
          <button type="button" onClick={() => handleExport('pdf')} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-semibold flex items-center gap-1">
            <Download size={13} /> PDF
          </button>
          <button type="button" onClick={() => handleExport('docx')} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-semibold flex items-center gap-1">
            <Download size={13} /> DOCX
          </button>
          <button type="button" onClick={() => handleExport('csv')} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-semibold flex items-center gap-1">
            <Download size={13} /> CSV
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300 flex items-center gap-2">
          <AlertCircle size={16} /> {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800 p-3 text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
          <CheckCircle2 size={16} /> {notice}
        </div>
      )}

      {report?.no_data && (
        <div className="rounded-xl bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 p-4 text-sm text-amber-800 dark:text-amber-300 flex items-center gap-2">
          <AlertCircle size={16} /> {report.message}
        </div>
      )}

      {/* Overall Index & Configurable Weight Model */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Overall Composite Score</span>
            <div className="flex items-center gap-1.5">
              {report?.config_version && (
                <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300">
                  {report.config_version}
                </span>
              )}
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200">
                {report?.data_source_label || 'synthetic_demonstration'}
              </span>
            </div>
          </div>

          <div className="flex items-baseline gap-3">
            <span className="text-5xl font-extrabold text-slate-900 dark:text-white">
              {loading ? '...' : report?.overall?.score ?? 'N/A'}
            </span>
            <span className="text-sm text-slate-500">/ 100</span>
            {report?.overall?.risk_classification && (
              <span className={`px-3 py-1 rounded-full text-xs font-bold ${getBandBadge(report.overall.risk_classification)}`}>
                {report.overall.risk_classification}
              </span>
            )}
          </div>

          <div className="grid grid-cols-3 gap-2.5 text-xs pt-2">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50">
              <p className="text-slate-500">Data Coverage</p>
              <p className="font-bold text-slate-900 dark:text-white">{report?.overall?.data_coverage_pct ?? 0}%</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50">
              <p className="text-slate-500">Confidence</p>
              <p className="font-bold text-slate-900 dark:text-white">{report?.overall?.confidence_level || '—'}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50">
              <p className="text-slate-500">Sample Size</p>
              <p className="font-bold text-slate-900 dark:text-white">n={report?.overall?.sample_size ?? 0}</p>
            </div>
          </div>

          {comparison?.comparable && (
            <div className="p-3 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 text-xs space-y-1">
              <div className="flex items-center justify-between font-bold text-indigo-800 dark:text-indigo-300">
                <span>Comparison vs {comparison.previous_period}</span>
                <span>{comparison.score_delta !== null ? `${comparison.score_delta >= 0 ? '+' : ''}${comparison.score_delta} pts` : 'N/A'}</span>
              </div>
              <p className="text-[11px] text-slate-600 dark:text-slate-300">
                Coverage delta: {comparison.coverage_delta >= 0 ? '+' : ''}{comparison.coverage_delta}% •{' '}
                {comparison.methodology_compatible ? 'Same config version' : 'Config versions differ'}
              </p>
            </div>
          )}

          {report?.overall?.contributions && (
            <div className="space-y-1.5 pt-2">
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">Weighted Contribution Breakdown</p>
              {Object.entries(report.overall.contributions).map(([k, val]) => (
                <div key={k} className="flex items-center justify-between text-xs">
                  <span className="text-slate-600 dark:text-slate-400 capitalize">{k.replace('_', ' ')}</span>
                  <span className="font-mono font-semibold text-slate-900 dark:text-white">
                    {val === null ? 'Missing (Re-normalized)' : `+${val} pts`}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Configurable Weights */}
        <div className="lg:col-span-7 bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Sliders size={16} className="text-blue-600" /> Configurable Scoring Weights (Must Sum to 100%)
            </h2>
            <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full ${
              Math.abs(weightSum - 100) <= 0.1
                ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300'
                : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300'
            }`}>
              Total: {weightSum}%
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {[
              { key: 'breach_rate', label: 'Sakala Deadline-Breach Rate' },
              { key: 'complaint_density', label: 'Normalized Complaint Density' },
              { key: 'rti_pattern', label: 'RTI File-Status Request Patterns' },
              { key: 'digitization_gap', label: 'Digitization Gaps' },
              { key: 'processing_variance', label: 'Processing-Time Variance' },
            ].map((item) => (
              <div key={item.key} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300">{item.label}</span>
                  <span className="font-mono font-bold text-blue-600">{weights[item.key]}%</span>
                </div>
                <input
                  aria-label={`${item.label} weight slider`}
                  type="range"
                  min={0}
                  max={60}
                  step={5}
                  value={weights[item.key]}
                  onChange={(e) => setWeights({ ...weights, [item.key]: Number(e.target.value) })}
                  className="w-full accent-blue-600"
                />
              </div>
            ))}
          </div>

          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setWeights(DEFAULT_WEIGHTS_PCT)}
              className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium"
            >
              Reset Default (30/25/15/15/15)
            </button>
            <button
              type="button"
              disabled={calculating}
              onClick={() => handleRecalculate(false)}
              className="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold disabled:opacity-50"
            >
              {calculating ? 'Calculating...' : 'Recalculate Index'}
            </button>
            <button
              type="button"
              disabled={calculating}
              onClick={() => handleRecalculate(true)}
              className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold disabled:opacity-50"
            >
              Save Snapshot
            </button>
          </div>
        </div>
      </div>

      {/* Charts: Scope Bar Chart & Historical Trend */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Breakdown Comparison</h3>
            <div className="flex gap-1">
              {[
                { key: 'by_office', label: 'Offices' },
                { key: 'by_department', label: 'Departments' },
                { key: 'by_district', label: 'Districts' },
                { key: 'by_service', label: 'Services' },
              ].map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setActiveScope(tab.key)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold ${
                    activeScope === tab.key
                      ? 'bg-blue-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={scopeRows.map((r) => ({
                  name: (r.office_name || r.name || '').slice(0, 18),
                  score: r.score || 0,
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="score" fill="#2563eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-4">Historical Index Trend</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={report?.historical_trends || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="overall_score" name="Overall Score" stroke="#2563eb" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Detailed Table for Active Scope */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 overflow-x-auto shadow-sm">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
              <th className="p-3.5 font-semibold">Entity ({activeScope.replace('by_', '')})</th>
              <th className="p-3.5 font-semibold">Index Score</th>
              <th className="p-3.5 font-semibold">Classification</th>
              <th className="p-3.5 font-semibold">Breach</th>
              <th className="p-3.5 font-semibold">Complaints</th>
              <th className="p-3.5 font-semibold">RTI Pattern</th>
              <th className="p-3.5 font-semibold">Dig. Gap</th>
              <th className="p-3.5 font-semibold">Variance</th>
              <th className="p-3.5 font-semibold">Coverage & Confidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-700">
            {scopeRows.map((row, idx) => (
              <tr key={idx} className="hover:bg-slate-50/70 dark:hover:bg-slate-700/30">
                <td className="p-3.5 font-semibold text-slate-900 dark:text-white">
                  {row.office_name || row.name}
                  {row.service_name && row.office_name ? (
                    <span className="block text-[11px] font-normal text-slate-500">{row.service_name} • {row.district}</span>
                  ) : null}
                </td>
                <td className="p-3.5 font-mono font-bold text-sm text-blue-600 dark:text-blue-400">
                  {row.score !== null ? row.score : 'Insufficient'}
                </td>
                <td className="p-3.5">
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${getBandBadge(row.risk_classification)}`}>
                    {row.risk_classification}
                  </span>
                  {row.is_provisional && (
                    <span className="ml-1 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 text-[10px] font-bold">
                      Provisional
                    </span>
                  )}
                </td>
                <td className="p-3.5 font-mono">
                  {row.raw_indicators?.breach_rate ?? 'Missing'}
                  {row.raw_values?.breach_rate?.raw_value !== null && row.raw_values?.breach_rate?.raw_value !== undefined && (
                    <span className="block text-[10px] text-slate-400">({row.raw_values.breach_rate.raw_value}%)</span>
                  )}
                </td>
                <td className="p-3.5 font-mono">
                  {row.raw_indicators?.complaint_density ?? 'Missing'}
                  {row.raw_values?.complaint_density?.raw_value !== null && row.raw_values?.complaint_density?.raw_value !== undefined && (
                    <span className="block text-[10px] text-slate-400">({row.raw_values.complaint_density.raw_value}/1k)</span>
                  )}
                </td>
                <td className="p-3.5 font-mono">
                  {row.raw_indicators?.rti_pattern === null ? (
                    <span className="text-amber-600 font-semibold">Missing</span>
                  ) : (
                    <>
                      {row.raw_indicators?.rti_pattern}
                      {row.raw_values?.rti_pattern?.raw_value !== null && row.raw_values?.rti_pattern?.raw_value !== undefined && (
                        <span className="block text-[10px] text-slate-400">({row.raw_values.rti_pattern.raw_value}%)</span>
                      )}
                    </>
                  )}
                </td>
                <td className="p-3.5 font-mono">
                  {row.raw_indicators?.digitization_gap ?? 'Missing'}
                  {row.raw_values?.digitization_gap?.raw_value !== null && row.raw_values?.digitization_gap?.raw_value !== undefined && (
                    <span className="block text-[10px] text-slate-400">({row.raw_values.digitization_gap.raw_value}%)</span>
                  )}
                </td>
                <td className="p-3.5 font-mono">
                  {row.raw_indicators?.processing_variance ?? 'Missing'}
                  {row.raw_values?.processing_variance?.raw_value !== null && row.raw_values?.processing_variance?.raw_value !== undefined && (
                    <span className="block text-[10px] text-slate-400">(CV {row.raw_values.processing_variance.raw_value}%)</span>
                  )}
                </td>
                <td className="p-3.5">
                  <span className="font-medium">{row.data_coverage_pct}%</span>
                  <span className="block text-[11px] text-slate-500">
                    {row.confidence_level} (n={row.sample_size})
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Methodology & Threshold Documentation */}
      {report?.methodology && (
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-2 text-xs text-slate-600 dark:text-slate-300 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <BookOpen size={16} className="text-indigo-600" /> Calculation Methodology & Missing-Data Policy
          </h3>
          <p>{report.methodology.description}</p>
          <p><strong>Normalization Profile:</strong> Fixed 0–100 threshold scaling across raw metrics (zero-filling of missing data prohibited).</p>
          <p><strong>Denominators:</strong> {report.methodology.denominators}</p>
          <p className="flex items-start gap-1.5 text-amber-800 dark:text-amber-300">
            <HelpCircle size={14} className="shrink-0 mt-0.5" />
            <span><strong>Missing Indicators Policy:</strong> {report.methodology.missing_data_handling} Minimum sample: {report.methodology.minimum_sample_requirement}</span>
          </p>
        </div>
      )}
    </div>
  );
};

export default TransparencyIndexPage;
