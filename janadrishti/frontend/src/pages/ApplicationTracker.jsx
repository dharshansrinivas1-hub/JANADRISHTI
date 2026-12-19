import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { localizeDepartment, localizeServiceName, localizeStatus } from '../i18n/localizeHelpers';
import { formatLocaleDate } from '../i18n/languages';
import apiClient from '../api/client';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  ClipboardList, Plus, Search, ExternalLink, AlertTriangle,
  Clock, CheckCircle2, Info, Trash2, Edit3, ChevronDown, ChevronUp, FileWarning
} from 'lucide-react';

const RECORDED_STATUSES = [
  'DRAFT',
  'SUBMITTED_REPORTED',
  'IN_PROGRESS',
  'DOCUMENTS_REQUIRED',
  'APPROVED',
  'REJECTED',
  'COMPLETED',
  'WITHDRAWN',
  'Submitted',
  'Under Review',
  'Additional Documents Required',
  'Approved',
  'Rejected',
  'Completed',
  'Delayed',
  'Status Unknown',
];

const DEFAULT_PORTALS = [
  { label: 'Sakala Application Tracking', url: 'https://sakala.kar.nic.in/' },
  { label: 'Seva Sindhu Tracking', url: 'https://sevasindhu.karnataka.gov.in/' },
  { label: 'Nadakacheri Portal', url: 'https://nadakacheri.karnataka.gov.in/' },
  { label: 'Bhoomi Land Records', url: 'https://landrecords.karnataka.gov.in/' },
  { label: 'Kaveri Online Services', url: 'https://kaveri.karnataka.gov.in/' },
];

