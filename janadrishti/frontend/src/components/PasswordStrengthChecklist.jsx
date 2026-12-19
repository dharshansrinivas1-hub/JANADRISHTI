import React from 'react';
import { Check, Circle } from 'lucide-react';

export const COMPROMISED_PASSWORDS = new Set([
  'admin123',
  'officer123',
  'citizen123',
  'pass123',
  'password',
  'password123',
  'password@123',
  '123456',
  '12345678',
  '123456789',
  '1234567890',
  'qwerty',
  'qwerty123',
  'letmein',
  'welcome123',
  'janadrishti',
  'janadrishti123',
  'admin@123',
  'test@123',
  'changeme123',
]);

export function evaluatePasswordPolicy(password = '', currentPassword = '', email = '', confirmPassword = null) {
  const val = String(password || '');
  const trimmedLower = val.trim().toLowerCase();
  const normEmail = String(email || '').trim().toLowerCase();
  const localPart = normEmail.includes('@') ? normEmail.split('@')[0] : '';

  const min8 = val.length >= 8 && val.length <= 256 && Boolean(val.trim());
  const isPassphrase = val.length >= 15;
  const hasLetter = /[A-Za-z]/.test(val);
  const hasDigit = /\d/.test(val);
  const hasLower = /[a-z]/.test(val);
  const hasUpper = /[A-Z]/.test(val);
  const hasSymbol = /[^A-Za-z0-9\s]/.test(val);
  const classes = [hasLower, hasUpper, hasDigit, hasSymbol].filter(Boolean).length;
  const wordsCount = val.trim().split(/\s+/).filter(Boolean).length;
  const letterDigit = isPassphrase ? classes >= 2 || wordsCount >= 3 : hasLetter && hasDigit;
  const variety = new Set(val).size >= 4;
  const notCommon = Boolean(val) && !COMPROMISED_PASSWORDS.has(trimmedLower);
  const matchesEmail =
    Boolean(trimmedLower) &&
    (trimmedLower === normEmail || (localPart.length >= 4 && trimmedLower === localPart));
  const notSameCurrent =
    Boolean(val) && (!currentPassword || val !== currentPassword) && !matchesEmail;
  const matchesConfirm = confirmPassword === null ? true : Boolean(val) && val === confirmPassword;

  let score = 0;
  if (min8) score += 1;
  if (letterDigit && variety) score += 1;
  if (notCommon && notSameCurrent) score += 1;
  if (isPassphrase && (classes >= 3 || wordsCount >= 3)) score += 1;

  let strengthKey = 'auth.strengthWeak';
  let barClass = 'bg-rose-500';
  if (score >= 4) {
    strengthKey = 'auth.strengthStrong';
    barClass = 'bg-emerald-500';
  } else if (score === 3) {
    strengthKey = 'auth.strengthGood';
    barClass = 'bg-blue-500';
  } else if (score === 2) {
    strengthKey = 'auth.strengthFair';
    barClass = 'bg-amber-500';
  }

  return {
    min8,
    letterDigit,
    variety,
    notCommon,
    notSameCurrent,
    matchesConfirm,
    isPassphrase,
    score,
    strengthKey,
    barClass,
    allValid: min8 && letterDigit && variety && notCommon && notSameCurrent && matchesConfirm,
  };
}

export function mapAuthErrorMessage(err, ti, fallbackKey = 'errors.networkError') {
  const detail = err?.response?.data?.detail;
  const code = err?.response?.headers?.['x-error-code'];
  const text = typeof detail === 'string' ? detail : '';

  if (code === 'EMAIL_ALREADY_EXISTS' || /email already registered/i.test(text)) {
    return ti('auth.emailDuplicateError');
  }
  if (code === 'MOBILE_ALREADY_EXISTS' || /mobile number already registered/i.test(text)) {
    return ti('auth.mobileDuplicateError');
  }
  if (code === 'INCORRECT_CURRENT_PASSWORD' || /current password is incorrect/i.test(text)) {
    return ti('auth.currentPasswordIncorrectError');
  }
  if (code === 'NEW_PASSWORD_SAME_AS_CURRENT' || /must be different from your current/i.test(text)) {
    return ti('auth.passwordSameError');
  }
  if (err?.response?.status === 429 || /too many/i.test(text)) {
    return ti('auth.passwordRateLimitedError');
  }
  if (Array.isArray(detail) && detail[0]?.msg) {
    return String(detail[0].msg).replace(/^Value error,\s*/i, '');
  }
  return text || ti(fallbackKey);
}

const PasswordStrengthChecklist = ({
  password,
  currentPassword = '',
  email = '',
  confirmPassword = null,
  ti,
}) => {
  const evalRes = evaluatePasswordPolicy(password, currentPassword, email, confirmPassword);
  const pct = Math.max(10, Math.min(100, evalRes.score * 25));

  const items = [
    { ok: evalRes.min8, label: ti('auth.reqMin8') },
    { ok: evalRes.letterDigit && evalRes.variety, label: ti('auth.reqLetterDigit') },
    { ok: evalRes.notCommon, label: ti('auth.reqNotCommon') },
    { ok: evalRes.notSameCurrent, label: ti('auth.reqNotSameCurrent') },
  ];
  if (confirmPassword !== null) {
    items.push({ ok: evalRes.matchesConfirm, label: ti('auth.reqMatchConfirm') });
  }

  return (
    <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 space-y-2.5 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-bold text-slate-600 dark:text-slate-300">
          {ti('auth.passwordStrengthLabel')}
        </span>
        <span className="font-extrabold text-slate-800 dark:text-slate-100" data-testid="password-strength-label">
          {ti(evalRes.strengthKey)}
        </span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        className="w-full h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden"
      >
        <div
          className={`h-full transition-all duration-300 ${evalRes.barClass}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <ul className="space-y-1">
        {items.map((item, idx) => (
          <li
            key={idx}
            className={`flex items-start gap-1.5 text-[11px] ${
              item.ok ? 'text-emerald-600 dark:text-emerald-400 font-semibold' : 'text-slate-500 dark:text-slate-400'
            }`}
          >
            {item.ok ? (
              <Check size={13} className="shrink-0 mt-0.5" />
            ) : (
              <Circle size={11} className="shrink-0 mt-1 opacity-60" />
            )}
            <span>{item.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default PasswordStrengthChecklist;
