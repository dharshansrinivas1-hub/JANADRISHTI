import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { localizeDepartment, localizeStatus } from '../i18n/localizeHelpers';
import { formatLocaleDate } from '../i18n/languages';
import apiClient from '../api/client';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  FileText, Eye, Edit3, Download, ExternalLink, Trash2,
  Plus, ArrowUpRight, ShieldAlert, CheckCircle2, X, Search
} from 'lucide-react';

const GRIEVANCE_STATUSES = [
  'Draft',
  'Submitted',
  'Acknowledged',
  'Under Review',
  'Response Received',
  'Resolved',
  'Escalated',
  'Closed',
];

const MyGrievances = () => {
  const { lang, ti } = useContext(ThemeContext);
  const navigate = useNavigate();

  const [grievances, setGrievances] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedGrievance, setSelectedGrievance] = useState(null);
  const [editingDraft, setEditingDraft] = useState('');
  const [isEditingModal, setIsEditingModal] = useState(false);

  const [statusModalItem, setStatusModalItem] = useState(null);
  const [statusForm, setStatusForm] = useState({
    status: 'Draft',
    acknowledgment_number: '',
    submitted_at: '',
    escalation_info: '',
    followup_notes: '',
    supporting_doc_refs: '',
    resolution_summary: '',
  });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadGrievances = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/api/grievances');
      setGrievances(res.data || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load grievance records.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGrievances();
  }, []);

  const handleSaveEditedDraft = async () => {
    if (!selectedGrievance) return;
    setError('');
    try {
      await apiClient.patch(`/api/grievances/${selectedGrievance.grievance_id}`, {
        generated_complaint: editingDraft,
      });
      setNotice('Complaint draft updated.');
      setSelectedGrievance({ ...selectedGrievance, generated_complaint: editingDraft });
      setIsEditingModal(false);
      loadGrievances();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save draft edits.');
    }
  };

  const handleUpdateStatus = async (e) => {
    e.preventDefault();
    if (!statusModalItem) return;
    setError('');
    setNotice('');
    try {
      await apiClient.patch(`/api/grievances/${statusModalItem.grievance_id}`, {
        status: statusForm.status,
        acknowledgment_number: statusForm.acknowledgment_number || null,
        submitted_at: statusForm.submitted_at || null,
        escalation_info: statusForm.escalation_info || null,
        followup_notes: statusForm.followup_notes || null,
        supporting_doc_refs: statusForm.supporting_doc_refs || null,
        resolution_summary: statusForm.resolution_summary || null,
      });
      setStatusModalItem(null);
      setNotice('Grievance status & acknowledgment details updated.');
      loadGrievances();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update grievance status.');
    }
  };

  const handleDownload = async (item, fmt) => {
    const content = item.generated_complaint || item.grievance_text;
    const title = item.subject || `Grievance_${item.grievance_id}`;
    if (fmt === 'txt') {
      const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Janadrishti_Grievance_${item.grievance_id}.txt`;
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
      a.download = `Janadrishti_Grievance_${item.grievance_id}.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || `Failed to export ${fmt.toUpperCase()}.`);
    }
  };

  const handleDelete = async (grievanceId) => {
    setError('');
    try {
      await apiClient.delete(`/api/grievances/${grievanceId}`);
      setNotice('Grievance draft deleted.');
      loadGrievances();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete grievance.');
    }
  };

  const handleFollowUp = (item) => {
    navigate('/citizen/complaint-draft', {
      state: {
        prefill: {
          department: item.department || '',
          service_name: item.service_name || '',
          acknowledgment_number: item.acknowledgment_number || item.application_number || '',
          subject: `Follow-up to Grievance GRV-${item.grievance_id}: ${item.subject || item.service_name || 'Pending Resolution'}`,
          problem_description: `Follow-up regarding earlier grievance GRV-${item.grievance_id} (Status: ${item.status}${item.acknowledgment_number ? `, Ack: ${item.acknowledgment_number}` : ''}). Original summary: ${item.grievance_text}`,
        },
      },
    });
  };

  const getBadgeStyle = (status) => {
    if (status === 'Resolved' || status === 'Closed') return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300';
    if (status === 'Escalated') return 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300';
    if (status === 'Draft') return 'bg-slate-200 text-slate-800 dark:bg-slate-700 dark:text-slate-200';
    return 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300';
  };

  const filtered = grievances.filter((g) => {
    const q = searchTerm.trim().toLowerCase();
    const matchQ = !q ||
      (g.subject || '').toLowerCase().includes(q) ||
      (g.department || '').toLowerCase().includes(q) ||
      (g.grievance_text || '').toLowerCase().includes(q) ||
      (g.acknowledgment_number || '').toLowerCase().includes(q) ||
      `grv-${g.grievance_id}`.includes(q);
    const matchStatus = !statusFilter || g.status === statusFilter;
    return matchQ && matchStatus;
  });

  const ipgrsUrl = 'https://ipgrs.karnataka.gov.in/';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FileText className="text-blue-600" size={26} />
            <span>{ti('nav.myGrievances')}</span>
          </h1>
        </div>
        <button
          type="button"
          onClick={() => navigate('/citizen/complaint-draft')}
          className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold flex items-center gap-2 self-start"
        >
          <Plus size={18} /> {ti('citizen.generateComplaintBtn')}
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
              placeholder={ti('grievances.searchPlaceholder')}
              className="w-full ps-9 pe-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
          >
            <option value="">{ti('tracker.allStatuses')}</option>
            {GRIEVANCE_STATUSES.map((s) => (
              <option key={s} value={s}>{localizeStatus(ti, s)}</option>
            ))}
          </select>
      </div>

      {/* Grievance Records */}
      <div className="space-y-4">
        {loading ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-10 text-center text-sm text-slate-500">
            {ti('common.loading')}
          </div>
        ) : filtered.length === 0 ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-10 text-center space-y-2">
            <FileText className="mx-auto text-slate-400" size={32} />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">{ti('citizen.noGrievances')}</p>
          </div>
        ) : (
          filtered.map((item) => (
            <div key={item.grievance_id} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm space-y-3">
              <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 rtl-keep-ltr">
                      GRV-{item.grievance_id}
                    </span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${getBadgeStyle(item.status)}`}>
                      {localizeStatus(ti, item.status)}
                    </span>
                    <span className="px-2 py-0.5 rounded-full text-[11px] bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 font-medium">
                      {item.document_language || 'English'}
                    </span>
                    {item.acknowledgment_number && (
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300 rtl-keep-ltr">
                        Ack: {item.acknowledgment_number}
                      </span>
                    )}
                    {item.routing_mechanism && (
                      <span className="text-[11px] px-2 py-0.5 rounded-full bg-amber-50 dark:bg-amber-900/30 text-amber-800 dark:text-amber-300 font-medium">
                        {item.routing_mechanism}
                      </span>
                    )}
                  </div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    {item.subject || item.service_name || ti('nav.myGrievances')}
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {localizeDepartment(ti, item.department || 'Government of Karnataka')} • {ti('common.date')}: {formatLocaleDate(item.created_at, lang)}
                    {item.submitted_at ? ` • ${ti('status.submitted')}: ${formatLocaleDate(item.submitted_at, lang)}` : ''}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedGrievance(item);
                      setEditingDraft(item.generated_complaint || item.grievance_text);
                      setIsEditingModal(false);
                    }}
                    className="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 text-xs font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-1"
                  >
                    <Eye size={13} /> {ti('common.view')} / {ti('common.edit')}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDownload(item, 'pdf')}
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 flex items-center gap-1"
                  >
                    <Download size={12} /> PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDownload(item, 'docx')}
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 flex items-center gap-1"
                  >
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
                        escalation_info: item.escalation_info || '',
                        followup_notes: item.followup_notes || '',
                        supporting_doc_refs: item.supporting_doc_refs || '',
                        resolution_summary: item.resolution_summary || '',
                      });
                    }}
                    className="px-3 py-1.5 rounded-lg border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20 text-xs font-semibold text-blue-700 dark:text-blue-300 flex items-center gap-1"
                  >
                    <CheckCircle2 size={12} /> {ti('common.update')}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleFollowUp(item)}
                    className="px-3 py-1.5 rounded-lg border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-900/20 text-xs font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-1"
                  >
                    <ArrowUpRight size={12} /> {ti('citizen.generateComplaintBtn')}
                  </button>
                  {isSafeExternalUrl(ipgrsUrl) && (
                    <a
                      href={ipgrsUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 flex items-center gap-1"
                    >
                      {ti('citizen.openOfficialPortal')} <ExternalLink size={12} />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => handleDelete(item.grievance_id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20"
                    title={ti('common.delete')}
                    aria-label={ti('common.delete')}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                {item.grievance_text}
              </p>

              {(item.followup_notes || item.resolution_summary || item.supporting_doc_refs) && (
                <div className="rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 p-3 text-xs space-y-1">
                  {item.followup_notes && (
                    <p className="text-slate-700 dark:text-slate-200">
                      <strong>Follow-up Notes:</strong> {item.followup_notes}
                    </p>
                  )}
                  {item.supporting_doc_refs && (
                    <p className="text-slate-600 dark:text-slate-300">
                      <strong>Supporting References:</strong> {item.supporting_doc_refs}
                    </p>
                  )}
                  {item.resolution_summary && (
                    <p className="text-emerald-700 dark:text-emerald-300">
                      <strong>Resolution Summary:</strong> {item.resolution_summary}
                    </p>
                  )}
                </div>
              )}

              {Array.isArray(item.status_history) && item.status_history.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                  <span className="font-semibold">Timeline:</span>
                  {item.status_history.slice(-4).map((ev, idx) => (
                    <span key={`${item.grievance_id}-st-${idx}`} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700/70">
                      {ev.status} ({String(ev.changed_at || '').slice(0, 10)})
                    </span>
                  ))}
                </div>
              )}

              <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-2 pt-1 border-t border-slate-100 dark:border-slate-700/60">
                <ShieldAlert size={13} className="text-amber-500 shrink-0" />
                <span>
                  <strong>Escalation Guidance:</strong>{' '}
                  {item.escalation_info || 'Submit on Janaspandana (iPGRS) -> Escalate to Sakala Appellate Authority if statutory SLA expired -> File RTI for file-movement status -> Approach Lokayukta only for unresolved systemic inaction.'}
                </span>
              </div>
            </div>
          ))
        )}
      </div>

      {/* View / Edit Complaint Modal */}
      {selectedGrievance && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-3xl w-full max-h-[85vh] flex flex-col border border-slate-200 dark:border-slate-700 shadow-2xl">
            <div className="p-4 border-b border-slate-200 dark:border-slate-700 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  GRV-{selectedGrievance.grievance_id}: {selectedGrievance.subject || ti('complaint.generatedHeading')}
                </h3>
                <p className="text-xs text-slate-500">{selectedGrievance.document_language || 'English'} • {localizeStatus(ti, selectedGrievance.status)}</p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedGrievance(null)}
                aria-label={ti('common.close')}
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X size={18} />
              </button>
            </div>
            <div className="p-5 overflow-y-auto flex-1">
              {isEditingModal ? (
                <textarea
                  rows={16}
                  value={editingDraft}
                  onChange={(e) => setEditingDraft(e.target.value)}
                  className="w-full p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white"
                />
              ) : (
                <pre className="whitespace-pre-wrap font-sans text-sm text-slate-800 dark:text-slate-200 leading-relaxed">
                  {selectedGrievance.generated_complaint || selectedGrievance.grievance_text}
                </pre>
              )}
            </div>
            <div className="p-4 border-t border-slate-200 dark:border-slate-700 flex flex-wrap justify-between gap-2">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => handleDownload(selectedGrievance, 'pdf')}
                  className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold"
                >
                  {ti('common.downloadPdf')}
                </button>
                <button
                  type="button"
                  onClick={() => handleDownload(selectedGrievance, 'docx')}
                  className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold"
                >
                  {ti('common.downloadDocx')}
                </button>
              </div>
              <div className="flex gap-2">
                {isEditingModal ? (
                  <>
                    <button
                      type="button"
                      onClick={() => setIsEditingModal(false)}
                      className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                    >
                      {ti('common.cancel')}
                    </button>
                    <button
                      type="button"
                      onClick={handleSaveEditedDraft}
                      className="px-4 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold"
                    >
                      {ti('common.save')}
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => setIsEditingModal(true)}
                    className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold flex items-center gap-1"
                  >
                    <Edit3 size={13} /> {ti('common.edit')}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Status & Acknowledgment Update Modal */}
      {statusModalItem && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleUpdateStatus} className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-5 border border-slate-200 dark:border-slate-700 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {ti('common.update')} — GRV-{statusModalItem.grievance_id}
              </h3>
              <button type="button" onClick={() => setStatusModalItem(null)} aria-label={ti('common.close')}><X size={18} /></button>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.statusLabel')}</label>
              <select
                value={statusForm.status}
                onChange={(e) => setStatusForm({ ...statusForm, status: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              >
                {GRIEVANCE_STATUSES.map((s) => (
                  <option key={s} value={s}>{localizeStatus(ti, s)}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.ackNumberLabel')}</label>
              <input
                type="text"
                value={statusForm.acknowledgment_number}
                onChange={(e) => setStatusForm({ ...statusForm, acknowledgment_number: e.target.value })}
                placeholder={ti('grievances.ackPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm rtl-keep-ltr"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.submissionDateLabel')}</label>
              <input
                type="date"
                value={statusForm.submitted_at}
                onChange={(e) => setStatusForm({ ...statusForm, submitted_at: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.escalationNotesLabel')}</label>
              <input
                type="text"
                value={statusForm.escalation_info}
                onChange={(e) => setStatusForm({ ...statusForm, escalation_info: e.target.value })}
                placeholder={ti('grievances.escalationNotesPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.followUpLabel')}</label>
              <textarea
                rows={2}
                value={statusForm.followup_notes}
                onChange={(e) => setStatusForm({ ...statusForm, followup_notes: e.target.value })}
                placeholder={ti('grievances.followUpPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.docsLabel')}</label>
              <input
                type="text"
                value={statusForm.supporting_doc_refs}
                onChange={(e) => setStatusForm({ ...statusForm, supporting_doc_refs: e.target.value })}
                placeholder={ti('grievances.docsPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('grievances.resolutionLabel')}</label>
              <input
                type="text"
                value={statusForm.resolution_summary}
                onChange={(e) => setStatusForm({ ...statusForm, resolution_summary: e.target.value })}
                placeholder={ti('grievances.resolutionPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setStatusModalItem(null)} className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs">{ti('common.cancel')}</button>
              <button type="submit" className="px-4 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold">{ti('common.save')}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

export default MyGrievances;
