const ALLOWED_INTERNAL_ROUTES = new Set([
  '/',
  '/login',
  '/register',
  '/dashboard',
  '/assistant',
  '/citizen/dashboard',
  '/citizen/assistant',
  '/citizen/services',
  '/citizen/sakala',
  '/citizen/sakala-checker',
  '/citizen/complaint-draft',
  '/citizen/complaint-generator',
  '/citizen/rti-draft',
  '/citizen/rti-generator',
  '/citizen/applications',
  '/citizen/tracking',
  '/citizen/grievances',
  '/citizen/rti-history',
  '/citizen/chat-history',
  '/citizen/history',
  '/citizen/profile',
  '/citizen/transparency',
  '/oversight/dashboard',
  '/oversight/transparency-diagnostic',
  '/oversight/transparency-index',
  '/oversight/department-analytics',
  '/oversight/office-analytics',
  '/oversight/service-performance',
  '/oversight/complaint-patterns',
  '/oversight/rti-patterns',
  '/oversight/digitization-gaps',
  '/oversight/file-analytics',
  '/oversight/bottlenecks',
  '/oversight/analytics-assistant',
  '/oversight/reports',
  '/oversight/profile',
  '/admin/dashboard',
  '/admin/users',
  '/admin/roles',
  '/admin/departments',
  '/admin/services',
  '/admin/knowledge-base',
  '/admin/websites',
  '/admin/translations',
  '/admin/ai-config',
  '/admin/ai-settings',
  '/admin/data-sources',
  '/admin/audit-logs',
  '/admin/settings',
  '/admin/profile',
]);

const UNSAFE_SCHEME_RE = /^(javascript|data|vbscript|file|about|blob):/i;

export function isSafeExternalUrl(url) {
  if (!url || typeof url !== 'string') return false;
  const trimmed = url.trim();
  if (!trimmed || UNSAFE_SCHEME_RE.test(trimmed)) return false;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
      return false;
    }
    const host = (parsed.hostname || '').toLowerCase();
    if (!host || host === 'localhost' || host === '0.0.0.0' || host.endsWith('.local')) {
      return false;
    }
    return true;
  } catch {
    return false;
  }
}

export function isAllowedInternalRoute(route) {
  if (!route || typeof route !== 'string') return false;
  return ALLOWED_INTERNAL_ROUTES.has(route.trim());
}

export function executeAssistantAction(action, navigate, handlers = {}) {
  if (!action || !action.type) {
    return { ok: false, reason: 'Invalid action payload' };
  }

  switch (action.type) {
    case 'open_external_url': {
      if (!isSafeExternalUrl(action.url)) {
        return { ok: false, reason: 'Blocked unsafe or invalid external URL.' };
      }
      const win = window.open(action.url, '_blank', 'noopener,noreferrer');
      if (!win || win.closed) {
        return {
          ok: true,
          popupBlocked: true,
          url: action.url,
          reason: 'Browser blocked automatic tab opening. Use the direct link below.',
        };
      }
      return { ok: true, opened: true, url: action.url };
    }

    case 'navigate_internal': {
      if (!isAllowedInternalRoute(action.route)) {
        return { ok: false, reason: 'Blocked disallowed internal route.' };
      }
      if (typeof navigate === 'function') {
        navigate(action.route);
      }
      if (
        (action.route === '/assistant?tab=history' || action.route === '/citizen/grievances') &&
        typeof handlers.onOpenHistory === 'function'
      ) {
        handlers.onOpenHistory();
      }
      return { ok: true, navigated: action.route };
    }

    case 'generate_grievance': {
      if (typeof handlers.onGenerateDraft === 'function') {
        handlers.onGenerateDraft(action.payload?.action_type || 'SAKALA_APPEAL');
      }
      return { ok: true };
    }

    case 'generate_rti': {
      if (typeof handlers.onGenerateDraft === 'function') {
        handlers.onGenerateDraft('RTI');
      }
      return { ok: true };
    }

    case 'show_documents': {
      if (typeof handlers.onShowDocuments === 'function') {
        handlers.onShowDocuments(action.payload);
      }
      return { ok: true };
    }

    case 'check_sakala_deadline': {
      if (typeof handlers.onCheckDeadline === 'function') {
        handlers.onCheckDeadline(action.payload);
      }
      return { ok: true };
    }

    default:
      return { ok: false, reason: `Unsupported action type: ${action.type}` };
  }
}
