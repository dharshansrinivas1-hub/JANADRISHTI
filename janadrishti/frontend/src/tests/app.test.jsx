import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../components/ThemeContext';
import { AuthContext } from '../context/authStore';
import CitizenLayout from '../components/CitizenLayout';
import OversightLayout from '../components/OversightLayout';
import AdminLayout from '../components/AdminLayout';
import ProtectedRoute from '../components/ProtectedRoute';
import Login from '../pages/Login';
import Register from '../pages/Register';
import CitizenDashboard from '../pages/CitizenDashboard';
import CitizenProfile from '../pages/CitizenProfile';
import CitizenAssistant from '../pages/CitizenAssistant';
import SakalaChecker from '../pages/SakalaChecker';
import ComplaintGenerator from '../pages/ComplaintGenerator';
import RtiGenerator from '../pages/RtiGenerator';
import ApplicationTracker from '../pages/ApplicationTracker';
import MyGrievances from '../pages/MyGrievances';
import TransparencyDiagnostic from '../pages/TransparencyDiagnostic';
import OversightDashboard from '../pages/OversightDashboard';
import AdminMLPanel from '../components/AdminMLPanel';
import AdminTranslationsPanel from '../components/AdminTranslationsPanel';
import { OversightComplaintMLSection, OversightAnomalyPanel } from '../components/OversightMLPanels';
import { OversightFileMovementIntelligencePanel, OversightBottleneckIntelligencePanel } from '../components/OversightWorkflowPanels';
import TransparencyIndexPage from '../pages/TransparencyIndexPage';
import GovernanceAnalyticsAssistant from '../pages/GovernanceAnalyticsAssistant';
import MyRtiApplications from '../pages/MyRtiApplications';
import OversightAnalyticsViews from '../pages/OversightAnalyticsViews';
import AdminDashboard from '../pages/AdminDashboard';
import GlobalLanguageSelector from '../components/GlobalLanguageSelector';
import i18n, { loadLanguageBundle } from '../i18n';
import { UI_LANGUAGES, UI_LANGUAGE_CODES } from '../i18n/languages';
import enTranslation from '../i18n/locales/en/translation.json';
import apiClient from '../api/client';
import {
  isSafeExternalUrl,
  isAllowedInternalRoute,
  executeAssistantAction,
} from '../utils/actionExecutor';

vi.mock('../api/client', () => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    put: vi.fn(),
  };
  return {
    API_BASE_URL: 'http://localhost:8000',
    apiClient: mockClient,
    default: mockClient,
  };
});

const renderWithAuth = (ui, authValue, initialRoute = '/') => {
  return render(
    <ThemeProvider>
      <AuthContext.Provider value={authValue}>
        <MemoryRouter initialEntries={[initialRoute]}>{ui}</MemoryRouter>
      </AuthContext.Provider>
    </ThemeProvider>
  );
};

describe('Action Executor & URL Safety', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('validates safe external URLs and rejects unsafe schemes', () => {
    expect(isSafeExternalUrl('https://sevasindhu.karnataka.gov.in/')).toBe(true);
    expect(isSafeExternalUrl('javascript:alert(1)')).toBe(false);
    expect(isSafeExternalUrl('data:text/html,<script>alert(1)</script>')).toBe(false);
    expect(isSafeExternalUrl('http://localhost:8000/admin')).toBe(false);
    expect(isAllowedInternalRoute('/citizen/dashboard')).toBe(true);
    expect(isAllowedInternalRoute('/admin/dashboard')).toBe(true);
    expect(isAllowedInternalRoute('https://evil.com')).toBe(false);
  });

  it('opens safe external URL and handles popup blocks gracefully', () => {
    const openSpy = vi.spyOn(window, 'open').mockReturnValue({ closed: false });
    const okRes = executeAssistantAction(
      { type: 'open_external_url', url: 'https://sakala.kar.nic.in/' },
      vi.fn()
    );
    expect(okRes.ok).toBe(true);
    expect(openSpy).toHaveBeenCalledWith('https://sakala.kar.nic.in/', '_blank', 'noopener,noreferrer');

    vi.spyOn(window, 'open').mockReturnValue(null);
    const blockedRes = executeAssistantAction(
      { type: 'open_external_url', url: 'https://sakala.kar.nic.in/' },
      vi.fn()
    );
    expect(blockedRes.ok).toBe(true);
    expect(blockedRes.popupBlocked).toBe(true);
  });

  it('navigates internal routes safely', () => {
    const navSpy = vi.fn();
    const res = executeAssistantAction(
      { type: 'navigate_internal', route: '/citizen/dashboard' },
      navSpy
    );
    expect(res.ok).toBe(true);
    expect(navSpy).toHaveBeenCalledWith('/citizen/dashboard');
  });
});

describe('Role-Separated Layouts & Route Guards', () => {
  beforeEach(async () => {
    localStorage.clear();
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');
  });

  it('CitizenLayout shows Citizen sidebar items and excludes Admin options', () => {
    renderWithAuth(
      <CitizenLayout><div>Citizen Body</div></CitizenLayout>,
      {
        user: { id: 2, name: 'Citizen Demo', role: 'CITIZEN' },
        token: 'jwt',
        loading: false,
        logout: vi.fn(),
      }
    );

    expect(screen.getByText('Citizen Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Janadrishti AI Assistant')).toBeInTheDocument();
    expect(screen.getByText('Complaint Draft Generator')).toBeInTheDocument();
    expect(screen.getByText('RTI Draft Generator')).toBeInTheDocument();
    expect(screen.queryByText('User Management')).not.toBeInTheDocument();
    expect(screen.queryByText('Governance Analytics Assistant')).not.toBeInTheDocument();
  });

  it('AdminLayout shows System Admin sidebar items and excludes Oversight/Citizen tools', () => {
    renderWithAuth(
      <AdminLayout><div>Admin Body</div></AdminLayout>,
      {
        user: { id: 1, name: 'Admin Demo', role: 'ADMIN', file_analytics_authorized: false },
        token: 'jwt',
        loading: false,
        logout: vi.fn(),
      }
    );

    expect(screen.getByText('System Dashboard')).toBeInTheDocument();
    expect(screen.getByText('User Management')).toBeInTheDocument();
    expect(screen.getByText('Role & Permissions')).toBeInTheDocument();
    expect(screen.getByText('AI Configuration')).toBeInTheDocument();
    expect(screen.getByText('System Audit Logs')).toBeInTheDocument();
    expect(screen.queryByText('Governance Analytics Assistant')).not.toBeInTheDocument();
    expect(screen.queryByText('Janadrishti AI Assistant')).not.toBeInTheDocument();
    expect(screen.queryByText('Complaint Draft Generator')).not.toBeInTheDocument();
  });

  it('OversightLayout shows Oversight Officer sidebar items and excludes System User Mgmt / Citizen tools', () => {
    renderWithAuth(
      <OversightLayout><div>Oversight Body</div></OversightLayout>,
      {
        user: { id: 3, name: 'Officer Demo', role: 'OFFICER', file_analytics_authorized: true },
        token: 'jwt',
        loading: false,
        logout: vi.fn(),
      }
    );

    expect(screen.getByText('Oversight Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Transparency Diagnostic')).toBeInTheDocument();
    expect(screen.getByText('Transparency Index')).toBeInTheDocument();
    expect(screen.getByText('Governance Analytics Assistant')).toBeInTheDocument();
    expect(screen.queryByText('User Management')).not.toBeInTheDocument();
    expect(screen.queryByText('Complaint Draft Generator')).not.toBeInTheDocument();
  });

  it('ProtectedRoute blocks Citizen from Admin routes even if localStorage role is spoofed', () => {
    localStorage.setItem('role', 'ADMIN'); // Spoofed in browser storage
    renderWithAuth(
      <ProtectedRoute allowedRoles={['ADMIN']}><div>Secret Admin Panel</div></ProtectedRoute>,
      {
        user: { id: 2, name: 'Citizen Demo', role: 'CITIZEN' }, // Backend verified role
        token: 'jwt',
        loading: false,
      }
    );

    expect(screen.queryByText('Secret Admin Panel')).not.toBeInTheDocument();
    expect(screen.getByText(/403 — Unauthorized Portal Access/i)).toBeInTheDocument();
  });

  it('ProtectedRoute blocks Admin from Citizen-only workflows', () => {
    renderWithAuth(
      <ProtectedRoute allowedRoles={['CITIZEN']}><div>Citizen Workflow</div></ProtectedRoute>,
      {
        user: { id: 1, name: 'Admin Demo', role: 'ADMIN' },
        token: 'jwt',
        loading: false,
      }
    );

    expect(screen.queryByText('Citizen Workflow')).not.toBeInTheDocument();
    expect(screen.getByText(/403 — Unauthorized Portal Access/i)).toBeInTheDocument();
  });
});

