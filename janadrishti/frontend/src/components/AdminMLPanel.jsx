import React, { useCallback, useEffect, useRef, useState } from 'react';
import apiClient from '../api/client';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';

const AdminMLPanel = ({ onNotify }) => {
  const [sourceScope, setSourceScope] = useState('SYNTHETIC_DEMONSTRATION');
  const [algorithm, setAlgorithm] = useState('');
  const [qualityReport, setQualityReport] = useState(null);
  const [models, setModels] = useState([]);
  const [selectedModel, setSelectedModel] = useState(null);
  const [rtiEval, setRtiEval] = useState(null);
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState('');
  const notifyRef = useRef(onNotify);

  useEffect(() => {
    notifyRef.current = onNotify;
  }, [onNotify]);

  const loadMLState = useCallback(async () => {
    setLoading(true);
    try {
      const [qRes, mRes] = await Promise.all([
        apiClient.get(`/api/ml/datasets/quality?source_classification=${sourceScope}&for_model_training=true`),
        apiClient.get('/api/ml/models'),
      ]);
      setQualityReport(qRes.data || null);
      const list = mRes.data?.models || [];
      setModels(list);
      setSelectedModel((prev) => {
        if (prev) {
          const found = list.find((m) => m.model_id === prev.model_id);
          if (found) return found;
        }
        return list.find((m) => m.is_active && m.model_purpose === 'COMPLAINT_CLASSIFICATION') || list[0] || null;
      });
    } catch (err) {
      if (notifyRef.current) notifyRef.current(err.response?.data?.detail || 'Failed to load ML registry');
    } finally {
      setLoading(false);
    }
  }, [sourceScope]);

  useEffect(() => {
    loadMLState();
  }, [loadMLState]);

  const handleTrainComplaint = async () => {
    setBusyAction('train_complaint');
    try {
      const res = await apiClient.post('/api/ml/train/complaints', {
        preferred_algorithm: algorithm || null,
        source_classification: sourceScope,
        activate: true,
        include_embedding_candidate: true,
      });
      if (onNotify) onNotify(`Trained & activated ${res.data?.model_version} (${res.data?.evaluation?.selected_algorithm}).`);
      await loadMLState();
    } catch (err) {
      if (onNotify) onNotify(err.response?.data?.detail || 'Complaint model training failed.');
    } finally {
      setBusyAction('');
    }
  };

  const handleTrainRti = async () => {
    setBusyAction('train_rti');
    try {
      const res = await apiClient.post('/api/ml/train/rti', {
        preferred_algorithm: null,
        activate: true,
      });
      setRtiEval(res.data?.evaluation || null);
      if (onNotify) onNotify(`Trained & activated RTI NLP model ${res.data?.model_version}.`);
      await loadMLState();
    } catch (err) {
      if (onNotify) onNotify(err.response?.data?.detail || 'RTI model training failed.');
    } finally {
      setBusyAction('');
    }
  };

  const handleActivateOrRollback = async (modelId, action) => {
    setBusyAction(`${action}_${modelId}`);
    try {
      await apiClient.post(`/api/ml/models/${modelId}/${action}`);
      if (onNotify) onNotify(`Model ${action} completed and SHA-256 verified.`);
      await loadMLState();
    } catch (err) {
      if (onNotify) onNotify(err.response?.data?.detail || `Model ${action} failed.`);
    } finally {
      setBusyAction('');
    }
  };

  const metrics = selectedModel?.evaluation_metrics || {};
  const testMetrics = metrics?.test_metrics || {};
  const valBenchmark = metrics?.validation_benchmark || {};
  const cm = selectedModel?.confusion_matrix || {};

  return (
    <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
            <Cpu size={17} className="text-indigo-500" />
            <span>Phase 6 Machine Learning &amp; Model Registry</span>
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Train, benchmark, activate, and roll back genuine scikit-learn models with separate ML training consent gating.
          </p>
        </div>
        <button
          type="button"
          onClick={loadMLState}
          className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs font-semibold flex items-center gap-1.5 hover:bg-slate-50 dark:hover:bg-slate-900"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      {qualityReport?.consent_impact?.retraining_required && (
        <div className="p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-900/20 border border-amber-300 dark:border-amber-700 text-xs flex items-start gap-2.5 text-amber-900 dark:text-amber-200">
          <AlertTriangle size={16} className="shrink-0 mt-0.5 text-amber-600" />
          <div>
            <strong>Consent Withdrawal Impact Notice:</strong> One or more ML models trained on consented citizen records must be retrained cleanly following a consent withdrawal.
          </div>
        </div>
      )}

      {/* Training Controls & Dataset Quality Gate */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3 text-xs">
          <div className="flex items-center gap-2 font-bold text-slate-800 dark:text-slate-100">
            <Database size={15} className="text-blue-600" /> Training Dataset &amp; Consent Policy Gate
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <label className="space-y-1">
              <span className="text-[11px] font-semibold text-slate-500">Dataset Scope</span>
              <select
                value={sourceScope}
                onChange={(e) => setSourceScope(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700 text-xs"
              >
                <option value="SYNTHETIC_DEMONSTRATION">Synthetic Benchmark Corpus (1,440 Grievances / 420 RTIs)</option>
                <option value="AUTHORIZED_INTERNAL_GOVERNMENT">Authorized Internal Government Records</option>
                <option value="CONSENTED_CITIZEN_DATA">Consented Citizen Records (ML_MODEL_TRAINING Only)</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-[11px] font-semibold text-slate-500">Complaint Algorithm</span>
              <select
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700 text-xs"
              >
                <option value="">Auto Select Best (Validation Macro F1)</option>
                <option value="TFIDF_LOGISTIC_REGRESSION">TF-IDF (Word + Char) + Logistic Regression</option>
                <option value="TFIDF_CALIBRATED_LINEAR_SVC">TF-IDF (Word + Char) + Calibrated LinearSVC</option>
                <option value="TFIDF_MULTINOMIAL_NB">TF-IDF + Multinomial Naive Bayes</option>
                <option value="SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION">Semantic Embeddings + Logistic Regression</option>
              </select>
            </label>
          </div>
          {qualityReport?.db_dataset_quality && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1 text-[11px]">
              <div className="p-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">DB Scanned</span>
                <p className="font-bold text-sm">{qualityReport.db_dataset_quality.total_scanned}</p>
              </div>
              <div className="p-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Eligible</span>
                <p className="font-bold text-sm text-emerald-600">{qualityReport.db_dataset_quality.eligible_count}</p>
              </div>
              <div className="p-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Consent Blocked</span>
                <p className="font-bold text-sm text-amber-600">{qualityReport.db_dataset_quality.excluded_by_consent_policy}</p>
              </div>
              <div className="p-2 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Drafts Excluded</span>
                <p className="font-bold text-sm text-red-600">{qualityReport.db_dataset_quality.excluded_private_drafts}</p>
              </div>
            </div>
          )}
          <div className="flex flex-wrap gap-2 pt-1">
            <button
              type="button"
              onClick={handleTrainComplaint}
              disabled={busyAction !== ''}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-xs font-bold flex items-center gap-1.5"
            >
              <Play size={13} />
              {busyAction === 'train_complaint' ? 'Training...' : 'Train & Benchmark Complaint Model'}
            </button>
            <button
              type="button"
              onClick={handleTrainRti}
              disabled={busyAction !== ''}
              className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-bold flex items-center gap-1.5"
            >
              <Activity size={13} />
              {busyAction === 'train_rti' ? 'Training...' : 'Train RTI NLP vs Rule Baseline'}
            </button>
          </div>
          <p className="text-[11px] text-slate-500">
            Privacy Boundary: Analytics consent (`MODULE_B_ANONYMIZED_ANALYTICS`) never grants model training permission; only explicit `ML_MODEL_TRAINING` consent, authorized records, or labeled synthetic corpora are permitted.
          </p>
        </div>

        {/* RTI Baseline Comparison & Quick Evaluation */}
        <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
              <ShieldCheck size={15} className="text-emerald-600" /> Selected Model Evaluation Snapshot
            </span>
            {selectedModel && (
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${selectedModel.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-700'}`}>
                {selectedModel.model_version} ({selectedModel.algorithm})
              </span>
            )}
          </div>
          {selectedModel ? (
            <div className="space-y-3">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                <div className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-400">Test Accuracy</span>
                  <p className="text-sm font-bold text-indigo-600">{testMetrics.accuracy !== undefined ? `${(testMetrics.accuracy * 100).toFixed(1)}%` : 'N/A'}</p>
                </div>
                <div className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-400">Macro F1</span>
                  <p className="text-sm font-bold text-emerald-600">{testMetrics.macro_f1 !== undefined ? `${(testMetrics.macro_f1 * 100).toFixed(1)}%` : 'N/A'}</p>
                </div>
                <div className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-400">Weighted F1</span>
                  <p className="text-sm font-bold">{testMetrics.weighted_f1 !== undefined ? `${(testMetrics.weighted_f1 * 100).toFixed(1)}%` : 'N/A'}</p>
                </div>
                <div className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-400">Infer Latency</span>
                  <p className="text-sm font-bold">{testMetrics.inference_ms_per_record ?? '-'} ms</p>
                </div>
              </div>
              {Object.keys(valBenchmark).length > 0 && (
                <div className="space-y-1">
                  <span className="text-[11px] font-bold text-slate-500">Validation Candidate Comparison (No Test Leakage):</span>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                    {Object.entries(valBenchmark).map(([algoName, row]) => (
                      <div key={algoName} className="flex justify-between px-2.5 py-1.5 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[11px]">
                        <span className="truncate font-medium">{algoName.replace('TFIDF_', '').replace('SEMANTIC_', 'EMB_')}</span>
                        <span className="font-mono font-bold">F1 {(row.macro_f1 * 100).toFixed(1)}%</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {(metrics?.baseline_comparison_vs_phase5_rules || rtiEval?.baseline_comparison_vs_phase5_rules) && (() => {
                const cmp = metrics?.baseline_comparison_vs_phase5_rules || rtiEval?.baseline_comparison_vs_phase5_rules;
                return (
                  <div className="p-2.5 rounded-xl bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 text-[11px]">
                    <strong>RTI ML vs Phase 5 Keyword Rule Baseline:</strong> ML Binary Accuracy {(cmp.ml_transparency_binary_accuracy * 100).toFixed(1)}% vs Rule Baseline {(cmp.rule_based_phase5_accuracy * 100).toFixed(1)}% (Gain: {(cmp.accuracy_gain * 100).toFixed(1)} pts)
                  </div>
                );
              })()}
            </div>
          ) : (
            <p className="text-slate-500">No trained model registered yet. Click &quot;Train &amp; Benchmark Complaint Model&quot; to train and register the baseline classifier.</p>
          )}
        </div>
      </div>

      {/* Model Registry History & Rollback */}
      <div className="space-y-2">
        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Model Registry Versions ({models.length})
        </h4>
        <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-2xl">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="p-3">Purpose / Version</th>
                <th className="p-3">Algorithm</th>
                <th className="p-3">Scope</th>
                <th className="p-3">Test Macro F1</th>
                <th className="p-3">Status</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {models.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-4 text-center text-slate-500">No ML models trained yet.</td>
                </tr>
              ) : (
                models.map((m) => (
                  <tr
                    key={m.model_id}
                    onClick={() => setSelectedModel(m)}
                    className={`cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/60 ${selectedModel?.model_id === m.model_id ? 'bg-indigo-50/40 dark:bg-indigo-900/10' : ''}`}
                  >
                    <td className="p-3">
                      <div className="font-bold">{m.model_purpose}</div>
                      <div className="text-[11px] font-mono text-slate-500">{m.model_version}</div>
                    </td>
                    <td className="p-3 font-mono text-[11px]">{m.algorithm}</td>
                    <td className="p-3 text-[11px]">{m.source_classification}</td>
                    <td className="p-3 font-mono font-bold">
                      {m.evaluation_metrics?.test_metrics?.macro_f1 !== undefined
                        ? `${(m.evaluation_metrics.test_metrics.macro_f1 * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="p-3">
                      {m.is_active ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 text-[10px] font-bold">
                          <CheckCircle2 size={11} /> Active
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 text-[10px] font-semibold">
                          Archived
                        </span>
                      )}
                    </td>
                    <td className="p-3 text-right space-x-2" onClick={(e) => e.stopPropagation()}>
                      {!m.is_active && (
                        <button
                          type="button"
                          onClick={() => handleActivateOrRollback(m.model_id, 'rollback')}
                          disabled={busyAction !== ''}
                          className="px-2.5 py-1 rounded-lg bg-amber-500/10 text-amber-700 dark:text-amber-300 hover:bg-amber-500/20 font-semibold text-[11px] inline-flex items-center gap-1"
                        >
                          <RotateCcw size={11} /> Rollback / Activate
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Compact Confusion Matrix Preview */}
      {cm?.labels && Array.isArray(cm?.matrix) && (
        <div className="space-y-2">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Held-Out Test Confusion Matrix ({selectedModel?.model_version})
          </h4>
          <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-2xl p-3 bg-slate-50 dark:bg-slate-900">
            <table className="text-[10px] font-mono border-collapse w-full">
              <thead>
                <tr>
                  <th className="p-1 text-left text-slate-500">True \ Pred</th>
                  {cm.labels.map((lbl, idx) => (
                    <th key={idx} className="p-1 text-center text-slate-500 truncate max-w-[70px]" title={lbl}>
                      {lbl.slice(0, 6)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {cm.matrix.map((row, rIdx) => (
                  <tr key={rIdx}>
                    <td className="p-1 font-bold text-slate-600 dark:text-slate-300 truncate max-w-[90px]" title={cm.labels[rIdx]}>
                      {cm.labels[rIdx]?.slice(0, 10)}
                    </td>
                    {row.map((val, cIdx) => (
                      <td
                        key={cIdx}
                        className={`p-1 text-center rounded ${
                          rIdx === cIdx && val > 0
                            ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 font-bold'
                            : val > 0
                            ? 'bg-amber-500/15 text-amber-700'
                            : 'text-slate-400'
                        }`}
                      >
                        {val}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
};

export default AdminMLPanel;
