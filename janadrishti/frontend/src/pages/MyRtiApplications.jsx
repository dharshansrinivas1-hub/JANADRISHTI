import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { localizeDepartment, localizeStatus } from '../i18n/localizeHelpers';
import { formatLocaleDate } from '../i18n/languages';
import LanguageSelector from '../components/LanguageSelector';
import apiClient from '../api/client';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  FileCheck2, Eye, Edit3, Download, ExternalLink, Trash2,
  Plus, Clock, CheckCircle2, X, Search, Languages, AlertTriangle
} from 'lucide-react';

const RTI_STATUSES = [
  'Draft',
  'Submitted',
  'Acknowledged',
  'Response Received',
  'First Appeal Filed',
  'Closed',
];

const RTI_PORTAL_URL = 'https://rtionline.karnataka.gov.in/';

const MyRtiApplications = () => {
  const { lang, ti } = useContext(ThemeContext);
  const navigate = useNavigate();

  const [rtis, setRtis] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [searchTerm, setSearchTerm] = useState('');

  const [selectedRti, setSelectedRti] = useState(null);
  const [editingDraft, setEditingDraft] = useState('');
  const [isEditingModal, setIsEditingModal] = useState(false);
  const [translateTargetLang, setTranslateTargetLang] = useState('Kannada');
  const [translating, setTranslating] = useState(false);

  const [statusModalItem, setStatusModalItem] = useState(null);
  const [statusForm, setStatusForm] = useState({
    status: 'Draft',
    acknowledgment_number: '',
    submitted_at: '',
    response_received: '',
    response_received_at: '',
    partial_response_notes: '',
    rejection_reason: '',
    appeal_info: '',
  });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadRtis = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/api/rti');
      setRtis(res.data || []);
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.networkError'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRtis();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSaveEditedDraft = async () => {
    if (!selectedRti) return;
    setError('');
    try {
      const res = await apiClient.patch(`/api/rti/${selectedRti.rti_id}`, {
        generated_rti: editingDraft,
      });
      setSelectedRti(res.data);
      setIsEditingModal(false);
      setNotice('RTI draft updated.');
      loadRtis();
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.networkError'));
    }
  };

  const handleTranslateSelected = async () => {
    if (!selectedRti) return;
    setTranslating(true);
    setError('');
    try {
      const res = await apiClient.post('/api/citizen/documents/translate', {
        text: editingDraft || selectedRti.generated_rti,
        target_language: translateTargetLang,
      });
      setEditingDraft(res.data.translated_text);
      setIsEditingModal(true);
      setNotice(`Translated RTI draft to ${translateTargetLang}. Review and save to update.`);
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.offlineUnsupportedLang'));
    } finally {
      setTranslating(false);
    }
  };

  const handleUpdateStatus = async (e) => {
    e.preventDefault();
    if (!statusModalItem) return;
    setError('');
    setNotice('');
    try {
      await apiClient.patch(`/api/rti/${statusModalItem.rti_id}`, {
        status: statusForm.status,
        acknowledgment_number: statusForm.acknowledgment_number || null,
        submitted_at: statusForm.submitted_at || null,
        response_received: statusForm.response_received || null,
        response_received_at: statusForm.response_received_at || null,
        partial_response_notes: statusForm.partial_response_notes || null,
        rejection_reason: statusForm.rejection_reason || null,
        appeal_info: statusForm.appeal_info || null,
      });
      setStatusModalItem(null);
      setNotice('RTI application status and 30-day statutory deadline updated.');
      loadRtis();
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.networkError'));
    }
  };

  const handleDownload = async (item, fmt) => {
    const content = item.generated_rti;
    const title = item.subject || `RTI_${item.rti_id}`;
    if (fmt === 'txt') {
      const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Janadrishti_RTI_${item.rti_id}.txt`;
      a.click();
      URL.revokeObjectURL(url);
      return;
    }
    try {
      const res = await apiClient.post(
        '/api/citizen/documents/export',
        {
          title,
          content,
          language: item.document_language || 'English',
          format: fmt,
        },
        { responseType: 'blob' }
      );
      const blob = new Blob([res.data], { type: res.headers['content-type'] || 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Janadrishti_RTI_${item.rti_id}.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || `Failed to export ${fmt.toUpperCase()}.`);
    }
  };

  const handleDelete = async (rtiId) => {
    setError('');
    try {
      await apiClient.delete(`/api/rti/${rtiId}`);
      setNotice('RTI draft deleted.');
      loadRtis();
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.networkError'));
    }
  };

  const isResponseOverdue = (item) => {
    if (!item.response_deadline || ['Response Received', 'Closed', 'Draft'].includes(item.status)) return false;
    return item.response_deadline < new Date().toISOString().split('T')[0];
  };

  const filtered = rtis.filter((r) => {
    const q = searchTerm.trim().toLowerCase();
    const matchQ = !q ||
      (r.subject || '').toLowerCase().includes(q) ||
      (r.public_authority || '').toLowerCase().includes(q) ||
      (r.department || '').toLowerCase().includes(q) ||
      (r.acknowledgment_number || '').toLowerCase().includes(q) ||
      `rti-${r.rti_id}`.includes(q);
    const matchStatus = !statusFilter || r.status === statusFilter;
    return matchQ && matchStatus;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FileCheck2 className="text-indigo-600" size={26} />
            <span>{ti('nav.myRtiApplications')}</span>
          </h1>
        </div>
        <button
          type="button"
          onClick={() => navigate('/citizen/rti-draft')}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold flex items-center gap-2 self-start"
        >
          <Plus size={18} /> {ti('citizen.generateRtiBtn')}
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {/* Search & Status Filter */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1 min-w-0">
          <Search className="absolute start-3 top-2.5 text-slate-400" size={16} />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={ti('common.search')}
            className="w-full ps-9 pe-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          />
        </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm"
          >
            <option value="">{ti('common.status')}</option>
            {RTI_STATUSES.map((s) => (
              <option key={s} value={s}>{localizeStatus(ti, s)}</option>
            ))}
          </select>
      </div>

      {/* RTI Records */}
      <div className="space-y-4">
        {loading ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-10 text-center text-sm text-slate-500">
            {ti('common.loading')}
          </div>
        ) : filtered.length === 0 ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-10 text-center space-y-2">
            <FileCheck2 className="mx-auto text-slate-400" size={32} />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">{ti('citizen.noRtiApplications')}</p>
          </div>
        ) : (
          filtered.map((item) => {
            const overdue = isResponseOverdue(item);
            return (
              <div key={item.rti_id} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-3">
                <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 rtl-keep-ltr">
                        RTI-{item.rti_id}
                      </span>
                      <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                        item.status === 'Draft'
                          ? 'bg-slate-200 text-slate-800 dark:bg-slate-700 dark:text-slate-200'
                          : item.status === 'Response Received' || item.status === 'Closed'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300'
                            : 'bg-indigo-100 text-indigo-800 dark:bg-indigo-900/30 dark:text-indigo-300'
                      }`}>
                        {localizeStatus(ti, item.status)}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[11px] bg-amber-100 dark:bg-amber-900/30 text-amber-800 dark:text-amber-300 font-medium">
                        {item.document_language || 'English'}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[11px] bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300">
                        {ti('status.citizenReported')}
                      </span>
                      {item.is_first_appeal && (
                        <span className="px-2 py-0.5 rounded-full text-[11px] bg-purple-100 dark:bg-purple-900/30 text-purple-800 dark:text-purple-300 font-semibold">
                          First Appeal (Sec 19(1))
                        </span>
                      )}
                      {item.acknowledgment_number && (
                        <span className="font-mono text-xs px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300 rtl-keep-ltr">
                          Ack: {item.acknowledgment_number}
                        </span>
                      )}
                      {overdue && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300">
                          <AlertTriangle size={11} /> 30-Day Response Overdue
                        </span>
                      )}
                    </div>

                    <h3 className="text-base font-bold text-slate-900 dark:text-white">
                      {item.subject || `RTI Information Request (${item.department})`}
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {item.public_authority || localizeDepartment(ti, item.department)} • {ti('common.date')}: {formatLocaleDate(item.created_at, lang)}
                      {item.submitted_at ? ` • Submitted: ${item.submitted_at}` : ''}
                      {item.response_deadline
                        ? ` • Statutory 30d Deadline: ${item.response_deadline} (${item.deadline_rule_verified ? 'Verified Sec 7(1)' : 'Check Rule'})`
                        : ''}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedRti(item);
                        setEditingDraft(item.generated_rti);
                        setIsEditingModal(false);
                      }}
                      className="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-700 text-xs font-semibold flex items-center gap-1"
                    >
                      <Eye size={13} /> {ti('common.view')} / {ti('common.edit')}
                    </button>
                    <button type="button" onClick={() => handleDownload(item, 'pdf')} className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium flex items-center gap-1">
                      <Download size={12} /> PDF
                    </button>
                    <button type="button" onClick={() => handleDownload(item, 'docx')} className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium flex items-center gap-1">
                      <Download size={12} /> DOCX
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setStatusModalItem(item);
                        setStatusForm({
                          status: item.status,
                          acknowledgment_number: item.acknowledgment_number || '',
                          submitted_at: item.submitted_at || new Date().toISOString().split('T')[0],
                          response_received: item.response_received || '',
                          response_received_at: item.response_received_at || '',
                          partial_response_notes: item.partial_response_notes || '',
                          rejection_reason: item.rejection_reason || '',
                          appeal_info: item.appeal_info || '',
                        });
                      }}
                      className="px-3 py-1.5 rounded-lg border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-900/20 text-xs font-semibold text-indigo-700 dark:text-indigo-300 flex items-center gap-1"
                    >
                      <CheckCircle2 size={12} /> {ti('common.update')}
                    </button>
                    {isSafeExternalUrl(RTI_PORTAL_URL) && (
                      <a
                        href={RTI_PORTAL_URL}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium flex items-center gap-1"
                      >
                        RTI Portal <ExternalLink size={12} />
                      </a>
                    )}
                    {(overdue || item.partial_response_notes || item.rejection_reason) && !item.is_first_appeal && (
                      <button
                        type="button"
                        onClick={() =>
                          navigate('/citizen/rti-draft', {
                            state: {
                              prefill: {
                                is_first_appeal: true,
                                original_rti_ref: item.acknowledgment_number || `RTI-${item.rti_id}`,
                                original_submission_date: item.submitted_at || '',
                                department: item.department || '',
                                public_authority: item.public_authority || '',
                                subject: `First Appeal (Sec 19(1)): ${item.subject || `RTI-${item.rti_id}`}`,
                                information_sought: item.information_sought || '',
                              },
                            },
                          })
                        }
                        className="px-3 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold"
                      >
                        {ti('myRti.prepareFirstAppeal')}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleDelete(item.rti_id)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20"
                      title={ti('common.delete')}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>

                {item.response_received && (
                  <p className="text-xs text-emerald-800 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-900/20 rounded-lg px-3 py-2">
                    <strong>Response Recorded{item.response_received_at ? ` (${item.response_received_at})` : ''}:</strong> {item.response_received}
                  </p>
                )}
                {item.partial_response_notes && (
                  <p className="text-xs text-amber-800 dark:text-amber-300 bg-amber-50 dark:bg-amber-900/20 rounded-lg px-3 py-2">
                    <strong>Partial / Incomplete Response Notes:</strong> {item.partial_response_notes}
                  </p>
                )}
                {item.rejection_reason && (
                  <p className="text-xs text-red-800 dark:text-red-300 bg-red-50 dark:bg-red-900/20 rounded-lg px-3 py-2">
                    <strong>Rejection / Exemption Ground Cited:</strong> {item.rejection_reason}
                  </p>
                )}
                {Array.isArray(item.status_history) && item.status_history.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                    <span className="font-semibold">Timeline:</span>
                    {item.status_history.slice(-4).map((ev, idx) => (
                      <span key={`${item.rti_id}-st-${idx}`} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700/70">
                        {ev.status} ({String(ev.changed_at || '').slice(0, 10)})
                      </span>
                    ))}
                  </div>
                )}

                <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-2 pt-1 border-t border-slate-100 dark:border-slate-700/60">
                  <Clock size={13} className="text-indigo-500 shrink-0" />
                  <span>
                    <strong>First Appeal Guidance (RTI Act Sec 19(1)):</strong>{' '}
                    {item.appeal_info || 'If no reply is received within 30 days from submission (or reply is incomplete), you may file a First Appeal to the First Appellate Authority of the same department within 30 days thereafter.'}
                  </span>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* View / Edit / Translate Modal */}
      {selectedRti && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-3xl w-full max-h-[88vh] flex flex-col border border-slate-200 dark:border-slate-700 shadow-2xl">
            <div className="p-4 border-b border-slate-200 dark:border-slate-700 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  RTI-{selectedRti.rti_id}: {selectedRti.subject || 'RTI Draft'}
                </h3>
                <p className="text-xs text-slate-500">{selectedRti.document_language} • {selectedRti.status}</p>
              </div>
              <button type="button" onClick={() => setSelectedRti(null)} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
                <X size={18} />
              </button>
            </div>
            <div className="p-5 overflow-y-auto flex-1 space-y-4">
              {isEditingModal ? (
                <textarea
                  rows={14}
                  value={editingDraft}
                  onChange={(e) => setEditingDraft(e.target.value)}
                  className="w-full p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono"
                />
              ) : (
                <pre className="whitespace-pre-wrap font-sans text-sm text-slate-800 dark:text-slate-200 leading-relaxed">
                  {selectedRti.generated_rti}
                </pre>
              )}

              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 flex flex-wrap items-end gap-3">
                <div className="flex-1 min-w-[200px]">
                  <LanguageSelector
                    label={ti('citizen.translateDraftBtn')}
                    value={translateTargetLang}
                    onChange={setTranslateTargetLang}
                  />
                </div>
                <button
                  type="button"
                  disabled={translating}
                  onClick={handleTranslateSelected}
                  className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold flex items-center gap-1.5"
                >
                  <Languages size={14} /> {translating ? ti('common.loading') : ti('citizen.translateDraftBtn')}
                </button>
              </div>
            </div>
            <div className="p-4 border-t border-slate-200 dark:border-slate-700 flex flex-wrap justify-between gap-2">
              <div className="flex gap-2">
                <button type="button" onClick={() => handleDownload(selectedRti, 'pdf')} className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold">PDF</button>
                <button type="button" onClick={() => handleDownload(selectedRti, 'docx')} className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold">DOCX</button>
                <button type="button" onClick={() => handleDownload(selectedRti, 'txt')} className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold">TXT</button>
              </div>
              <div className="flex gap-2">
                {isEditingModal ? (
                  <>
                    <button type="button" onClick={() => setIsEditingModal(false)} className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs">{ti('common.cancel')}</button>
                    <button type="button" onClick={handleSaveEditedDraft} className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold">{ti('common.save')}</button>
                  </>
                ) : (
                  <button type="button" onClick={() => setIsEditingModal(true)} className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold flex items-center gap-1">
                    <Edit3 size={13} /> {ti('common.edit')}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Update Status / Response / Appeal Modal */}
      {statusModalItem && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleUpdateStatus} className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-5 border border-slate-200 dark:border-slate-700 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {ti('common.update')} — RTI-{statusModalItem.rti_id}
              </h3>
              <button type="button" onClick={() => setStatusModalItem(null)}><X size={18} /></button>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('common.status')}</label>
              <select
                value={statusForm.status}
                onChange={(e) => setStatusForm({ ...statusForm, status: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              >
                {RTI_STATUSES.map((s) => (
                  <option key={s} value={s}>{localizeStatus(ti, s)}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.ackLabel')}</label>
              <input
                type="text"
                value={statusForm.acknowledgment_number}
                onChange={(e) => setStatusForm({ ...statusForm, acknowledgment_number: e.target.value })}
                placeholder={ti('myRti.ackPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm rtl-keep-ltr"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.subDateLabel')}</label>
              <input
                type="date"
                value={statusForm.submitted_at}
                onChange={(e) => setStatusForm({ ...statusForm, submitted_at: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.respDateLabel')}</label>
              <input
                type="date"
                value={statusForm.response_received_at}
                onChange={(e) => setStatusForm({ ...statusForm, response_received_at: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.respNotesLabel')}</label>
              <textarea
                rows={2}
                value={statusForm.response_received}
                onChange={(e) => setStatusForm({ ...statusForm, response_received: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.partialNotesLabel')}</label>
              <input
                type="text"
                value={statusForm.partial_response_notes}
                onChange={(e) => setStatusForm({ ...statusForm, partial_response_notes: e.target.value })}
                placeholder={ti('myRti.partialNotesPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.rejectionLabel')}</label>
              <input
                type="text"
                value={statusForm.rejection_reason}
                onChange={(e) => setStatusForm({ ...statusForm, rejection_reason: e.target.value })}
                placeholder={ti('myRti.rejectionPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">{ti('myRti.faaRefLabel')}</label>
              <input
                type="text"
                value={statusForm.appeal_info}
                onChange={(e) => setStatusForm({ ...statusForm, appeal_info: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setStatusModalItem(null)} className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs">{ti('common.cancel')}</button>
              <button type="submit" className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold">{ti('common.save')}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

export default MyRtiApplications;