describe('Authentication UI', () => {
  beforeEach(async () => {
    localStorage.clear();
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');
    vi.clearAllMocks();
  });

  it('displays error on invalid login', async () => {
    apiClient.post.mockRejectedValueOnce({ response: { data: { detail: 'Incorrect email or password' } } });

    renderWithAuth(
      <Login />,
      { user: null, token: null, loading: false, login: vi.fn() }
    );

    fireEvent.change(screen.getByPlaceholderText('name@gmail.com'), { target: { value: 'bad@gmail.com' } });
    fireEvent.change(screen.getByPlaceholderText('••••••••'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));

    await waitFor(() => {
      expect(screen.getByText('Incorrect email or password')).toBeInTheDocument();
      expect(screen.queryByText(/Demo Credentials/i)).not.toBeInTheDocument();
      expect(screen.queryByText(/citizen123|officer123|admin123/)).not.toBeInTheDocument();
    });
  });
});

describe('CitizenAssistant Chat & Portal Cards', () => {
  beforeEach(async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');
    localStorage.setItem('token', 'test-token');
    localStorage.setItem('userName', 'Test Citizen');
    vi.clearAllMocks();

    apiClient.get.mockImplementation((url) => {
      if (url === '/api/grievances' || url === '/api/rti') return Promise.resolve({ data: [] });
      if (url === '/api/assistant/conversations') {
        return Promise.resolve({
          data: [
            {
              conversation_id: 'conv-1',
              title: 'Income Certificate Chat',
              language: 'en',
              message_count: 2,
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          ],
        });
      }
      if (url.startsWith('/api/websites')) {
        return Promise.resolve({
          data: [
            {
              id: 1,
              slug: 'seva-sindhu',
              website_name: 'Seva Sindhu (Government of Karnataka)',
              verified_url: 'https://sevasindhu.karnataka.gov.in/',
              department: 'DPAR e-Governance',
              description: 'Single-window Karnataka citizen services portal',
              verification_date: '2026-12-08',
              verification_status: 'VERIFIED_ACTIVE',
              is_official: true,
            },
          ],
        });
      }
      return Promise.resolve({ data: [] });
    });
  });

  it('processes chat query and renders official website card and source links', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({ ok: false, body: null });
    apiClient.post.mockResolvedValueOnce({
      data: {
        conversation_id: 'conv-1',
        message: 'Opening **Seva Sindhu** portal.',
        intent: 'website_navigation',
        language: 'en',
        sources: [
          { title: 'Seva Sindhu', url: 'https://sevasindhu.karnataka.gov.in/', is_official: true, date: '2026-12-08' },
        ],
        actions: [
          { type: 'open_external_url', label: 'Open Seva Sindhu', url: 'https://sevasindhu.karnataka.gov.in/', requires_confirmation: false },
        ],
        matched_websites: [
          {
            slug: 'seva-sindhu',
            website_name: 'Seva Sindhu (Government of Karnataka)',
            verified_url: 'https://sevasindhu.karnataka.gov.in/',
            description: 'Single-window Karnataka portal',
            verification_date: '2026-12-08',
            is_official: true,
          },
        ],
        suggested_followups: ['What documents are required?'],
        ai_provider: 'grounded_fallback',
      },
    });

    renderWithAuth(
      <CitizenAssistant />,
      { user: { id: 2, name: 'Test Citizen', role: 'CITIZEN' }, token: 'test-token', loading: false }
    );

    await waitFor(() => {
      expect(screen.getByText('Income Certificate Chat')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText(/Ask anything/i), { target: { value: 'Open Seva Sindhu' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));

    await waitFor(() => {
      expect(screen.getByText('Seva Sindhu (Government of Karnataka)')).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /Open Portal/i })).toHaveAttribute('href', 'https://sevasindhu.karnataka.gov.in/');
    });
  });
});

describe('Dedicated Citizen & Oversight Pages (v3 Upgrade)', () => {
  beforeEach(async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');
    vi.clearAllMocks();
    apiClient.get.mockImplementation((url) => {
      if (url === '/api/citizen/sakala/services') {
        return Promise.resolve({
          data: [
            { service_code: 'REV-INCOME', service_name: 'Income Certificate', department: 'Revenue Department', statutory_days: 7, day_type: 'WORKING' },
          ],
        });
      }
      if (url === '/api/citizen/documents/languages') {
        return Promise.resolve({
          data: [
            { name: 'English', script: 'Latin', rtl: false, offline_supported: true },
            { name: 'Hindi', script: 'Devanagari', rtl: false, offline_supported: false },
            { name: 'Urdu', script: 'Arabic', rtl: true, offline_supported: false },
          ],
        });
      }
      if (url === '/api/citizen/applications') {
        return Promise.resolve({
          data: [
            {
              application_id: 1,
              application_number: 'SAK-1001',
              gsc_number: 'GSC-1001',
              department: 'Revenue Department',
              service_name: 'Income Certificate',
              submission_date: '2026-10-01',
              expected_completion_date: '2026-10-10',
              recorded_status: 'Delayed',
              status_verification_source: 'CITIZEN_REPORTED',
              official_tracking_url: 'https://sakala.kar.nic.in/',
              timeline: [{ date: '2026-10-01', event: 'Recorded', source: 'CITIZEN_REPORTED' }],
            },
          ],
        });
      }
      if (url === '/api/grievances') {
        return Promise.resolve({
          data: [
            {
              grievance_id: 10,
              subject: 'Delayed Khata',
              department: 'Revenue Department',
              complaint_category: 'SLA Delay',
              document_language: 'Hindi',
              grievance_text: 'Delayed beyond 30 days',
              generated_complaint: 'Complaint text',
              status: 'Draft',
              created_at: '2026-10-05T10:00:00Z',
            },
          ],
        });
      }
      if (url.startsWith('/api/analytics/diagnostic')) {
        return Promise.resolve({
          data: {
            data_source_label: 'demonstration_seed',
            total_indicator_records: 5,
            data_completeness_pct: 96.0,
            missing_indicator_cells: 1,
            anonymized_grievance_totals: { total_grievances: 2, total_rti_requests: 1, by_service: [], by_category: [] },
            ai_explanation: 'Grounded diagnostic synthesis.',
            findings: [
              {
                identified_issue: 'Elevated Sakala SLA breach indicator in Khata Transfer',
                category: 'Service Delays & SLA Breaches',
                supporting_evidence: 'Breach score 65/100',
                affected_department_or_service: 'BBMP Revenue',
                record_count: 180,
                observed_pattern: 'Repeated SLA breach',
                possible_contributing_factors: 'Verification queue congestion',
                severity: 'High',
                data_limitations: 'Demonstration dataset',
                recommended_corrective_action: 'Audit field verification steps',
              },
            ],
          },
        });
      }
      if (url.startsWith('/api/analytics/index')) {
        return Promise.resolve({
          data: {
            data_source_label: 'demonstration_seed',
            period: '2026-Q4',
            methodology: {
              description: 'Proposed weighted composite methodology.',
              normalization: '0-100 scale',
              denominators: 'Per 1000 applications',
              missing_data_handling: 'Re-normalized without zero-fill',
              minimum_sample_requirement: '200 applications',
            },
            overall: {
              score: 51.4,
              risk_classification: 'Elevated risk',
              data_coverage_pct: 100,
              confidence_level: 'High',
              contributions: { breach_rate: 15.0 },
            },
            by_office: [],
            by_department: [],
            by_district: [],
            by_service: [],
            historical_trends: [{ period: '2026-Q4', overall_score: 51.4 }],
          },
        });
      }
      return Promise.resolve({ data: [] });
    });
  });

  it('renders dedicated SakalaChecker, ComplaintGenerator, RtiGenerator, ApplicationTracker, and MyGrievances distinctly', async () => {
    const auth = { user: { id: 2, name: 'Citizen', role: 'CITIZEN' }, token: 'jwt', loading: false };

    const { unmount: u1 } = renderWithAuth(<SakalaChecker />, auth);
    await waitFor(() => expect(screen.getByRole('button', { name: /Check Sakala Deadline/i })).toBeInTheDocument());
    u1();

    const { unmount: u2 } = renderWithAuth(<ComplaintGenerator />, auth);
    await waitFor(() => expect(screen.getByRole('button', { name: /Generate Complaint/i })).toBeInTheDocument());
    u2();

    const { unmount: u3 } = renderWithAuth(<RtiGenerator />, auth);
    await waitFor(() => expect(screen.getByRole('button', { name: /Generate RTI/i })).toBeInTheDocument());
    u3();

    const { unmount: u4 } = renderWithAuth(<ApplicationTracker />, auth);
    await waitFor(() => {
      expect(screen.getByText('SAK-1001')).toBeInTheDocument();
      expect(screen.getAllByText(/Citizen-Reported/i).length).toBeGreaterThanOrEqual(1);
    });
    u4();

    const { unmount: u5 } = renderWithAuth(<MyGrievances />, auth);
    await waitFor(() => {
      expect(screen.getByText('GRV-10')).toBeInTheDocument();
      expect(screen.getByText('Delayed Khata')).toBeInTheDocument();
    });
    u5();
  });

  it('renders distinct TransparencyDiagnostic vs TransparencyIndexPage for Oversight Officers', async () => {
    const auth = { user: { id: 3, name: 'Officer', role: 'OFFICER', file_analytics_authorized: true }, token: 'jwt', loading: false };

    const { unmount: u1 } = renderWithAuth(<TransparencyDiagnostic />, auth);
    await waitFor(() => {
      expect(screen.getByText(/Elevated Sakala SLA breach indicator in Khata Transfer/i)).toBeInTheDocument();
      expect(screen.getByText(/96%/i)).toBeInTheDocument();
    });
    u1();

    const { unmount: u2 } = renderWithAuth(<TransparencyIndexPage />, auth);
    await waitFor(() => {
      expect(screen.getByText('51.4')).toBeInTheDocument();
      expect(screen.getByText('Elevated risk')).toBeInTheDocument();
    });
    u2();
  });

  it('GovernanceAnalyticsAssistant submits analytics query cleanly without exposing internal tools or SQL', async () => {
    apiClient.post.mockResolvedValueOnce({
      data: {
        assistant_name: 'Governance Analytics Assistant',
        title: 'Transparency-Risk Index Analysis',
        answer: 'Highest risk office is **Kalaburagi FCS** (`62.5`).',
        analysis_type: 'Transparency-Risk Index Analysis',
        data_source_label: 'Source: Demonstration Governance Dataset',
        record_count: 1,
        statistics: [{ label: 'Aggregate Index', value: 62.5 }],
        records: [{ Office: 'Kalaburagi FCS', 'Risk Score': 62.5 }],
        suggested_queries: [],
      },
    });

    renderWithAuth(
      <GovernanceAnalyticsAssistant />,
      { user: { id: 3, name: 'Officer', role: 'OFFICER' }, token: 'jwt', loading: false }
    );

    fireEvent.change(screen.getByPlaceholderText(/Ask about transparency risk/i), {
      target: { value: 'Explain highest risk offices' },
    });
    fireEvent.click(screen.getByRole('button', { name: /^Analyze$/i }));

    await waitFor(() => {
      expect(screen.getByText('Transparency-Risk Index Analysis')).toBeInTheDocument();
      expect(screen.getAllByText('Kalaburagi FCS').length).toBeGreaterThanOrEqual(1);
      expect(screen.queryByText(/SELECT /i)).not.toBeInTheDocument();
      expect(screen.queryByText(/Tool:/i)).not.toBeInTheDocument();
    });
  });
});

