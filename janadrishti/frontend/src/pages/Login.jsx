import React, { useState, useContext, useEffect } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import GlobalLanguageSelector from '../components/GlobalLanguageSelector';
import ThemeSwitcher from '../components/ThemeSwitcher';
import PasswordStrengthChecklist, {
  evaluatePasswordPolicy,
  mapAuthErrorMessage,
} from '../components/PasswordStrengthChecklist';
import apiClient from '../api/client';
import {
  ShieldCheck,
  Mail,
  Lock,
  AlertCircle,
  CheckCircle,
  Home,
  Eye,
  EyeOff,
  KeyRound,
  ArrowLeft,
} from 'lucide-react';

const Login = () => {
  const { ti } = useContext(ThemeContext);
  const { login } = useContext(AuthContext);
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState(() => location.state?.notice || '');
  const [loading, setLoading] = useState(false);

  // Forgot Password / Single-Use Reset Token states
  const [mode, setMode] = useState('login'); // 'login' | 'forgot' | 'token'
  const [emailConfigured, setEmailConfigured] = useState(null);
  const [resetEmail, setResetEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [resetNewPw, setResetNewPw] = useState('');
  const [resetConfirmPw, setResetConfirmPw] = useState('');
  const [showResetPw, setShowResetPw] = useState(false);
  const [showResetConfirmPw, setShowResetConfirmPw] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const urlToken = params.get('reset_token');
    if (urlToken) {
      setResetToken(urlToken);
      setMode('token');
    }
  }, [location.search]);

  const openForgotMode = async () => {
    setError('');
    setNotice('');
    setMode('forgot');
    try {
      const res = await apiClient.get('/api/auth/password-reset-status');
      setEmailConfigured(Boolean(res.data?.email_delivery_configured));
    } catch {
      setEmailConfigured(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append('username', email.trim().toLowerCase());
      formData.append('password', password);

      const response = await apiClient.post('/api/auth/login', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });

      const { access_token } = response.data;
      const profile = await login(access_token);

      if (!profile) {
        setError(ti('errors.loginFailed'));
        return;
      }

      if (profile.role === 'CITIZEN') {
        navigate(profile.must_change_password ? '/citizen/profile' : '/citizen/dashboard', { replace: true });
      } else if (profile.role === 'OFFICER' || profile.role === 'OVERSIGHT_OFFICER') {
        navigate(profile.must_change_password ? '/oversight/profile' : '/oversight/dashboard', { replace: true });
      } else {
        navigate(profile.must_change_password ? '/admin/profile' : '/admin/dashboard', { replace: true });
      }
    } catch (err) {
      setError(err.response?.data?.detail || ti('errors.loginFailed'));
    } finally {
      setLoading(false);
    }
  };

  const handleForgotSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    setLoading(true);
    try {
      const res = await apiClient.post('/api/auth/forgot-password', {
        email: resetEmail.trim().toLowerCase(),
      });
      const configured = Boolean(res.data?.email_delivery_configured);
      setEmailConfigured(configured);
      setNotice(configured ? res.data.message : ti('auth.emailNotConfiguredNotice'));
    } catch (err) {
      setError(mapAuthErrorMessage(err, ti, 'errors.networkError'));
    } finally {
      setLoading(false);
    }
  };

  const resetPolicy = evaluatePasswordPolicy(resetNewPw, '', resetEmail, resetConfirmPw);

  const handleResetTokenSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    if (resetNewPw !== resetConfirmPw) {
      setError(ti('auth.passwordMismatchError'));
      return;
    }
    if (!resetPolicy.allValid) {
      setError(ti('auth.reqNotCommon'));
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.post('/api/auth/reset-password', {
        token: resetToken.trim(),
        new_password: resetNewPw,
      });
      setNotice(res.data?.message || ti('auth.passwordChangedSuccess'));
      setResetToken('');
      setResetNewPw('');
      setResetConfirmPw('');
      setMode('login');
    } catch (err) {
      setError(mapAuthErrorMessage(err, ti, 'errors.networkError'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900 p-4 flex flex-col">
      <div className="max-w-md w-full mx-auto flex items-center justify-between py-3">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-600 dark:text-slate-300 hover:text-amber-600"
        >
          <Home size={15} />
          <span>{ti('nav.home')}</span>
        </Link>
        <div className="flex items-center gap-2">
          <GlobalLanguageSelector compact />
          <ThemeSwitcher />
        </div>
      </div>

      <div className="max-w-md w-full mx-auto my-6 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-8 shadow-xl space-y-6">
        <div className="text-center space-y-2">
          <div className="w-12 h-12 rounded-2xl bg-amber-500/10 text-amber-500 flex items-center justify-center mx-auto">
            {mode === 'login' ? <ShieldCheck size={28} /> : <KeyRound size={28} />}
          </div>
          <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {mode === 'login' ? ti('auth.signInTitle') : ti('auth.forgotPasswordTitle')}
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {mode === 'login' ? ti('auth.signInSubtitle') : ti('auth.forgotPasswordSubtitle')}
          </p>
        </div>

        {notice && (
          <div role="status" className="flex items-start gap-2 p-3.5 bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-300 rounded-xl text-xs font-semibold">
            <CheckCircle size={16} className="shrink-0 mt-0.5" />
            <span>{notice}</span>
          </div>
        )}

        {error && (
          <div role="alert" className="flex items-center gap-2 p-3.5 bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 rounded-xl text-sm font-medium">
            <AlertCircle size={16} className="shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {mode === 'login' && (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
                {ti('auth.email')}
              </label>
              <div className="relative">
                <Mail size={18} className="absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@gmail.com"
                  className="w-full ps-10 pe-4 py-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 focus:outline-none focus:border-amber-500 transition-all text-sm rtl-keep-ltr"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
                  {ti('auth.password')}
                </label>
                <button
                  type="button"
                  data-testid="forgot-password-link"
                  onClick={openForgotMode}
                  className="text-xs font-bold text-amber-600 dark:text-amber-400 hover:underline"
                >
                  {ti('auth.forgotPasswordLink')}
                </button>
              </div>
              <div className="relative">
                <Lock size={18} className="absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full ps-10 pe-11 py-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 focus:outline-none focus:border-amber-500 transition-all text-sm rtl-keep-ltr"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? ti('auth.hidePassword') : ti('auth.showPassword')}
                  className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-xl transition-all shadow-lg shadow-amber-500/10 flex items-center justify-center gap-2"
            >
              {loading ? ti('auth.signingIn') : ti('auth.signInBtn')}
            </button>
          </form>
        )}

        {mode === 'forgot' && (
          <div className="space-y-4">
            {emailConfigured === false && (
              <div
                data-testid="email-not-configured-notice"
                className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-200 leading-relaxed"
              >
                {ti('auth.emailNotConfiguredNotice')}
              </div>
            )}
            <form onSubmit={handleForgotSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
                  {ti('auth.email')}
                </label>
                <input
                  type="email"
                  required
                  value={resetEmail}
                  onChange={(e) => setResetEmail(e.target.value)}
                  placeholder="name@gmail.com"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm rtl-keep-ltr"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-xl text-xs"
              >
                {loading ? ti('common.loading') : ti('auth.sendResetLinkBtn')}
              </button>
            </form>
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs pt-2 border-t border-slate-200 dark:border-slate-800">
              <button
                type="button"
                onClick={() => {
                  setError('');
                  setMode('token');
                }}
                className="font-bold text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                {ti('auth.haveResetTokenBtn')}
              </button>
              <button
                type="button"
                onClick={() => {
                  setError('');
                  setNotice('');
                  setMode('login');
                }}
                className="inline-flex items-center gap-1 font-bold text-slate-600 dark:text-slate-300 hover:underline"
              >
                <ArrowLeft size={13} />
                {ti('auth.backToLogin')}
              </button>
            </div>
          </div>
        )}

        {mode === 'token' && (
          <div className="space-y-4">
            <form onSubmit={handleResetTokenSubmit} className="space-y-3">
              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-500 uppercase block">{ti('auth.resetTokenLabel')}</label>
                <input
                  type="text"
                  required
                  value={resetToken}
                  onChange={(e) => setResetToken(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs font-mono rtl-keep-ltr"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-500 uppercase block">{ti('auth.newPassword')}</label>
                <div className="relative">
                  <input
                    type={showResetPw ? 'text' : 'password'}
                    required
                    value={resetNewPw}
                    onChange={(e) => setResetNewPw(e.target.value)}
                    className="w-full px-3.5 pe-10 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm rtl-keep-ltr"
                  />
                  <button
                    type="button"
                    onClick={() => setShowResetPw((p) => !p)}
                    aria-label={showResetPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                    className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 p-1"
                  >
                    {showResetPw ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>
              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-500 uppercase block">{ti('auth.confirmNewPassword')}</label>
                <div className="relative">
                  <input
                    type={showResetConfirmPw ? 'text' : 'password'}
                    required
                    value={resetConfirmPw}
                    onChange={(e) => setResetConfirmPw(e.target.value)}
                    className="w-full px-3.5 pe-10 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm rtl-keep-ltr"
                  />
                  <button
                    type="button"
                    onClick={() => setShowResetConfirmPw((p) => !p)}
                    aria-label={showResetConfirmPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                    className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 p-1"
                  >
                    {showResetConfirmPw ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>
              <PasswordStrengthChecklist
                password={resetNewPw}
                confirmPassword={resetConfirmPw}
                email={resetEmail}
                ti={ti}
              />
              <button
                type="submit"
                disabled={loading || !resetPolicy.allValid}
                className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-slate-950 font-bold rounded-xl text-xs"
              >
                {loading ? ti('common.loading') : ti('auth.resetPasswordSubmitBtn')}
              </button>
            </form>
            <button
              type="button"
              onClick={() => {
                setError('');
                setMode('login');
              }}
              className="inline-flex items-center gap-1 text-xs font-bold text-slate-600 dark:text-slate-300 hover:underline"
            >
              <ArrowLeft size={13} />
              {ti('auth.backToLogin')}
            </button>
          </div>
        )}

        <div className="text-center text-sm text-slate-500 dark:text-slate-400 pt-2 border-t border-slate-200 dark:border-slate-800">
          <span>{ti('auth.noAccount')} </span>
          <Link to="/register" className="font-bold text-amber-600 dark:text-amber-400 hover:underline">
            {ti('auth.registerBtn')}
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Login;
