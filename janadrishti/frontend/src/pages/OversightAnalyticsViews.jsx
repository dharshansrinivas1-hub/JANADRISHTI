import React, { useState, useEffect, useContext } from 'react';
import apiClient from '../api/client';
import { ThemeContext } from '../components/themeStore';
import { OversightComplaintMLSection, OversightAnomalyPanel } from '../components/OversightMLPanels';
import { OversightFileMovementIntelligencePanel, OversightBottleneckIntelligencePanel } from '../components/OversightWorkflowPanels';
import {
  Building2, MapPin, Layers, Activity, FileSearch, Cpu, GitCommit,
  AlertTriangle, FileBarChart, Download, Lock, ShieldCheck
} from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid
} from 'recharts';

const OversightAnalyticsViews = ({ mode = 'departments' }) => {
  const { ti } = useContext(ThemeContext);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [forbiddenMsg, setForbiddenMsg] = useState('');

  useEffect(() => {
    const loadView = async () => {
      setLoading(true);
      setError('');
      setForbiddenMsg('');
      try {
        if (mode === 'anomalies') {
          setData({});
          return;
        }
        const endpointMap = {
          departments: '/api/analytics/departments',
          offices: '/api/analytics/offices',
          services: '/api/analytics/services',
          patterns: '/api/analytics/complaint-patterns',
          'rti-patterns': '/api/analytics/rti-patterns',
          'digitization-gaps': '/api/analytics/digitization-gaps',
          'file-analytics': '/api/analytics/file-movement',
          bottlenecks: '/api/analytics/bottlenecks',
          reports: '/api/analytics/index',
        };
        const url = endpointMap[mode] || '/api/analytics/departments';
        const res = await apiClient.get(url);
        setData(res.data);
      } catch (err) {
        if (err.response?.status === 403) {
          setForbiddenMsg(err.response?.data?.detail || ti('oversight.clearanceRequired'));
        } else {
          setError(err.response?.data?.detail || ti('errors.networkError'));
        }
      } finally {
        setLoading(false);
      }
    };
    loadView();
  }, [mode, ti]);

  const downloadIndexExport = async (fmt) => {
    try {
      const res = await apiClient.get(`/api/analytics/index/export?format=${fmt}&period=2026-Q4`, {
        responseType: 'blob',
      });
      const blob = new Blob([res.data], { type: res.headers['content-type'] || 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Janadrishti_Oversight_Report.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || 'Report export failed.');
    }
  };

  if (loading) {
    return <div className="p-10 text-center text-sm text-slate-500">{ti('common.loading')}</div>;
  }

  if (forbiddenMsg) {
    return (
      <div className="bg-amber-50 dark:bg-amber-900/20 border border-amber-300 dark:border-amber-700 rounded-2xl p-8 text-center space-y-3">
        <Lock className="mx-auto text-amber-600" size={32} />
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">{ti('oversight.clearanceRequired')}</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300 max-w-lg mx-auto">{forbiddenMsg}</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-4 text-sm text-red-700 dark:text-red-300">
        {error}
      </div>
    );
  }

  if (mode === 'departments') {
    const depts = data?.departments || [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Building2 className="text-indigo-600" size={26} /> {ti('nav.departmentAnalytics')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Department average risk scores, Sakala SLA breach rates, and digitization gaps ({data?.data_source_label}).
          </p>
        </div>
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 h-72 shadow-sm">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={depts}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
              <XAxis dataKey="department" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="avg_risk_score" name="Avg Risk Score" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              <Bar dataKey="avg_breach_rate" name="Avg Breach Rate (%)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {depts.map((d, i) => (
            <div key={i} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
              <h3 className="font-bold text-slate-900 dark:text-white">{d.department}</h3>
              <p className="text-xs text-slate-500 mt-0.5">Highest risk office: {d.highest_risk_office} ({d.office_count} monitored)</p>
              <div className="grid grid-cols-3 gap-2 mt-3 text-xs">
                <div className="p-2 rounded bg-slate-50 dark:bg-slate-900/60">Risk: <strong>{d.avg_risk_score}</strong></div>
                <div className="p-2 rounded bg-slate-50 dark:bg-slate-900/60">Breach: <strong>{d.avg_breach_rate}%</strong></div>
                <div className="p-2 rounded bg-slate-50 dark:bg-slate-900/60">Dig Gap: <strong>{d.avg_digitization_gap}%</strong></div>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (mode === 'offices') {
    const offices = data?.offices || [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <MapPin className="text-indigo-600" size={26} /> {ti('nav.officeAnalytics')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Office-level normalized delay, complaint, digitization &amp; sample size benchmarks ({data?.data_source_label}).
          </p>
        </div>
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 overflow-x-auto shadow-sm">
          <table className="w-full text-xs text-left rtl:text-right">
            <thead className="bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-700">
              <tr>
                <th className="p-3.5">Office Name</th>
                <th className="p-3.5">District</th>
                <th className="p-3.5">Service</th>
                <th className="p-3.5">Breach</th>
                <th className="p-3.5">Complaints</th>
                <th className="p-3.5">RTI Pattern</th>
                <th className="p-3.5">Dig. Gap</th>
                <th className="p-3.5">Sample (n)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-700">
              {offices.map((o, idx) => (
                <tr key={idx}>
                  <td className="p-3.5 font-bold">{o.office_name}</td>
                  <td className="p-3.5">{o.district}</td>
                  <td className="p-3.5">{o.service_name}</td>
                  <td className="p-3.5 font-mono">{o.breach_rate_score ?? 'Missing'}</td>
                  <td className="p-3.5 font-mono">{o.complaint_density_score ?? 'Missing'}</td>
                  <td className="p-3.5 font-mono">{o.rti_pattern_score ?? 'Missing'}</td>
                  <td className="p-3.5 font-mono">{o.digitization_gap_score ?? 'Missing'}</td>
                  <td className="p-3.5 font-mono">{o.sample_size}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (mode === 'services') {
    const services = data?.services || [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Layers className="text-blue-600" size={26} /> {ti('nav.serviceAnalytics')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Sakala service-level SLA breach averages and processing variance ({data?.data_source_label}).
          </p>
        </div>
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 h-72 shadow-sm">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={services}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
              <XAxis dataKey="service_name" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="avg_breach_score" name="Avg Breach Indicator" fill="#2563eb" radius={[6, 6, 0, 0]} />
              <Bar dataKey="avg_processing_variance" name="Avg Processing Variance" fill="#f97316" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {services.map((s, i) => (
            <div key={i} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
              <h3 className="font-bold text-slate-900 dark:text-white">{s.service_name}</h3>
              <p className="text-xs text-slate-500">{s.department} • Offices: {s.offices_tracked} • Sample n={s.total_sample_size}</p>
              <div className="flex gap-3 mt-3 text-xs">
                <span className="px-2.5 py-1 rounded bg-blue-50 dark:bg-blue-900/20">Breach: <strong>{s.avg_breach_score ?? 'N/A'}</strong></span>
                <span className="px-2.5 py-1 rounded bg-orange-50 dark:bg-orange-900/20">Variance: <strong>{s.avg_processing_variance ?? 'N/A'}</strong></span>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (mode === 'rti-patterns') {
    const items = data?.office_rti_indicators || [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FileSearch className="text-indigo-600" size={26} /> {ti('nav.rtiPatterns')}
          </h1>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5">
            <h3 className="text-sm font-bold mb-2">Aggregated RTI Filings ({data?.total_rti_filings || 0})</h3>
            <div className="space-y-1.5 text-xs">
              {(data?.by_department || []).map((d, idx) => (
                <div key={idx} className="flex justify-between p-2 rounded bg-slate-50 dark:bg-slate-900/50">
                  <span>{d.department}</span>
                  <span className="font-bold">{d.count}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5">
            <h3 className="text-sm font-bold mb-2">Office RTI-File-Status Pattern Scores</h3>
            <div className="space-y-1.5 text-xs max-h-56 overflow-y-auto">
              {items.map((row, idx) => (
                <div key={idx} className="flex justify-between p-2 rounded bg-slate-50 dark:bg-slate-900/50">
                  <span>{row.office_name}</span>
                  <span className="font-mono font-bold">{row.rti_pattern_score ?? 'Missing'}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
        <OversightComplaintMLSection />
      </div>
    );
  }

  if (mode === 'anomalies') {
    return <OversightAnomalyPanel />;
  }

  if (mode === 'digitization-gaps') {
    const gaps = data?.gaps || [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="text-amber-600" size={26} /> {ti('nav.digitizationGaps')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Off-portal manual processing indicators and workflow digitization upgrade priorities ({data?.data_source_label}).
          </p>
        </div>
        <div className="space-y-3">
          {gaps.map((g, idx) => (
            <div key={idx} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-sm text-slate-900 dark:text-white">{g.office_name} ({g.district})</h3>
                <p className="text-xs text-slate-500">{g.department} • {g.service_name}</p>
                <p className="text-xs text-emerald-700 dark:text-emerald-400 mt-1">{g.recommendation}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="font-mono text-sm font-bold px-3 py-1 rounded-xl bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300">
                  Gap: {g.digitization_gap_score ?? 'N/A'}/100
                </span>
                <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-slate-100 dark:bg-slate-700">{g.priority}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (mode === 'patterns') {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Activity className="text-purple-600" size={26} /> {ti('nav.complaintPatterns')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">{data?.privacy_notice}</p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5">
            <h3 className="text-sm font-bold mb-3">By Grievance Status ({data?.total_records || 0} total)</h3>
            <div className="space-y-2 text-xs">
              {(data?.by_status || []).map((s, idx) => (
                <div key={idx} className="flex justify-between p-2 rounded bg-slate-50 dark:bg-slate-900/50">
                  <span>{s.status}</span>
                  <span className="font-bold">{s.count}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5">
            <h3 className="text-sm font-bold mb-3">By Affected Service</h3>
            <div className="space-y-2 text-xs">
              {(data?.by_service || []).map((s, idx) => (
                <div key={idx} className="flex justify-between p-2 rounded bg-slate-50 dark:bg-slate-900/50">
                  <span>{s.service_name}</span>
                  <span className="font-bold">{s.count}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
        <OversightComplaintMLSection />
      </div>
    );
  }

  if (mode === 'anomalies') {
    return <OversightAnomalyPanel />;
  }

  if (mode === 'file-analytics') {
    const records = Array.isArray(data) ? data : [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <GitCommit className="text-emerald-600" size={26} /> {ti('oversight.fileTimelineTitle')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Official workflow step sequences and dwell times from authorized workflow telemetry.
          </p>
        </div>
        <OversightFileMovementIntelligencePanel />
        <div className="space-y-4">
          {records.map((rec) => (
            <div key={rec.record_id} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 rtl-keep-ltr">
                    {rec.application_number}
                  </span>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1">
                    {rec.service_name} — {rec.office_name} ({rec.district})
                  </h3>
                </div>
                <div className="text-end text-xs">
                  <span className={`px-2.5 py-0.5 rounded-full font-bold ${
                    rec.status === 'DELAYED' ? 'bg-red-100 text-red-800' : 'bg-emerald-100 text-emerald-800'
                  }`}>
                    {rec.status} ({rec.elapsed_days}d / {rec.sla_days}d SLA)
                  </span>
                  {rec.anomaly_type && <p className="text-amber-600 font-semibold mt-1">Anomaly: {rec.anomaly_type}</p>}
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-xs">
                {(rec.stages || []).map((st, idx) => (
                  <div key={idx} className={`p-2.5 rounded-xl border ${
                    st.dwell_days > st.expected_days
                      ? 'border-red-300 bg-red-50/70 dark:bg-red-900/15'
                      : 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/40'
                  }`}>
                    <div className="flex items-center justify-between gap-1">
                      <p className="font-bold">{st.stage}</p>
                      {st.is_discretionary && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-700 dark:text-amber-300 text-[9px] font-bold">Discretionary</span>
                      )}
                    </div>
                    <p className="text-slate-500">{st.officer_role}</p>
                    <p className="mt-1 font-mono">Dwell: {st.dwell_days}d (Exp: {st.expected_days}d)</p>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (mode === 'bottlenecks') {
    const items = data?.bottlenecks || [];
    const heatmap = data?.stage_heatmap || [];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <AlertTriangle className="text-red-600" size={26} /> {ti('nav.bottlenecks')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Detected {data?.count || 0} flagged files with discretionary delays, skipped stages, or dwell-time overruns ({data?.data_source_label}).
          </p>
        </div>

        {/* Stage-Wise Bottleneck Heatmap */}
        {heatmap.length > 0 && (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-3 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">{ti('oversight.bottleneckHeatmapTitle')}</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
              {heatmap.map((h, i) => (
                <div key={i} className={`p-3.5 rounded-xl border ${
                  h.deviation_days >= 10
                    ? 'border-rose-400 bg-rose-500/10'
                    : h.deviation_days > 0
                      ? 'border-amber-400 bg-amber-500/10'
                      : 'border-emerald-300 bg-emerald-500/5'
                }`}>
                  <div className="flex justify-between items-center">
                    <span className="font-bold">{h.stage}</span>
                    {h.is_discretionary && <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-[10px] font-bold">Discretionary</span>}
                  </div>
                  <p className="text-slate-600 dark:text-slate-300 mt-1 font-mono">
                    Median: {h.median_dwell_days}d • Max: {h.max_dwell_days}d • Expected: {h.expected_days}d
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="space-y-4">
          {items.map((b, idx) => (
            <div key={idx} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  {b.application_number}: {b.service_name} ({b.office_name})
                </h3>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-red-100 text-red-700">
                  {b.anomaly_type || 'SLA Overrun'} ({b.elapsed_days}d / {b.sla_days}d)
                </span>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {(b.flagged_stages || []).map((st, sIdx) => (
                  <span key={sIdx} className="px-2.5 py-1 rounded-lg bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 text-xs">
                    {st.stage}: <strong>{st.dwell_days}d</strong> (Expected {st.expected_days}d) [{st.status}]
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>

        {(data?.process_recommendations || []).length > 0 && (
          <div className="bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800 rounded-2xl p-5 text-xs space-y-1.5">
            <p className="font-bold text-emerald-900 dark:text-emerald-200">Process Improvement Recommendations</p>
            {data.process_recommendations.map((rec, i) => (
              <p key={i} className="text-emerald-800 dark:text-emerald-300">• {rec}</p>
            ))}
          </div>
        )}
        <OversightBottleneckIntelligencePanel />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <FileBarChart className="text-blue-600" size={26} /> {ti('nav.reports')}
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
          Download official Oversight Transparency-Risk Index snapshots, methodology statements, and office rankings.
        </p>
      </div>
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-3">
          <ShieldCheck className="text-emerald-600" size={24} />
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Karnataka Transparency-Risk Index Report ({data?.period || '2026-Q4'})
            </h3>
            <p className="text-xs text-slate-500">
              Composite score ({data?.overall?.score ?? 'N/A'}), risk classification ({data?.overall?.risk_classification}), missing-data notes, and all office indicators.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3 pt-2">
          <button type="button" onClick={() => downloadIndexExport('pdf')} className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold flex items-center gap-1.5">
            <Download size={14} /> {ti('common.downloadPdf')}
          </button>
          <button type="button" onClick={() => downloadIndexExport('docx')} className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1.5">
            <Download size={14} /> {ti('common.downloadDocx')}
          </button>
          <button type="button" onClick={() => downloadIndexExport('csv')} className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold flex items-center gap-1.5">
            <Download size={14} /> {ti('common.downloadCsv')}
          </button>
        </div>
      </div>
    </div>
  );
};

export default OversightAnalyticsViews;
