import React, { useState, useEffect, useContext } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import apiClient from '../api/client';
import LanguageSelector from '../components/LanguageSelector';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  FileWarning, Sparkles, Copy, Download, Save, RefreshCw,
  Languages, ExternalLink, AlertCircle, CheckCircle
} from 'lucide-react';

const ComplaintGenerator = () => {
  const { ti, effectiveDocLang, docLang, setDocLang } = useContext(ThemeContext);
  const { user } = useContext(AuthContext);
  const location = useLocation();
  const navigate = useNavigate();

  const [citizenName, setCitizenName] = useState(user?.name || '');
  const [namePreview, setNamePreview] = useState('');
  const [namePreviewBusy, setNamePreviewBusy] = useState(false);

  const [department, setDepartment] = useState('');
  const [serviceName, setServiceName] = useState('');
  const [complaintCategory, setComplaintCategory] = useState('Service Delay / Sakala Appeal');
  const [subject, setSubject] = useState('');
  const [problemDesc, setProblemDesc] = useState('');
  const [ackNumber, setAckNumber] = useState('');
  const [appDate, setAppDate] = useState('');
  const [prevComm, setPrevComm] = useState('');
  const [desiredResolution, setDesiredResolution] = useState('');
  const [recipientAuthority, setRecipientAuthority] = useState('');
  const [preferredLanguage, setPreferredLanguage] = useState(() => effectiveDocLang || 'English');
  const [manualLangChosen, setManualLangChosen] = useState(() => Boolean(docLang));

  const [draftText, setDraftText] = useState('');
  const [isRtl, setIsRtl] = useState(false);
  const [applicableRules, setApplicableRules] = useState('');
  const [supportingChecklist, setSupportingChecklist] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [consentAnonymized, setConsentAnonymized] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    if (!manualLangChosen && !docLang && effectiveDocLang) {
      setPreferredLanguage(effectiveDocLang);
    }
  }, [effectiveDocLang, docLang, manualLangChosen]);

  useEffect(() => {
    const prefill = location.state?.prefill;
    if (prefill) {
      if (prefill.department) setDepartment(prefill.department);
      if (prefill.service_name) setServiceName(prefill.service_name);
      if (prefill.subject) setSubject(prefill.subject);
      if (prefill.problem_description) setProblemDesc(prefill.problem_description);
      if (prefill.acknowledgment_number) setAckNumber(prefill.acknowledgment_number);
      if (prefill.application_date) setAppDate(prefill.application_date);
      if (prefill.recipient_authority) setRecipientAuthority(prefill.recipient_authority);
      if (prefill.desired_resolution) setDesiredResolution(prefill.desired_resolution);
    }
  }, [location.state]);

  const showNotice = (msg) => {
    setNotice(msg);
    setTimeout(() => setNotice(''), 3500);
  };

  const handlePreviewNameScript = async () => {
    if (!citizenName.trim() || preferredLanguage === 'English') return;
    setNamePreviewBusy(true);
    setError('');
    try {
      const res = await apiClient.post('/api/citizen/documents/translate', {
        text: citizenName.trim(),
        target_language: preferredLanguage,
        doc_type: 'person name script transliteration only (preserve pronunciation)',
      });
      setNamePreview((res.data.translated_text || '').trim());
    } catch {
      setError(ti('rti.transliterationFailed'));
    } finally {
      setNamePreviewBusy(false);
    }
  };

  const handleGenerate = async (e) => {
    if (e) e.preventDefault();
    if (!problemDesc.trim()) {
      setError(ti('complaint.missingProblemError'));
      return;
    }
    setError('');
    setGenerating(true);
    try {
      const res = await apiClient.post('/api/citizen/complaints/generate', {
        citizen_name: citizenName,
        department,
        service_name: serviceName,
        subject,
        problem_description: problemDesc,
        acknowledgment_number: ackNumber,
        application_date: appDate,
        previous_communication: prevComm,
        desired_resolution: desiredResolution,
        recipient_authority: recipientAuthority,
        preferred_language: preferredLanguage,
        complaint_category: complaintCategory,
      });
      setDraftText(res.data.letter_text);
      if (res.data.subject && !subject) setSubject(res.data.subject);
      setIsRtl(Boolean(res.data.is_rtl));
      setApplicableRules(res.data.applicable_rules || '');
      setSupportingChecklist(Array.isArray(res.data.supporting_checklist) ? res.data.supporting_checklist : []);
      showNotice(
        ti('complaint.generatedNotice', {
          language: res.data.language || preferredLanguage,
          provider: res.data.ai_provider || 'Janadrishti',
        })
      );
    } catch (err) {
      setError(err.response?.data?.detail || ti('complaint.generateFailed'));
    } finally {
      setGenerating(false);
    }
  };

  const handleTranslate = async () => {
    if (!draftText.trim()) return;
    setError('');
    setTranslating(true);
    try {
      const res = await apiClient.post('/api/citizen/documents/translate', {
        text: draftText,
        target_language: preferredLanguage,
        doc_type: 'complaint',
      });
      setDraftText(res.data.translated_text);
      setIsRtl(Boolean(res.data.is_rtl));
      showNotice(ti('complaint.translatedNotice', { language: res.data.language || preferredLanguage }));
    } catch (err) {
      setError(err.response?.data?.detail || ti('complaint.translateFailed', { language: preferredLanguage }));
    } finally {
      setTranslating(false);
    }
  };

  const handleDownload = async (format) => {
    if (!draftText.trim()) return;
    setError('');
    try {
      const res = await apiClient.post(
        '/api/citizen/documents/export',
        {
          title: subject || ti('complaint.generatedHeading'),
          content: draftText,
          language: preferredLanguage,
          format,
        },
        { responseType: 'blob' }
      );
      const blob = new Blob([res.data]);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `janadrishti_complaint_${preferredLanguage.toLowerCase()}.${format}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      setError(ti('rti.exportFailed', { format: format.toUpperCase() }));
    }
  };

  const handleSaveDraft = async () => {
    if (!draftText.trim()) return;
    setSaving(true);
    setError('');
    try {
      await apiClient.post('/api/grievances', {
        subject: subject || `${serviceName || 'Public Service'}`,
        complaint_category: complaintCategory,
        department: department || 'Government of Karnataka',
        recipient_authority: recipientAuthority,
        document_language: preferredLanguage,
        application_number: ackNumber,
        grievance_text: problemDesc,
        generated_complaint: draftText,
        status: 'Draft',
        acknowledgment_number: ackNumber || null,
        is_anonymized_consented: consentAnonymized,
      });
      showNotice(ti('complaint.savedNotice'));
    } catch (err) {
      setError(err.response?.data?.detail || ti('complaint.saveFailed'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 dark:border-slate-800 pb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
            <FileWarning className="text-amber-500" />
            <span>{ti('nav.complaintGenerator')}</span>
          </h2>
        </div>
        <button
          type="button"
          onClick={() => navigate('/citizen/grievances')}
          className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-bold hover:border-amber-500 text-slate-800 dark:text-slate-200"
        >
          {ti('nav.myGrievances')}
        </button>
      </div>

      {notice && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-300 text-xs font-bold flex items-center gap-2">
          <CheckCircle size={15} />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-bold flex items-center gap-2">
          <AlertCircle size={15} />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <form
          onSubmit={handleGenerate}
          className="lg:col-span-6 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3.5 shadow-sm"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.citizenName')}
              </label>
              <input
                type="text"
                value={citizenName}
                onChange={(e) => setCitizenName(e.target.value)}
                placeholder={ti('rti.applicantNamePlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
              {preferredLanguage !== 'English' && citizenName.trim() && (
                <button
                  type="button"
                  disabled={namePreviewBusy}
                  onClick={handlePreviewNameScript}
                  className="mt-1 text-[10px] font-bold text-indigo-600 dark:text-indigo-400 hover:underline disabled:opacity-50"
                >
                  {namePreviewBusy ? ti('common.loading') : ti('rti.transliterateNameBtn')}
                </button>
              )}
              {namePreview && (
                <div className="mt-1.5 p-2 rounded-lg border border-indigo-300 dark:border-indigo-700 bg-indigo-50/70 dark:bg-indigo-950/30 text-[11px] space-y-1.5">
                  <div className="font-semibold text-indigo-800 dark:text-indigo-200">{ti('rti.transliteratePreviewLabel')}</div>
                  <input
                    type="text"
                    value={namePreview}
                    onChange={(e) => setNamePreview(e.target.value)}
                    className="w-full px-2 py-1 text-xs rounded border border-indigo-200 dark:border-indigo-800 bg-white dark:bg-slate-900"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => { setCitizenName(namePreview); setNamePreview(''); }}
                      className="px-2 py-0.5 rounded bg-indigo-600 text-white font-bold text-[10px]"
                    >
                      {ti('common.apply')}
                    </button>
                    <button
                      type="button"
                      onClick={() => setNamePreview('')}
                      className="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800 text-[10px] font-semibold"
                    >
                      {ti('common.keepOriginal')}
                    </button>
                  </div>
                </div>
              )}
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.department')}
              </label>
              <input
                type="text"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder={ti('complaint.departmentPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.govtService')}
              </label>
              <input
                type="text"
                value={serviceName}
                onChange={(e) => setServiceName(e.target.value)}
                placeholder={ti('complaint.govtServicePlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.recipientAuthority')}
              </label>
              <input
                type="text"
                value={recipientAuthority}
                onChange={(e) => setRecipientAuthority(e.target.value)}
                placeholder={ti('complaint.recipientPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.appNumber')}
              </label>
              <input
                type="text"
                value={ackNumber}
                onChange={(e) => setAckNumber(e.target.value)}
                placeholder={ti('complaint.appNumberPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 rtl-keep-ltr"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.appDate')}
              </label>
              <input
                type="date"
                value={appDate}
                onChange={(e) => setAppDate(e.target.value)}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('complaint.categoryLabel')}
            </label>
            <select
              aria-label={ti('complaint.categoryLabel')}
              value={complaintCategory}
              onChange={(e) => setComplaintCategory(e.target.value)}
              className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            >
              <option value="Service Delay / Sakala Appeal">{ti('complaint.catSakalaAppeal')}</option>
              <option value="Janaspandana (iPGRS) Grievance">{ti('complaint.catJanaspandana')}</option>
              <option value="Departmental Escalation">{ti('complaint.catDepartmental')}</option>
              <option value="Compensation Claim Request">{ti('complaint.catCompensation')}</option>
              <option value="Procedural Deficiency / Non-Response">{ti('complaint.catProcedural')}</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('complaint.subjectLabel')}
            </label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder={ti('complaint.subjectPlaceholder')}
              className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            />
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('complaint.problemLabel')}
            </label>
            <textarea
              required
              rows={4}
              value={problemDesc}
              onChange={(e) => setProblemDesc(e.target.value)}
              placeholder={ti('complaint.problemPlaceholder')}
              className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.prevCommLabel')}
              </label>
              <input
                type="text"
                value={prevComm}
                onChange={(e) => setPrevComm(e.target.value)}
                placeholder={ti('complaint.prevCommPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('complaint.desiredResLabel')}
              </label>
              <input
                type="text"
                value={desiredResolution}
                onChange={(e) => setDesiredResolution(e.target.value)}
                placeholder={ti('complaint.desiredResPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
          </div>

          <LanguageSelector
            value={preferredLanguage}
            onChange={(val) => {
              setManualLangChosen(true);
              setPreferredLanguage(val);
              if (val) setDocLang(val);
            }}
          />

          <label className="flex items-start gap-2 text-[11px] text-slate-600 dark:text-slate-400 cursor-pointer">
            <input type="checkbox" checked={consentAnonymized} onChange={(e) => setConsentAnonymized(e.target.checked)} className="mt-0.5 rounded" />
            <span>{ti('complaint.consentAnalytics')}</span>
          </label>

          <button
            type="submit"
            disabled={generating}
            className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs rounded-xl inline-flex items-center justify-center gap-1.5 shadow-md"
          >
            <Sparkles size={15} />
            <span>{generating ? ti('common.loading') : ti('citizen.generateComplaintBtn')}</span>
          </button>
        </form>

        <div className="lg:col-span-6 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <h3 className="font-extrabold text-sm uppercase tracking-wider text-slate-900 dark:text-white">
                {ti('complaint.generatedHeading')}
              </h3>
              {applicableRules && <p className="text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">{applicableRules}</p>}
            </div>
            {draftText && (
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => handleGenerate()}
                  disabled={generating}
                  className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] font-bold inline-flex items-center gap-1"
                >
                  <RefreshCw size={12} />
                  <span>{ti('citizen.regenerate')}</span>
                </button>
                <button
                  type="button"
                  onClick={handleTranslate}
                  disabled={translating}
                  className="px-2.5 py-1.5 rounded-lg border border-amber-500/40 text-amber-600 dark:text-amber-400 text-[11px] font-bold inline-flex items-center gap-1"
                >
                  <Languages size={12} />
                  <span>{translating ? ti('common.loading') : `${ti('citizen.translateDraftBtn')}: ${preferredLanguage}`}</span>
                </button>
              </div>
            )}
          </div>

          <textarea
            dir={isRtl ? 'rtl' : 'ltr'}
            value={draftText}
            onChange={(e) => setDraftText(e.target.value)}
            placeholder={ti('complaint.draftPlaceholder')}
            className={`w-full h-80 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 text-xs leading-relaxed font-sans focus:outline-none focus:border-amber-500 ${isRtl ? 'text-right' : 'text-left'}`}
          />

          {supportingChecklist.length > 0 && (
            <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1">
              <p className="text-[11px] font-bold text-slate-700 dark:text-slate-200">
                {ti('complaint.attachmentsHeading')}
              </p>
              <ul className="list-disc ps-4 space-y-0.5 text-[11px] text-slate-600 dark:text-slate-300">
                {supportingChecklist.map((chk, idx) => (
                  <li key={`chk-${idx}`}>{chk}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs font-bold">
            <button type="button" disabled={!draftText} onClick={() => { navigator.clipboard?.writeText(draftText); showNotice(ti('complaint.copiedNotice')); }} className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 inline-flex items-center justify-center gap-1 disabled:opacity-40">
              <Copy size={13} />
              <span>{ti('common.copy')}</span>
            </button>
            <button type="button" disabled={!draftText} onClick={() => handleDownload('pdf')} className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 inline-flex items-center justify-center gap-1 disabled:opacity-40">
              <Download size={13} />
              <span>{ti('common.downloadPdf')}</span>
            </button>
            <button type="button" disabled={!draftText} onClick={() => handleDownload('docx')} className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 inline-flex items-center justify-center gap-1 disabled:opacity-40">
              <Download size={13} />
              <span>{ti('common.downloadDocx')}</span>
            </button>
            <button type="button" disabled={!draftText} onClick={() => handleDownload('txt')} className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 inline-flex items-center justify-center gap-1 disabled:opacity-40">
              <Download size={13} />
              <span>{ti('common.downloadTxt')}</span>
            </button>
            <button type="button" disabled={!draftText || saving} onClick={handleSaveDraft} className="py-2 rounded-xl bg-slate-900 dark:bg-amber-500 text-white dark:text-slate-950 inline-flex items-center justify-center gap-1 disabled:opacity-40">
              <Save size={13} />
              <span>{saving ? ti('common.loading') : ti('citizen.saveDraftBtn')}</span>
            </button>
            {isSafeExternalUrl('https://ipgrs.karnataka.gov.in/') && (
              <a href="https://ipgrs.karnataka.gov.in/" target="_blank" rel="noopener noreferrer" className="py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white inline-flex items-center justify-center gap-1">
                <ExternalLink size={13} />
                <span>{ti('citizen.openOfficialPortal')}</span>
              </a>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ComplaintGenerator;
