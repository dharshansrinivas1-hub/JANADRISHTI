import React, { useCallback, useContext, useEffect, useState } from 'react';
import apiClient from '../api/client';
import { ThemeContext } from './themeStore';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  GitBranch,
  GitCommit,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export const OversightFileMovementIntelligencePanel = () => {
  const { ti } = useContext(ThemeContext);
  const [sourceScope, setSourceScope] = useState('SYNTHETIC_DEMONSTRATION');
  const [conformanceFilter, setConformanceFilter] = useState('');
  const [serviceFilter, setServiceFilter] = useState('');
  const [journeys, setJourneys] = useState([]);
  const [totalMatched, setTotalMatched] = useState(0);
  const [graph, setGraph] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  const loadWorkflowData = useCallback(async () => {
    try {
      const params = new URLSearchParams({ source_classification: sourceScope, limit: '40' });
      if (conformanceFilter) params.set('conformance_status', conformanceFilter);
      if (serviceFilter) params.set('service_name', serviceFilter);
      const gParams = new URLSearchParams({ source_classification: sourceScope });
      if (serviceFilter) gParams.set('service_name', serviceFilter);

      const [jRes, gRes] = await Promise.all([
        apiClient.get(`/api/workflow/journeys?${params.toString()}`),
        apiClient.get(`/api/workflow/process-graph?${gParams.toString()}`),
      ]);
      const list = jRes.data?.journeys || [];
      setJourneys(list);
      setTotalMatched(jRes.data?.total_matched || 0);
      setGraph(gRes.data || null);
      setSelectedFile((prev) => prev || list[0] || null);
    } catch {
      // Handled gracefully when no raw workflow events exist yet
    }
  }, [sourceScope, conformanceFilter, serviceFilter]);

  useEffect(() => {
    loadWorkflowData();
  }, [loadWorkflowData]);

  const handleRecalculate = async () => {
    setBusy(true);
    setMsg('');
    try {
      const res = await apiClient.post('/api/workflow/recalculate', {
        source_classification: sourceScope,
        force: true,
      });
      setMsg(
        `Reconstructed ${res.data?.summary?.files_reconstructed || 0} file journeys from ${res.data?.summary?.events_valid || 0} raw events (${res.data?.summary?.events_excluded_invalid || 0} invalid/duplicate excluded).`
      );
      await loadWorkflowData();
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Workflow recalculation failed.');
    } finally {
      setBusy(false);
    }
  };

  if (journeys.length === 0 && !graph?.nodes?.length) {
    return (
      <div className="bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 rounded-2xl p-5 text-xs flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-bold text-slate-800 dark:text-slate-100">
            Phase 7 Raw Workflow Process Mining ({sourceScope})
          </p>
          <p className="text-slate-500">
            No raw `WorkflowEvent` telemetry imported in this scope yet. Legacy historical demonstration records remain clearly marked above.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRecalculate}
          disabled={busy}
          className="px-3.5 py-2 rounded-xl bg-indigo-600 text-white font-semibold flex items-center gap-1.5"
        >
          <RefreshCw size={13} className={busy ? 'animate-spin' : ''} /> Scan Raw Workflow Events
        </button>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl border border-indigo-200 dark:border-indigo-900/50 p-5 space-y-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <GitBranch className="text-indigo-600" size={20} /> Phase 7 Raw File-Journey Reconstruction &amp; Process Mining
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Deterministic event sorting, calendar/working dwell times, historical version conformance, and directly-follows process discovery ({totalMatched} matched files).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={sourceScope}
            onChange={(e) => setSourceScope(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          >
            <option value="SYNTHETIC_DEMONSTRATION">Synthetic Workflow Dataset</option>
            <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Authorized Internal Government</option>
          </select>
          <select
            value={conformanceFilter}
            onChange={(e) => setConformanceFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          >
            <option value="">All Conformance Statuses</option>
            <option value="CONFORMANT">Conformant</option>
            <option value="APPROVED_EXCEPTION">Approved Exception</option>
            <option value="POTENTIAL_DEVIATION">Potential Deviation</option>
            <option value="INCOMPLETE_EVENT_LOG">Incomplete Event Log</option>
          </select>
          <input
            value={serviceFilter}
            onChange={(e) => setServiceFilter(e.target.value)}
            placeholder={ti('oversight.filterServicePlaceholder')}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          />
          <button
            type="button"
            onClick={handleRecalculate}
            disabled={busy}
            className="px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold flex items-center gap-1"
          >
            <RefreshCw size={12} className={busy ? 'animate-spin' : ''} /> Reconstruct
          </button>
        </div>
      </div>

      {msg && (
        <div className="p-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800 text-xs text-indigo-800 dark:text-indigo-200">
          {msg}
        </div>
      )}

      {/* Dynamic Process Graph Nodes + Observed Variants */}
      {graph && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-2">
            <div className="flex justify-between font-bold">
              <span>Discovered Directly-Follows Stage Transitions ({graph.edges?.length || 0} edges)</span>
              <span className="text-indigo-600">{graph.unique_variants_count} variants</span>
            </div>
            <div className="space-y-1.5 max-h-56 overflow-y-auto">
              {(graph.edges || []).slice(0, 12).map((ed, i) => (
                <div key={i} className="flex items-center justify-between p-2 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="font-mono">
                    {ed.source} -&gt; {ed.target}{' '}
                    {ed.is_rework_loop && <span className="ml-1 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[9px] font-bold">Rework</span>}
                  </span>
                  <span className="font-bold">{ed.frequency}x (med {ed.median_transition_days}d)</span>
                </div>
              ))}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-2">
            <span className="font-bold">Observed Stage Median Dwell Time (Days)</span>
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={(graph.nodes || []).slice(0, 8)}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="stage_id" tick={{ fontSize: 9 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="median_dwell_days" name="Median Dwell (d)" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* File Selector + Expected vs Observed Timeline */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
          <p className="font-bold text-slate-700 dark:text-slate-200">Reconstructed Files (Select to Inspect)</p>
          {journeys.slice(0, 20).map((j) => (
            <button
              key={j.file_ref_pseudo}
              type="button"
              onClick={() => setSelectedFile(j)}
              className={`w-full text-left p-2.5 rounded-xl border transition-colors ${
                selectedFile?.file_ref_pseudo === j.file_ref_pseudo
                  ? 'border-indigo-500 bg-indigo-50/50 dark:bg-indigo-900/20'
                  : 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/40'
              }`}
            >
              <div className="flex items-center justify-between font-bold">
                <span className="font-mono">{j.file_ref_pseudo}</span>
                <span className={`px-2 py-0.5 rounded-full text-[9px] ${
                  j.conformance_status === 'POTENTIAL_DEVIATION'
                    ? 'bg-red-100 text-red-700'
                    : j.conformance_status === 'APPROVED_EXCEPTION'
                    ? 'bg-blue-100 text-blue-700'
                    : 'bg-emerald-100 text-emerald-700'
                }`}>
                  {j.conformance_status}
                </span>
              </div>
              <p className="text-[11px] text-slate-500 mt-0.5">{j.service_name} • {j.total_elapsed_days}d • {j.completion_status}</p>
            </button>
          ))}
        </div>

        {selectedFile && (
          <div className="lg:col-span-2 p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-bold text-sm">{selectedFile.file_ref_pseudo} — {selectedFile.service_name}</h3>
                <p className="text-[11px] text-slate-500">
                  {selectedFile.office_name} • Workflow {selectedFile.workflow_code} (v{selectedFile.workflow_version}) • Priority {selectedFile.priority_category}
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full bg-indigo-100 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 font-bold text-[11px]">
                Elapsed {selectedFile.total_elapsed_days}d | Active {selectedFile.active_processing_days ?? 'Unavailable'}d
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px]">
              <div className="p-2.5 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <strong className="text-slate-500">Expected Mandatory Path:</strong>
                <p className="font-mono mt-0.5">{(selectedFile.conformance_findings?.expected_mandatory_stages || []).join(' -> ')}</p>
              </div>
              <div className="p-2.5 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <strong className="text-slate-500">Observed Path:</strong>
                <p className="font-mono mt-0.5">{(selectedFile.conformance_findings?.observed_stages || []).join(' -> ')}</p>
              </div>
            </div>

            {selectedFile.data_quality_notes && (
              <p className="text-[11px] text-amber-700 dark:text-amber-300 flex items-center gap-1">
                <AlertTriangle size={12} /> {selectedFile.data_quality_notes}
              </p>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {(selectedFile.stage_occurrences || []).map((o, idx) => (
                <div key={idx} className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-0.5">
                  <div className="flex justify-between font-bold">
                    <span>{o.stage_name} (#{o.occurrence_number})</span>
                    <span className={o.is_pending ? 'text-amber-600' : 'text-emerald-600'}>
                      {o.dwell_days}d {o.is_pending ? '(Open)' : ''}
                    </span>
                  </div>
                  <p className="text-[10px] text-slate-500">
                    Role: {o.officer_role} • Queue Wait: {o.queue_wait_days ?? 'N/A'}d • Hold: {o.is_hold ? (o.hold_type || 'Yes') : 'No'}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export const OversightBottleneckIntelligencePanel = () => {
  const { ti } = useContext(ThemeContext);
  const [sourceScope, setSourceScope] = useState('SYNTHETIC_DEMONSTRATION');
  const [serviceFilter, setServiceFilter] = useState('');
  const [officeFilter, setOfficeFilter] = useState('');
  const [heatmapDim, setHeatmapDim] = useState('office_x_stage');
  const [intel, setIntel] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadIntel = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ source_classification: sourceScope });
      if (serviceFilter) params.set('service_name', serviceFilter);
      if (officeFilter) params.set('office_name', officeFilter);
      const res = await apiClient.get(`/api/workflow/intelligence?${params.toString()}`);
      setIntel(res.data || null);
    } catch {
      setIntel(null);
    } finally {
      setLoading(false);
    }
  }, [sourceScope, serviceFilter, officeFilter]);

  useEffect(() => {
    loadIntel();
  }, [loadIntel]);

  if (loading && !intel) {
    return <div className="p-6 text-xs text-slate-500">Loading Module C bottleneck intelligence...</div>;
  }

  if (!intel || intel.no_data) {
    return (
      <div className="bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 rounded-2xl p-5 text-xs text-slate-500">
        {intel?.message || 'No raw workflow intelligence available for the selected scope yet.'}
      </div>
    );
  }

  const stageBn = intel.bottlenecks?.stage_bottlenecks || [];
  const fifo = intel.fifo_analysis || {};
  const heatRows = intel.heatmaps?.[heatmapDim] || [];
  const recs = intel.recommendations || [];
  const desks = intel.discretionary_and_desks?.desk_workloads || [];

  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl border border-amber-200 dark:border-amber-900/50 p-5 space-y-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldAlert className="text-amber-600" size={20} /> Phase 7 Data-Driven Bottleneck, Heatmap &amp; FIFO Intelligence
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Computed over {intel.journeys_count} reconstructed journeys ({intel.source_classification}). Distinct from Phase 6 global administrative anomalies.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <select
            value={sourceScope}
            onChange={(e) => setSourceScope(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          >
            <option value="SYNTHETIC_DEMONSTRATION">Synthetic Dataset</option>
            <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Authorized Internal Government</option>
          </select>
          <input
            value={serviceFilter}
            onChange={(e) => setServiceFilter(e.target.value)}
            placeholder={ti('oversight.filterServicePlaceholder')}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          />
          <input
            value={officeFilter}
            onChange={(e) => setOfficeFilter(e.target.value)}
            placeholder={ti('oversight.filterOfficePlaceholder')}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          />
        </div>
      </div>

      {/* Stage Bottleneck Cards + FIFO Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
        <div className="lg:col-span-2 space-y-2">
          <p className="font-bold">Persistent Stage Bottlenecks ({stageBn.length})</p>
          {stageBn.length === 0 ? (
            <p className="text-slate-500 flex items-center gap-1.5"><CheckCircle2 size={14} className="text-emerald-500" /> No persistent stage bottlenecks flagged in filtered cohort.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {stageBn.slice(0, 6).map((b, i) => (
                <div key={i} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 space-y-1">
                  <div className="flex justify-between font-bold">
                    <span>{b.service_name} — {b.stage_id}</span>
                    <span className="text-red-600">P90 {b.p90_dwell_days}d</span>
                  </div>
                  <p className="text-slate-500">
                    Median {b.median_dwell_days}d (Exp {b.expected_days ?? 'N/A'}d) • Pending {b.pending_count} • Rework {b.rework_rate_pct}% • n={b.sample_size}
                  </p>
                  <p className="text-[11px] text-emerald-700 dark:text-emerald-300">{b.recommended_action}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 space-y-2">
          <div className="font-bold flex items-center gap-1.5">
            <Clock size={14} className="text-amber-600" /> Queue &amp; FIFO Compliance
          </div>
          <p>Status: <strong>{fifo.status}</strong></p>
          <p>Queues Analyzed: <strong>{fifo.queues_analyzed || 0}</strong> • Potential Deviations: <strong className="text-amber-600">{fifo.potential_fifo_deviations || 0}</strong></p>
          {(fifo.findings || []).slice(0, 3).map((f, idx) => (
            <div key={idx} className="p-2 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[11px]">
              <strong>{f.office_name}</strong> ({f.stage_id}): {f.out_of_order_starts}/{f.queue_sample_size} out-of-order starts
            </div>
          ))}
          <p className="text-[10px] text-slate-400">{fifo.limitation}</p>
        </div>
      </div>

      {/* Multi-Dimensional Heatmap */}
      <div className="space-y-2 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-bold flex items-center gap-1.5"><Activity size={14} className="text-indigo-600" /> Calculated Workflow Heatmap</span>
          <select
            value={heatmapDim}
            onChange={(e) => setHeatmapDim(e.target.value)}
            className="px-3 py-1 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          >
            <option value="office_x_stage">Office × Stage</option>
            <option value="service_x_stage">Service × Stage</option>
            <option value="period_x_stage">Period × Stage</option>
            <option value="desk_x_stage">Pseudonymous Desk × Stage</option>
          </select>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 max-h-56 overflow-y-auto">
          {heatRows.slice(0, 16).map((cell, idx) => (
            <div key={idx} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700">
              <p className="font-bold truncate" title={cell.dimension}>{cell.dimension}</p>
              <p className="text-[10px] text-indigo-600 font-semibold">{cell.stage_id} (n={cell.sample_size})</p>
              {cell.is_suppressed ? (
                <p className="text-[10px] text-slate-400 italic">Suppressed (&lt; 3 privacy rule)</p>
              ) : (
                <p className="text-[11px] font-mono mt-0.5">
                  Med {cell.median_dwell_days}d | P90 {cell.p90_dwell_days ?? 'Unavailable'}d | Pend {cell.pending_count}
                </p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Evidence-Based Structured Recommendations & Pseudonymous Desk Guardrail */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        <div className="space-y-2">
          <p className="font-bold">Structured Governance Recommendations ({recs.length})</p>
          {recs.slice(0, 4).map((r) => (
            <div key={r.wf_rec_id} className="p-3 rounded-xl bg-emerald-50/50 dark:bg-emerald-900/15 border border-emerald-200 dark:border-emerald-800 space-y-1">
              <div className="flex justify-between font-bold">
                <span>{r.recommendation_type} ({r.stage_id})</span>
                <span>{r.priority}</span>
              </div>
              <p>{r.finding_summary}</p>
              <p className="text-[10px] text-slate-500"><strong>Objective:</strong> {r.expected_objective} • <strong>Limits:</strong> {r.data_limitations}</p>
            </div>
          ))}
        </div>
        <div className="space-y-2">
          <p className="font-bold flex items-center gap-1.5">
            <GitCommit size={14} className="text-slate-600" /> Pseudonymous Desk Workloads (Zero Officer Rankings)
          </p>
          <div className="space-y-1.5 max-h-52 overflow-y-auto">
            {desks.slice(0, 6).map((d) => (
              <div key={d.desk_role_pseudo} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 flex justify-between">
                <span><strong>{d.desk_role_pseudo}</strong> ({d.assigned_occurrences} assigned, {d.pending_count} pending)</span>
                <span className="font-mono">Med {d.median_dwell_days}d | Rework {d.rework_frequency_pct}%</span>
              </div>
            ))}
          </div>
          <p className="text-[10px] text-slate-400">{intel.discretionary_and_desks?.privacy_notice}</p>
        </div>
      </div>
    </div>
  );
};
