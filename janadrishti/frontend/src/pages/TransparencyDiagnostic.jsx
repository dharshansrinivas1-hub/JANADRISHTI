import React, { useState, useEffect, useCallback, useContext } from 'react';
import { ThemeContext } from '../components/themeStore';
import apiClient from '../api/client';
import MarkdownMessage from '../components/MarkdownMessage';
import {
  Search, AlertTriangle, CheckCircle2, Info, Sparkles, Filter, Database, RefreshCw
} from 'lucide-react';

const TransparencyDiagnostic = () => {
  const { ti } = useContext(ThemeContext);

  const [filters, setFilters] = useState({
    department: '',
    district: '',
    office: '',
    service: '',
    issue_category: '',
    period: '2026-Q4',
    source_classification: 'SYNTHETIC_DEMONSTRATION',
  });
  const [data, setData] = useState(null);
  const [govCoverage, setGovCoverage] = useState(null);
  const [interventionMsg, setInterventionMsg] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchDiagnostic = useCallback(async (activeFilters = filters) => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams();
      Object.entries(activeFilters).forEach(([k, v]) => {
        if (v && v.trim()) params.set(k, v.trim());
      });
      const [res, asmRes] = await Promise.all([
        apiClient.get(`/api/analytics/diagnostic?${params.toString()}`),
        apiClient.get(`/api/governance/assessment?${params.toString()}`).catch(() => ({ data: null })),
      ]);
      setData(res.data);
      setGovCoverage(asmRes.data?.coverage || null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load Transparency Diagnostic findings.');
    } finally {
      setLoading(false);
    }
  }, [filters]);

  const handleProposeIntervention = async (finding) => {
    setInterventionMsg('');
    try {
      const res = await apiClient.post('/api/governance/interventions', {
        associated_findings: finding.title || finding.finding_category,
        proposed_intervention: finding.recommended_corrective_action,
        affected_office: finding.affected_department_or_service,
        affected_service: filters.service || null,
        baseline_period: filters.period || '2026-Q4',
        source_classification: filters.source_classification || 'SYNTHETIC_DEMONSTRATION',
      });
      setInterventionMsg(`Registered intervention ${res.data.intervention_code} (${res.data.review_status}) for oversight review.`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not propose governance intervention.');
    }
  };

  useEffect(() => {
    fetchDiagnostic({});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleApplyFilters = (e) => {
    e.preventDefault();
    fetchDiagnostic(filters);
  };

  const handleReset = () => {
    const empty = {
      department: '',
      district: '',
      office: '',
      service: '',
      issue_category: '',
      period: '2026-Q4',
      source_classification: 'SYNTHETIC_DEMONSTRATION',
    };
    setFilters(empty);
    fetchDiagnostic(empty);
  };

  const severityBadge = (sev) => {
    if (sev === 'High') return 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300';
    if (sev === 'Moderate') return 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300';
    return 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300';
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Search className="text-amber-600" size={26} />
            <span>{ti('oversight.diagnosticTitle')}</span>
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            {ti('oversight.diagnosticSubtitle')}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 self-start">
          {govCoverage && (
            <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300">
              Cross-Module Coverage: {govCoverage.evidence_coverage_pct}%
            </span>
          )}
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300">
            Source: {data?.data_source_label || 'demonstration_seed'}
          </span>
        </div>
      </div>

      {interventionMsg && (
        <div className="rounded-xl bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800 p-3 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
          {interventionMsg}
        </div>
      )}

      {/* Filters */}
      <form onSubmit={handleApplyFilters} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-4">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
          <Filter size={14} /> Diagnostic Investigation Filters
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-3">
          <select
            value={filters.period}
            onChange={(e) => setFilters({ ...filters, period: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          >
            <option value="2026-Q4">Period: 2026-Q4</option>
            <option value="2026-Q3">Period: 2026-Q3</option>
            <option value="2026">Annual: 2026</option>
          </select>
          <select
            value={filters.source_classification}
            onChange={(e) => setFilters({ ...filters, source_classification: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          >
            <option value="SYNTHETIC_DEMONSTRATION">Synthetic Demo</option>
            <option value="VERIFIED_PUBLIC_GOVERNMENT">Verified Public Govt</option>
            <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Authorized Internal</option>
            <option value="CONSENTED_CITIZEN_DATA">Consented Citizen</option>
          </select>
          <input
            type="text"
            value={filters.department}
            onChange={(e) => setFilters({ ...filters, department: e.target.value })}
            placeholder={ti('oversight.departmentPlaceholder')}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          />
          <input
            type="text"
            value={filters.district}
            onChange={(e) => setFilters({ ...filters, district: e.target.value })}
            placeholder={ti('oversight.districtPlaceholder')}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          />
          <input
            type="text"
            value={filters.office}
            onChange={(e) => setFilters({ ...filters, office: e.target.value })}
            placeholder={ti('oversight.officeNamePlaceholder')}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          />
          <input
            type="text"
            value={filters.service}
            onChange={(e) => setFilters({ ...filters, service: e.target.value })}
            placeholder={ti('oversight.govtServicePlaceholder')}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          />
          <select
            value={filters.issue_category}
            onChange={(e) => setFilters({ ...filters, issue_category: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          >
            <option value="">All Issue Categories</option>
            <option value="Service Delays & SLA Breaches">Service Delays & SLA Breaches</option>
            <option value="Complaint Intensity">Complaint Intensity</option>
            <option value="RTI Information Demand">RTI Information Demand</option>
            <option value="Digitization Gaps">Digitization Gaps</option>
            <option value="Processing Inconsistency">Processing Inconsistency</option>
            <option value="Data Completeness">Data Completeness</option>
          </select>
        </div>
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold flex items-center gap-1"
          >
            <RefreshCw size={13} /> {ti('common.reset')}
          </button>
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
          >
            {ti('oversight.runFiltersBtn')}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Completeness & Grounded AI Summary */}
      {data && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-3 shadow-sm">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Database size={16} className="text-indigo-600" /> Data Completeness & Scope
            </h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60">
                <p className="text-slate-500">Indicator Rows</p>
                <p className="text-lg font-bold text-slate-900 dark:text-white">{data.total_indicator_records}</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60">
                <p className="text-slate-500">Completeness</p>
                <p className="text-lg font-bold text-slate-900 dark:text-white">{data.data_completeness_pct}%</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60">
                <p className="text-slate-500">Missing Cells</p>
                <p className="text-lg font-bold text-amber-600">{data.missing_indicator_cells}</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60">
                <p className="text-slate-500">Anonymized Grievances</p>
                <p className="text-lg font-bold text-slate-900 dark:text-white">{data.anonymized_grievance_totals?.total_grievances ?? 0}</p>
              </div>
            </div>
            {(data.anonymized_grievance_totals?.by_service || []).length > 0 && (
              <div className="pt-2">
                <p className="text-[11px] font-semibold text-slate-500 uppercase mb-1.5">Recurring Services in Grievances</p>
                <div className="flex flex-wrap gap-1.5">
                  {data.anonymized_grievance_totals.by_service.map((s, idx) => (
                    <span key={idx} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-[11px] text-slate-700 dark:text-slate-200">
                      {s.name}: {s.count}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="lg:col-span-2 bg-gradient-to-br from-slate-900 to-slate-800 text-white rounded-2xl p-5 space-y-3 shadow-sm">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold flex items-center gap-2">
                <Sparkles size={16} className="text-amber-400" /> AI Diagnostic Synthesis (Grounded in Observed Data)
              </h3>
              <span className="text-[11px] text-slate-300">No corruption verdicts • Statistical patterns only</span>
            </div>
            <div className="text-sm text-slate-100 leading-relaxed prose prose-invert max-w-none">
              <MarkdownMessage content={data.ai_explanation || 'No summary generated.'} />
            </div>
            {(data.dominant_drivers_summary || []).length > 0 && (
              <div className="pt-2 border-t border-slate-700 flex flex-wrap gap-2 text-[11px]">
                <span className="font-bold text-amber-300">Dominant Drivers:</span>
                {data.dominant_drivers_summary.map((d) => (
                  <span key={d.indicator} className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-200">
                    {d.indicator.replace('_', ' ')}: {d.office_count} office-service(s)
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Evidence-Based Upgrade Recommendations */}
      {data?.recommendations && data.recommendations.length > 0 && (
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-3 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Evidence-Based Transparency Upgrade Recommendations ({data.recommendations.length})
            </h2>
            <span className="text-[11px] text-slate-500">Qualitative prioritization only (financial ROI not fabricated)</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.recommendations.slice(0, 6).map((rec, idx) => (
              <div key={rec.rec_id || idx} className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2 font-bold text-slate-900 dark:text-white">
                  <span>{rec.title}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] ${rec.priority === 'High' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-800'}`}>
                    {rec.priority}
                  </span>
                </div>
                <p className="text-blue-600 dark:text-blue-400 font-semibold">{rec.affected_office} — {rec.affected_service}</p>
                <p className="text-slate-600 dark:text-slate-300">{rec.supporting_evidence}</p>
                <p className="text-emerald-700 dark:text-emerald-300"><strong>Objective:</strong> {rec.expected_objective}</p>
                <p className="text-[11px] text-slate-500">{rec.data_limitations}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Evidence-Backed Diagnostic Findings */}
      <div className="space-y-4">
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          Detected Issues & Corrective Recommendations ({data?.findings?.length ?? 0})
        </h2>

        {loading ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-10 text-center text-sm text-slate-500">
            Running diagnostic inspection...
          </div>
        ) : (data?.findings || []).length === 0 ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-10 text-center space-y-2">
            <CheckCircle2 className="mx-auto text-emerald-500" size={30} />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">No diagnostic issues matched the selected filters.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {data.findings.map((f, idx) => (
              <div key={idx} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AlertTriangle size={18} className={f.severity === 'High' ? 'text-red-600' : 'text-amber-500'} />
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">{f.identified_issue}</h3>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 dark:bg-indigo-900/30 dark:text-indigo-300">
                      {f.category}
                    </span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${severityBadge(f.severity)}`}>
                      Severity: {f.severity}
                    </span>
                  </div>
                </div>

                <p className="text-xs font-semibold text-blue-600 dark:text-blue-400">
                  Affected Scope: {f.affected_department_or_service} • Sample Records: {f.record_count}
                </p>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50 space-y-1">
                    <p className="font-bold text-slate-700 dark:text-slate-200">Observed Evidence & Pattern</p>
                    <p className="text-slate-600 dark:text-slate-300">{f.supporting_evidence}</p>
                    <p className="text-slate-500 dark:text-slate-400 italic">{f.observed_pattern}</p>
                  </div>
                  <div className="p-3 rounded-xl bg-amber-50/70 dark:bg-amber-900/15 space-y-1">
                    <p className="font-bold text-amber-900 dark:text-amber-300">Possible Contributing Factors (Hypotheses)</p>
                    <p className="text-amber-900/80 dark:text-amber-200">{f.possible_contributing_factors}</p>
                  </div>
                </div>

                <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2 pt-2 border-t border-slate-100 dark:border-slate-700 text-xs">
                  <div className="text-emerald-800 dark:text-emerald-300 font-medium">
                    <strong>Recommended Corrective Action:</strong> {f.recommended_corrective_action}
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <button
                      type="button"
                      onClick={() => handleProposeIntervention(f)}
                      className="px-2.5 py-1 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-[11px]"
                    >
                      Propose Intervention
                    </button>
                    <div className="text-slate-500 flex items-center gap-1">
                      <Info size={12} /> {f.data_limitations}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Phase 6 ML Insights Integration (Distinct from 5-Indicator Score) */}
      {data?.ml_insights && (
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-indigo-200 dark:border-indigo-900/50 p-5 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Sparkles size={16} className="text-indigo-500" /> Phase 6 Machine Learning Intelligence &amp; Anomaly Signals
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">{data.ml_insights.note}</p>
            </div>
            {data.ml_insights.active_model_version && (
              <span className="px-2.5 py-1 rounded-full bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 text-[11px] font-bold">
                Active Classifier: {data.ml_insights.active_model_version}
              </span>
            )}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-1.5">
              <p className="font-bold">Dominant ML Categories ({data.ml_insights.classified_complaints_count || 0})</p>
              {(data.ml_insights.dominant_ml_categories || []).length > 0 ? (
                data.ml_insights.dominant_ml_categories.map((c) => (
                  <div key={c.category} className="flex justify-between">
                    <span>{c.category.replace(/_/g, ' ')}</span>
                    <span className="font-mono font-bold">{c.count}</span>
                  </div>
                ))
              ) : (
                <p className="text-slate-400">Run complaint classification in Complaint Patterns or small-sample suppressed.</p>
              )}
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-1.5">
              <p className="font-bold">Semantic Complaint Clusters ({(data.ml_insights.semantic_clusters || []).length})</p>
              {(data.ml_insights.semantic_clusters || []).slice(0, 4).map((cl) => (
                <div key={cl.cluster_code} className="text-[11px] border-b border-slate-200 dark:border-slate-800 pb-1 last:border-0">
                  <span className="font-bold">{cl.cluster_code}</span> ({cl.member_count}): {cl.cluster_summary}
                </div>
              ))}
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-1.5">
              <p className="font-bold">Flagged Processing Anomalies ({(data.ml_insights.administrative_anomalies || []).length})</p>
              {(data.ml_insights.administrative_anomalies || []).slice(0, 4).map((a) => (
                <div key={a.anomaly_id} className="text-[11px] border-b border-slate-200 dark:border-slate-800 pb-1 last:border-0">
                  <span className="font-bold text-amber-600">{a.office_name}</span> ({a.service_name}): {a.observed_value}d vs {a.baseline_value}d
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Phase 7 Module C Aggregate Workflow Insights (Preserves 5-Indicator Index & Citizen Privacy) */}
      {data?.workflow_insights?.available && (
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-emerald-200 dark:border-emerald-900/50 p-5 space-y-3 shadow-sm text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Module C Aggregate File-Movement &amp; Rework Signals ({data.workflow_insights.reconstructed_files_total} journeys)
            </h2>
            <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold text-[11px]">
              Rework Rate: {data.workflow_insights.rework_share_pct}%
            </span>
          </div>
          <p className="text-slate-500">{data.workflow_insights.privacy_and_scope_note}</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {(data.workflow_insights.top_stage_durations || []).slice(0, 4).map((st, idx) => (
              <div key={idx} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 flex justify-between">
                <span><strong>{st.service_name}</strong> · {st.stage_id}</span>
                <span className="font-mono">Med {st.median_days}d | P90 {st.p90_days ?? 'N/A'}d (Pend {st.pending_count})</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default TransparencyDiagnostic;
