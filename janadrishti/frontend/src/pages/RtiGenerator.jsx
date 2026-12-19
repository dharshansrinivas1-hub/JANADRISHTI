import React, { useState, useEffect, useContext } from 'react';
import { useLocation } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import apiClient from '../api/client';
import LanguageSelector from '../components/LanguageSelector';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import {
  Scale, Plus, Trash2, Sparkles, RefreshCw, Languages, Copy,
  Download, Save, ExternalLink, AlertCircle, CheckCircle
} from 'lucide-react';

const RtiGenerator = () => {
  const { ti, effectiveDocLang, docLang, setDocLang } = useContext(ThemeContext);
  const { user } = useContext(AuthContext);
  const location = useLocation();

  const [applicantName, setApplicantName] = useState(user?.name || '');
  const [namePreview, setNamePreview] = useState('');
  const [namePreviewBusy, setNamePreviewBusy] = useState(false);

  const [publicAuthority, setPublicAuthority] = useState('');
  const [department, setDepartment] = useState('');
  const [pioDetails, setPioDetails] = useState('');
  const [subject, setSubject] = useState('');
  const [infoItems, setInfoItems] = useState(['']);
  const [timePeriod, setTimePeriod] = useState('');
  const [fileRef, setFileRef] = useState('');
  const [deliveryMode, setDeliveryMode] = useState('Electronic / Portal & Email');
  const [preferredLanguage, setPreferredLanguage] = useState(() => effectiveDocLang || 'English');
  const [manualLangChosen, setManualLangChosen] = useState(() => Boolean(docLang));
  const [isFirstAppeal, setIsFirstAppeal] = useState(false);
  const [originalRtiRef, setOriginalRtiRef] = useState('');
  const [originalSubDate, setOriginalSubDate] = useState('');

  // Sync default document language ONLY when user has not explicitly picked one
  useEffect(() => {
    if (!manualLangChosen && !docLang && effectiveDocLang) {
      setPreferredLanguage(effectiveDocLang);
    }
  }, [effectiveDocLang, docLang, manualLangChosen]);

  useEffect(() => {
    const prefill = location.state?.prefill;
    if (prefill) {
      if (prefill.is_first_appeal !== undefined) setIsFirstAppeal(Boolean(prefill.is_first_appeal));
      if (prefill.original_rti_ref) setOriginalRtiRef(prefill.original_rti_ref);
      if (prefill.original_submission_date) setOriginalSubDate(prefill.original_submission_date);
      if (prefill.department) setDepartment(prefill.department);
      if (prefill.public_authority) setPublicAuthority(prefill.public_authority);
      if (prefill.subject) setSubject(prefill.subject);
      if (prefill.information_sought) {
        const items = String(prefill.information_sought)
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean);
        if (items.length > 0) setInfoItems(items);
      }
    }
  }, [location.state]);

  const [draftText, setDraftText] = useState('');
  const [isRtl, setIsRtl] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const showNotice = (msg) => {
    setNotice(msg);
    setTimeout(() => setNotice(''), 3500);
  };

  const handleAddItem = () => setInfoItems((prev) => [...prev, '']);
  const handleRemoveItem = (idx) => setInfoItems((prev) => prev.filter((_, i) => i !== idx));
  const handleItemChange = (idx, val) => {
    setInfoItems((prev) => prev.map((item, i) => (i === idx ? val : item)));
  };

  const handlePreviewNameScript = async () => {
    if (!applicantName.trim() || preferredLanguage === 'English') return;
    setNamePreviewBusy(true);
    setError('');
    try {
      const res = await apiClient.post('/api/citizen/documents/translate', {
        text: applicantName.trim(),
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
    const cleanedItems = infoItems.map((s) => s.trim()).filter(Boolean);
    if (cleanedItems.length === 0) {
      setError(ti('rti.missingItemError'));
      return;
    }
    setError('');
    setGenerating(true);
    try {
      const res = await apiClient.post('/api/citizen/rti/generate', {
        applicant_name: applicantName,
        public_authority: publicAuthority,
        department,
        pio_details: pioDetails,
        subject,
        information_items: cleanedItems,
        time_period: timePeriod,
        file_reference_number: fileRef,
        delivery_mode: deliveryMode,
        preferred_language: preferredLanguage,
        is_first_appeal: isFirstAppeal,
        original_rti_ref: originalRtiRef,
        original_submission_date: originalSubDate,
      });
      setDraftText(res.data.rti_text);
      setIsRtl(Boolean(res.data.is_rtl));
      showNotice(
        ti('rti.generatedNotice', {
          language: res.data.language || preferredLanguage,
          provider: res.data.ai_provider || 'Janadrishti',
        })
      );
    } catch (err) {
      setError(err.response?.data?.detail || ti('rti.generateFailed'));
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
        doc_type: 'RTI application',
      });
      setDraftText(res.data.translated_text);
      setIsRtl(Boolean(res.data.is_rtl));
      showNotice(ti('rti.translatedNotice', { language: res.data.language || preferredLanguage }));
    } catch (err) {
      setError(err.response?.data?.detail || ti('rti.translateFailed', { language: preferredLanguage }));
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
          title: subject || ti('rti.generatedHeading'),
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
      a.download = `janadrishti_rti_${preferredLanguage.toLowerCase()}.${format}`;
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
      await apiClient.post('/api/rti', {
        applicant_name: applicantName,
        public_authority: publicAuthority,
        pio_details: pioDetails,
        subject,
        information_items: infoItems.map((s) => s.trim()).filter(Boolean),
        time_period: timePeriod,
        file_reference_number: fileRef,
        delivery_mode: deliveryMode,
        document_language: preferredLanguage,
        generated_rti: draftText,
        department: department || publicAuthority || 'Public Authority',
        status: 'Draft',
        is_first_appeal: isFirstAppeal,
      });
      showNotice(ti('rti.savedNotice'));
    } catch (err) {
      setError(err.response?.data?.detail || ti('rti.saveFailed'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 dark:border-slate-800 pb-4">
        <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
          <Scale className="text-amber-500" />
          <span>{ti('nav.rtiGenerator')}</span>
        </h2>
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
        <form onSubmit={handleGenerate} className="lg:col-span-6 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3.5 shadow-sm">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('rti.applicantName')}
              </label>
              <input
                type="text"
                value={applicantName}
                onChange={(e) => setApplicantName(e.target.value)}
                placeholder={ti('rti.applicantNamePlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
              {preferredLanguage !== 'English' && applicantName.trim() && (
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
                  <div className="font-semibold text-indigo-800 dark:text-indigo-200">
                    {ti('rti.transliteratePreviewLabel')}
                  </div>
                  <input
                    type="text"
                    value={namePreview}
                    onChange={(e) => setNamePreview(e.target.value)}
                    className="w-full px-2 py-1 text-xs rounded border border-indigo-200 dark:border-indigo-800 bg-white dark:bg-slate-900"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setApplicantName(namePreview);
                        setNamePreview('');
                      }}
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
                {ti('rti.publicAuthority')}
              </label>
              <input
                type="text"
                required
                value={publicAuthority}
                onChange={(e) => setPublicAuthority(e.target.value)}
                placeholder={ti('rti.publicAuthorityPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('rti.department')}
              </label>
              <input
                type="text"
                required
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder={ti('rti.departmentPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('rti.pioDetails')}
              </label>
              <input
                type="text"
                value={pioDetails}
                onChange={(e) => setPioDetails(e.target.value)}
                placeholder={ti('rti.pioDetailsPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('rti.timePeriod')}
              </label>
              <input
                type="text"
                value={timePeriod}
                onChange={(e) => setTimePeriod(e.target.value)}
                placeholder={ti('rti.timePeriodPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
            <div>
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
                {ti('rti.fileRef')}
              </label>
              <input
                type="text"
                value={fileRef}
                onChange={(e) => setFileRef(e.target.value)}
                placeholder={ti('rti.fileRefPlaceholder')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 rtl-keep-ltr"
              />
            </div>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('rti.subject')}
            </label>
            <input
              type="text"
              required
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder={ti('rti.subjectPlaceholder')}
              className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            />
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400">
                {ti('rti.infoRequests')}
              </label>
              <button
                type="button"
                onClick={handleAddItem}
                className="text-xs font-bold text-amber-600 dark:text-amber-400 inline-flex items-center gap-1"
              >
                <Plus size={13} />
                <span>{ti('rti.addItemBtn')}</span>
              </button>
            </div>
            {infoItems.map((item, idx) => (
              <div key={idx} className="flex gap-2">
                <input
                  type="text"
                  value={item}
                  onChange={(e) => handleItemChange(idx, e.target.value)}
                  placeholder={ti('rti.infoPointPlaceholder', { num: idx + 1 })}
                  className="flex-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
                />
                {infoItems.length > 1 && (
                  <button
                    type="button"
                    onClick={() => handleRemoveItem(idx)}
                    className="p-2 text-rose-500 rounded-xl border border-slate-200 dark:border-slate-700"
                    title={ti('rti.removeItemTitle')}
                    aria-label={ti('rti.removeItemTitle')}
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('rti.deliveryModeLabel')}
            </label>
            <select
              aria-label={ti('rti.deliveryModeLabel')}
              value={deliveryMode}
              onChange={(e) => setDeliveryMode(e.target.value)}
              className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            >
              <option value="Electronic / Portal & Email">{ti('rti.deliveryElectronic')}</option>
              <option value="Certified Hard Copy via Post">{ti('rti.deliveryPost')}</option>
              <option value="Inspection of Records + Certified Extracts">{ti('rti.deliveryInspection')}</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-500 dark:text-slate-400 block">
              {ti('rti.filingTypeLabel')}
            </label>
            <select
              aria-label={ti('rti.filingTypeLabel')}
              value={isFirstAppeal ? 'first_appeal' : 'initial'}
              onChange={(e) => setIsFirstAppeal(e.target.value === 'first_appeal')}
              className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
            >
              <option value="initial">{ti('rti.filingInitial')}</option>
              <option value="first_appeal">{ti('rti.filingFirstAppeal')}</option>
            </select>
          </div>

          {isFirstAppeal && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                placeholder={ti('rti.originalAckPlaceholder')}
                value={originalRtiRef}
                onChange={(e) => setOriginalRtiRef(e.target.value)}
                className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
              <input
                type="date"
                title={ti('rti.originalSubDateTitle')}
                aria-label={ti('rti.originalSubDateTitle')}
                value={originalSubDate}
                onChange={(e) => setOriginalSubDate(e.target.value)}
                className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100"
              />
            </div>
          )}

          <LanguageSelector
            value={preferredLanguage}
            onChange={(val) => {
              setManualLangChosen(true);
              setPreferredLanguage(val);
              if (val) setDocLang(val);
            }}
          />

          <button
            type="submit"
            disabled={generating}
            className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs rounded-xl inline-flex items-center justify-center gap-1.5 shadow-md"
          >
            <Sparkles size={15} />
            <span>{generating ? ti('common.loading') : ti('citizen.generateRtiBtn')}</span>
          </button>
        </form>

        <div className="lg:col-span-6 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-3">
            <h3 className="font-extrabold text-sm uppercase tracking-wider text-slate-900 dark:text-white">
              {ti('rti.generatedHeading')}
            </h3>
            {draftText && (
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => handleGenerate()}
                  disabled={generating}
                  className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] font-bold inline-flex items-center gap-1 text-slate-700 dark:text-slate-200"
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
                  <span>
                    {translating ? ti('rti.translating') : ti('rti.translateTo', { language: preferredLanguage })}
                  </span>
                </button>
              </div>
            )}
          </div>

          <textarea
            dir={isRtl ? 'rtl' : 'ltr'}
            value={draftText}
            onChange={(e) => setDraftText(e.target.value)}
            placeholder={ti('rti.draftPlaceholder')}
            className={`w-full h-80 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 text-xs leading-relaxed focus:outline-none focus:border-amber-500 ${isRtl ? 'text-right' : 'text-left'}`}
          />

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs font-bold">
            <button
              type="button"
              disabled={!draftText}
              onClick={() => {
                navigator.clipboard?.writeText(draftText);
                showNotice(ti('rti.copiedNotice'));
              }}
              className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200 inline-flex items-center justify-center gap-1 disabled:opacity-40"
            >
              <Copy size={13} />
              <span>{ti('common.copy')}</span>
            </button>
            <button
              type="button"
              disabled={!draftText}
              onClick={() => handleDownload('pdf')}
              className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200 inline-flex items-center justify-center gap-1 disabled:opacity-40"
            >
              <Download size={13} />
              <span>{ti('common.downloadPdf')}</span>
            </button>
            <button
              type="button"
              disabled={!draftText}
              onClick={() => handleDownload('docx')}
              className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200 inline-flex items-center justify-center gap-1 disabled:opacity-40"
            >
              <Download size={13} />
              <span>{ti('common.downloadDocx')}</span>
            </button>
            <button
              type="button"
              disabled={!draftText}
              onClick={() => handleDownload('txt')}
              className="py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200 inline-flex items-center justify-center gap-1 disabled:opacity-40"
            >
              <Download size={13} />
              <span>{ti('common.downloadTxt')}</span>
            </button>
            <button
              type="button"
              disabled={!draftText || saving}
              onClick={handleSaveDraft}
              className="py-2 rounded-xl bg-slate-900 dark:bg-amber-500 text-white dark:text-slate-950 inline-flex items-center justify-center gap-1 disabled:opacity-40"
            >
              <Save size={13} />
              <span>{saving ? ti('common.loading') : ti('citizen.saveDraftBtn')}</span>
            </button>
            {isSafeExternalUrl('https://rtionline.karnataka.gov.in/') && (
              <a
                href="https://rtionline.karnataka.gov.in/"
                target="_blank"
                rel="noopener noreferrer"
                className="py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white inline-flex items-center justify-center gap-1"
              >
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

export default RtiGenerator;
