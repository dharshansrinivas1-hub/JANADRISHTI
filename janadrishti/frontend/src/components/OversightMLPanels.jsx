import React, { useCallback, useContext, useEffect, useState } from 'react';
import apiClient from '../api/client';
import { ThemeContext } from './themeStore';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Layers,
  Play,
  Search,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export const OversightComplaintMLSection = () => {
  const { ti } = useContext(ThemeContext);
  const [sourceScope, setSourceScope] = useState('SYNTHETIC_DEMONSTRATION');
  const [clusterAlgo, setClusterAlgo] = useState('');
  const [clfData, setClfData] = useState(null);
  const [clusterData, setClusterData] = useState(null);
  const [emergingData, setEmergingData] = useState(null);
  const [simQuery, setSimQuery] = useState('');
  const [simResult, setSimResult] = useState(null);
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState('');
  const [editMap, setEditMap] = useState({});
  const [showDetailedML, setShowDetailedML] = useState(false);

  const loadExisting = useCallback(async () => {
    try {
      const [cRes, clRes, emRes] = await Promise.all([
        apiClient.get(`/api/ml/classifications?source_classification=${sourceScope}&limit=60`),
        apiClient.get(`/api/ml/clusters?source_classification=${sourceScope}`),
        apiClient.get(`/api/ml/emerging-patterns?source_classification=${sourceScope}`),
      ]);
      setClfData(cRes.data || null);
      setClusterData((prev) => ({
        ...(prev || {}),
        clusters: clRes.data?.clusters || [],
      }));
      setEmergingData(emRes.data || null);
    } catch {
      // Initial empty state handled gracefully
    }
  }, [sourceScope]);

  useEffect(() => {
    loadExisting();
  }, [loadExisting]);

  const handleRunClassify = async () => {
    setBusy('classify');
    setMsg('');
    try {
      const res = await apiClient.post('/api/ml/classify/complaints', {
        source_classification: sourceScope,
        confidence_threshold: 0.55,
      });
      setClfData({
        total_returned: res.data.classified_count,
        needs_review_count: res.data.needs_review_count,
        category_distribution: res.data.category_distribution,
        items: res.data.items,
      });
      setMsg(`Classified ${res.data.classified_count} anonymized records (${res.data.needs_review_count} flagged for human review).`);
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Classification run failed.');
    } finally {
      setBusy('');
    }
  };

  const handleRunCluster = async () => {
    setBusy('cluster');
    setMsg('');
    try {
      const res = await apiClient.post('/api/ml/clustering/run', {
        source_classification: sourceScope,
        algorithm: clusterAlgo || null,
      });
      setClusterData(res.data || null);
      setMsg(`Semantic clustering (${res.data?.selected_algorithm}) grouped ${res.data?.records_evaluated} records into ${res.data?.cluster_count} theme cluster(s).`);
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Clustering failed.');
    } finally {
      setBusy('');
    }
  };

  const handleSimilarity = async (e) => {
    e.preventDefault();
    if (!simQuery.trim()) return;
    setBusy('similarity');
    try {
      const res = await apiClient.post('/api/ml/similarity', {
        query_text: simQuery,
        source_classification: sourceScope,
      });
      setSimResult(res.data || null);
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Similarity search failed.');
    } finally {
      setBusy('');
    }
  };

  const handleHumanReview = async (classificationId, correctedCategory) => {
    try {
      await apiClient.patch(`/api/ml/classifications/${classificationId}/review`, {
        corrected_category: correctedCategory,
        review_notes: 'Reviewed by Oversight Officer in Complaint Intelligence',
      });
      setMsg(`Updated human verification for classification #${classificationId}.`);
      await loadExisting();
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Review update failed.');
    }
  };

  const catChartData = Object.entries(clfData?.category_distribution || {}).map(([name, count]) => ({
    category: name.replace(/_/g, ' '),
    count,
  }));

  const taxonomyList = clfData?.taxonomy || [
    'SERVICE_DELAY', 'REPEATED_OFFICE_VISITS', 'APPLICATION_STATUS_UNAVAILABLE',
    'UNEXPLAINED_REJECTION', 'DOCUMENT_VERIFICATION_ISSUE', 'TECHNICAL_PORTAL_ISSUE',
    'PROCEDURAL_COMPLEXITY', 'COMMUNICATION_GAP', 'SERVICE_ACCESSIBILITY',
    'MANUAL_PROCESS_DEPENDENCY', 'PAYMENT_OR_FEE_ISSUE', 'OTHER_ADMINISTRATIVE_ISSUE',
  ];

  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 space-y-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="text-indigo-600" size={20} /> Phase 6 ML Complaint Classification &amp; Semantic Clustering
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Automatically group similar issues, see top complaint categories, and spot rising service delays.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={sourceScope}
            onChange={(e) => setSourceScope(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
          >
            <option value="SYNTHETIC_DEMONSTRATION">Sample Dataset</option>
            <option value="CONSENTED_CITIZEN_DATA">Consented Citizen Records</option>
            <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Department Records</option>
          </select>
          <button
            type="button"
            onClick={handleRunClassify}
            disabled={busy !== ''}
            className="px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold flex items-center gap-1"
          >
            <Play size={12} /> {busy === 'classify' ? 'Classifying...' : 'Classify Issues'}
          </button>
          <button
            type="button"
            onClick={handleRunCluster}
            disabled={busy !== ''}
            className="px-3 py-1.5 rounded-xl bg-purple-600 hover:bg-purple-700 text-white font-semibold flex items-center gap-1"
          >
            <Layers size={12} /> {busy === 'cluster' ? 'Grouping...' : 'Group Topics'}
          </button>
          <button
            type="button"
            onClick={() => setShowDetailedML((v) => !v)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-semibold hover:bg-slate-50 dark:hover:bg-slate-900"
          >
            {showDetailedML ? 'Simple View' : 'Detailed Tools & Review'}
          </button>
        </div>
      </div>

      {/* Simple Summary KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
        <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700">
          <p className="text-slate-500 font-semibold">Classified Complaints</p>
          <p className="text-xl font-extrabold mt-0.5 text-slate-900 dark:text-white">{clfData?.total_returned || 0}</p>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700">
          <p className="text-slate-500 font-semibold">Needs Officer Check</p>
          <p className="text-xl font-extrabold mt-0.5 text-amber-600">{clfData?.needs_review_count || 0}</p>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700">
          <p className="text-slate-500 font-semibold">Similar Issue Groups</p>
          <p className="text-xl font-extrabold mt-0.5 text-indigo-600">{(clusterData?.clusters || []).length}</p>
        </div>
      </div>

      {msg && (
        <div className="p-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800 text-xs text-indigo-800 dark:text-indigo-200">
          {msg}
        </div>
      )}

      {/* Main Clean Chart + Top Topic Groups & Rising Trends */}
      <div className={`grid grid-cols-1 ${showDetailedML ? 'lg:grid-cols-2' : ''} gap-4`}>
        <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 space-y-2">
          <div className="flex items-center justify-between text-xs font-bold">
            <span>Issue Categories ({clfData?.total_returned || 0} records)</span>
          </div>
          <div className="h-56">
            {catChartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={catChartData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">
                Click &quot;Classify Issues&quot; to view the category breakdown.
              </div>
            )}
          </div>
        </div>

        {showDetailedML && (
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 space-y-2">
            <div className="flex items-center justify-between text-xs font-bold">
              <span>2D PCA Topic Map ({clusterData?.selected_algorithm || 'Auto'})</span>
              <select
                value={clusterAlgo}
                onChange={(e) => setClusterAlgo(e.target.value)}
                className="px-2 py-1 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700 text-[11px] font-normal"
              >
                <option value="">Auto Best Clustering</option>
                <option value="KMEANS">K-Means</option>
                <option value="DBSCAN">DBSCAN (Outliers)</option>
                <option value="AGGLOMERATIVE">Agglomerative</option>
              </select>
            </div>
            <div className="h-56">
              {(clusterData?.pca_points || []).length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis type="number" dataKey="x" name="PCA-1" tick={{ fontSize: 10 }} />
                    <YAxis type="number" dataKey="y" name="PCA-2" tick={{ fontSize: 10 }} />
                    <Tooltip cursor={{ strokeDasharray: '3 3' }} />
                    <Scatter name="Complaints" data={clusterData.pca_points} fill="#9333ea" />
                  </ScatterChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-slate-400">
                  Click &quot;Group Topics&quot; to plot clusters.
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Clusters & Emerging Patterns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        <div className="space-y-2">
          <h3 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
            <Layers size={14} className="text-purple-600" /> Topic Groups ({(clusterData?.clusters || []).length})
          </h3>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {(clusterData?.clusters || []).map((cl) => (
              <div key={cl.cluster_code} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-1">
                <div className="flex items-center justify-between font-bold">
                  <span>{cl.cluster_code} ({cl.member_count} issues)</span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300">
                    {cl.is_small_sample_suppressed ? 'Hidden (<3 records)' : `Match ${Math.round((cl.cohesion_score || 0) * 100)}%`}
                  </span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">{cl.cluster_summary}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-2">
          <h3 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
            <TrendingUp size={14} className="text-amber-600" /> Rising Trends
          </h3>
          <div className="space-y-1.5 max-h-60 overflow-y-auto">
            {(emergingData?.emerging_themes || []).slice(0, 6).map((t) => (
              <div key={t.category} className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700">
                <div>
                  <span className="font-bold">{t.category.replace(/_/g, ' ')}</span>
                  <p className="text-[10px] text-slate-500">{t.previous_period}: {t.previous_count} -&gt; {t.current_period}: {t.current_count}</p>
                </div>
                <span className={`font-mono font-bold ${t.growth_delta_pct > 0 ? 'text-red-600' : 'text-emerald-600'}`}>
                  {t.growth_delta_pct >= 0 ? '+' : ''}{t.growth_delta_pct}%
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Similarity Search & Officer Review Table (Hidden cleanly until expanded) */}
      {showDetailedML && (
        <>
          <form onSubmit={handleSimilarity} className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-2 text-xs">
            <div className="flex gap-2">
              <input
                type="text"
                value={simQuery}
                onChange={(e) => setSimQuery(e.target.value)}
                placeholder={ti('oversight.searchComplaintsPlaceholder')}
                className="flex-1 px-3 py-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700"
              />
              <button
                type="submit"
                disabled={busy === 'similarity'}
                className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-900 text-white font-semibold flex items-center gap-1"
              >
                <Search size={13} /> Find Similar Issues
              </button>
            </div>
            {simResult && (
              <div className="space-y-1 pt-1">
                <p className="text-[11px] text-slate-500">
                  Similar matches: <strong>{simResult.recurring_issue_count}</strong> • Close duplicates: <strong>{simResult.near_duplicate_flag_count}</strong>
                </p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {(simResult.matches || []).slice(0, 4).map((m) => (
                    <div key={m.grievance_ref_pseudo} className="p-2 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex justify-between">
                      <span>{m.grievance_ref_pseudo} ({m.service_name})</span>
                      <span className="font-mono font-bold">{Math.round((m.similarity_score || 0) * 100)}% match</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </form>

          {(clfData?.items || []).length > 0 && (
            <div className="overflow-x-auto border border-slate-200 dark:border-slate-700 rounded-xl">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="p-2.5">Ref</th>
                    <th className="p-2.5">Lang</th>
                    <th className="p-2.5">Category</th>
                    <th className="p-2.5">Confidence</th>
                    <th className="p-2.5">Status</th>
                    <th className="p-2.5">Update Category</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-700">
                  {clfData.items.slice(0, 15).map((item) => (
                    <tr key={item.classification_id}>
                      <td className="p-2.5 font-mono">{item.grievance_ref_pseudo}</td>
                      <td className="p-2.5 uppercase">{item.language}</td>
                      <td className="p-2.5 font-semibold">{item.human_corrected_category || item.predicted_category}</td>
                      <td className="p-2.5 font-mono">{(item.confidence_score * 100).toFixed(0)}%</td>
                      <td className="p-2.5">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          item.review_status === 'NEEDS_REVIEW'
                            ? 'bg-amber-100 text-amber-800'
                            : item.review_status.startsWith('HUMAN')
                            ? 'bg-blue-100 text-blue-800'
                            : 'bg-emerald-100 text-emerald-800'
                        }`}>
                          {item.review_status}
                        </span>
                      </td>
                      <td className="p-2.5 flex items-center gap-1.5">
                        <select
                          value={editMap[item.classification_id] || item.human_corrected_category || item.predicted_category}
                          onChange={(e) => setEditMap((p) => ({ ...p, [item.classification_id]: e.target.value }))}
                          className="px-2 py-1 rounded bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-[11px]"
                        >
                          {taxonomyList.map((t) => (
                            <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>
                          ))}
                        </select>
                        <button
                          type="button"
                          onClick={() => handleHumanReview(item.classification_id, editMap[item.classification_id] || item.predicted_category)}
                          className="px-2 py-1 rounded bg-indigo-600 text-white text-[11px] font-semibold"
                        >
                          Save
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export const OversightAnomalyPanel = () => {
  const { ti } = useContext(ThemeContext);
  const [sourceScope, setSourceScope] = useState('SYNTHETIC_DEMONSTRATION');
  const [officeFilter, setOfficeFilter] = useState('');
  const [serviceFilter, setServiceFilter] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [anomalies, setAnomalies] = useState([]);
  const [summary, setSummary] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadAnomalies = useCallback(async () => {
    try {
      const params = new URLSearchParams({ source_classification: sourceScope });
      if (officeFilter) params.set('office_name', officeFilter);
      if (serviceFilter) params.set('service_name', serviceFilter);
      if (methodFilter) params.set('method', methodFilter);
      const res = await apiClient.get(`/api/ml/anomalies?${params.toString()}`);
      setAnomalies(res.data?.anomalies || []);
    } catch {
      // handled cleanly
    }
  }, [sourceScope, officeFilter, serviceFilter, methodFilter]);

  useEffect(() => {
    loadAnomalies();
  }, [loadAnomalies]);

  const handleRunDetection = async () => {
    setBusy(true);
    try {
      const res = await apiClient.post('/api/ml/anomalies/run', {
        source_classification: sourceScope,
      });
      setAnomalies(res.data?.anomalies || []);
      setSummary(res.data?.summary || null);
    } finally {
      setBusy(false);
    }
  };

  const updateAnomalyStatus = async (anomalyId, reviewStatus) => {
    await apiClient.patch(`/api/ml/anomalies/${anomalyId}/review`, { review_status: reviewStatus });
    await loadAnomalies();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldAlert className="text-amber-600" size={26} /> Anomaly Intelligence &amp; Outlier Review
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Service-normalized Isolation Forest, IQR, Modified Robust Z-Score (MAD), and 90th-percentile screening. Statistical flags require administrative review and never accuse staff.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRunDetection}
          disabled={busy}
          className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Activity size={14} /> {busy ? 'Scanning...' : 'Run Anomaly Screening'}
        </button>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
        <select
          value={sourceScope}
          onChange={(e) => setSourceScope(e.target.value)}
          className="px-3 py-2 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
        >
          <option value="SYNTHETIC_DEMONSTRATION">Synthetic Benchmark Dataset</option>
          <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Authorized Internal Government</option>
          <option value="VERIFIED_PUBLIC_GOVERNMENT">Verified Public Government</option>
        </select>
        <input
          value={officeFilter}
          onChange={(e) => setOfficeFilter(e.target.value)}
          placeholder={ti('oversight.filterOfficePlaceholder')}
          className="px-3 py-2 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
        />
        <input
          value={serviceFilter}
          onChange={(e) => setServiceFilter(e.target.value)}
          placeholder={ti('oversight.filterServicePlaceholder')}
          className="px-3 py-2 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
        />
        <select
          value={methodFilter}
          onChange={(e) => setMethodFilter(e.target.value)}
          className="px-3 py-2 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
        >
          <option value="">All Detection Methods</option>
          <option value="ISOLATION_FOREST">Isolation Forest</option>
          <option value="MODIFIED_Z_SCORE">Modified Z-Score (MAD)</option>
          <option value="IQR_OUTLIER">IQR Outlier</option>
          <option value="P90_BASELINE">P90 Tail Baseline</option>
        </select>
      </div>

      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
            <span className="text-slate-400">Valid Records</span>
            <p className="text-lg font-bold">{summary.valid_records}</p>
          </div>
          <div className="p-3 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
            <span className="text-slate-400">Cohorts Evaluated</span>
            <p className="text-lg font-bold">{summary.cohorts_evaluated}</p>
          </div>
          <div className="p-3 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
            <span className="text-slate-400">Anomalies Flagged</span>
            <p className="text-lg font-bold text-amber-600">{summary.anomalies_detected}</p>
          </div>
          <div className="p-3 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
            <span className="text-slate-400">Invalid Excluded</span>
            <p className="text-lg font-bold">{summary.excluded_invalid_records}</p>
          </div>
        </div>
      )}

      {anomalies.length === 0 ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-8 text-center text-sm text-slate-500 space-y-2">
          <CheckCircle2 className="mx-auto text-emerald-500" size={28} />
          <p>No flagged anomalies matched the selected filters. Run screening to evaluate office-service cohorts.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {anomalies.map((a) => (
            <div key={a.anomaly_id} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 font-bold text-[11px]">
                    <AlertTriangle size={12} /> {a.anomaly_type}
                  </span>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1.5">
                    {a.office_name} — {a.service_name} ({a.period_label})
                  </h3>
                </div>
                <div className="text-right space-y-1">
                  <span className="px-2.5 py-0.5 rounded-full bg-indigo-100 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 font-bold">
                    {a.detection_method} • Score {a.anomaly_score}
                  </span>
                  <p className="text-[11px] text-slate-500">Observed {a.observed_value}d vs Peer Median {a.baseline_value}d (n={a.sample_size})</p>
                </div>
              </div>
              <p className="text-slate-600 dark:text-slate-300">{a.explanation_text}</p>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 dark:border-slate-700">
                <span className="text-emerald-700 dark:text-emerald-300 font-medium">{a.recommended_action}</span>
                <select
                  value={a.review_status}
                  onChange={(e) => updateAnomalyStatus(a.anomaly_id, e.target.value)}
                  className="px-2.5 py-1 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-semibold"
                >
                  <option value="REQUIRES_ADMINISTRATIVE_REVIEW">Requires Administrative Review</option>
                  <option value="UNDER_VERIFICATION">Under Verification</option>
                  <option value="ACKNOWLEDGED">Acknowledged</option>
                  <option value="DISMISSED_FALSE_POSITIVE">Dismissed False Positive</option>
                  <option value="RESOLVED">Resolved</option>
                </select>
              </div>
              <p className="text-[10px] text-slate-400">{a.limitations}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
