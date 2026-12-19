import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import PasswordStrengthChecklist, {
  evaluatePasswordPolicy,
  mapAuthErrorMessage,
} from '../components/PasswordStrengthChecklist';
import apiClient from '../api/client';
import {
  User,
  Shield,
  Globe,
  Save,
  CheckCircle,
  AlertCircle,
  Download,
  Trash2,
  FileText,
  KeyRound,
  Eye,
  EyeOff,
} from 'lucide-react';

const ANALYTICS_CONSENT_PURPOSE = 'MODULE_B_ANONYMIZED_ANALYTICS';
const OPTIONAL_PURPOSES = [
  { code: 'MODULE_B_ANONYMIZED_ANALYTICS', label: 'Anonymized Governance Analytics', desc: 'Allow anonymized, PII-redacted grievance categories in Module B statistics.' },
  { code: 'ML_MODEL_TRAINING', label: 'ML Classifier Training', desc: 'Allow PII-redacted grievance text for supervised NLP model training (never required for core services).' },
  { code: 'OPTIONAL_VOICE_PROCESSING', label: 'Browser Voice Assistance', desc: 'Enable browser-native speech recognition (zero server audio storage).' },
  { code: 'OPTIONAL_EXTERNAL_AI', label: 'External Gemini Synthesis', desc: 'Allow PII-minimized prompts for live Gemini synthesis (core Sakala/portal tools work offline).' },
];

