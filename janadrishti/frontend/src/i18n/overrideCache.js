/**
 * Offline-resilient localStorage cache for admin-approved Janadrishti UI overrides.
 * Stores ONLY approved public overrides (never AI unapproved drafts or sensitive data).
 */

export const OVERRIDES_CACHE_KEY = 'janadrishti_cached_overrides_v1';
export const DISABLED_LANGS_CACHE_KEY = 'janadrishti_cached_disabled_langs_v1';

const UNSAFE_KEYS = new Set(['__proto__', 'constructor', 'prototype']);

export function sanitizeOverridePayload(obj) {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
    return {};
  }
  const clean = {};
  for (const [k, v] of Object.entries(obj)) {
    if (typeof k !== 'string' || UNSAFE_KEYS.has(k.toLowerCase())) {
      continue;
    }
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      clean[k] = sanitizeOverridePayload(v);
    } else if (typeof v === 'string') {
      clean[k] = v;
    }
  }
  return clean;
}

export function loadCachedOverrides() {
  try {
    const raw = window.localStorage.getItem(OVERRIDES_CACHE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return sanitizeOverridePayload(parsed);
  } catch {
    return {};
  }
}

export function saveCachedOverrides(overridesByLang) {
  try {
    const clean = sanitizeOverridePayload(overridesByLang);
    window.localStorage.setItem(OVERRIDES_CACHE_KEY, JSON.stringify(clean));
    return clean;
  } catch {
    return {};
  }
}

export function loadCachedDisabledLanguages() {
  try {
    const raw = window.localStorage.getItem(DISABLED_LANGS_CACHE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((c) => typeof c === 'string') : [];
  } catch {
    return [];
  }
}

export function saveCachedDisabledLanguages(codes) {
  try {
    const safeList = Array.isArray(codes) ? codes.filter((c) => typeof c === 'string') : [];
    window.localStorage.setItem(DISABLED_LANGS_CACHE_KEY, JSON.stringify(safeList));
    return safeList;
  } catch {
    return [];
  }
}
