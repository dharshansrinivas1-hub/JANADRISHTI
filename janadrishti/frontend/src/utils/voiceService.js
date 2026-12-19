/**
 * Phase 9+ Voice Assistance Service (Browser Web Speech API STT + TTS with Privacy & Voice-Match Safeguards).
 * - Never auto-records or continuously listens in the background.
 * - Never stores raw audio on server.
 * - Supports all 25 Janadrishti portal languages with graceful BCP-47 fallback and explicit user error feedback.
 */

export const VOICE_LOCALE_MAP = {
  kn: 'kn-IN',
  en: 'en-IN',
  hi: 'hi-IN',
  ta: 'ta-IN',
  te: 'te-IN',
  ml: 'ml-IN',
  mr: 'mr-IN',
  bn: 'bn-IN',
  gu: 'gu-IN',
  pa: 'pa-IN',
  ur: 'ur-IN',
  or: 'or-IN',
  as: 'as-IN',
  ne: 'ne-NP',
  sa: 'sa-IN',
  sd: 'sd-IN',
  ks: 'ks-IN',
  kok: 'kok-IN',
  mai: 'mai-IN',
  doi: 'doi-IN',
  brx: 'hi-IN',
  tcy: 'kn-IN',
  kfa: 'kn-IN',
  sat: 'hi-IN',
  mni: 'bn-IN',
};

export function isSpeechRecognitionSupported() {
  return typeof window !== 'undefined' && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function isSpeechSynthesisSupported() {
  return typeof window !== 'undefined' && Boolean(window.speechSynthesis);
}

export function getBcp47ForLang(langCode) {
  const clean = (langCode || 'kn').toLowerCase().split('-')[0];
  return VOICE_LOCALE_MAP[clean] || 'en-IN';
}

export function detectScriptLang(text, fallbackLang = 'en') {
  const sample = String(text || '');
  if (/[\u0C80-\u0CFF]/.test(sample)) return 'kn';
  if (/[\u0900-\u097F]/.test(sample)) return fallbackLang === 'mr' ? 'mr' : 'hi';
  if (/[\u0B80-\u0BFF]/.test(sample)) return 'ta';
  if (/[\u0C00-\u0C7F]/.test(sample)) return 'te';
  if (/[\u0D00-\u0D7F]/.test(sample)) return 'ml';
  if (/[\u0A80-\u0AFF]/.test(sample)) return 'gu';
  if (/[\u0980-\u09FF]/.test(sample)) return fallbackLang === 'as' ? 'as' : 'bn';
  if (/[\u0A00-\u0A7F]/.test(sample)) return 'pa';
  if (/[\u0B00-\u0B7F]/.test(sample)) return 'or';
  if (/[\u0600-\u06FF]/.test(sample)) return fallbackLang === 'ks' ? 'ks' : 'ur';
  return fallbackLang || 'en';
}

export function findMatchingVoice(langCode) {
  if (!isSpeechSynthesisSupported()) return { voice: null, availableVoices: [] };
  const voices = window.speechSynthesis.getVoices() || [];
  const targetLocale = getBcp47ForLang(langCode);
  if (!targetLocale) return { voice: null, availableVoices: voices };
  const prefix = targetLocale.split('-')[0].toLowerCase();
  const exact = voices.find((v) => (v.lang || '').toLowerCase() === targetLocale.toLowerCase());
  if (exact) return { voice: exact, availableVoices: voices };
  const partial = voices.find((v) => (v.lang || '').toLowerCase().startsWith(prefix));
  return { voice: partial || null, availableVoices: voices };
}

export function getVoicePrivacyNotice() {
  return (
    'Voice Privacy Notice: Speech recognition uses your browser’s built-in speech engine ' +
    '(which may transmit transient audio to your browser vendor). Janadrishti never auto-records, ' +
    'never stores raw audio on the server, and always lets you edit or cancel the transcript before submitting. ' +
    'You can revoke microphone permission anytime in browser site settings.'
  );
}
