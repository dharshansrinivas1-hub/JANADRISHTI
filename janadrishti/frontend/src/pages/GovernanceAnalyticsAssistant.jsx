import React, { useState, useContext } from 'react';
import { ThemeContext } from '../components/themeStore';
import apiClient from '../api/client';
import MarkdownMessage from '../components/MarkdownMessage';
import { Bot, Send, Sparkles, Lock, Database, AlertCircle, ShieldCheck, Info, RotateCcw, BookOpen } from 'lucide-react';

const GovernanceAnalyticsAssistant = () => {
  const { ti, lang } = useContext(ThemeContext);
  const [query, setQuery] = useState('');
  const [sessionId, setSessionId] = useState(null);
  const [activeFilters, setActiveFilters] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [history, setHistory] = useState([
    {
      role: 'assistant',
      title: 'Governance Analytics Assistant',
      answer:
        '### Governance Analytics Assistant (Authorized Oversight Scope)\n\n' +
        'I provide privacy-protected analytical insights across authorized governance datasets:\n' +
        '- **Transparency-Risk Index & Department Performance**\n' +
        '- **Anonymized Complaint Pattern Analysis** (personal citizen identities and raw drafts are excluded)\n' +
        '- **Authorized Workflow Bottleneck Detection**\n' +
        '- **Cross-Module Root-Cause & Before/After Comparisons**',
      analysis_type: 'Governance Analytics Report',
      data_source_label: 'Authorized Oversight Portal',
      suggested_queries: [
        'Explain why Bengaluru South has high delay risk and which stage bottleneck contributes',
        'Compare 2026-Q3 vs 2026-Q4 for Khata Transfer',
        'Analyze anonymized complaint patterns',
        'Detect file-movement bottlenecks exceeding 15 days',
      ],
    },
  ]);

  const sendQuery = async (overrideText = null, resetFlag = false) => {
    const qText = (overrideText ?? query).trim();
    if (!qText || loading) return;

    if (overrideText === null) setQuery('');
    setError('');
    setHistory((prev) => [...prev, { role: 'user', answer: qText }]);
    setLoading(true);

    try {
      const res = await apiClient.post('/api/oversight/assistant/query', {
        query: qText,
        language: lang || 'en',
        session_id: sessionId,
        reset_filters: resetFlag,
      });
      if (res.data?.session_id) setSessionId(res.data.session_id);
      if (res.data?.active_filters) setActiveFilters(res.data.active_filters);
      setHistory((prev) => [...prev, { role: 'assistant', ...res.data }]);
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.networkError'));
    } finally {
      setLoading(false);
    }
  };

  const handleClearSessionFilters = async () => {
    try {
      await apiClient.post('/api/oversight/assistant/reset', null, {
        params: sessionId ? { session_id: sessionId } : {},
      });
      setActiveFilters({});
    } catch {
      setActiveFilters({});
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 dark:border-slate-800 pb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
            <Bot className="text-amber-500" />
            <span>{ti('nav.governanceAssistant')}</span>
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {ti('oversight.assistantSubtitle')}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {Object.keys(activeFilters).length > 0 && (
            <button
              type="button"
              onClick={handleClearSessionFilters}
              className="px-3 py-1 rounded-full bg-amber-500/10 hover:bg-amber-500/20 text-amber-600 dark:text-amber-300 text-[10px] font-bold uppercase inline-flex items-center gap-1"
            >
              <RotateCcw size={11} />
              <span>Reset Scope ({Object.values(activeFilters).join(', ')})</span>
            </button>
          )}
          <span className="px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 text-[10px] font-bold uppercase inline-flex items-center gap-1">
            <ShieldCheck size={12} />
            <span>Privacy-Protected Analysis</span>
          </span>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl overflow-hidden shadow-xl flex flex-col h-[580px]">
        <div className="flex-1 p-5 overflow-y-auto space-y-4">
          {history.map((item, idx) => (
            <div key={idx} className={`flex ${item.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[92%] rounded-2xl px-4 py-3.5 space-y-3 ${
                  item.role === 'user'
                    ? 'bg-amber-500 text-slate-950 font-semibold text-sm'
                    : 'bg-slate-100 dark:bg-slate-900 text-slate-800 dark:text-slate-100 border border-slate-200 dark:border-slate-800'
                }`}
              >
                {item.role === 'user' ? (
                  <p>{item.answer}</p>
                ) : (
                  <>
                    <div className="flex flex-wrap gap-1.5 text-[10px] font-bold">
                      {item.analysis_type && (
                        <span className="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
                          {item.analysis_type}
                        </span>
                      )}
                      {item.data_source_label && (
                        <span className="px-2.5 py-0.5 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300 inline-flex items-center gap-1">
                          <Database size={10} />
                          <span>{item.data_source_label}</span>
                        </span>
                      )}
                    </div>

                    {item.statistics && item.statistics.length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                        {item.statistics.map((st, sIdx) => (
                          <div
                            key={sIdx}
                            className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800"
                          >
                            <div className="text-[10px] font-bold uppercase text-slate-400">{st.label}</div>
                            <div className="text-base font-extrabold text-slate-900 dark:text-white">{st.value}</div>
                          </div>
                        ))}
                      </div>
                    )}

                    <MarkdownMessage content={item.answer} />

                    {item.rag_citations && item.rag_citations.length > 0 && (
                      <div className="p-2.5 rounded-xl bg-blue-500/10 border border-blue-500/20 text-xs space-y-1">
                        <div className="font-bold text-blue-700 dark:text-blue-300 flex items-center gap-1.5 text-[11px]">
                          <BookOpen size={12} />
                          <span>Verified Legal &amp; Procedural Citations (Separate from Operational Metrics)</span>
                        </div>
                        {item.rag_citations.slice(0, 3).map((c, cIdx) => (
                          <div key={cIdx} className="text-[11px] text-slate-700 dark:text-slate-300">
                            <span className="font-mono font-bold">[{c.cite_label}]</span> {c.title} — {c.excerpt?.slice(0, 140)}
                          </div>
                        ))}
                      </div>
                    )}

                    {item.validation_status && (
                      <div className="text-[10px] text-slate-500 flex flex-wrap gap-2">
                        <span>Validation: {item.validation_status.validated ? 'Verified against tool evidence' : 'Deterministic safety fallback applied'}</span>
                        {item.evidence_coverage && (
                          <span>· Modules: {(item.evidence_coverage.available_modules || []).join(', ') || 'None'}</span>
                        )}
                      </div>
                    )}

                    {item.access_notice && (
                      <div className="p-2.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-500 text-xs font-semibold flex items-center gap-2">
                        <Lock size={14} />
                        <span>{item.access_notice}</span>
                      </div>
                    )}

                    {item.records && item.records.length > 0 && (
                      <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950">
                        <table className="w-full text-xs text-left">
                          <thead className="bg-slate-100 dark:bg-slate-800 font-bold text-slate-600 dark:text-slate-300">
                            <tr>
                              {Object.keys(item.records[0]).slice(0, 5).map((col) => (
                                <th key={col} className="px-3 py-2 uppercase text-[10px]">
                                  {col.replace(/_/g, ' ')}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                            {item.records.slice(0, 8).map((row, rIdx) => (
                              <tr key={rIdx}>
                                {Object.keys(item.records[0]).slice(0, 5).map((col) => (
                                  <td key={col} className="px-3 py-2">
                                    {String(row[col] ?? '')}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    {item.limitations && (
                      <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-700 dark:text-amber-300 text-[11px] flex items-start gap-2">
                        <Info size={14} className="shrink-0 mt-0.5" />
                        <span>{item.limitations}</span>
                      </div>
                    )}

                    {item.suggested_queries && item.suggested_queries.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {item.suggested_queries.map((sq, sIdx) => (
                          <button
                            key={sIdx}
                            type="button"
                            onClick={() => sendQuery(sq)}
                            className="px-2.5 py-1 rounded-full bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700 hover:border-amber-500 text-[11px] font-medium inline-flex items-center gap-1"
                          >
                            <Sparkles size={10} className="text-amber-500" />
                            <span>{sq}</span>
                          </button>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="text-xs text-slate-400 flex items-center gap-2">
              <span className="w-4 h-4 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
              <span>{ti('oversight.runningAnalytics')}</span>
            </div>
          )}

          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 text-rose-500 text-xs flex items-center gap-2">
              <AlertCircle size={14} />
              <span>{error}</span>
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery();
          }}
          className="p-3 bg-slate-50 dark:bg-slate-900/60 border-t border-slate-200 dark:border-slate-800 flex gap-2"
        >
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={ti('oversight.askAnalyticsPlaceholder')}
            className="flex-1 min-w-0 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-sm focus:outline-none focus:border-amber-500"
          />
          <button
            type="submit"
            disabled={loading}
            className="px-4 py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-xl text-xs flex items-center gap-1.5"
          >
            <Send size={15} />
            <span>{ti('oversight.analyzeBtn')}</span>
          </button>
        </form>
      </div>
    </div>
  );
};

export default GovernanceAnalyticsAssistant;
