import React, { useState, useContext } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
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
  User,
  Phone,
  AlertCircle,
  Globe,
  Home,
  Eye,
  EyeOff,
} from 'lucide-react';

const EMAIL_FORMAT_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const Register = () => {
  const { lang, setLang, enabledLanguages, ti } = useContext(ThemeContext);
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [mobileNumber, setMobileNumber] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [langPref, setLangPref] = useState(lang || 'kn');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(false);

  const policy = evaluatePasswordPolicy(password, '', email);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const normalizedEmail = email.trim().toLowerCase();
    if (!EMAIL_FORMAT_RE.test(normalizedEmail)) {
      setError(ti('auth.invalidEmailError'));
      return;
    }
    if (!policy.allValid) {
      setError(ti('auth.reqNotCommon'));
      return;
    }

    setLoading(true);
    try {
      await apiClient.post('/api/auth/register', {
        name: name.trim(),
        email: normalizedEmail,
        mobile_number: mobileNumber.trim() || null,
        password,
        language_preference: langPref,
      });
      await setLang(langPref);
      setSuccess(true);
      setTimeout(() => {
        navigate('/login');
      }, 1500);
    } catch (err) {
      setError(mapAuthErrorMessage(err, ti, 'errors.registrationFailed'));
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
            <ShieldCheck size={28} />
          </div>
          <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {ti('auth.createAccountTitle')}
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {ti('auth.createAccountSubtitle')}
          </p>
        </div>

        {success && (
          <div className="p-4 bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 rounded-xl text-sm font-semibold text-center">
            {ti('auth.registerSuccess')}
          </div>
        )}

        {error && (
          <div role="alert" className="flex items-center gap-2 p-3.5 bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 rounded-xl text-sm font-medium">
            <AlertCircle size={16} className="shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
              {ti('auth.fullName')}
            </label>
            <div className="relative">
              <User size={18} className="absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={ti('auth.fullNamePlaceholder')}
                className="w-full ps-10 pe-4 py-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 focus:outline-none focus:border-amber-500 transition-all text-sm"
              />
            </div>
          </div>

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
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
              {ti('auth.mobileOptional')}
            </label>
            <div className="relative">
              <Phone size={18} className="absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="tel"
                value={mobileNumber}
                onChange={(e) => setMobileNumber(e.target.value)}
                placeholder={ti('auth.mobilePlaceholder')}
                className="w-full ps-10 pe-4 py-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 focus:outline-none focus:border-amber-500 transition-all text-sm rtl-keep-ltr"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
              {ti('auth.password')}
            </label>
            <div className="relative">
              <Lock size={18} className="absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type={showPassword ? 'text' : 'password'}
                required
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="•••••••••••••••"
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
            <PasswordStrengthChecklist password={password} email={email} ti={ti} />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block">
              {ti('auth.preferredLanguage')}
            </label>
            <div className="relative">
              <Globe size={18} className="absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <select
                value={langPref}
                onChange={(e) => {
                  setLangPref(e.target.value);
                  setLang(e.target.value);
                }}
                className="w-full ps-10 pe-4 py-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 focus:outline-none focus:border-amber-500 transition-all text-sm"
              >
                {enabledLanguages.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.nativeName} ({item.name})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 bg-amber-500 hover:bg-amber-400 disabled:opacity-60 text-slate-950 font-bold rounded-xl transition-all duration-300 shadow-lg shadow-amber-500/10 flex items-center justify-center gap-2"
          >
            {loading ? ti('auth.creatingAccount') : ti('auth.registerBtn')}
          </button>
        </form>

        <div className="text-center text-sm text-slate-500 dark:text-slate-400 pt-2 border-t border-slate-200 dark:border-slate-800">
          <span>{ti('auth.haveAccount')} </span>
          <Link to="/login" className="font-bold text-amber-600 dark:text-amber-400 hover:underline">
            {ti('auth.signInBtn')}
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Register;