const ApplicationTracker = () => {
  const { lang, ti } = useContext(ThemeContext);
  const navigate = useNavigate();

  const [applications, setApplications] = useState([]);
  const [servicesCatalog, setServicesCatalog] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);
  const [expandedId, setExpandedId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({ recorded_status: '', notes: '', timeline_event: '' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [newForm, setNewForm] = useState({
    application_number: '',
    gsc_number: '',
    department: 'Revenue Department',
    service_name: '',
    office_name: '',
    submission_date: new Date().toISOString().split('T')[0],
    expected_completion_date: '',
    actual_completion_date: '',
    recorded_status: 'Submitted',
    status_verification_source: 'CITIZEN_REPORTED',
    official_tracking_url: 'https://sakala.kar.nic.in/',
    notes: '',
  });

  const loadApplications = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/api/citizen/applications');
      setApplications(res.data || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load service applications.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApplications();
    apiClient.get('/api/citizen/sakala/services')
      .then((res) => setServicesCatalog(res.data || []))
      .catch(() => {});
  }, []);

  const handleAddApplication = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    try {
      await apiClient.post('/api/citizen/applications', {
        ...newForm,
        expected_completion_date: newForm.expected_completion_date || null,
        actual_completion_date: newForm.actual_completion_date || null,
        office_name: newForm.office_name || null,
        gsc_number: newForm.gsc_number || null,
        notes: newForm.notes || null,
      });
      setNotice('Government service application recorded locally (citizen-reported tracking).');
      setShowAddForm(false);
      setNewForm({
        application_number: '',
        gsc_number: '',
        department: 'Revenue Department',
        service_name: '',
        submission_date: new Date().toISOString().split('T')[0],
        expected_completion_date: '',
        recorded_status: 'Submitted',
        status_verification_source: 'CITIZEN_REPORTED',
        official_tracking_url: 'https://sakala.kar.nic.in/',
        notes: '',
      });
      loadApplications();
    } catch (err) {
      setError(err.response?.data?.detail || 'Unable to save application record.');
    }
  };

  const handleUpdateApplication = async (appId) => {
    setError('');
    setNotice('');
    try {
      await apiClient.patch(`/api/citizen/applications/${appId}`, {
        recorded_status: editForm.recorded_status || undefined,
        notes: editForm.notes,
        timeline_event: editForm.timeline_event || undefined,
      });
      setEditingId(null);
      setNotice('Application status and timeline updated.');
      loadApplications();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update application.');
    }
  };

  const handleDeleteApplication = async (appId) => {
    try {
      await apiClient.delete(`/api/citizen/applications/${appId}`);
      setNotice('Application record removed.');
      loadApplications();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to remove record.');
    }
  };

  const isApplicationOverdue = (app) => {
    if (app.recorded_status === 'Delayed') return true;
    if (['Completed', 'Approved', 'Rejected'].includes(app.recorded_status)) return false;
    if (!app.expected_completion_date) return false;
    const today = new Date().toISOString().split('T')[0];
    return app.expected_completion_date < today;
  };

  const handleCreateComplaintFromApp = (app) => {
    navigate('/citizen/complaint-draft', {
      state: {
        prefill: {
          department: app.department,
          service_name: app.service_name,
          acknowledgment_number: app.gsc_number || app.application_number,
          application_date: app.submission_date,
          subject: `Delay / Grievance regarding ${app.service_name} (${app.application_number})`,
          problem_description: `My application ${app.application_number}${app.gsc_number ? ` (GSC: ${app.gsc_number})` : ''} submitted on ${app.submission_date} for ${app.service_name} (${app.department}) shows status "${app.recorded_status}".${app.expected_completion_date ? ` Expected completion date was ${app.expected_completion_date}.` : ''}`,
        },
      },
    });
  };

  const getVerificationBadge = (source) => {
    if (source === 'OFFICIALLY_VERIFIED') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300">
          <CheckCircle2 size={11} /> {ti('status.officiallyVerified')}
        </span>
      );
    }
    if (source === 'UNKNOWN') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-300">
          <Info size={11} /> {ti('status.unknown')}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300">
        <Edit3 size={11} /> {ti('status.citizenReported')}
      </span>
    );
  };

  const getStatusBadgeColor = (status) => {
    if (status === 'Completed' || status === 'Approved') return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300';
    if (status === 'Delayed' || status === 'Rejected') return 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300';
    if (status === 'Additional Documents Required') return 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300';
    return 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300';
  };

  const filtered = applications.filter((a) => {
    const q = searchTerm.trim().toLowerCase();
    const matchesQ = !q ||
      a.application_number?.toLowerCase().includes(q) ||
      (a.gsc_number || '').toLowerCase().includes(q) ||
      a.service_name?.toLowerCase().includes(q) ||
      a.department?.toLowerCase().includes(q);
    const matchesStatus = !statusFilter || a.recorded_status === statusFilter;
    return matchesQ && matchesStatus;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ClipboardList className="text-blue-600" size={26} />
            <span>{ti('nav.applicationTracker')}</span>
          </h1>
        </div>
        <button
          type="button"
          onClick={() => setShowAddForm(!showAddForm)}
          className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold flex items-center gap-2 self-start shadow-sm"
        >
          <Plus size={18} /> {ti('citizen.addApplicationBtn')}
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

      {/* Add Application Form */}
      {showAddForm && (
        <form onSubmit={handleAddApplication} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-slate-900 dark:text-white">{ti('tracker.recordNewTitle')}</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.appNumberReq')}</label>
              <input
                type="text"
                required
                value={newForm.application_number}
                onChange={(e) => setNewForm({ ...newForm, application_number: e.target.value })}
                placeholder={ti('tracker.appNoPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white rtl-keep-ltr"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.gscOptional')}</label>
              <input
                type="text"
                value={newForm.gsc_number}
                onChange={(e) => setNewForm({ ...newForm, gsc_number: e.target.value })}
                placeholder={ti('tracker.gscPlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white rtl-keep-ltr"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.departmentReq')}</label>
              <input
                type="text"
                required
                value={newForm.department}
                onChange={(e) => setNewForm({ ...newForm, department: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.serviceNameReq')}</label>
              <input
                type="text"
                required
                list="sakala-service-suggestions"
                value={newForm.service_name}
                onChange={(e) => setNewForm({ ...newForm, service_name: e.target.value })}
                placeholder={ti('tracker.servicePlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              />
              <datalist id="sakala-service-suggestions">
                {servicesCatalog.map((s) => (
                  <option key={s.service_code} value={s.service_name} />
                ))}
              </datalist>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.submissionDateReq')}</label>
              <input
                type="date"
                required
                value={newForm.submission_date}
                onChange={(e) => setNewForm({ ...newForm, submission_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.expectedCompletion')}</label>
              <input
                type="date"
                value={newForm.expected_completion_date}
                onChange={(e) => setNewForm({ ...newForm, expected_completion_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.officeOptional')}</label>
              <input
                type="text"
                value={newForm.office_name}
                onChange={(e) => setNewForm({ ...newForm, office_name: e.target.value })}
                placeholder={ti('tracker.officePlaceholder')}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.actualCompletionOptional')}</label>
              <input
                type="date"
                value={newForm.actual_completion_date}
                onChange={(e) => setNewForm({ ...newForm, actual_completion_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.recordedStatus')}</label>
              <select
                value={newForm.recorded_status}
                onChange={(e) => setNewForm({ ...newForm, recorded_status: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              >
                {RECORDED_STATUSES.map((s) => (
                  <option key={s} value={s}>{localizeStatus(ti, s)}</option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.trackingPortalUrl')}</label>
              <select
                value={newForm.official_tracking_url}
                onChange={(e) => setNewForm({ ...newForm, official_tracking_url: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
              >
                {DEFAULT_PORTALS.map((p) => (
                  <option key={p.url} value={p.url}>{p.label} ({p.url})</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.notesLabel')}</label>
            <textarea
              rows={2}
              value={newForm.notes}
              onChange={(e) => setNewForm({ ...newForm, notes: e.target.value })}
              placeholder={ti('tracker.notesPlaceholder')}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAddForm(false)}
              className="px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-sm font-medium text-slate-600 dark:text-slate-300"
            >
              {ti('common.cancel')}
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
            >
              {ti('tracker.saveApplicationBtn')}
            </button>
          </div>
        </form>
      )}

      {/* Search and Filter Controls */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1 min-w-0">
          <Search className="absolute start-3 top-2.5 text-slate-400" size={16} />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={ti('tracker.searchPlaceholder')}
            className="w-full ps-9 pe-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-sm text-slate-900 dark:text-white"
        >
          <option value="">{ti('tracker.allStatuses')}</option>
          {RECORDED_STATUSES.map((s) => (
            <option key={s} value={s}>{localizeStatus(ti, s)}</option>
          ))}
        </select>
      </div>

      {/* Applications Table / List */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 overflow-hidden shadow-sm">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-500">{ti('common.loading')}</div>
        ) : filtered.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <ClipboardList className="mx-auto text-slate-400" size={32} />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">{ti('citizen.noApplications')}</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-700">
            {filtered.map((app) => {
              const overdue = isApplicationOverdue(app);
              const isExpanded = expandedId === app.application_id;
              const isEditing = editingId === app.application_id;

              return (
                <div key={app.application_id} className="p-4 sm:p-5 space-y-3">
                  <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-800 dark:text-slate-200 rtl-keep-ltr">
                          {app.application_number}
                        </span>
                        {app.gsc_number && (
                          <span className="font-mono text-xs px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 rtl-keep-ltr">
                            GSC: {app.gsc_number}
                          </span>
                        )}
                        <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${getStatusBadgeColor(app.recorded_status)}`}>
                          {localizeStatus(ti, app.recorded_status)}
                        </span>
                        {getVerificationBadge(app.status_verification_source)}
                        {overdue && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300">
                            <AlertTriangle size={11} /> {ti('status.overdue')}
                          </span>
                        )}
                      </div>
                      <h3 className="text-base font-bold text-slate-900 dark:text-white">
                        {localizeServiceName(ti, app.service_name, '', lang)}
                      </h3>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        {localizeDepartment(ti, app.department)} • {ti('status.submitted')}: {formatLocaleDate(app.submission_date, lang)}
                        {app.expected_completion_date ? ` • ${ti('sakala.expectedCompletion')}: ${formatLocaleDate(app.expected_completion_date, lang)}` : ''}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {app.official_tracking_url && isSafeExternalUrl(app.official_tracking_url) && (
                        <a
                          href={app.official_tracking_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 text-xs font-semibold text-blue-600 dark:text-blue-400 flex items-center gap-1"
                        >
                          {ti('citizen.openOfficialPortal')} <ExternalLink size={12} />
                        </a>
                      )}
                      {overdue && (
                        <button
                          type="button"
                          onClick={() => handleCreateComplaintFromApp(app)}
                          className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold flex items-center gap-1"
                        >
                          <FileWarning size={12} /> {ti('citizen.generateComplaintBtn')}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(isEditing ? null : app.application_id);
                          setEditForm({
                            recorded_status: app.recorded_status,
                            notes: app.notes || '',
                            timeline_event: '',
                          });
                        }}
                        className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 flex items-center gap-1"
                      >
                        <Edit3 size={12} /> {ti('common.update')}
                      </button>
                      <button
                        type="button"
                        onClick={() => setExpandedId(isExpanded ? null : app.application_id)}
                        className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 flex items-center gap-1"
                      >
                        {ti('common.view')} {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteApplication(app.application_id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20"
                        title={ti('common.delete')}
                        aria-label={ti('common.delete')}
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>

                  {app.notes && !isEditing && (
                    <p className="text-xs text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-900/50 rounded-lg px-3 py-2">
                      {ti('common.notes')}: {app.notes}
                    </p>
                  )}

                  {isEditing && (
                    <div className="bg-slate-50 dark:bg-slate-900/60 rounded-xl p-4 border border-slate-200 dark:border-slate-700 space-y-3">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.recordedStatus')}</label>
                          <select
                            value={editForm.recorded_status}
                            onChange={(e) => setEditForm({ ...editForm, recorded_status: e.target.value })}
                            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                          >
                            {RECORDED_STATUSES.map((s) => (
                              <option key={s} value={s}>{localizeStatus(ti, s)}</option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('tracker.updateTimelineBtn')}</label>
                          <input
                            type="text"
                            value={editForm.timeline_event}
                            onChange={(e) => setEditForm({ ...editForm, timeline_event: e.target.value })}
                            placeholder={ti('tracker.timelineEventPlaceholder')}
                            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                          />
                        </div>
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">{ti('common.notes')}</label>
                        <input
                          type="text"
                          value={editForm.notes}
                          onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })}
                          className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                        />
                      </div>
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="px-3 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-600"
                        >
                          {ti('common.cancel')}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleUpdateApplication(app.application_id)}
                          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 text-white"
                        >
                          {ti('common.save')}
                        </button>
                      </div>
                    </div>
                  )}

                  {isExpanded && (
                    <div className="pt-2 ps-3 border-s-2 border-blue-200 dark:border-blue-800 space-y-2">
                      <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">{ti('tracker.updateTimelineBtn')}</p>
                      {(app.timeline || []).length === 0 ? (
                        <p className="text-xs text-slate-500">{ti('common.noData')}</p>
                      ) : (
                        <div className="space-y-1.5">
                          {app.timeline.map((ev, idx) => (
                            <div key={idx} className="text-xs flex items-center gap-2 text-slate-600 dark:text-slate-400">
                              <Clock size={12} className="text-blue-500 shrink-0" />
                              <span className="font-mono text-[11px] text-slate-500">{ev.date || '—'}</span>
                              <span className="font-semibold text-slate-800 dark:text-slate-200">{ev.event}</span>
                              <span className="text-[11px] text-slate-400">({localizeStatus(ti, ev.source || 'CITIZEN_REPORTED')})</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

export default ApplicationTracker;
