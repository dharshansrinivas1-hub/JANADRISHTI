import React, { useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Download,
  History,
  Languages,
  Loader2,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  StopCircle,
  X,
} from 'lucide-react';
import apiClient from '../api/client';
import { UI_LANGUAGES } from '../i18n/languages';
import { ThemeContext } from './themeStore';

const BULK_MODES = [
  { id: 'selected_keys', label: 'Translate Selected Keys', desc: 'Generate AI drafts for specific chosen keys in chosen languages.' },
  { id: 'missing_keys', label: 'Translate Missing Keys', desc: 'Fill only missing or blank keys for chosen languages.' },
  { id: 'full_pack', label: 'Translate Entire Language Pack', desc: 'Generate drafts across all canonical keys (skips approved overrides).' },
  { id: 'improve_existing', label: 'Improve Existing Translations', desc: 'Refine fluency and civic terminology without auto-publishing.' },
  { id: 'new_keys_all_languages', label: 'New Keys Across All 25 Languages', desc: 'Roll out selected/missing keys across all non-English languages.' },
];

const EXPORT_MODES = [
  { id: 'effective', label: 'Effective Pack (Bundled + Approved DB Overrides)' },
  { id: 'original', label: 'Original Bundled Pack' },
  { id: 'overrides', label: 'Approved Overrides Only' },
  { id: 'all', label: 'All 25 Supported Effective Packs (Combined JSON)' },
];