const flattenKeys = (obj, prefix = '') => {
  const keys = [];
  Object.entries(obj || {}).forEach(([k, v]) => {
    const path = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...flattenKeys(v, path));
    } else {
      keys.push([path, v]);
    }
  });
  return keys;
};

describe('v4 25-Language i18next, Kannada Default, RTL, & New Portal Modules', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.dir = 'ltr';
    document.documentElement.lang = 'kn';
    vi.clearAllMocks();
  });

  it('defaults first-time users (empty localStorage) to Kannada (kn)', async () => {
    localStorage.clear();
    await loadLanguageBundle('kn');
    await i18n.changeLanguage('kn');
    apiClient.get.mockResolvedValue({ data: [] });
    renderWithAuth(
      <CitizenLayout><div>Home</div></CitizenLayout>,
      {
        user: { id: 2, name: 'Citizen Demo', role: 'CITIZEN' },
        token: 'jwt',
        loading: false,
        logout: vi.fn(),
      }
    );

    await waitFor(() => {
      expect(screen.getByText('ನಾಗರಿಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್')).toBeInTheDocument();
      expect(document.documentElement.lang).toBe('kn');
      expect(document.documentElement.dir).toBe('ltr');
    });
  });

  it('verifies 100% key parity across all 25 language bundles with zero empty values', () => {
    const localeModules = import.meta.glob('../i18n/locales/*/translation.json', { eager: true });
    expect(UI_LANGUAGES).toHaveLength(25);
    const enLeafEntries = flattenKeys(enTranslation);
    const expectedKeySet = new Set(enLeafEntries.map(([k]) => k));
    expect(expectedKeySet.size).toBeGreaterThan(200);

    UI_LANGUAGE_CODES.forEach((code) => {
      const modKey = `../i18n/locales/${code}/translation.json`;
      const mod = localeModules[modKey];
      expect(mod, `Missing bundle ${modKey}`).toBeDefined();
      const bundle = mod.default || mod;
      const leaves = flattenKeys(bundle);
      const bundleKeys = new Set(leaves.map(([k]) => k));
      expectedKeySet.forEach((ek) => {
        expect(bundleKeys.has(ek), `${code} missing key ${ek}`).toBe(true);
      });
      leaves.forEach(([k, val]) => {
        expect(typeof val === 'string' && val.trim().length > 0, `${code}.${k} empty`).toBe(true);
      });
    });
  });

  it('switches direction to RTL for Urdu (ur) and Kashmiri (ks), and reverts cleanly to LTR for Kannada', async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');
    apiClient.get.mockResolvedValue({ data: { disabled_codes: [], overrides: {} } });

    renderWithAuth(
      <GlobalLanguageSelector />,
      { user: null, token: null, loading: false, refreshProfile: vi.fn() }
    );

    // Switch to Urdu
    fireEvent.click(screen.getByRole('button', { name: /Select Language/i }));
    fireEvent.change(screen.getByPlaceholderText(/Search 25 languages/i), { target: { value: 'ur' } });
    fireEvent.click(screen.getByText('اردو'));

    await waitFor(() => {
      expect(document.documentElement.dir).toBe('rtl');
      expect(document.documentElement.lang).toBe('ur');
    });

    // Switch to Kashmiri (RTL)
    fireEvent.click(screen.getByRole('button'));
    fireEvent.change(screen.getByRole('dialog').querySelector('input'), { target: { value: 'ks' } });
    fireEvent.click(screen.getByText('کٲشُر'));

    await waitFor(() => {
      expect(document.documentElement.dir).toBe('rtl');
      expect(document.documentElement.lang).toBe('ks');
    });

    // Switch back to Kannada (LTR)
    fireEvent.click(screen.getByRole('button'));
    fireEvent.click(screen.getByText('ಕನ್ನಡ'));

    await waitFor(() => {
      expect(document.documentElement.dir).toBe('ltr');
      expect(document.documentElement.lang).toBe('kn');
    });
  });

  it('renders MyRtiApplications, Bottleneck Heatmap (Module C), and Admin Translation Management', async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');
    apiClient.get.mockImplementation((url) => {
      if (url === '/api/rti') {
        return Promise.resolve({
          data: [
            {
              rti_id: 77,
              subject: 'File Movement Log for Ward 12',
              public_authority: 'BBMP Revenue Office',
              department: 'BBMP',
              document_language: 'Kannada',
              generated_rti: 'RTI formal body text',
              status: 'Submitted',
              acknowledgment_number: 'RTI-2026-77',
              submitted_at: '2026-11-01',
              response_deadline: '2026-12-01',
              created_at: '2026-11-01T00:00:00Z',
            },
          ],
        });
      }
      if (url === '/api/analytics/bottlenecks') {
        return Promise.resolve({
          data: {
            data_source_label: 'authorized_demonstration_dataset',
            count: 1,
            bottlenecks: [
              {
                application_number: 'KA-REV-2026-1041',
                service_name: 'Khata Transfer',
                office_name: 'Tahsildar Office, Bengaluru South',
                district: 'Bengaluru Urban',
                anomaly_type: 'DWELL_BOTTLENECK',
                elapsed_days: 42,
                sla_days: 30,
                flagged_stages: [{ stage: 'REVENUE_INSPECTOR_VERIFICATION', dwell_days: 35, expected_days: 10, is_discretionary: true }],
              },
            ],
            stage_heatmap: [
              { stage: 'REVENUE_INSPECTOR_VERIFICATION', occurrences: 1, median_dwell_days: 35, max_dwell_days: 35, expected_days: 10, deviation_days: 25, is_discretionary: true },
            ],
            process_recommendations: ['Implement First-In-First-Out (FIFO) automated queue allocation.'],
          },
        });
      }
      if (url === '/api/admin/translations') {
        return Promise.resolve({ data: [{ lang_code: 'ta', enabled: true, custom_overrides: {} }] });
      }
      return Promise.resolve({ data: [] });
    });

    const { unmount: uRti } = renderWithAuth(
      <MyRtiApplications />,
      { user: { id: 2, name: 'Citizen', role: 'CITIZEN' }, token: 'jwt', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText('File Movement Log for Ward 12')).toBeInTheDocument();
      expect(screen.getByText(/RTI-2026-77/)).toBeInTheDocument();
    });
    uRti();

    const { unmount: uOvr } = renderWithAuth(
      <OversightAnalyticsViews mode="bottlenecks" />,
      { user: { id: 3, name: 'Officer', role: 'OVERSIGHT_OFFICER', file_analytics_authorized: true }, token: 'jwt', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText('REVENUE_INSPECTOR_VERIFICATION')).toBeInTheDocument();
    });
    uOvr();

    const { unmount: uAdm } = renderWithAuth(
      <AdminDashboard section="translations" />,
      { user: { id: 1, name: 'Admin', role: 'ADMIN' }, token: 'jwt', loading: false, refreshProfile: vi.fn() }
    );
    await waitFor(() => {
      expect(screen.getAllByText(/ಕನ್ನಡ/).length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText(/தமிழ்/).length).toBeGreaterThanOrEqual(1);
    });
    uAdm();
  });

  it('AdminDashboard data-sources renders Phase 2 dataset ingestion, templates, statistics, and import history', async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');

    apiClient.get.mockImplementation((url) => {
      if (url === '/api/admin/datasets/meta') {
        return Promise.resolve({
          data: {
            categories: [
              { key: 'service_transactions', label: 'Government Service Transactions' },
              { key: 'government_offices', label: 'Government Office Records' },
            ],
            source_classifications: [
              { key: 'SYNTHETIC_DEMONSTRATION', label: 'Synthetic demonstration data' },
              { key: 'VERIFIED_PUBLIC_GOVERNMENT', label: 'Verified public government data' },
            ],
          },
        });
      }
      if (url === '/api/admin/datasets/imports') {
        return Promise.resolve({
          data: [
            {
              import_id: 1,
              import_uuid: 'IMP-TEST1234',
              dataset_category: 'government_offices',
              source_classification: 'SYNTHETIC_DEMONSTRATION',
              dataset_name: 'Synthetic Offices Batch',
              file_name: 'synthetic_offices.csv',
              dataset_version: 'v1.0',
              total_rows: 3,
              accepted_count: 3,
              rejected_count: 0,
              import_status: 'COMMITTED',
            },
          ],
        });
      }
      if (url === '/api/admin/datasets/statistics') {
        return Promise.resolve({
          data: {
            total_imports: 1,
            committed_imports: 1,
            offices_count: 7,
            service_transactions_count: 3,
            workflow_definitions_count: 1,
            workflow_events_count: 3,
            active_consents_count: 2,
            withdrawn_consents_count: 0,
          },
        });
      }
      if (url === '/api/admin/holidays') {
        return Promise.resolve({
          data: [
            {
              holiday_id: 1,
              holiday_date: '2026-01-26',
              holiday_name: 'Republic Day',
              applicable_year: 2026,
              state_or_region: 'Karnataka',
              holiday_classification: 'NATIONAL',
              official_notification_ref: 'DPAR 12 HHL 2025',
              verification_status: 'VERIFIED',
            },
          ],
        });
      }
      if (url === '/api/admin/knowledge-base') {
        return Promise.resolve({
          data: [{ service_code: 'REV-INCOME', service_name: 'Income Certificate', department: 'Revenue', sla_days: 7, procedure: 'Apply via Seva Sindhu' }],
        });
      }
      if (url === '/api/admin/knowledge-base/documents') {
        return Promise.resolve({
          data: {
            documents: [
              {
                doc_id: 1,
                doc_code: 'CATALOG-REV-INCOME',
                title: 'Income Certificate Verified Sakala Rule',
                issuing_authority: 'Sakala Mission',
                department: 'Revenue Department',
                verification_status: 'VERIFIED',
                chunk_count: 1,
                ocr_quality_status: 'NOT_NEEDED',
                effective_date: '2026-01-01',
              },
            ],
            embedding_status: { total_chunks: 13, current_chunks: 13, missing_embeddings: 0, outdated_embeddings: 0, target_model: 'gemini-embedding-001' },
            coverage: [{ department: 'Revenue Department', verification_status: 'VERIFIED', document_count: 3, chunk_count: 3 }],
          },
        });
      }
      return Promise.resolve({ data: [] });
    });

    const { unmount } = renderWithAuth(
      <AdminDashboard section="data-sources" />,
      { user: { id: 1, name: 'Admin', role: 'ADMIN' }, token: 'jwt', loading: false, refreshProfile: vi.fn() }
    );

    await waitFor(() => {
      expect(screen.getByText(/Authorized Dataset Ingestion & Validation/i)).toBeInTheDocument();
      expect(screen.getByText('IMP-TEST1234')).toBeInTheDocument();
      expect(screen.getByText(/Template \(CSV\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Template \(XLSX\)/i)).toBeInTheDocument();
    });
    unmount();

    const { unmount: unmountKb } = renderWithAuth(
      <AdminDashboard section="knowledge-base" />,
      { user: { id: 1, name: 'Admin', role: 'ADMIN' }, token: 'jwt', loading: false, refreshProfile: vi.fn() }
    );
    await waitFor(() => {
      expect(screen.getByText(/Ingest Government Document/i)).toBeInTheDocument();
      expect(screen.getByText('CATALOG-REV-INCOME')).toBeInTheDocument();
      expect(screen.getByText(/Test Hybrid Retrieval & Citations/i)).toBeInTheDocument();
      expect(screen.getByText('gemini-embedding-001')).toBeInTheDocument();
      expect(screen.getByText(/Holiday Calendar Verification Registry/i)).toBeInTheDocument();
      expect(screen.getByText('Republic Day')).toBeInTheDocument();
    });
    unmountKb();
  });
});

