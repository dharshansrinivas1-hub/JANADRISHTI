import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { localizeDepartment, localizeServiceName, localizeStatus } from '../i18n/localizeHelpers';
import { formatLocaleDate, formatLocaleNumber } from '../i18n/languages';
import apiClient from '../api/client';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  Clock, Search, Calendar, CheckCircle2, AlertTriangle,
  ExternalLink, FileWarning, Landmark, Info
} from 'lucide-react';

const SakalaChecker = () => {
  const { lang, ti } = useContext(ThemeContext);
  const navigate = useNavigate();

  const [services, setServices] = useState([]);
  const [departmentFilter, setDepartmentFilter] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCode, setSelectedCode] = useState('');
  const [submissionDate, setSubmissionDate] = useState('');
  const [actualCompletionDate, setActualCompletionDate] = useState('');
  const [region, setRegion] = useState('Karnataka');
  const [ackNumber, setAckNumber] = useState('');
  const [isCompleted, setIsCompleted] = useState(false);

  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const loadCatalog = async () => {
      try {
        const res = await apiClient.get('/api/citizen/sakala/services');
        const list = res.data || [];
        setServices(list);
        if (list.length > 0) {
          setSelectedCode(list[0].service_code);
        }
      } catch (err) {
        console.error(err);
      }
    };
    loadCatalog();
  }, []);

  const departments = [...new Set(services.map((s) => s.department))];

  const filteredServices = services.filter((s) => {
    const matchDept = !departmentFilter || s.department === departmentFilter;
    const matchQ =
      !searchQuery.trim() ||
      `${s.service_name} ${s.service_name_kn || ''} ${s.department} ${s.service_code}`
        .toLowerCase()
        .includes(searchQuery.toLowerCase());
    return matchDept && matchQ;
  });

  const handleCheckDeadline = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await apiClient.post('/api/citizen/sakala/check', {
        service_code: selectedCode,
        submission_date: submissionDate || null,
        actual_completion_date: actualCompletionDate || null,
        region: region || 'Karnataka',
        acknowledgment_number: ackNumber.trim() || null,
        is_completed: isCompleted,
      });
      setResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || ti('sakala.computeFailed'));
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateOverdueComplaint = () => {
    if (!result) return;
    navigate('/citizen/complaint-draft', {
      state: {
        prefill: {
          department: result.department,
          service_name: result.service_name,
          subject: `Sakala SLA Exceeded for ${result.service_name} (${result.overdue_days} working days overdue)`,
          acknowledgment_number: result.acknowledgment_number || '',
          application_date: result.submission_date || '',
          problem_description:
            `My application for ${result.service_name} (${result.department}) submitted on ${result.submission_date} ` +
            `has exceeded the notified Sakala deadline of ${result.sla_days} working days (expected by ${result.expected_completion_date}). ` +
            `Currently ${result.elapsed_days} working days have elapsed (${result.overdue_days} days overdue).`,
          recipient_authority: `First Appellate Authority (${result.first_appellate || 'Appellate Authority'})`,
          desired_resolution: 'Immediate processing and delivery of the service under Section 6 of the Karnataka Sakala Services Act, 2011.',
        },
      },
    });
  };

  const statusBadgeClass = (status) => {
    if (status === 'Deadline exceeded') return 'bg-rose-500/15 text-rose-500 border-rose-500/30';
    if (status === 'Approaching deadline') return 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30';
    if (status === 'Within deadline' || status === 'Completed') return 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30';
    return 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-300 dark:border-slate-700';
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 dark:border-slate-800 pb-4">
        <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
          <Clock className="text-amber-500" />
          <span>{ti('citizen.sakalaTitle')}</span>
        </h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          {ti('citizen.sakalaSubtitle')}
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <form
          onSubmit={handleCheckDeadline}
          className="lg:col-span-5 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm"
        >
          <div className="space-y-1">
            <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('sakala.searchLabel')}
            </label>
            <div className="relative">
              <Search size={14} className="absolute start-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={ti('sakala.searchPlaceholder')}
                className="w-full ps-9 pe-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('sakala.departmentFilter')}
            </label>
            <select
              aria-label={ti('sakala.departmentFilter')}
              value={departmentFilter}
              onChange={(e) => setDepartmentFilter(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            >
              <option value="">{ti('sakala.allDepartments')}</option>
              {departments.map((d) => (
                <option key={d} value={d}>{localizeDepartment(ti, d)}</option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('sakala.serviceLabel')}
            </label>
            <select
              aria-label={ti('sakala.serviceLabel')}
              required
              value={selectedCode}
              onChange={(e) => setSelectedCode(e.target.value)}
              className="w-full px-3 py-2.5 text-xs font-semibold rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            >
              {filteredServices.map((s) => (
                <option key={s.service_code} value={s.service_code}>
                  {localizeServiceName(ti, s.service_name, s.service_name_kn, lang)} ({formatLocaleNumber(s.sla_days, lang)} {ti('common.workingDays')})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 flex items-center gap-1">
                <Calendar size={12} />
                <span>{ti('sakala.submissionDate')}</span>
              </label>
              <input
                aria-label={ti('sakala.submissionDate')}
                type="date"
                value={submissionDate}
                onChange={(e) => setSubmissionDate(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('sakala.gscOptional')}
              </label>
              <input
                type="text"
                value={ackNumber}
                onChange={(e) => setAckNumber(e.target.value)}
                placeholder={ti('sakala.gscPlaceholder')}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 rtl-keep-ltr"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('sakala.actualCompletionOptional')}
              </label>
              <input
                aria-label={ti('sakala.actualCompletionOptional')}
                type="date"
                value={actualCompletionDate}
                onChange={(e) => {
                  setActualCompletionDate(e.target.value);
                  if (e.target.value) setIsCompleted(true);
                }}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[11px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('sakala.regionLabel')}
              </label>
              <input
                type="text"
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
            <input
              aria-label={ti('sakala.alreadyDelivered')}
              type="checkbox"
              checked={isCompleted}
              onChange={(e) => setIsCompleted(e.target.checked)}
              className="rounded border-slate-300"
            />
            <span>{ti('sakala.alreadyDelivered')}</span>
          </label>

          {error && <p className="text-xs text-rose-500 font-semibold">{error}</p>}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs rounded-xl shadow-md"
          >
            {loading ? ti('common.loading') : ti('citizen.checkDeadlineBtn')}
          </button>
        </form>

        <div className="lg:col-span-7 space-y-4">
          {!result ? (
            <div className="bg-white dark:bg-slate-950 border border-dashed border-slate-300 dark:border-slate-800 rounded-3xl p-10 text-center space-y-2 text-slate-500 text-sm">
              <Clock size={32} className="mx-auto text-amber-500/70" />
              <p className="font-semibold text-slate-700 dark:text-slate-300">
                {ti('sakala.emptyTitle')}
              </p>
              <p className="text-xs">
                {ti('sakala.emptySubtitle')}
              </p>
            </div>
          ) : (
            <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-5 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-4">
                <div>
                  <span className="text-[10px] font-bold uppercase tracking-widest text-amber-600 dark:text-amber-400">
                    {localizeDepartment(ti, result.department)}
                  </span>
                  <h3 className="text-xl font-extrabold text-slate-900 dark:text-white">
                    {localizeServiceName(ti, result.service_name, result.service_name_kn, lang)}
                  </h3>
                  {result.acknowledgment_number && (
                    <span className="text-xs font-mono text-slate-500 rtl-keep-ltr">GSC / Ack: {result.acknowledgment_number}</span>
                  )}
                </div>
                <span className={`px-3 py-1.5 rounded-full text-xs font-extrabold border ${statusBadgeClass(result.status)}`}>
                  {localizeStatus(ti, result.status)}
                </span>
              </div>

              {result.reason && (
                <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
                  <Info size={15} />
                  <span>{result.reason}</span>
                </div>
              )}

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-500 uppercase font-bold block">{ti('sakala.statutorySla')}</span>
                  <span className="text-lg font-extrabold">{result.sla_days ?? '—'} {ti('common.days')}</span>
                </div>
                <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-500 uppercase font-bold block">{ti('sakala.expectedCompletion')}</span>
                  <span className="text-sm font-bold">{result.expected_completion_date ? formatLocaleDate(result.expected_completion_date, lang) : '—'}</span>
                </div>
                <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-500 uppercase font-bold block">{ti('sakala.elapsedWorking')}</span>
                  <span className="text-lg font-extrabold">{result.elapsed_days ?? '—'} {ti('common.days')}</span>
                </div>
                <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] text-slate-500 uppercase font-bold block">
                    {result.overdue_days > 0 ? ti('sakala.overdueDays') : ti('sakala.remainingDays')}
                  </span>
                  <span className={`text-lg font-extrabold ${result.overdue_days > 0 ? 'text-rose-500' : 'text-emerald-600 dark:text-emerald-400'}`}>
                    {result.overdue_days > 0 ? `${result.overdue_days} ${ti('common.days')}` : `${result.remaining_days ?? '—'} ${ti('common.days')}`}
                  </span>
                </div>
              </div>

              <div className="space-y-3 text-xs">
                <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1">
                  <span className="font-bold uppercase text-slate-500 flex items-center gap-1">
                    <Landmark size={13} className="text-amber-500" />
                    <span>{ti('sakala.officerEscalationHeading')}</span>
                  </span>
                  <p><strong>{ti('sakala.designatedOfficer')}</strong> {result.designated_officer || ti('sakala.verifyPortal')}</p>
                  <p><strong>{ti('sakala.escalationPath')}</strong> {result.escalation_procedure}</p>
                </div>

                <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold uppercase text-slate-500 flex items-center gap-1">
                      <CheckCircle2 size={13} className="text-emerald-500" />
                      <span>{ti('sakala.compensationHeading')}</span>
                    </span>
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${result.holiday_calendar_verified ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400' : 'bg-amber-500/15 text-amber-600 dark:text-amber-400'}`}>
                      {result.holiday_calendar_verified ? ti('sakala.holidayVerified') : ti('sakala.holidayUnverified')}
                    </span>
                  </div>
                  <p>{result.compensation_info}</p>
                  {result.compensation_assessment && (
                    <div className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[11px] space-y-0.5">
                      <div>
                        <strong>{ti('sakala.assessmentStatus')}</strong> {result.compensation_assessment.eligibility_status}
                        {result.compensation_assessment.indicative_amount !== null && result.compensation_assessment.indicative_amount !== undefined && (
                          <span className="ms-2 font-bold text-amber-600 dark:text-amber-400">
                            ({ti('sakala.indicativeEstimate')}: ₹{result.compensation_assessment.indicative_amount} @ ₹{result.compensation_assessment.rate_per_day}/day, cap ₹{result.compensation_assessment.max_amount})
                          </span>
                        )}
                      </div>
                      <p className="text-slate-500">{result.compensation_assessment.notice}</p>
                    </div>
                  )}
                  {result.calculation_note && <p className="text-[11px] text-slate-400 pt-1">{result.calculation_note}</p>}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  {isSafeExternalUrl(result.official_sakala_url) && (
                    <a
                      href={result.official_sakala_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 font-bold text-amber-600 dark:text-amber-400 hover:border-amber-500"
                    >
                      <ExternalLink size={14} />
                      <span>{ti('sakala.openOfficialSakala')}</span>
                    </a>
                  )}
                  {result.source_url && isSafeExternalUrl(result.source_url) && (
                    <a
                      href={result.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[11px] text-slate-400 underline"
                    >
                      {ti('sakala.sourcePrefix')} {result.source_title}
                    </a>
                  )}
                </div>

                {result.status === 'Deadline exceeded' && (
                  <button
                    type="button"
                    onClick={handleGenerateOverdueComplaint}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs shadow-md"
                  >
                    <AlertTriangle size={14} />
                    <span>{ti('citizen.generateComplaintBtn')}</span>
                    <FileWarning size={14} />
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default SakalaChecker;