const EMAIL_FORMAT_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const CitizenProfile = () => {
  const { lang, setLang, enabledLanguages, langMeta, ti } = useContext(ThemeContext);
  const { user, refreshProfile, logout } = useContext(AuthContext);
  const navigate = useNavigate();

  const [name, setName] = useState(user?.name || '');
  const [emailInput, setEmailInput] = useState(user?.email || '');
  const [mobileNumber, setMobileNumber] = useState(user?.mobile_number || '');
  const [langPref, setLangPref] = useState(user?.language_preference || lang || 'kn');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [profileError, setProfileError] = useState('');

  // Self-Service Change Password state (shared across Citizen, Oversight Officer, Admin)
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [showCurrentPw, setShowCurrentPw] = useState(false);
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [pwSaving, setPwSaving] = useState(false);
  const [pwSuccess, setPwSuccess] = useState('');
  const [pwError, setPwError] = useState('');

  // Consent state
  const [consents, setConsents] = useState([]);
  const [privacySummary, setPrivacySummary] = useState(null);
  const [consentBusy, setConsentBusy] = useState(false);

  useEffect(() => {
    if (user) {
      setName((prev) => prev || user.name || '');
      setEmailInput((prev) => prev || user.email || '');
      setMobileNumber((prev) => prev || user.mobile_number || '');
    }
  }, [user]);

  const loadConsents = async () => {
    if (user?.role !== 'CITIZEN') return;
    try {
      const [cRes, pRes] = await Promise.all([
        apiClient.get('/api/citizen/consents'),
        apiClient.get('/api/privacy/citizen/summary').catch(() => ({ data: null })),
      ]);
      setConsents(cRes.data || []);
      if (pRes.data) setPrivacySummary(pRes.data);
    } catch {
      // ignore initial read errors in offline test environments
    }
  };

  useEffect(() => {
    if (user?.role === 'CITIZEN') {
      loadConsents();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role]);

  const analyticsConsent = consents.find((c) => c.purpose === ANALYTICS_CONSENT_PURPOSE);

  const handleTogglePurposeConsent = async (purposeCode) => {
    setConsentBusy(true);
    try {
      const existing = consents.find((c) => c.purpose === purposeCode);
      if (existing?.granted) {
        await apiClient.post(`/api/citizen/consents/${existing.consent_id}/withdraw`);
        setMessage(`Consent withdrawn for ${purposeCode}. Future processing excluded.`);
      } else {
        await apiClient.post('/api/citizen/consents', {
          purpose: purposeCode,
          consent_version: 'v1.1',
          granted: true,
          processing_permissions: { anonymize_text: true, exclude_personal_ids: true },
        });
        setMessage(`Granted optional consent for ${purposeCode}.`);
      }
      await loadConsents();
    } catch (err) {
      setMessage(err.response?.data?.detail || ti('errors.networkError'));
    } finally {
      setConsentBusy(false);
    }
  };

  const handleExportPersonalData = async () => {
    setConsentBusy(true);
    try {
      const res = await apiClient.get('/api/privacy/citizen/export');
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `janadrishti_personal_data_${user?.id || 'citizen'}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setMessage('Personal data JSON export downloaded cleanly.');
    } catch (err) {
      setMessage(err.response?.data?.detail || 'Failed to export personal data.');
    } finally {
      setConsentBusy(false);
    }
  };

  const handleRequestDeletion = async () => {
    if (!window.confirm('Submit an account deletion request for review? Required audit log integrity records are kept without personal narratives.')) {
      return;
    }
    setConsentBusy(true);
    try {
      const res = await apiClient.post('/api/privacy/citizen/requests', {
        request_type: 'ACCOUNT_DELETION',
        reason: 'Citizen self-service erasure request via Privacy Dashboard',
      });
      setMessage(`Privacy request ${res.data.request_uuid} submitted (${res.data.status}).`);
      await loadConsents();
    } catch (err) {
      setMessage(err.response?.data?.detail || 'Failed to submit deletion request.');
    } finally {
      setConsentBusy(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setProfileError('');
    setMessage('');
    const normEmail = emailInput.trim().toLowerCase();
    if (!EMAIL_FORMAT_RE.test(normEmail)) {
      setProfileError(ti('auth.invalidEmailError'));
      return;
    }
    setSaving(true);
    try {
      await apiClient.put('/api/auth/profile', {
        name: name.trim(),
        email: normEmail,
        mobile_number: mobileNumber.trim() || null,
        language_preference: langPref,
      });
      await setLang(langPref);
      await refreshProfile(null, { silent: true });
      setMessage(ti('auth.profileSaved'));
    } catch (err) {
      setProfileError(mapAuthErrorMessage(err, ti, 'errors.networkError'));
    } finally {
      setSaving(false);
    }
  };

  const pwPolicy = evaluatePasswordPolicy(
    newPassword,
    currentPassword,
    user?.email || emailInput,
    confirmNewPassword
  );

  const handleResetPasswordForm = () => {
    setCurrentPassword('');
    setNewPassword('');
    setConfirmNewPassword('');
    setPwError('');
    setPwSuccess('');
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwError('');
    setPwSuccess('');

    if (!currentPassword) {
      setPwError(ti('auth.currentPasswordIncorrectError'));
      return;
    }
    if (newPassword === currentPassword) {
      setPwError(ti('auth.passwordSameError'));
      return;
    }
    if (newPassword !== confirmNewPassword) {
      setPwError(ti('auth.passwordMismatchError'));
      return;
    }
    if (!pwPolicy.allValid) {
      setPwError(ti('auth.reqNotCommon'));
      return;
    }

    setPwSaving(true);
    try {
      await apiClient.post('/api/auth/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmNewPassword('');
      setPwSuccess(ti('auth.passwordChangedSuccess'));
      // Server already revoked all active tokens & incremented token_valid_after_ts;
      // Clear local session cleanly after notice renders and require fresh login with new password.
      setTimeout(async () => {
        if (typeof logout === 'function') {
          await logout();
        }
        navigate('/login', {
          replace: true,
          state: { notice: ti('auth.passwordChangedSuccess') },
        });
      }, 1200);
    } catch (err) {
      setPwError(mapAuthErrorMessage(err, ti, 'errors.networkError'));
    } finally {
      setPwSaving(false);
    }
  };

  return (
    <div className="max-w-xl space-y-6">
      <div>
        <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
          <User className="text-amber-500" />
          <span>{ti('auth.profileTitle')}</span>
        </h2>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {ti('auth.profileSubtitle')}
        </p>
      </div>

      {user?.must_change_password && (
        <div
          role="alert"
          data-testid="must-change-password-banner"
          className="p-3.5 rounded-xl bg-amber-500/15 border border-amber-500/40 text-amber-800 dark:text-amber-200 text-xs font-bold flex items-start gap-2"
        >
          <KeyRound size={16} className="shrink-0 mt-0.5" />
          <span>{ti('auth.mustChangePasswordBanner')}</span>
        </div>
      )}

      {message && (
        <div role="status" aria-live="polite" className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs font-bold flex items-center gap-2">
          <CheckCircle size={15} />
          <span>{message}</span>
        </div>
      )}

      {profileError && (
        <div role="alert" className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-bold flex items-center gap-2">
          <AlertCircle size={15} />
          <span>{profileError}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
        <div className="space-y-1">
          <label className="text-[10px] font-bold text-slate-400 uppercase">{ti('auth.email')}</label>
          <input
            type="email"
            required
            value={emailInput}
            onChange={(e) => setEmailInput(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs rtl-keep-ltr"
          />
          <p className="text-[11px] text-slate-400">{ti('auth.emailUpdateNote')}</p>
        </div>

        <div className="space-y-1">
          <label className="text-[10px] font-bold text-slate-400 uppercase">{ti('auth.mobileOptional')}</label>
          <input
            type="tel"
            value={mobileNumber}
            onChange={(e) => setMobileNumber(e.target.value)}
            placeholder={ti('auth.mobilePlaceholder')}
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs rtl-keep-ltr"
          />
        </div>

        <div className="space-y-1">
          <label className="text-[10px] font-bold text-slate-400 uppercase">{ti('auth.assignedRole')}</label>
          <div className="px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-100 dark:bg-slate-900 text-xs font-bold flex items-center gap-2 text-emerald-600 dark:text-emerald-400">
            <Shield size={14} />
            <span className="rtl-keep-ltr">{user?.role || 'CITIZEN'}</span>
          </div>
        </div>

        <div className="space-y-1">
          <label className="text-[10px] font-bold text-slate-400 uppercase">{ti('auth.fullName')}</label>
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm"
          />
        </div>

        <div className="space-y-1">
          <label className="text-[10px] font-bold text-slate-400 uppercase flex items-center gap-1">
            <Globe size={12} />
            <span>{ti('common.interfaceLanguage')}</span>
          </label>
          <select
            value={langPref}
            onChange={(e) => setLangPref(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm"
          >
            {enabledLanguages.map((item) => (
              <option key={item.code} value={item.code}>
                {item.nativeName} — {item.name} ({item.script})
              </option>
            ))}
          </select>
          <p className="text-[11px] text-slate-400 pt-1">
            {langMeta?.scriptConvention}
          </p>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="px-5 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs flex items-center gap-1.5"
        >
          <Save size={14} />
          <span>{saving ? ti('common.loading') : ti('auth.saveProfile')}</span>
        </button>
      </form>

      {/* Self-Service Change Password Section (All Portals) */}
      <section
        data-testid="change-password-section"
        aria-label={ti('auth.changePasswordTitle')}
        className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm"
      >
        <div>
          <h3 className="text-base font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
            <KeyRound size={17} className="text-amber-500" />
            <span>{ti('auth.changePasswordTitle')}</span>
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            {ti('auth.changePasswordSubtitle')}
          </p>
        </div>

        {pwSuccess && (
          <div
            role="status"
            data-testid="password-change-success"
            className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-300 text-xs font-bold flex items-center gap-2"
          >
            <CheckCircle size={15} />
            <span>{pwSuccess}</span>
          </div>
        )}

        {pwError && (
          <div
            role="alert"
            data-testid="password-change-error"
            className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-bold flex items-center gap-2"
          >
            <AlertCircle size={15} />
            <span>{pwError}</span>
          </div>
        )}

        <form onSubmit={handleChangePassword} className="space-y-3.5">
          <div className="space-y-1">
            <label className="text-[10px] font-bold text-slate-400 uppercase block">
              {ti('auth.currentPassword')}
            </label>
            <div className="relative">
              <input
                type={showCurrentPw ? 'text' : 'password'}
                required
                data-testid="current-password-input"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full px-3.5 pe-10 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm rtl-keep-ltr"
              />
              <button
                type="button"
                onClick={() => setShowCurrentPw((p) => !p)}
                aria-label={showCurrentPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
              >
                {showCurrentPw ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-[10px] font-bold text-slate-400 uppercase block">
              {ti('auth.newPassword')}
            </label>
            <div className="relative">
              <input
                type={showNewPw ? 'text' : 'password'}
                required
                data-testid="new-password-input"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full px-3.5 pe-10 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm rtl-keep-ltr"
              />
              <button
                type="button"
                onClick={() => setShowNewPw((p) => !p)}
                aria-label={showNewPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
              >
                {showNewPw ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-[10px] font-bold text-slate-400 uppercase block">
              {ti('auth.confirmNewPassword')}
            </label>
            <div className="relative">
              <input
                type={showConfirmPw ? 'text' : 'password'}
                required
                data-testid="confirm-password-input"
                autoComplete="new-password"
                value={confirmNewPassword}
                onChange={(e) => setConfirmNewPassword(e.target.value)}
                className="w-full px-3.5 pe-10 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm rtl-keep-ltr"
              />
              <button
                type="button"
                onClick={() => setShowConfirmPw((p) => !p)}
                aria-label={showConfirmPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
              >
                {showConfirmPw ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          <PasswordStrengthChecklist
            password={newPassword}
            currentPassword={currentPassword}
            email={user?.email || emailInput}
            confirmPassword={confirmNewPassword}
            ti={ti}
          />

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="submit"
              disabled={pwSaving || !currentPassword || !pwPolicy.allValid}
              data-testid="update-password-btn"
              className="px-5 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-slate-950 font-bold text-xs flex items-center gap-1.5"
            >
              <KeyRound size={14} />
              <span>{pwSaving ? ti('auth.updatingPassword') : ti('auth.updatePasswordBtn')}</span>
            </button>
            <button
              type="button"
              onClick={handleResetPasswordForm}
              data-testid="cancel-password-btn"
              className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-900 font-bold text-xs"
            >
              {ti('common.cancel')}
            </button>
          </div>
        </form>
      </section>

      {/* Phase 9 DPDP Citizen Privacy Dashboard & Purpose-Specific Consent Ledger */}
      {user?.role === 'CITIZEN' && (
        <section aria-label="Citizen Privacy Dashboard" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
          <div>
            <h3 className="text-sm font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
              <Shield size={16} className="text-amber-500" />
              <span>DPDP Act Data Consent &amp; Citizen Privacy Dashboard</span>
            </h3>
            <p className="text-xs text-slate-500 mt-1">
              {privacySummary?.privacy_notice ||
                'Control each optional data purpose independently. Refusing or withdrawing optional consent never disables Sakala deadline checks, complaint/RTI drafting, or core citizen assistance.'}
            </p>
          </div>

          <div className="space-y-2.5">
            {OPTIONAL_PURPOSES.map((p) => {
              const rec = consents.find((c) => c.purpose === p.code);
              const isGranted = Boolean(rec?.granted);
              return (
                <div key={p.code} className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-bold text-slate-900 dark:text-white">{p.label}</p>
                    <p className="text-[11px] text-slate-500">{p.desc}</p>
                    <p className="text-[10px] font-mono mt-0.5 text-slate-400">
                      Status: <strong className={isGranted ? 'text-emerald-600' : 'text-slate-500'}>{isGranted ? 'GRANTED' : rec ? 'WITHDRAWN' : 'NOT GRANTED'}</strong>
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={consentBusy}
                    onClick={() => handleTogglePurposeConsent(p.code)}
                    className={`px-3 py-1.5 rounded-xl font-bold text-xs shrink-0 ${
                      isGranted
                        ? 'bg-rose-600 hover:bg-rose-500 text-white'
                        : 'bg-emerald-600 hover:bg-emerald-500 text-white'
                    }`}
                  >
                    {isGranted ? 'Withdraw' : 'Grant Optional Consent'}
                  </button>
                </div>
              );
            })}
          </div>

          <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-slate-500">
              Active Analytics Status:{' '}
              <strong className={analyticsConsent?.granted ? 'text-emerald-600' : 'text-slate-600 dark:text-slate-300'}>
                {analyticsConsent?.granted ? 'GRANTED (Anonymized Only)' : analyticsConsent ? 'WITHDRAWN' : 'NOT GRANTED'}
              </strong>
              {privacySummary && ` · Stored Conversations: ${privacySummary.conversations_count}`}
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={consentBusy}
                onClick={handleExportPersonalData}
                className="px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold inline-flex items-center gap-1.5"
              >
                <Download size={13} /> Export My Data (JSON)
              </button>
              <button
                type="button"
                disabled={consentBusy}
                onClick={handleRequestDeletion}
                className="px-3 py-1.5 rounded-xl border border-rose-400 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/30 text-xs font-bold inline-flex items-center gap-1.5"
              >
                <Trash2 size={13} /> Request Account Deletion
              </button>
            </div>
          </div>

          {privacySummary?.privacy_requests?.length > 0 && (
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1.5">
              <p className="text-[11px] font-bold uppercase text-slate-400 flex items-center gap-1">
                <FileText size={12} /> Submitted Privacy Requests
              </p>
              {privacySummary.privacy_requests.slice(0, 5).map((r) => (
                <div key={r.request_uuid} className="text-xs flex justify-between p-2 rounded-lg bg-slate-50 dark:bg-slate-900">
                  <span className="font-mono font-bold">{r.request_uuid} ({r.request_type})</span>
                  <span className="font-semibold text-amber-600 dark:text-amber-400">{r.status}</span>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
};

export default CitizenProfile;