describe('Phase 4 Citizen Workflows & Sakala UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('token', 'cit-token');
  });

  it('renders unified dashboard summary and in-app reminders on CitizenDashboard', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url === '/api/citizen/dashboard-summary') {
        return Promise.resolve({
          data: {
            applications: { total: 2, active: 1, approaching_deadline: 0, overdue: 1, completed: 1 },
            grievances: { total: 1, drafts: 1, submitted_reported: 0 },
            rti_requests: { total: 1, drafts: 0, active: 1 },
            reminders_count: 1,
            reminders: [
              {
                reminder_id: 10,
                title: 'Sakala Overdue Alert',
                message: 'Application GSC-1 exceeded SLA; consider Sakala Appeal.',
                due_date: '2026-02-01',
                status: 'ACTIVE',
                notification_channel: 'in_app_only',
              },
            ],
            consent_active: true,
            recent_activity: [],
          },
        });
      }
      return Promise.resolve({ data: [] });
    });

    renderWithAuth(
      <CitizenDashboard />,
      { user: { id: 2, name: 'Test Citizen', role: 'CITIZEN' }, token: 'cit-token', loading: false }
    );

    await waitFor(() => {
      expect(screen.getByText(/Active Deadlines & In-App Reminders/i)).toBeInTheDocument();
      expect(screen.getByText(/Sakala Overdue Alert/i)).toBeInTheDocument();
    });
  });

  it('displays compensation eligibility and holiday verification badge in SakalaChecker', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url === '/api/citizen/sakala/services') {
        return Promise.resolve({
          data: [
            {
              service_code: 'REV-INC-01',
              service_name: 'Income Certificate',
              department: 'Revenue Department',
              sla_days: 7,
              rule_verified: true,
            },
          ],
        });
      }
      return Promise.resolve({ data: [] });
    });
    apiClient.post.mockResolvedValueOnce({
      data: {
        service_name: 'Income Certificate',
        service_code: 'REV-INC-01',
        department: 'Revenue Department',
        rule_verified: true,
        sla_days: 7,
        effective_sla_days: 7,
        day_basis_label: 'Working days (Mon–Sat excluding verified holidays)',
        status: 'Deadline exceeded',
        elapsed_days: 12,
        remaining_days: 0,
        overdue_days: 5,
        historical_delay_days: 0,
        submission_date: '2026-01-05',
        expected_completion_date: '2026-01-13',
        holiday_calendar_verified: true,
        excluded_verified_holidays: [],
        compensation_assessment: {
          eligibility_status: 'Potential eligibility',
          indicative_amount: 100,
          rate_per_day: 20,
          max_amount: 500,
          claim_procedure: 'Submit Form-1 appeal',
          notice: 'Indicative calculation only (not an approved government payout).',
        },
        escalation_procedure: 'Escalate to Tahsildar',
        official_portal_url: 'https://sakala.kar.nic.in/',
      },
    });

    renderWithAuth(
      <SakalaChecker />,
      { user: { id: 2, name: 'Test Citizen', role: 'CITIZEN' }, token: 'cit-token', loading: false }
    );

    await waitFor(() => {
      expect(screen.getByText(/Income Certificate \(7 working days\)/i)).toBeInTheDocument();
    });

    const dateInput = document.querySelector('input[type="date"]');
    fireEvent.change(dateInput, { target: { value: '2026-01-05' } });
    const submitBtn = screen.getByRole('button', { name: /Check Sakala Deadline/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/Potential eligibility/i)).toBeInTheDocument();
      expect(screen.getByText(/Verified Holiday Calendar Applied/i)).toBeInTheDocument();
    });
  });
});