export default function AdminTranslationsPanel({ onStatusMessage }) {
  const { langMeta, refreshLanguageCatalog, ti } = useContext(ThemeContext);
  const [activeTab, setActiveTab] = useState('studio'); // studio | bulk | matrix | queue_history
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [revisions, setRevisions] = useState([]);
  const [bulkJobs, setBulkJobs] = useState([]);
  const [activeJob, setActiveJob] = useState(null);

  // Single-Key AI Studio state
  const [langSearch, setLangSearch] = useState('');
  const [selectedLang, setSelectedLang] = useState('kn');
  const [keySearch, setKeySearch] = useState('');
  const [selectedKey, setSelectedKey] = useState('common.tagline');
  const [draftValue, setDraftValue] = useState('');
  const [aiNotes, setAiNotes] = useState('');
  const [lastRevisionId, setLastRevisionId] = useState(null);
  const [lastSource, setLastSource] = useState('manual');
  const [qualityReport, setQualityReport] = useState(null);
  const [aiBusy, setAiBusy] = useState(false);

  // Bulk Studio state
  const [bulkMode, setBulkMode] = useState('missing_keys');
  const [bulkLangs, setBulkLangs] = useState(['kn', 'hi']);
  const [bulkKeysInput, setBulkKeysInput] = useState('common.tagline');
  const [bulkBatchSize, setBulkBatchSize] = useState(8);
  const [overwriteApproved, setOverwriteApproved] = useState(false);

  // Export & Matrix inspection state
  const [exportMode, setExportMode] = useState('effective');
  const [exportLang, setExportLang] = useState('kn');
  const [inspectedLangCode, setInspectedLangCode] = useState(null);
  const [revFilterLang, setRevFilterLang] = useState('');

  const notify = useCallback(
    (msg) => {
      if (onStatusMessage) onStatusMessage(msg);
    },
    [onStatusMessage]
  );

  const loadAllTranslationData = useCallback(async () => {
    setLoading(true);
    try {
      const [ovRes, revRes, jobsRes] = await Promise.all([
        apiClient.get('/api/admin/translations/overview'),
        apiClient.get('/api/admin/translations/revisions', {
          params: revFilterLang ? { lang_code: revFilterLang, limit: 80 } : { limit: 80 },
        }),
        apiClient.get('/api/admin/translations/bulk-jobs?limit=12'),
      ]);
      setOverview(ovRes.data);
      setRevisions(revRes.data || []);
      setBulkJobs(jobsRes.data || []);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to load translation telemetry.');
    } finally {
      setLoading(false);
    }
  }, [notify, revFilterLang]);

  useEffect(() => {
    loadAllTranslationData();
  }, [loadAllTranslationData]);

  // Poll active background bulk job until terminal state
  useEffect(() => {
    if (!activeJob || !['PENDING', 'RUNNING'].includes(activeJob.status)) return undefined;
    const timer = setInterval(async () => {
      try {
        const res = await apiClient.get(`/api/admin/translations/bulk-jobs/${activeJob.id}`);
        setActiveJob(res.data);
        if (!['PENDING', 'RUNNING'].includes(res.data.status)) {
          clearInterval(timer);
          await loadAllTranslationData();
          notify(`Bulk job ${res.data.job_uuid} finished (${res.data.status}): ${res.data.generated_items} drafts queued for approval.`);
        }
      } catch {
        clearInterval(timer);
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [activeJob, loadAllTranslationData, notify]);

  const languagesList = useMemo(() => overview?.languages || [], [overview]);
  const canonicalKeys = useMemo(() => overview?.canonical_keys || ['common.tagline'], [overview]);
  const englishSourceMap = useMemo(() => overview?.english_source_map || {}, [overview]);

  const filteredLanguages = useMemo(() => {
    const q = langSearch.trim().toLowerCase();
    const list = languagesList.length > 0 ? languagesList : UI_LANGUAGES.map((l) => ({ lang_code: l.code, name: l.name, native_name: l.nativeName }));
    if (!q) return list;
    return list.filter(
      (item) =>
        item.lang_code.toLowerCase().includes(q) ||
        (item.name || '').toLowerCase().includes(q) ||
        (item.native_name || '').toLowerCase().includes(q)
    );
  }, [langSearch, languagesList]);

  const filteredKeys = useMemo(() => {
    const q = keySearch.trim().toLowerCase();
    if (!q) return canonicalKeys;
    return canonicalKeys.filter(
      (k) => k.toLowerCase().includes(q) || (englishSourceMap[k] || '').toLowerCase().includes(q)
    );
  }, [canonicalKeys, englishSourceMap, keySearch]);

  const selectedLangInfo = useMemo(
    () => languagesList.find((l) => l.lang_code === selectedLang) || null,
    [languagesList, selectedLang]
  );

  // Sync draft editor when user changes language or key
  const getNestedFromObj = (obj, dotKey) => {
    if (!obj || typeof obj !== 'object') return '';
    if (typeof obj[dotKey] === 'string') return obj[dotKey];
    const parts = dotKey.split('.');
    let cur = obj;
    for (const part of parts) {
      if (!cur || typeof cur !== 'object') return '';
      cur = cur[part];
    }
    return typeof cur === 'string' ? cur : '';
  };

  const currentApprovedOverride = useMemo(
    () => getNestedFromObj(selectedLangInfo?.custom_overrides, selectedKey),
    [selectedKey, selectedLangInfo]
  );
  const currentPendingDraft = useMemo(
    () => getNestedFromObj(selectedLangInfo?.pending_overrides, selectedKey),
    [selectedKey, selectedLangInfo]
  );

  const lastSelectedPairRef = useRef('');

  useEffect(() => {
    const pairKey = `${selectedLang}::${selectedKey}`;
    const pairChanged = lastSelectedPairRef.current !== pairKey;
    if (pairChanged) {
      lastSelectedPairRef.current = pairKey;
      setQualityReport(null);
      setAiNotes('');
      setLastRevisionId(null);
    }
    if (currentPendingDraft) {
      setDraftValue(currentPendingDraft);
      setLastSource('ai_gemini');
    } else if (currentApprovedOverride) {
      setDraftValue(currentApprovedOverride);
      setLastSource('manual');
    } else if (pairChanged) {
      setDraftValue('');
      setLastSource('manual');
    }
  }, [selectedLang, selectedKey, currentPendingDraft, currentApprovedOverride]);

  const relevantGlossary = useMemo(() => {
    const enVal = (englishSourceMap[selectedKey] || '').toLowerCase();
    return (overview?.glossary || []).filter((g) =>
      (g.en_aliases || []).some((alias) => enVal.includes(alias))
    );
  }, [englishSourceMap, overview, selectedKey]);

  const handleAiTranslate = async (mode = 'translate') => {
    setAiBusy(true);
    try {
      const res = await apiClient.post('/api/admin/translations/ai-translate', {
        lang_code: selectedLang,
        translation_key: selectedKey,
        mode,
        save_as_pending: true,
      });
      setDraftValue(res.data.proposed_translation || '');
      setAiNotes(res.data.ai_notes || '');
      setQualityReport(res.data.quality || null);
      setLastRevisionId(res.data.revision_id || null);
      setLastSource('ai_gemini');
      await loadAllTranslationData();
      notify(`AI translation draft generated for "${selectedKey}" (${selectedLang}). Review and approve before publishing.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Gemini translation failed. Existing active translations remain untouched.');
    } finally {
      setAiBusy(false);
    }
  };

  const handleQualityCheck = async (valToCheck = draftValue) => {
    if (!valToCheck.trim()) return;
    try {
      const res = await apiClient.post('/api/admin/translations/quality-check', {
        lang_code: selectedLang,
        translation_key: selectedKey,
        updated_value: valToCheck,
        source: lastSource,
      });
      setQualityReport(res.data);
    } catch (err) {
      notify(err.response?.data?.detail || 'Quality validation check failed.');
    }
  };

  const handleApproveAndPublish = async (overrideSource = null, customPayload = null) => {
    const payload = customPayload || {
      lang_code: selectedLang,
      translation_key: selectedKey,
      updated_value: draftValue,
      source: overrideSource || lastSource || 'manual',
      revision_id: lastRevisionId,
    };
    if (!payload.updated_value?.trim()) {
      notify('Enter a translation value before approving.');
      return;
    }
    try {
      const res = await apiClient.post('/api/admin/translations/approve', payload);
      setQualityReport(res.data.quality || null);
      setLastRevisionId(null);
      await refreshLanguageCatalog();
      await loadAllTranslationData();
      notify(`Published approved translation for ${payload.lang_code} -> ${payload.translation_key}.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to publish translation override.');
    }
  };

  const handleRejectDraft = async (langCode, key, revisionId = null) => {
    try {
      await apiClient.post('/api/admin/translations/reject', {
        lang_code: langCode,
        translation_key: key,
        revision_id: revisionId,
        reason: 'Rejected during Admin review',
      });
      await loadAllTranslationData();
      notify(`Rejected pending AI draft for ${langCode} -> ${key}.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to reject pending draft.');
    }
  };

  const handleStartBulkJob = async (e) => {
    e.preventDefault();
    const keys = bulkKeysInput
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      const res = await apiClient.post('/api/admin/translations/bulk-jobs', {
        mode: bulkMode,
        lang_codes: bulkLangs,
        keys,
        batch_size: Number(bulkBatchSize) || 8,
        overwrite_approved: overwriteApproved,
        run_async: true,
      });
      setActiveJob(res.data);
      await loadAllTranslationData();
      notify(`Started bulk translation job ${res.data.job_uuid} (${res.data.total_items} queued, ${res.data.skipped_approved_items} approved skipped).`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to start bulk translation job.');
    }
  };

  const handleCancelBulkJob = async (jobId) => {
    try {
      const res = await apiClient.post(`/api/admin/translations/bulk-jobs/${jobId}/cancel`);
      setActiveJob(res.data);
      await loadAllTranslationData();
      notify(`Cancellation requested for bulk job ${res.data.job_uuid}.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to cancel bulk job.');
    }
  };

  const handleTogglePack = async (langCode, currentEnabled) => {
    try {
      await apiClient.patch(`/api/admin/translations/${langCode}`, { enabled: !currentEnabled });
      await refreshLanguageCatalog();
      await loadAllTranslationData();
      notify(`Language pack "${langCode}" ${!currentEnabled ? 'enabled' : 'disabled'}.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Core language packs cannot be disabled.');
    }
  };

  const handleExportJson = async (mode = exportMode, langCode = exportLang) => {
    try {
      const res = await apiClient.get('/api/admin/translations/export', {
        params: { mode, lang_code: langCode },
      });
      const blob = new Blob([JSON.stringify(res.data.payload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = res.data.filename || `translation_${langCode}_${mode}.json`;
      a.click();
      URL.revokeObjectURL(url);
      notify(`Validated and exported ${res.data.filename}.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to export validated translation JSON.');
    }
  };

  const handleRollbackRevision = async (revisionId) => {
    try {
      const res = await apiClient.post(`/api/admin/translations/revisions/${revisionId}/rollback`, {
        reason: 'Admin rollback from Translation Version History',
      });
      await refreshLanguageCatalog();
      await loadAllTranslationData();
      notify(`Rolled back ${res.data.lang_code} -> ${res.data.translation_key} cleanly.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Rollback failed.');
    }
  };

  const totals = useMemo(() => {
    const enabledCount = languagesList.filter((l) => l.enabled).length;
    const approvedCount = languagesList.reduce((acc, l) => acc + (l.approved_translations || 0), 0);
    const pendingCount = languagesList.reduce((acc, l) => acc + (l.pending_ai_translations || 0), 0);
    const missingOrEmptyCount = languagesList.reduce(
      (acc, l) => acc + (l.missing_keys || 0) + (l.empty_translations || 0),
      0
    );
    return { enabledCount, approvedCount, pendingCount, missingOrEmptyCount };
  }, [languagesList]);

  const inspectedLangObj = useMemo(
    () => languagesList.find((l) => l.lang_code === inspectedLangCode) || null,
    [inspectedLangCode, languagesList]
  );

  const pendingRevisions = useMemo(
    () => revisions.filter((r) => r.approval_status === 'PENDING_REVIEW'),
    [revisions]
  );

  return (
    <div className="space-y-6" data-testid="admin-translations-panel">
      {/* Header & Live Telemetry Metrics */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div className="flex items-center gap-3">
            <Languages className="w-7 h-7 text-indigo-600 dark:text-indigo-400" />
            <div>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                AI-Powered Translation Management Studio
              </h2>
              <p className="text-xs text-slate-500">
                Current Admin UI: {langMeta.nativeName} ({langMeta.dir.toUpperCase()}) · All AI proposals require explicit Admin approval before publishing
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold ${
                overview?.gemini_configured
                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300'
                  : 'bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300'
              }`}
            >
              Gemini AI: {overview?.gemini_configured ? 'Online' : 'Offline / Deterministic'}
            </span>
            <button
              type="button"
              onClick={loadAllTranslationData}
              className="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-semibold flex items-center gap-1.5 hover:bg-slate-200 dark:hover:bg-slate-700"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh
            </button>
          </div>
        </div>

        {/* Summary KPI Strip */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-4">
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Supported Packs</div>
            <div className="text-xl font-extrabold mt-0.5">{languagesList.length || 25}</div>
            <div className="text-[11px] text-emerald-600 font-semibold">{totals.enabledCount} enabled</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Canonical Keys</div>
            <div className="text-xl font-extrabold mt-0.5" data-testid="canonical-key-count">
              {overview?.canonical_total_keys ?? '—'}
            </div>
            <div className="text-[11px] text-slate-500">Measured dynamically</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Missing / Empty</div>
            <div className="text-xl font-extrabold mt-0.5" data-testid="total-missing-count">
              {totals.missingOrEmptyCount}
            </div>
            <div className="text-[11px] text-slate-500">Across 25 packs</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Approved Overrides</div>
            <div className="text-xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-0.5">
              {totals.approvedCount}
            </div>
            <div className="text-[11px] text-slate-500">Active across portals</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Pending AI Review</div>
            <div className="text-xl font-extrabold text-amber-600 dark:text-amber-400 mt-0.5">
              {totals.pendingCount}
            </div>
            <div className="text-[11px] text-slate-500">Awaiting approval</div>
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'studio', label: ti('admin.tabSingleStudio') },
          { id: 'bulk', label: ti('admin.tabBulkStudio') },
          { id: 'matrix', label: ti('admin.tabMatrixExport') },
          { id: 'queue_history', label: ti('admin.tabQueueHistory', { count: pendingRevisions.length }) },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            data-testid={`trans-tab-${tab.id}`}
            onClick={() => setActiveTab(tab.id)}
            className={`px-4 py-2 rounded-xl text-sm font-bold transition-colors ${
              activeTab === tab.id
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* TAB 1: SINGLE-KEY STUDIO & AI TRANSLATE */}
      {activeTab === 'studio' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Searchable Language Dropdown */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold uppercase text-slate-500">1. Search & Select Target Language</label>
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={langSearch}
                  onChange={(e) => setLangSearch(e.target.value)}
                  placeholder="Filter language name or code (e.g. kn, Urdu, Tamil)..."
                  className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 mb-1.5"
                />
              </div>
              <select
                value={selectedLang}
                onChange={(e) => setSelectedLang(e.target.value)}
                aria-label="Target Language"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm font-medium"
              >
                {filteredLanguages.map((l) => (
                  <option key={l.lang_code} value={l.lang_code}>
                    {l.name} ({l.native_name}) [{l.lang_code}] {l.text_direction === 'rtl' ? '· RTL' : ''}
                  </option>
                ))}
              </select>
            </div>

            {/* Searchable Key Dropdown */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold uppercase text-slate-500">2. Search & Select Translation Key</label>
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={keySearch}
                  onChange={(e) => setKeySearch(e.target.value)}
                  placeholder="Filter UI key or English phrase..."
                  className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 mb-1.5"
                />
              </div>
              <select
                value={selectedKey}
                onChange={(e) => setSelectedKey(e.target.value)}
                aria-label="Translation Key"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm font-mono"
              >
                {filteredKeys.map((k) => (
                  <option key={k} value={k}>
                    {k} — {(englishSourceMap[k] || '').slice(0, 48)}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* English Source + Existing State */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
              <div className="text-[11px] font-bold uppercase text-slate-500 mb-1">Canonical English Source</div>
              <p className="text-sm font-medium text-slate-900 dark:text-white" data-testid="english-source-text">
                {englishSourceMap[selectedKey] || '—'}
              </p>
              {relevantGlossary.length > 0 && (
                <div className="mt-2 pt-2 border-t border-slate-200 dark:border-slate-700 text-[11px] text-indigo-700 dark:text-indigo-300">
                  <strong>Gov Glossary Hints:</strong>{' '}
                  {relevantGlossary.map((g) => `${g.term}: ${g.rule}`).join(' | ')}
                </div>
              )}
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-2">
              <div className="flex items-center justify-between text-[11px] font-bold uppercase text-slate-500">
                <span>Current DB Override Status ({selectedLang})</span>
                {currentPendingDraft && (
                  <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold">Pending AI Draft</span>
                )}
              </div>
              <div className="text-xs text-slate-700 dark:text-slate-300">
                <strong>Approved Override:</strong> {currentApprovedOverride || <em className="text-slate-400">Using bundled pack string</em>}
              </div>
              {currentPendingDraft && (
                <div className="text-xs text-amber-700 dark:text-amber-300">
                  <strong>Pending Proposal:</strong> {currentPendingDraft}
                </div>
              )}
            </div>
          </div>

          {/* Editable Preview + AI Actions */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-bold uppercase text-slate-500">
                3. Editable Translation Preview ({selectedLang})
              </label>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={aiBusy}
                  onClick={() => handleAiTranslate('translate')}
                  className="px-3.5 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold flex items-center gap-1.5 hover:bg-indigo-700 disabled:opacity-60"
                >
                  {aiBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                  AI Translate (Gemini)
                </button>
                <button
                  type="button"
                  disabled={aiBusy}
                  onClick={() => handleAiTranslate('improve')}
                  className="px-3.5 py-2 rounded-xl bg-purple-600 text-white text-xs font-bold flex items-center gap-1.5 hover:bg-purple-700 disabled:opacity-60"
                >
                  <Sparkles className="w-3.5 h-3.5" /> AI Improve
                </button>
                <button
                  type="button"
                  onClick={() => handleQualityCheck(draftValue)}
                  className="px-3.5 py-2 rounded-xl bg-slate-200 dark:bg-slate-800 text-xs font-bold hover:bg-slate-300 dark:hover:bg-slate-700"
                >
                  Check Quality
                </button>
              </div>
            </div>

            <textarea
              rows={3}
              value={draftValue}
              onChange={(e) => setDraftValue(e.target.value)}
              dir={selectedLangInfo?.text_direction || 'ltr'}
              placeholder="Click 'AI Translate (Gemini)' to propose a translation or type your manual override..."
              className="w-full px-4 py-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            />
            {aiNotes && (
              <p className="text-xs text-slate-500 italic">AI Note: {aiNotes}</p>
            )}

            {/* Quality Validation Feedback */}
            {qualityReport && (
              <div
                data-testid="quality-report-box"
                className={`p-3.5 rounded-xl border text-xs space-y-1.5 ${
                  qualityReport.valid
                    ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800'
                    : 'bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800'
                }`}
              >
                <div className="flex items-center justify-between font-bold">
                  <span>Automated Quality Score: {qualityReport.score_pct}%</span>
                  <span>{qualityReport.valid ? 'Ready for Admin Review' : 'Blocking Validation Issues Found'}</span>
                </div>
                {(qualityReport.issues || []).length === 0 ? (
                  <p className="text-emerald-700 dark:text-emerald-300">No placeholder, script, glossary, or security issues detected.</p>
                ) : (
                  <ul className="list-disc pl-5 space-y-0.5">
                    {qualityReport.issues.map((iss, idx) => (
                      <li key={idx}>
                        <strong>[{iss.severity}] {iss.code}:</strong> {iss.message}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            <div className="flex flex-wrap gap-3 pt-1">
              <button
                type="button"
                onClick={() => handleApproveAndPublish(lastSource || 'ai_gemini')}
                className="px-4 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-bold flex items-center gap-1.5 hover:bg-emerald-700"
              >
                <CheckCircle2 className="w-4 h-4" /> Approve & Publish Live
              </button>
              <button
                type="button"
                onClick={() => handleApproveAndPublish('manual')}
                className="px-4 py-2.5 rounded-xl bg-slate-900 dark:bg-amber-500 text-white dark:text-slate-950 text-sm font-bold flex items-center gap-1.5 hover:opacity-95"
              >
                <Check className="w-4 h-4" /> Save Manual Override
              </button>
              {currentPendingDraft && (
                <button
                  type="button"
                  onClick={() => handleRejectDraft(selectedLang, selectedKey, lastRevisionId)}
                  className="px-4 py-2.5 rounded-xl bg-rose-600 text-white text-sm font-bold flex items-center gap-1.5 hover:bg-rose-700"
                >
                  <X className="w-4 h-4" /> Reject Pending Draft
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: BULK AI TRANSLATION STUDIO */}
      {activeTab === 'bulk' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-5">
          <form onSubmit={handleStartBulkJob} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-500 mb-1.5">Bulk Operation Mode</label>
                <select
                  value={bulkMode}
                  onChange={(e) => setBulkMode(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-semibold"
                >
                  {BULK_MODES.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label}
                    </option>
                  ))}
                </select>
                <p className="text-[11px] text-slate-500 mt-1">
                  {BULK_MODES.find((m) => m.id === bulkMode)?.desc}
                </p>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-slate-500 mb-1.5">Controlled Batch Size (1–25)</label>
                <input
                  type="number"
                  min={1}
                  max={25}
                  value={bulkBatchSize}
                  onChange={(e) => setBulkBatchSize(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
                />
                <label className="mt-2.5 flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overwriteApproved}
                    onChange={(e) => setOverwriteApproved(e.target.checked)}
                  />
                  Overwrite existing approved translations (unchecked by default for safety)
                </label>
              </div>
            </div>

            {bulkMode !== 'new_keys_all_languages' && (
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold uppercase text-slate-500">Target Languages ({bulkLangs.length} selected)</label>
                  <div className="flex gap-2 text-xs">
                    <button
                      type="button"
                      onClick={() => setBulkLangs(UI_LANGUAGES.map((l) => l.code).filter((c) => c !== 'en'))}
                      className="text-indigo-600 dark:text-indigo-400 font-semibold hover:underline"
                    >
                      Select All 24 Non-EN
                    </button>
                    <button
                      type="button"
                      onClick={() => setBulkLangs([])}
                      className="text-slate-500 font-semibold hover:underline"
                    >
                      Clear
                    </button>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5 max-h-36 overflow-y-auto p-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50">
                  {UI_LANGUAGES.filter((l) => l.code !== 'en').map((l) => {
                    const checked = bulkLangs.includes(l.code);
                    return (
                      <button
                        key={l.code}
                        type="button"
                        onClick={() =>
                          setBulkLangs((prev) =>
                            checked ? prev.filter((c) => c !== l.code) : [...prev, l.code]
                          )
                        }
                        className={`px-2.5 py-1 rounded-lg text-xs font-semibold border ${
                          checked
                            ? 'bg-indigo-600 text-white border-indigo-600'
                            : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        {l.name} ({l.code})
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {(bulkMode === 'selected_keys' || bulkMode === 'improve_existing' || bulkMode === 'new_keys_all_languages') && (
              <div>
                <label className="block text-xs font-bold uppercase text-slate-500 mb-1.5">
                  Specific UI Keys (comma or newline separated; leave blank in missing/new-key modes to auto-detect missing keys)
                </label>
                <textarea
                  rows={2}
                  value={bulkKeysInput}
                  onChange={(e) => setBulkKeysInput(e.target.value)}
                  placeholder="common.tagline, nav.overview, citizen.submitGrievance"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-mono"
                />
              </div>
            )}

            <button
              type="submit"
              className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-bold flex items-center gap-2 hover:bg-indigo-700"
            >
              <Sparkles className="w-4 h-4" /> Start Controlled Bulk AI Translation
            </button>
          </form>

          {/* Active Bulk Job Live Progress */}
          {activeJob && (
            <div className="p-4 rounded-xl bg-indigo-50 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-bold">
                  Job {activeJob.job_uuid} — <span className="uppercase">{activeJob.status}</span>
                </div>
                {['PENDING', 'RUNNING'].includes(activeJob.status) && (
                  <button
                    type="button"
                    onClick={() => handleCancelBulkJob(activeJob.id)}
                    className="px-3 py-1 rounded-lg bg-rose-600 text-white text-xs font-bold flex items-center gap-1"
                  >
                    <StopCircle className="w-3.5 h-3.5" /> Cancel Job
                  </button>
                )}
              </div>
              <div className="w-full bg-slate-200 dark:bg-slate-800 rounded-full h-2.5 overflow-hidden">
                <div
                  className="bg-indigo-600 h-2.5 transition-all"
                  style={{
                    width: `${
                      activeJob.total_items > 0
                        ? Math.round((activeJob.processed_items / activeJob.total_items) * 100)
                        : 100
                    }%`,
                  }}
                />
              </div>
              <div className="text-xs text-slate-600 dark:text-slate-300 flex flex-wrap gap-4">
                <span>Processed: {activeJob.processed_items}/{activeJob.total_items}</span>
                <span>Generated (Pending Review): {activeJob.generated_items}</span>
                <span>Skipped Approved: {activeJob.skipped_approved_items}</span>
                <span>Failed: {activeJob.failed_items}</span>
              </div>
            </div>
          )}

          {/* Recent Bulk Jobs */}
          {bulkJobs.length > 0 && (
            <div className="overflow-x-auto">
              <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Recent Bulk Translation Jobs</h4>
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                    <th className="py-2 pr-3">Job ID</th>
                    <th className="py-2 pr-3">Mode</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Progress</th>
                    <th className="py-2 pr-3">Generated / Skipped / Failed</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {bulkJobs.map((j) => (
                    <tr key={j.id} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 pr-3 font-mono">{j.job_uuid}</td>
                      <td className="py-2 pr-3">{j.mode}</td>
                      <td className="py-2 pr-3 font-bold">{j.status}</td>
                      <td className="py-2 pr-3">{j.processed_items}/{j.total_items}</td>
                      <td className="py-2 pr-3">{j.generated_items} / {j.skipped_approved_items} / {j.failed_items}</td>
                      <td className="py-2">
                        {['PENDING', 'RUNNING'].includes(j.status) && (
                          <button
                            type="button"
                            onClick={() => handleCancelBulkJob(j.id)}
                            className="text-rose-600 font-bold hover:underline"
                          >
                            Cancel
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: DYNAMIC COMPLETENESS MATRIX & 4-MODE EXPORT */}
      {activeTab === 'matrix' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-5">
          {/* 4-Mode Export Bar */}
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 flex flex-wrap items-end gap-3">
            <div className="flex-1 min-w-[220px]">
              <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">Export JSON Mode (4 Modes)</label>
              <select
                value={exportMode}
                onChange={(e) => setExportMode(e.target.value)}
                aria-label="Export Mode"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold"
              >
                {EXPORT_MODES.map((m) => (
                  <option key={m.id} value={m.id}>{m.label}</option>
                ))}
              </select>
            </div>
            {exportMode !== 'all' && (
              <div className="w-48">
                <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">Language Pack</label>
                <select
                  value={exportLang}
                  onChange={(e) => setExportLang(e.target.value)}
                  aria-label="Export Language"
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold"
                >
                  {UI_LANGUAGES.map((l) => (
                    <option key={l.code} value={l.code}>{l.name} ({l.code})</option>
                  ))}
                </select>
              </div>
            )}
            <button
              type="button"
              onClick={() => handleExportJson(exportMode, exportLang)}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-bold flex items-center gap-1.5 hover:bg-indigo-700"
            >
              <Download className="w-4 h-4" /> Export Validated JSON
            </button>
          </div>

          {/* 25-Language Real Completeness Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left" data-testid="completeness-table">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <th className="py-2 pr-3">{ti('common.selectLanguage')}</th>
                  <th className="py-2 pr-3">Dir</th>
                  <th className="py-2 pr-3">Required / Avail</th>
                  <th className="py-2 pr-3">{ti('admin.missingKeys')}</th>
                  <th className="py-2 pr-3">Empty</th>
                  <th className="py-2 pr-3">{ti('admin.unusedKeys')}</th>
                  <th className="py-2 pr-3">Approved</th>
                  <th className="py-2 pr-3">Pending AI</th>
                  <th className="py-2 pr-3">{ti('admin.enFallback')}</th>
                  <th className="py-2 pr-3">{ti('admin.completeness')}</th>
                  <th className="py-2 pr-3">{ti('admin.uiCoverage')}</th>
                  <th className="py-2">{ti('common.actions')}</th>
                </tr>
              </thead>
              <tbody>
                {languagesList.map((row) => (
                  <tr key={row.lang_code} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2.5 pr-3">
                      <div className="font-bold">{row.name} ({row.lang_code})</div>
                      <div className="text-[11px] text-slate-500">{row.native_name}</div>
                    </td>
                    <td className="py-2.5 pr-3 uppercase font-mono">{row.text_direction}</td>
                    <td className="py-2.5 pr-3 font-mono">{row.available_keys}/{row.total_required_keys}</td>
                    <td className={`py-2.5 pr-3 font-bold ${row.missing_keys > 0 ? 'text-rose-600' : 'text-emerald-600'}`}>{row.missing_keys}</td>
                    <td className={`py-2.5 pr-3 font-bold ${row.empty_translations > 0 ? 'text-rose-600' : ''}`}>{row.empty_translations}</td>
                    <td className="py-2.5 pr-3">{row.unused_keys ?? row.unexpected_keys}</td>
                    <td className="py-2.5 pr-3 text-indigo-600 font-semibold">{row.approved_translations}</td>
                    <td className="py-2.5 pr-3 text-amber-600 font-semibold">{row.pending_ai_translations}</td>
                    <td className="py-2.5 pr-3">{row.suspected_untranslated_fallback}</td>
                    <td className="py-2.5 pr-3 font-bold">{row.completeness_pct}%</td>
                    <td className="py-2.5 pr-3 font-bold text-indigo-600 dark:text-indigo-400">{row.ui_translation_coverage_pct ?? row.completeness_pct}%</td>
                    <td className="py-2.5 flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        disabled={row.is_core}
                        onClick={() => handleTogglePack(row.lang_code, row.enabled)}
                        className={`px-2 py-1 rounded text-[11px] font-bold ${
                          row.is_core
                            ? 'bg-slate-100 text-slate-400 cursor-not-allowed'
                            : row.enabled
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-rose-100 text-rose-700'
                        }`}
                      >
                        {row.is_core ? 'Core' : row.enabled ? 'Enabled' : 'Disabled'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setInspectedLangCode(inspectedLangCode === row.lang_code ? null : row.lang_code)}
                        className="px-2 py-1 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-semibold"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {inspectedLangObj && (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <strong>Key Diagnostics: {inspectedLangObj.name} ({inspectedLangObj.lang_code})</strong>
                <button type="button" onClick={() => setInspectedLangCode(null)} className="text-slate-500">Close</button>
              </div>
              <div><strong>Missing Keys ({inspectedLangObj.missing_keys}):</strong> {(inspectedLangObj.missing_key_list || []).join(', ') || 'None'}</div>
              <div><strong>Empty Keys ({inspectedLangObj.empty_translations}):</strong> {(inspectedLangObj.empty_key_list || []).join(', ') || 'None'}</div>
              <div><strong>Unexpected Keys ({inspectedLangObj.unexpected_keys}):</strong> {(inspectedLangObj.unexpected_key_list || []).join(', ') || 'None'}</div>
              <div><strong>Suspected EN Fallback ({inspectedLangObj.suspected_untranslated_fallback}):</strong> {(inspectedLangObj.suspected_key_list || []).join(', ') || 'None'}</div>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: PENDING REVIEW QUEUE & VERSION HISTORY / ROLLBACK */}
      {activeTab === 'queue_history' && (
        <div className="space-y-5">
          {/* Pending AI Review Queue */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-3">
            <h3 className="text-base font-bold flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-500" />
              Pending AI Translation Review Queue ({pendingRevisions.length})
            </h3>
            {pendingRevisions.length === 0 ? (
              <p className="text-xs text-slate-500">No pending unapproved AI proposals.</p>
            ) : (
              <div className="space-y-2.5">
                {pendingRevisions.map((rev) => (
                  <div key={rev.id} className="p-3 rounded-xl border border-amber-200 dark:border-amber-900/60 bg-amber-50/40 dark:bg-amber-950/20 flex flex-wrap items-center justify-between gap-3 text-xs">
                    <div className="space-y-0.5 flex-1 min-w-[240px]">
                      <div className="font-bold">
                        [{rev.lang_code}] <span className="font-mono">{rev.translation_key}</span> · {rev.source}
                      </div>
                      <div className="text-slate-500">Previous: {rev.previous_value || '—'}</div>
                      <div className="text-slate-900 dark:text-white font-semibold">Proposed: {rev.updated_value}</div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          handleApproveAndPublish(rev.source === 'ai_bulk' ? 'ai_bulk' : 'ai_gemini', {
                            lang_code: rev.lang_code,
                            translation_key: rev.translation_key,
                            updated_value: rev.updated_value,
                            source: rev.source === 'ai_bulk' ? 'ai_bulk' : 'ai_gemini',
                            revision_id: rev.id,
                          })
                        }
                        className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-bold"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleRejectDraft(rev.lang_code, rev.translation_key, rev.id)}
                        className="px-3 py-1.5 rounded-lg bg-rose-600 text-white font-bold"
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Version History & Rollback Table */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-base font-bold flex items-center gap-2">
                <History className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                Translation Version History & Rollback
              </h3>
              <select
                value={revFilterLang}
                onChange={(e) => setRevFilterLang(e.target.value)}
                className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs"
              >
                <option value="">All Languages</option>
                {UI_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>{l.name} ({l.code})</option>
                ))}
              </select>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                    <th className="py-2 pr-3">ID</th>
                    <th className="py-2 pr-3">Lang / Key</th>
                    <th className="py-2 pr-3">Previous</th>
                    <th className="py-2 pr-3">Updated</th>
                    <th className="py-2 pr-3">Source / Status</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {revisions.map((rev) => (
                    <tr key={rev.id} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 pr-3 font-mono">#{rev.id}</td>
                      <td className="py-2 pr-3">
                        <span className="font-bold uppercase">{rev.lang_code}</span>{' '}
                        <span className="font-mono">{rev.translation_key}</span>
                      </td>
                      <td className="py-2 pr-3 text-slate-500 max-w-[180px] truncate">{rev.previous_value || '—'}</td>
                      <td className="py-2 pr-3 font-medium max-w-[200px] truncate">{rev.updated_value}</td>
                      <td className="py-2 pr-3">
                        <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-semibold mr-1">{rev.source}</span>
                        <span className="px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300 font-bold">{rev.approval_status}</span>
                      </td>
                      <td className="py-2">
                        {rev.approval_status === 'APPROVED' && rev.source !== 'rollback' && (
                          <button
                            type="button"
                            onClick={() => handleRollbackRevision(rev.id)}
                            className="px-2.5 py-1 rounded bg-slate-200 dark:bg-slate-800 font-bold flex items-center gap-1 hover:bg-slate-300 dark:hover:bg-slate-700"
                          >
                            <RotateCcw className="w-3 h-3" /> Rollback
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
