import React, { useState, useEffect, useCallback, useContext } from 'react';
import { Link } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import apiClient from '../api/client';
import {
  ShieldCheck, Search, Scale, Building2, Activity, GitCommit,
  AlertTriangle, Bot, ArrowRight, FileBarChart, Download, Layers, RefreshCw, PlusCircle
} from 'lucide-react';

const OversightDashboard = () => {
  const { ti, lang } = useContext(ThemeContext);
  const { user } = useContext(AuthContext);

  const [diagnostic, setDiagnostic] = useState(null);
  const [indexReport, setIndexReport] = useState(null);
  const [patterns, setPatterns] = useState(null);
  const [integrated, setIntegrated] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [interventions, setInterventions] = useState([]);
  const [govFilters, setGovFilters] = useState({
    office: '',
    service: '',
    department: '',
    period: '2026-Q4',
    source_classification: 'SYNTHETIC_DEMONSTRATION',
  });
  const [loading, setLoading] = useState(true);
  const [govBusy, setGovBusy] = useState(false);
  const [error, setError] = useState('');
  const [actionMsg, setActionMsg] = useState('');

  const loadIntegratedIntelligence = useCallback(async (f = govFilters) => {
    setGovBusy(true);
    try {
      const p = new URLSearchParams();
      if (f.office) p.set('office', f.office);
      if (f.service) p.set('service', f.service);
      if (f.department) p.set('department', f.department);
      if (f.period) p.set('period', f.period);
      if (f.source_classification) p.set('source_classification', f.source_classification);

      const basePeriod = f.period === '2026-Q3' ? '2026-Q2' : '2026-Q3';
      const cmpParams = new URLSearchParams(p);
      cmpParams.set('baseline_period', basePeriod);
      cmpParams.set('followup_period', f.period || '2026-Q4');

      const [asmRes, cmpRes, intRes] = await Promise.all([
        apiClient.get(`/api/governance/assessment?${p.toString()}`),
        apiClient.get(`/api/governance/compare?${cmpParams.toString()}`),
        apiClient.get('/api/governance/interventions'),
      ]);
      setIntegrated(asmRes.data);
      setComparison(cmpRes.data);
      setInterventions(intRes.data?.interventions || []);
    } catch (err) {
      setError((prev) => prev || err.response?.data?.detail || 'Failed to load integrated governance intelligence.');
    } finally {
      setGovBusy(false);
    }
  }, [govFilters]);

  useEffect(() => {
    const loadOverview = async () => {
      setLoading(true);
      try {
        const [diagRes, idxRes, patRes] = await Promise.all([
          apiClient.get('/api/analytics/diagnostic'),
          apiClient.get('/api/analytics/index'),
          apiClient.get('/api/analytics/complaint-patterns'),
        ]);
        setDiagnostic(diagRes.data);
        setIndexReport(idxRes.data);
        setPatterns(patRes.data);
      } catch (err) {
        setError(err.response?.data?.detail || 'Failed to load oversight metrics.');
      } finally {
        setLoading(false);
      }
    };
    loadOverview();
    loadIntegratedIntelligence(govFilters);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleExportGovernanceReport = async (format) => {
    setGovBusy(true);
    setActionMsg('');
    try {
      const res = await apiClient.post('/api/governance/reports/export', {
        title: 'Janadrishti Integrated Governance Intelligence Report',
        report_type: 'EXECUTIVE_TECHNICAL',
        format,
        office: govFilters.office || null,
        service: govFilters.service || null,
        department: govFilters.department || null,
        period: govFilters.period || '2026-Q4',
        baseline_period: govFilters.period === '2026-Q3' ? '2026-Q2' : '2026-Q3',
        followup_period: govFilters.period || '2026-Q4',
        source_classification: govFilters.source_classification || 'SYNTHETIC_DEMONSTRATION',
        language: lang === 'kn' ? 'Kannada' : 'English',
      }, { responseType: 'blob' });
      const blobUrl = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = `janadrishti_governance_report.${format}`;
      a.click();
      URL.revokeObjectURL(blobUrl);
      setActionMsg(`Exported evidence-backed ${format.toUpperCase()} Governance Intelligence Report.`);
    } catch (err) {
      setError(err.response?.data?.detail || `Failed to export ${format.toUpperCase()} report.`);
    } finally {
      setGovBusy(false);
    }
  };

  const handleProposeInterventionFromPriority = async (rec) => {
    setGovBusy(true);
    try {
      const res = await apiClient.post('/api/governance/interventions', {
        recommendation_ref: rec.recommendation_ref,
        associated_findings: `${rec.affected_office || 'Office'} / ${rec.affected_service || 'Service'} (Index: ${rec.risk_score ?? 'N/A'})`,
        proposed_intervention: rec.suggested_action,
        affected_office: rec.affected_office,
        affected_service: rec.affected_service,
        baseline_period: govFilters.period || '2026-Q4',
        source_classification: govFilters.source_classification || 'SYNTHETIC_DEMONSTRATION',
      });
      setInterventions((prev) => [res.data, ...prev]);
      setActionMsg(`Registered ${res.data.intervention_code} as PROPOSED for oversight review.`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not register intervention.');
    } finally {
      setGovBusy(false);
    }
  };

  const handleUpdateInterventionStatus = async (ivId, nextStatus) => {
    setGovBusy(true);
    try {
      const res = await apiClient.patch(`/api/governance/interventions/${ivId}`, {
        review_status: nextStatus,
        followup_period: govFilters.period || '2026-Q4',
      });
      setInterventions((prev) => prev.map((it) => (it.intervention_id === ivId ? res.data : it)));
      setActionMsg(`Updated ${res.data.intervention_code} status -> ${res.data.review_status}.`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update intervention.');
    } finally {
      setGovBusy(false);
    }
  };

  const overallScore = indexReport?.overall?.score;
  const riskClass = indexReport?.overall?.risk_classification || '—';
  const findingsCount = diagnostic?.findings?.length ?? 0;
  const highSeverityCount = (diagnostic?.findings || []).filter((f) => f.severity === 'High').length;

  const quickModules = [
    {
      title: 'Transparency Diagnostic',
      desc: 'Investigate delay patterns, digitization gaps, evidence cards & corrective recommendations.',
      to: '/oversight/transparency-diagnostic',
      icon: Search,
      color: 'text-amber-600 bg-amber-50 dark:bg-amber-900/20',
    },
    {
      title: 'Transparency Index',
      desc: 'Configurable weighted numerical scoring across offices, departments, districts & trends.',
      to: '/oversight/transparency-index',
      icon: Scale,
      color: 'text-blue-600 bg-blue-50 dark:bg-blue-900/20',
    },
    {
      title: 'Department Analytics',
      desc: 'Compare average risk scores, Sakala breach rates, and digitization gaps by department.',
      to: '/oversight/department-analytics',
      icon: Building2,
      color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-900/20',
    },
    {
      title: 'Complaint Patterns',
      desc: 'Aggregated & anonymized citizen grievance patterns protecting citizen identity.',
      to: '/oversight/complaint-patterns',
      icon: Activity,
      color: 'text-purple-600 bg-purple-50 dark:bg-purple-900/20',
    },
    {
      title: 'File-Movement Analytics',
      desc: 'Authorized officer-only stage dwell times and workflow anomaly tracking.',
      to: '/oversight/file-analytics',
      icon: GitCommit,
      color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-900/20',
    },
    {
      title: 'Bottleneck Detection',
      desc: 'Pinpoint reordered/held application steps and overloaded counters.',
      to: '/oversight/bottlenecks',
      icon: AlertTriangle,
      color: 'text-red-600 bg-red-50 dark:bg-red-900/20',
    },
    {
      title: 'Governance Analytics Assistant',
      desc: 'Ask natural-language questions over authorized transparency & workflow datasets.',
      to: '/oversight/analytics-assistant',
      icon: Bot,
      color: 'text-cyan-600 bg-cyan-50 dark:bg-cyan-900/20',
    },
    {
      title: 'Oversight Reports',
      desc: 'Export Transparency-Risk Index methodologies and summaries to PDF, DOCX, or CSV.',
      to: '/oversight/reports',
      icon: FileBarChart,
      color: 'text-slate-700 bg-slate-100 dark:bg-slate-700 dark:text-slate-200',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="text-emerald-600" size={26} />
            <span>{ti('nav.oversightDashboard')}</span>
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Signed in as <strong>{user?.name || 'Oversight Officer'}</strong> ({user?.role}) • File Analytics Clearance:{' '}
            <strong>{user?.file_analytics_authorized ? 'Authorized' : 'Standard Oversight Only'}</strong>
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
          <p className="text-xs font-semibold text-slate-500 uppercase">Overall Transparency Index</p>
          <p className="text-3xl font-extrabold text-slate-900 dark:text-white mt-1">
            {loading ? '...' : overallScore !== null && overallScore !== undefined ? `${overallScore} / 100` : 'N/A'}
          </p>
          <p className="text-xs font-medium text-blue-600 dark:text-blue-400 mt-1">{riskClass}</p>
        </div>
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
          <p className="text-xs font-semibold text-slate-500 uppercase">Diagnostic Findings</p>
          <p className="text-3xl font-extrabold text-slate-900 dark:text-white mt-1">{loading ? '...' : findingsCount}</p>
          <p className="text-xs text-amber-600 dark:text-amber-400 mt-1">{highSeverityCount} High-severity anomalies</p>
        </div>
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
          <p className="text-xs font-semibold text-slate-500 uppercase">Indicator Data Completeness</p>
          <p className="text-3xl font-extrabold text-slate-900 dark:text-white mt-1">
            {loading ? '...' : `${diagnostic?.data_completeness_pct ?? 0}%`}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {diagnostic?.missing_indicator_cells ?? 0} missing cell(s) flagged
          </p>
        </div>
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm">
          <p className="text-xs font-semibold text-slate-500 uppercase">Anonymized Grievances</p>
          <p className="text-3xl font-extrabold text-slate-900 dark:text-white mt-1">
            {loading ? '...' : patterns?.total_records ?? 0}
          </p>
          <p className="text-xs text-emerald-600 dark:text-emerald-400 mt-1">
            {patterns?.consented_anonymized_count ?? 0} consented for public pattern research
          </p>
        </div>
      </div>

      {/* Phase 8 Synchronized Cross-Module Filter Bar & Executive Actions */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Layers size={16} className="text-indigo-500" />
              <span>Phase 8 Integrated Cross-Module Governance Intelligence (A + B + C)</span>
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Strict office/service/period/source dimension alignment · Evidence Coverage:{' '}
              <strong>{integrated?.coverage?.evidence_coverage_pct ?? 0}%</strong>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleExportGovernanceReport('pdf')}
              disabled={govBusy}
              className="px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold inline-flex items-center gap-1.5 disabled:opacity-60"
            >
              <Download size={13} /> Export PDF Report
            </button>
            <button
              type="button"
              onClick={() => handleExportGovernanceReport('docx')}
              disabled={govBusy}
              className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-xs font-bold inline-flex items-center gap-1.5 disabled:opacity-60"
            >
              <Download size={13} /> Export DOCX
            </button>
          </div>
        </div>

        {actionMsg && (
          <div className="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-700 dark:text-emerald-300 text-xs font-semibold">
            {actionMsg}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadIntegratedIntelligence(govFilters);
          }}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs"
        >
          <input
            type="text"
            placeholder={ti('oversight.officePlaceholder')}
            value={govFilters.office}
            onChange={(e) => setGovFilters((p) => ({ ...p, office: e.target.value }))}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
          />
          <input
            type="text"
            placeholder={ti('oversight.servicePlaceholder')}
            value={govFilters.service}
            onChange={(e) => setGovFilters((p) => ({ ...p, service: e.target.value }))}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
          />
          <select
            aria-label="Reporting period"
            value={govFilters.period}
            onChange={(e) => setGovFilters((p) => ({ ...p, period: e.target.value }))}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
          >
            <option value="2026-Q4">2026-Q4</option>
            <option value="2026-Q3">2026-Q3</option>
            <option value="2026-Q2">2026-Q2</option>
          </select>
          <select
            aria-label="Dataset source classification"
            value={govFilters.source_classification}
            onChange={(e) => setGovFilters((p) => ({ ...p, source_classification: e.target.value }))}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
          >
            <option value="SYNTHETIC_DEMONSTRATION">Synthetic Demonstration</option>
            <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Authorized Internal Gov</option>
            <option value="VERIFIED_PUBLIC_GOVERNMENT">Verified Public Gov</option>
          </select>
          <button
            type="submit"
            disabled={govBusy}
            className="px-3 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold inline-flex items-center justify-center gap-1"
          >
            <RefreshCw size={13} className={govBusy ? 'animate-spin' : ''} /> {ti('common.filter')}
          </button>
          <button
            type="button"
            onClick={() => {
              const reset = {
                office: '',
                service: '',
                department: '',
                period: '2026-Q4',
                source_classification: 'SYNTHETIC_DEMONSTRATION',
              };
              setGovFilters(reset);
              loadIntegratedIntelligence(reset);
            }}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 font-semibold"
          >
            {ti('common.reset')}
          </button>
        </form>

        {integrated && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 text-xs">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-800 dark:text-slate-200">
                  Cross-Module Findings ({(integrated.findings || []).length})
                </span>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  integrated.coverage?.is_provisional
                    ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300'
                    : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300'
                }`}>
                  {integrated.coverage?.is_provisional ? 'Provisional Coverage' : 'Full Multi-Module Coverage'}
                </span>
              </div>
              {(integrated.findings || []).map((f) => (
                <div key={f.finding_id} className="p-2.5 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{f.title}</span>
                    <span className="text-[10px] font-mono text-indigo-600 dark:text-indigo-400">{f.relationship_type}</span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{f.summary}</p>
                </div>
              ))}
              {comparison?.status === 'COMPLETED' && (
                <div className="p-2.5 rounded-lg bg-indigo-50/70 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800/40">
                  <p className="font-bold text-indigo-900 dark:text-indigo-300 mb-1">
                    Period Delta ({comparison.baseline_period} → {comparison.followup_period})
                  </p>
                  <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                    {Object.entries(comparison.deltas || {}).slice(0, 4).map(([k, d]) => (
                      <div key={k}>
                        <span className="text-slate-500">{k.replace(/_/g, ' ')}:</span>{' '}
                        <strong>{d.baseline ?? '—'} → {d.followup ?? '—'}</strong>{' '}
                        {d.delta !== null && d.delta !== undefined && `(${d.delta > 0 ? `+${d.delta}` : d.delta})`}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-800 dark:text-slate-200">
                  Oversight Review Priorities &amp; Interventions ({interventions.length})
                </span>
                <span className="text-[10px] text-slate-400">Human approval required · No synthetic ROI</span>
              </div>
              {(integrated.prioritized_recommendations || []).slice(0, 2).map((rec) => (
                <div key={rec.recommendation_ref} className="p-2.5 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">#{rec.priority_rank} {rec.affected_office} — {rec.affected_service}</span>
                    <button
                      type="button"
                      onClick={() => handleProposeInterventionFromPriority(rec)}
                      className="px-2 py-0.5 rounded bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-[10px] inline-flex items-center gap-1"
                    >
                      <PlusCircle size={11} /> Propose Intervention
                    </button>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{rec.suggested_action}</p>
                </div>
              ))}
              {interventions.slice(0, 3).map((iv) => (
                <div key={iv.intervention_id} className="p-2 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-2 text-[11px]">
                  <div className="truncate">
                    <span className="font-mono font-bold">{iv.intervention_code}</span> · {iv.affected_office || 'Scoped'} ({iv.review_status})
                  </div>
                  {iv.review_status === 'PROPOSED' && (
                    <button
                      type="button"
                      onClick={() => handleUpdateInterventionStatus(iv.intervention_id, 'UNDER_REVIEW')}
                      className="px-2 py-0.5 rounded bg-blue-600 text-white font-semibold shrink-0"
                    >
                      Mark Under Review
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Module Navigation Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {quickModules.map((mod) => {
          const Icon = mod.icon;
          return (
            <Link
              key={mod.to}
              to={mod.to}
              className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 hover:border-blue-400 dark:hover:border-blue-500 transition-all shadow-sm flex flex-col justify-between group"
            >
              <div>
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center mb-3 ${mod.color}`}>
                  <Icon size={20} />
                </div>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white group-hover:text-blue-600 transition-colors">
                  {mod.title}
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1.5 leading-relaxed">
                  {mod.desc}
                </p>
              </div>
              <div className="pt-4 flex items-center text-xs font-semibold text-blue-600 dark:text-blue-400 gap-1">
                Open Module <ArrowRight size={13} className="group-hover:translate-x-0.5 transition-transform" />
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
};

export default OversightDashboard;