describe('Phase 5 Transparency Index & Diagnostic UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('token', 'off-token');
  });

  it('renders Phase 5 raw indicators, provisional flags, and empty period no-data message cleanly on TransparencyIndexPage', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url.includes('period=2025-Q1')) {
        return Promise.resolve({
          data: {
            no_data: true,
            message: 'No data available for the selected reporting period (2025-Q1).',
            period: '2025-Q1',
            available_periods: ['2026-Q4'],
            data_source_label: 'synthetic_demonstration',
            overall: { score: null, risk_classification: 'Insufficient data', data_coverage_pct: 0, confidence_level: 'Unavailable', sample_size: 0 },
            by_office: [],
            by_department: [],
            by_district: [],
            by_service: [],
            historical_trends: [],
          },
        });
      }
      if (url.includes('/api/analytics/index/compare')) {
        return Promise.resolve({
          data: { comparable: true, previous_period: '2026-Q3', score_delta: 2.5, coverage_delta: 0.0, methodology_compatible: true },
        });
      }
      return Promise.resolve({
        data: {
          no_data: false,
          data_source_label: 'synthetic_demonstration',
          config_version: 'v1.0-default',
          period: '2026-Q4',
          available_periods: ['2026-Q3', '2026-Q4'],
          overall: {
            score: 61.58,
            risk_classification: 'High risk',
            data_coverage_pct: 100,
            confidence_level: 'High',
            sample_size: 100,
            contributions: { breach_rate: 18.0, complaint_density: 15.0, rti_pattern: 15.0, digitization_gap: 5.63, processing_variance: 7.96 },
          },
          by_office: [
            {
              office_name: 'Demo Taluk Office Bengaluru North (Synthetic)',
              service_name: 'Income Certificate',
              district: 'Bengaluru Demo',
              score: 61.58,
              risk_classification: 'High risk',
              is_provisional: true,
              data_coverage_pct: 100,
              confidence_level: 'Medium',
              sample_size: 100,
              raw_indicators: { breach_rate: 60.0, complaint_density: 60.0, rti_pattern: 100.0, digitization_gap: 37.5, processing_variance: 53.04 },
              raw_values: { breach_rate: { raw_value: 30.0 }, complaint_density: { raw_value: 60.0 }, rti_pattern: { raw_value: 80.0 }, digitization_gap: { raw_value: 37.5 }, processing_variance: { raw_value: 53.04 } },
              missing_indicators: [],
            },
          ],
          by_department: [],
          by_district: [],
          by_service: [],
          historical_trends: [{ period: '2026-Q3', overall_score: 59.0 }, { period: '2026-Q4', overall_score: 61.58 }],
          methodology: { description: 'MCA Index', normalization: {}, denominators: 'Eligible counts', missing_data_handling: 'Re-normalized', minimum_sample_requirement: '30 min' },
        },
      });
    });

    renderWithAuth(
      <TransparencyIndexPage />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER' }, token: 'off-token', loading: false }
    );

    await waitFor(() => {
      expect(screen.getByText('v1.0-default')).toBeInTheDocument();
      expect(screen.getByText(/Comparison vs 2026-Q3/i)).toBeInTheDocument();
      expect(screen.getByText('Provisional')).toBeInTheDocument();
      expect(screen.getByText(/Run Raw Pipeline/i)).toBeInTheDocument();
    });
  });

  it('renders dominant drivers and qualitative upgrade recommendations on TransparencyDiagnostic', async () => {
    apiClient.get.mockResolvedValueOnce({
      data: {
        data_source_label: 'synthetic_demonstration',
        total_indicator_records: 1,
        data_completeness_pct: 100,
        missing_indicator_cells: 0,
        anonymized_grievance_totals: { total_grievances: 6, total_rti_requests: 15, by_service: [] },
        dominant_drivers_summary: [{ indicator: 'rti_pattern', office_count: 1 }],
        ai_explanation: 'Diagnostic summary with statistical caution.',
        findings: [],
        recommendations: [
          {
            rec_id: 1,
            title: 'Digitize manual verification stages for Khata Transfer',
            priority: 'High',
            affected_office: 'Demo Taluk Office Bengaluru North',
            affected_service: 'Khata Transfer',
            supporting_evidence: 'Manual stage gap 60.0%',
            expected_objective: 'Improve digital tracking',
            data_limitations: 'Qualitative prioritization only',
          },
        ],
      },
    });

    renderWithAuth(
      <TransparencyDiagnostic />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER' }, token: 'off-token', loading: false }
    );

    await waitFor(() => {
      expect(screen.getByText(/Dominant Drivers:/i)).toBeInTheDocument();
      expect(screen.getByText(/Evidence-Based Transparency Upgrade Recommendations/i)).toBeInTheDocument();
      expect(screen.getByText(/Digitize manual verification stages for Khata Transfer/i)).toBeInTheDocument();
    });
  });

  it('renders Phase 6 AdminMLPanel, OversightComplaintMLSection, and OversightAnomalyPanel', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url.includes('/api/ml/datasets/quality')) {
        return Promise.resolve({
          data: {
            db_dataset_quality: { total_scanned: 2, eligible_count: 1, excluded_by_consent_policy: 1, excluded_private_drafts: 0 },
            consent_impact: { retraining_required: false },
          },
        });
      }
      if (url.includes('/api/ml/models')) {
        return Promise.resolve({
          data: {
            models: [
              {
                model_id: 1,
                model_purpose: 'COMPLAINT_CLASSIFICATION',
                algorithm: 'TFIDF_CALIBRATED_LINEAR_SVC',
                model_version: 'v6.1.0',
                source_classification: 'SYNTHETIC_DEMONSTRATION',
                is_active: true,
                evaluation_metrics: { test_metrics: { accuracy: 0.91, macro_f1: 0.89, weighted_f1: 0.90, inference_ms_per_record: 0.1 } },
                confusion_matrix: { labels: ['SERVICE_DELAY'], matrix: [[10]] },
              },
            ],
          },
        });
      }
      if (url.includes('/api/ml/classifications')) {
        return Promise.resolve({
          data: { total_returned: 2, needs_review_count: 1, category_distribution: { SERVICE_DELAY: 2 }, items: [] },
        });
      }
      if (url.includes('/api/ml/clusters')) {
        return Promise.resolve({
          data: { clusters: [{ cluster_code: 'CLU-01', member_count: 10, cohesion_score: 0.85, cluster_summary: 'Delay cluster', is_small_sample_suppressed: false }] },
        });
      }
      if (url.includes('/api/ml/emerging-patterns')) {
        return Promise.resolve({ data: { analysis_mode: '2_PERIOD_COMPARISON_DELTA', emerging_themes: [] } });
      }
      if (url.includes('/api/ml/anomalies')) {
        return Promise.resolve({
          data: {
            anomalies: [
              {
                anomaly_id: 1,
                anomaly_type: 'Unusual Processing Pattern',
                detection_method: 'ISOLATION_FOREST',
                office_name: 'Demo Office',
                service_name: 'Income Certificate',
                period_label: '2026-Q4',
                observed_value: 25,
                baseline_value: 5,
                anomaly_score: 0.72,
                sample_size: 40,
                explanation_text: 'Statistical deviation only.',
                recommended_action: 'Requires Administrative Review',
                limitations: 'Synthetic demo scope.',
                review_status: 'REQUIRES_ADMINISTRATIVE_REVIEW',
              },
            ],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });

    const { unmount } = renderWithAuth(
      <AdminMLPanel />,
      { user: { id: 1, name: 'Admin', role: 'ADMIN' }, token: 'adm-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Phase 6 Machine Learning & Model Registry/i)).toBeInTheDocument();
      expect(screen.getAllByText(/TFIDF_CALIBRATED_LINEAR_SVC/).length).toBeGreaterThan(0);
    });
    unmount();

    const { unmount: unmount2 } = renderWithAuth(
      <OversightComplaintMLSection />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER' }, token: 'off-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Phase 6 ML Complaint Classification & Semantic Clustering/i)).toBeInTheDocument();
      expect(screen.getByText(/CLU-01/)).toBeInTheDocument();
    });
    unmount2();

    renderWithAuth(
      <OversightAnomalyPanel />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER' }, token: 'off-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Anomaly Intelligence & Outlier Review/i)).toBeInTheDocument();
      expect(screen.getByText(/Demo Office — Income Certificate/i)).toBeInTheDocument();
    });
  });

  it('renders Phase 7 OversightFileMovementIntelligencePanel and OversightBottleneckIntelligencePanel', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url.includes('/api/workflow/journeys')) {
        return Promise.resolve({
          data: {
            total_matched: 1,
            journeys: [
              {
                file_ref_pseudo: 'SYN-FILE-0001',
                workflow_code: 'WF-SYN-KHATA-V2',
                workflow_version: '2.0',
                service_name: 'Khata Transfer',
                office_name: 'Demo Taluk Office Bengaluru North',
                priority_category: 'NORMAL',
                completion_status: 'COMPLETED',
                conformance_status: 'CONFORMANT',
                total_elapsed_days: 12.5,
                active_processing_days: 3.2,
                conformance_findings: { expected_mandatory_stages: ['INTAKE', 'RI_INSPECTION'], observed_stages: ['INTAKE', 'RI_INSPECTION'] },
                stage_occurrences: [{ stage_id: 'RI_INSPECTION', stage_name: 'RI Inspection', occurrence_number: 1, dwell_days: 9.0, is_pending: false, officer_role: 'Desk-RI', queue_wait_days: 0.5, is_hold: false }],
              },
            ],
          },
        });
      }
      if (url.includes('/api/workflow/process-graph')) {
        return Promise.resolve({
          data: {
            unique_variants_count: 2,
            nodes: [{ stage_id: 'RI_INSPECTION', median_dwell_days: 9.0 }],
            edges: [{ source: 'INTAKE', target: 'RI_INSPECTION', frequency: 5, median_transition_days: 1.0, is_rework_loop: false }],
          },
        });
      }
      if (url.includes('/api/workflow/intelligence')) {
        return Promise.resolve({
          data: {
            no_data: false,
            source_classification: 'SYNTHETIC_DEMONSTRATION',
            journeys_count: 100,
            bottlenecks: {
              stage_bottlenecks: [
                { service_name: 'Khata Transfer', stage_id: 'RI_INSPECTION', p90_dwell_days: 22.0, median_dwell_days: 8.5, expected_days: 6, pending_count: 4, rework_rate_pct: 5.0, sample_size: 40, recommended_action: 'Audit desk backlog' },
              ],
            },
            fifo_analysis: { status: 'COMPLETED', queues_analyzed: 5, potential_fifo_deviations: 2, findings: [], limitation: 'Synthetic sample' },
            heatmaps: { office_x_stage: [{ dimension: 'Demo Office', stage_id: 'RI_INSPECTION', sample_size: 20, is_suppressed: false, median_dwell_days: 8.5, p90_dwell_days: 22.0, pending_count: 4 }] },
            recommendations: [{ wf_rec_id: 1, recommendation_type: 'BOTTLENECK_QUEUE_TRIAGE', stage_id: 'RI_INSPECTION', priority: 'High', finding_summary: 'Elevated P90', expected_objective: 'Reduce queue aging', data_limitations: 'No ROI modeled' }],
            discretionary_and_desks: { desk_workloads: [{ desk_role_pseudo: 'Desk-RI', assigned_occurrences: 20, pending_count: 4, median_dwell_days: 8.5, rework_frequency_pct: 5.0 }], privacy_notice: 'No officer ranking.' },
          },
        });
      }
      return Promise.resolve({ data: {} });
    });

    const { unmount } = renderWithAuth(
      <OversightFileMovementIntelligencePanel />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER', file_analytics_authorized: true }, token: 'off-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Phase 7 Raw File-Journey Reconstruction & Process Mining/i)).toBeInTheDocument();
      expect(screen.getAllByText(/SYN-FILE-0001/).length).toBeGreaterThan(0);
    });
    unmount();

    renderWithAuth(
      <OversightBottleneckIntelligencePanel />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER', file_analytics_authorized: true }, token: 'off-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Phase 7 Data-Driven Bottleneck, Heatmap & FIFO Intelligence/i)).toBeInTheDocument();
      expect(screen.getAllByText(/P90 22d/i).length).toBeGreaterThan(0);
    });
  });

  it('renders Phase 8 Oversight Integrated Cross-Module Intelligence, Intervention Lifecycle & Assistant Session Reset', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url.startsWith('/api/governance/assessment')) {
        return Promise.resolve({
          data: {
            assessment_uuid: 'ASM-P8-TEST1',
            coverage: { evidence_coverage_pct: 100, available_modules: ['MODULE_A_CITIZEN', 'MODULE_B_INDEX_ML', 'MODULE_C_WORKFLOW'], missing_modules: [], is_provisional: false },
            findings: [{ finding_id: 'FND-SLA', title: 'High Delay Convergence', relationship_type: 'CONTRIBUTING_INDICATOR', summary: 'SLA breach 68% aligns with stage dwell.' }],
            prioritized_recommendations: [{ recommendation_ref: 'REC-01', priority_rank: 1, affected_office: 'Bengaluru South', affected_service: 'Khata Transfer', risk_score: 74.2, suggested_action: 'Audit verification checklist' }],
          },
        });
      }
      if (url.startsWith('/api/governance/compare')) {
        return Promise.resolve({
          data: {
            status: 'COMPLETED',
            baseline_period: '2026-Q3',
            followup_period: '2026-Q4',
            deltas: { avg_risk_index: { baseline: 71.0, followup: 68.5, delta: -2.5, direction: 'DECREASED' } },
          },
        });
      }
      if (url === '/api/governance/interventions') {
        return Promise.resolve({
          data: { interventions: [{ intervention_id: 1, intervention_code: 'INT-1001', affected_office: 'Bengaluru South', review_status: 'PROPOSED' }] },
        });
      }
      if (url.startsWith('/api/analytics/diagnostic')) {
        return Promise.resolve({ data: { data_completeness_pct: 95, missing_indicator_cells: 0, findings: [] } });
      }
      if (url.startsWith('/api/analytics/index')) {
        return Promise.resolve({ data: { overall: { score: 68.5, risk_classification: 'High risk' }, data_source_label: 'SYNTHETIC_DEMONSTRATION' } });
      }
      if (url.startsWith('/api/analytics/complaint-patterns')) {
        return Promise.resolve({ data: { total_records: 202, consented_anonymized_count: 202 } });
      }
      return Promise.resolve({ data: {} });
    });

    apiClient.post.mockImplementation((url) => {
      if (url === '/api/governance/interventions') {
        return Promise.resolve({ data: { intervention_id: 2, intervention_code: 'INT-1002', affected_office: 'Bengaluru South', review_status: 'PROPOSED' } });
      }
      if (url === '/api/oversight/assistant/query') {
        return Promise.resolve({
          data: {
            title: 'Integrated Analysis',
            answer: 'Verified cross-module insight for Khata Transfer.',
            analysis_type: 'CROSS_MODULE_GOVERNANCE_ANALYSIS',
            data_source_label: 'Evidence Coverage: 100%',
            session_id: 'GA-SESSION-1',
            active_filters: { service: 'Khata Transfer' },
            evidence_coverage: { evidence_coverage_pct: 100, available_modules: ['MODULE_A_CITIZEN', 'MODULE_B_INDEX_ML', 'MODULE_C_WORKFLOW'] },
            rag_citations: [{ cite_label: 'CITE-1', title: 'Sakala Khata Rules', excerpt: '30 working days statutory deadline.' }],
            validation_status: { validated: true, fallback_used: false, issues: [] },
            statistics: [],
            records: [],
            suggested_queries: [],
          },
        });
      }
      if (url === '/api/oversight/assistant/reset') {
        return Promise.resolve({ data: { cleared: true } });
      }
      return Promise.resolve({ data: {} });
    });

    const { unmount } = renderWithAuth(
      <OversightDashboard />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER', file_analytics_authorized: true }, token: 'off-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Phase 8 Integrated Cross-Module Governance Intelligence/i)).toBeInTheDocument();
      expect(screen.getByText(/High Delay Convergence/i)).toBeInTheDocument();
      expect(screen.getByText(/Export PDF Report/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Propose Intervention/i }));
    await waitFor(() => {
      expect(screen.getByText(/Registered INT-1002 as PROPOSED/i)).toBeInTheDocument();
    });
    unmount();

    renderWithAuth(
      <GovernanceAnalyticsAssistant />,
      { user: { id: 2, name: 'Officer', role: 'OVERSIGHT_OFFICER', file_analytics_authorized: true }, token: 'off-tok', loading: false }
    );
    fireEvent.change(screen.getByPlaceholderText(/Ask about/i), { target: { value: 'Compare 2026-Q3 vs 2026-Q4 for Khata Transfer' } });
    fireEvent.click(screen.getByRole('button', { name: /^Analyze$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Verified cross-module insight for Khata Transfer/i)).toBeInTheDocument();
      expect(screen.getByText(/Verified Legal & Procedural Citations/i)).toBeInTheDocument();
      expect(screen.getByText(/Reset Scope/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Reset Scope/i }));
    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith('/api/oversight/assistant/reset', null, { params: { session_id: 'GA-SESSION-1' } });
    });
  });

  it('renders Phase 9 Voice Privacy Notice, Citizen Privacy Dashboard (4 consents) & WCAG Skip-to-content landmarks', async () => {
    apiClient.get.mockImplementation((url) => {
      if (url === '/api/citizen/consents') {
        return Promise.resolve({
          data: [{ consent_id: 1, purpose: 'MODULE_B_ANONYMIZED_ANALYTICS', granted: true }],
        });
      }
      if (url === '/api/privacy/citizen/summary') {
        return Promise.resolve({
          data: {
            conversations_count: 3,
            privacy_notice: 'Optional consents are independent and never required for core Sakala assistance.',
            privacy_requests: [{ request_uuid: 'PRV-1001', request_type: 'DATA_EXPORT', status: 'COMPLETED' }],
          },
        });
      }
      return Promise.resolve({ data: [] });
    });

    const { unmount } = renderWithAuth(
      <CitizenLayout><div>Main Area</div></CitizenLayout>,
      { user: { id: 1, name: 'Citizen', role: 'CITIZEN' }, token: 'cit-tok', loading: false }
    );
    expect(screen.getByText(/Skip to main content/i)).toHaveAttribute('href', '#main-content');
    expect(document.getElementById('main-content')).toBeTruthy();
    unmount();

    const { unmount: unmountProf } = renderWithAuth(
      <CitizenProfile />,
      { user: { id: 1, name: 'Citizen', email: 'cit@example.com', role: 'CITIZEN' }, token: 'cit-tok', loading: false }
    );
    await waitFor(() => {
      expect(screen.getByText(/Citizen Privacy Dashboard/i)).toBeInTheDocument();
      expect(screen.getByText(/ML Classifier Training/i)).toBeInTheDocument();
      expect(screen.getByText(/Browser Voice Assistance/i)).toBeInTheDocument();
      expect(screen.getByText(/Export My Data \(JSON\)/i)).toBeInTheDocument();
      expect(screen.getByText(/PRV-1001/i)).toBeInTheDocument();
    });
    unmountProf();

    renderWithAuth(
      <CitizenAssistant />,
      { user: { id: 1, name: 'Citizen', role: 'CITIZEN' }, token: 'cit-tok', loading: false }
    );
    fireEvent.click(screen.getByRole('button', { name: /Start voice input/i }));
    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: /Voice Input Privacy Notice/i })).toBeInTheDocument();
      expect(screen.getByText(/never stores raw audio on the server/i)).toBeInTheDocument();
    });
  });

  it('renders AI Translation Management Studio with dynamic completeness, AI preview approval, bulk controls, and 4-mode export', async () => {
    const mockOverview = {
      canonical_total_keys: 213,
      canonical_keys: ['common.tagline', 'nav.overview'],
      english_source_map: {
        'common.tagline': 'GenAI for Governance Transparency in Karnataka',
        'nav.overview': 'Overview',
      },
      glossary: [{ term: 'Sakala', en_aliases: ['sakala'], rule: 'Preserve Sakala branding.' }],
      quality_disclaimer: 'Automated AI checks are not certified legal or native linguistic verification.',
      gemini_configured: true,
      languages: [
        {
          lang_code: 'kn',
          name: 'Kannada',
          native_name: 'ಕನ್ನಡ',
          text_direction: 'ltr',
          enabled: true,
          is_core: true,
          total_required_keys: 213,
          available_keys: 211,
          missing_keys: 2,
          empty_translations: 0,
          unexpected_keys: 1,
          approved_translations: 1,
          pending_ai_translations: 0,
          suspected_untranslated_fallback: 1,
          completeness_pct: 99.06,
          missing_key_list: ['nav.missing1', 'nav.missing2'],
          empty_key_list: [],
          unexpected_key_list: ['legacy.old'],
          suspected_key_list: ['nav.overview'],
          custom_overrides: {},
          pending_overrides: {},
        },
        {
          lang_code: 'ur',
          name: 'Urdu',
          native_name: 'اردو',
          text_direction: 'rtl',
          enabled: true,
          is_core: false,
          total_required_keys: 213,
          available_keys: 213,
          missing_keys: 0,
          empty_translations: 0,
          unexpected_keys: 0,
          approved_translations: 0,
          pending_ai_translations: 0,
          suspected_untranslated_fallback: 0,
          completeness_pct: 100.0,
          missing_key_list: [],
          empty_key_list: [],
          unexpected_key_list: [],
          suspected_key_list: [],
          custom_overrides: {},
          pending_overrides: {},
        },
      ],
    };

    apiClient.get.mockImplementation((url) => {
      if (url === '/api/translations/public') {
        return Promise.resolve({
          data: {
            disabled_codes: [],
            overrides: { kn: { common: { tagline: 'Cached Offline Override' } } },
          },
        });
      }
      if (url === '/api/admin/translations/overview') {
        return Promise.resolve({ data: mockOverview });
      }
      if (url === '/api/admin/translations/revisions') {
        return Promise.resolve({
          data: [
            {
              id: 77,
              lang_code: 'kn',
              translation_key: 'common.tagline',
              previous_value: 'Old tagline',
              updated_value: 'New approved tagline',
              source: 'ai_gemini',
              approval_status: 'APPROVED',
            },
          ],
        });
      }
      if (url.startsWith('/api/admin/translations/bulk-jobs')) {
        return Promise.resolve({ data: [] });
      }
      if (url === '/api/admin/translations/export') {
        return Promise.resolve({
          data: { filename: 'translation_kn_effective.json', validated_json: true, payload: { common: { tagline: 'OK' } } },
        });
      }
      return Promise.resolve({ data: {} });
    });

    apiClient.post.mockImplementation((url) => {
      if (url === '/api/admin/translations/ai-translate') {
        return Promise.resolve({
          data: {
            lang_code: 'kn',
            translation_key: 'common.tagline',
            proposed_translation: 'ಜನದೃಷ್ಟಿ ಆಡಳಿತ ಪಾರದರ್ಶಕತೆ ವೇದಿಕೆ',
            ai_notes: 'Gemini drafted Kannada civic phrasing.',
            revision_id: 99,
            quality: { valid: true, score_pct: 100, issues: [] },
          },
        });
      }
      if (url === '/api/admin/translations/approve') {
        return Promise.resolve({
          data: { status: 'approved', quality: { valid: true, score_pct: 100, issues: [] } },
        });
      }
      return Promise.resolve({ data: { status: 'ok' } });
    });

    const onStatusMessage = vi.fn();
    renderWithAuth(
      <AdminTranslationsPanel onStatusMessage={onStatusMessage} />,
      { user: { id: 1, name: 'Admin', role: 'ADMIN' }, token: 'adm-tok', loading: false }
    );

    await waitFor(() => {
      expect(screen.getByTestId('canonical-key-count')).toHaveTextContent('213');
      expect(screen.getByTestId('total-missing-count')).toHaveTextContent('2');
      expect(localStorage.getItem('janadrishti_cached_overrides_v1')).toContain('Cached Offline Override');
    });

    // Click AI Translate button and verify editable preview populates without auto-publishing
    fireEvent.click(screen.getByRole('button', { name: /AI Translate \(Gemini\)/i }));
    await waitFor(() => {
      expect(screen.getByDisplayValue('ಜನದೃಷ್ಟಿ ಆಡಳಿತ ಪಾರದರ್ಶಕತೆ ವೇದಿಕೆ')).toBeInTheDocument();
      expect(screen.getByTestId('quality-report-box')).toHaveTextContent('100%');
    });

    // Approve & Publish
    fireEvent.click(screen.getByRole('button', { name: /Approve & Publish Live/i }));
    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith(
        '/api/admin/translations/approve',
        expect.objectContaining({
          lang_code: 'kn',
          translation_key: 'common.tagline',
          updated_value: 'ಜನದೃಷ್ಟಿ ಆಡಳಿತ ಪಾರದರ್ಶಕತೆ ವೇದಿಕೆ',
        })
      );
    });

    // Switch to Completeness & 4-Mode Export tab and verify dynamic missing count (not hardcoded 100%/0)
    fireEvent.click(screen.getByRole('button', { name: /Completeness & 4-Mode Export/i }));
    await waitFor(() => {
      expect(screen.getByTestId('completeness-table')).toHaveTextContent('99.06%');
      expect(screen.getByTestId('completeness-table')).toHaveTextContent('211/213');
    });
  });

  it('toggles desktop sidebar collapse/expand with localStorage persistence and accessible tooltips', async () => {
    localStorage.removeItem('janadrishti_sidebar_collapsed');
    renderWithAuth(
      <CitizenLayout><div>Portal Body</div></CitizenLayout>,
      { user: { id: 1, name: 'Citizen', role: 'CITIZEN' }, token: 'cit-tok', loading: false }
    );

    const aside = screen.getByTestId('portal-sidebar');
    expect(aside).toHaveAttribute('data-collapsed', 'false');

    fireEvent.click(screen.getByTestId('sidebar-toggle-btn'));
    expect(aside).toHaveAttribute('data-collapsed', 'true');
    expect(localStorage.getItem('janadrishti_sidebar_collapsed')).toBe('true');
    expect(screen.getAllByRole('tooltip').length).toBeGreaterThan(5);

    fireEvent.click(screen.getByTestId('sidebar-toggle-btn'));
    expect(aside).toHaveAttribute('data-collapsed', 'false');
    expect(localStorage.getItem('janadrishti_sidebar_collapsed')).toBe('false');
  });

  it('cycles light -> dark -> system theme and updates html.dark class immediately', async () => {
    localStorage.setItem('theme', 'light');
    document.documentElement.classList.remove('dark');

    renderWithAuth(
      <CitizenLayout><div>Theme Body</div></CitizenLayout>,
      { user: { id: 1, name: 'Citizen', role: 'CITIZEN' }, token: 'cit-tok', loading: false }
    );

    const btn = screen.getByTestId('theme-toggle-btn');
    expect(document.documentElement.classList.contains('dark')).toBe(false);

    // light -> dark
    fireEvent.click(btn);
    await waitFor(() => {
      expect(document.documentElement.classList.contains('dark')).toBe(true);
      expect(localStorage.getItem('theme')).toBe('dark');
    });

    // dark -> system
    fireEvent.click(btn);
    await waitFor(() => {
      expect(localStorage.getItem('theme')).toBe('system');
      expect(btn).toHaveAttribute('data-theme-mode', 'system');
    });
  });

  it('localizes RtiGenerator cleanly across language switches while preserving typed form values', async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');

    renderWithAuth(
      <RtiGenerator />,
      { user: { id: 1, name: 'Darshan S', role: 'CITIZEN' }, token: 'cit-tok', loading: false }
    );

    const authInput = screen.getByPlaceholderText(/Office of the Tahsildar/i);
    fireEvent.change(authInput, { target: { value: 'Tahsildar Bengaluru South' } });

    // Switch to Kannada via GlobalLanguageSelector or directly via i18n
    await loadLanguageBundle('kn');
    await i18n.changeLanguage('kn');

    await waitFor(() => {
      expect(authInput).toHaveValue('Tahsildar Bengaluru South');
      expect(screen.queryByText(/^Applicant Name$/i)).not.toBeInTheDocument();
    });
  });

  it('validates Change Password strength, mismatch blocking, and calls /api/auth/change-password cleanly on CitizenProfile', async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');

    apiClient.post.mockResolvedValue({
      data: { message: 'Password updated successfully. Please sign in again.', message_code: 'PASSWORD_CHANGED_SUCCESS' },
    });

    renderWithAuth(
      <CitizenProfile />,
      { user: { id: 1, name: 'Officer Demo', email: 'off@sakala.gov.in', role: 'OFFICER', must_change_password: true }, token: 'off-tok', loading: false, logout: vi.fn() }
    );

    expect(screen.getByTestId('must-change-password-banner')).toBeInTheDocument();
    const curPw = screen.getByTestId('current-password-input');
    const newPw = screen.getByTestId('new-password-input');
    const confPw = screen.getByTestId('confirm-password-input');
    const submitBtn = screen.getByTestId('update-password-btn');

    fireEvent.change(curPw, { target: { value: 'OldOffPass#2025' } });
    fireEvent.change(newPw, { target: { value: 'Citizen-Passphrase-2026-Strong!' } });
    fireEvent.change(confPw, { target: { value: 'Mismatch#2026' } });
    expect(submitBtn).toBeDisabled();

    fireEvent.change(confPw, { target: { value: 'Citizen-Passphrase-2026-Strong!' } });
    expect(submitBtn).not.toBeDisabled();
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith('/api/auth/change-password', {
        current_password: 'OldOffPass#2025',
        new_password: 'Citizen-Passphrase-2026-Strong!',
      });
      expect(screen.getByTestId('password-change-success')).toBeInTheDocument();
    });
  });

  it('displays localized duplicate registration error on 409 conflict and honest unconfigured notice on Forgot Password', async () => {
    localStorage.setItem('lang', 'en');
    await loadLanguageBundle('en');
    await i18n.changeLanguage('en');

    apiClient.post.mockRejectedValueOnce({
      response: { status: 409, data: { detail: 'Email already registered' }, headers: { 'x-error-code': 'EMAIL_ALREADY_EXISTS' } },
    });

    renderWithAuth(<Register />, { user: null, token: null, loading: false });
    fireEvent.change(screen.getByPlaceholderText(/Enter your full name/i), { target: { value: 'Darshan S' } });
    fireEvent.change(screen.getByPlaceholderText(/name@gmail.com/i), { target: { value: '  DUPLICATE@EXAMPLE.COM ' } });
    fireEvent.change(screen.getByPlaceholderText(/•{6,}/), { target: { value: 'StrongUniquePass#2026!' } });
    fireEvent.click(screen.getByRole('button', { name: /Register Account/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/already exists/i);
    });

    apiClient.get.mockResolvedValueOnce({ data: { email_delivery_configured: false, reset_token_ttl_minutes: 15 } });
    renderWithAuth(<Login />, { user: null, token: null, loading: false });
    fireEvent.click(screen.getByTestId('forgot-password-link'));
    await waitFor(() => {
      expect(screen.getByTestId('email-not-configured-notice')).toHaveTextContent(/Email delivery is not configured/i);
    });
  });
});
