import React, { useState, useEffect, useContext, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import { AuthContext } from '../context/authStore';
import { UI_LANGUAGES, formatLocaleDate } from '../i18n/languages';
import apiClient from '../api/client';
import { isSafeExternalUrl } from '../utils/actionExecutor';
import AdminMLPanel from '../components/AdminMLPanel';
import AdminTranslationsPanel from '../components/AdminTranslationsPanel';
import PasswordStrengthChecklist, {
  evaluatePasswordPolicy,
  mapAuthErrorMessage,
} from '../components/PasswordStrengthChecklist';
import {
  Users, Shield, Trash2, Terminal, RefreshCw, Globe, Plus,
  ExternalLink, Lock, BookOpen, Settings, Cpu, Save, KeyRound,
  Building2, Layers, Database, Download, Upload,
  CheckCircle2, AlertTriangle, FileSpreadsheet, Eye, EyeOff, Copy, X
} from 'lucide-react';

const AdminDashboard = ({ section = 'dashboard' }) => {
  const { lang, ti, refreshLanguageCatalog } = useContext(ThemeContext);
  const { user, refreshProfile } = useContext(AuthContext);

  const [users, setUsers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [services, setServices] = useState([]);
  const [logs, setLogs] = useState([]);
  const [websites, setWebsites] = useState([]);
  const [kbRules, setKbRules] = useState([]);
  const [aiConfig, setAiConfig] = useState(null);
  const [dataSources, setDataSources] = useState([]);
  const [datasetMeta, setDatasetMeta] = useState({ categories: [], source_classifications: [] });
  const [datasetImports, setDatasetImports] = useState([]);
  const [datasetStats, setDatasetStats] = useState(null);
  const [datasetCategory, setDatasetCategory] = useState('service_transactions');
  const [datasetSourceClass, setDatasetSourceClass] = useState('SYNTHETIC_DEMONSTRATION');
  const [datasetName, setDatasetName] = useState('');
  const [datasetSourceRef, setDatasetSourceRef] = useState('');
  const [datasetAuthNote, setDatasetAuthNote] = useState('');
  const [datasetVersion, setDatasetVersion] = useState('v1.0');
  const [datasetFile, setDatasetFile] = useState(null);
  const [stagedPreview, setStagedPreview] = useState(null);
  const [datasetBusy, setDatasetBusy] = useState(false);
  const [kbDocs, setKbDocs] = useState([]);
  const [kbCoverage, setKbCoverage] = useState([]);
  const [kbEmbStats, setKbEmbStats] = useState(null);
  const [kbUpload, setKbUpload] = useState({ title: '', issuing_authority: 'Government of Karnataka', official_source_url: '', document_category: 'circular', department: '', service_name: '', effective_date: '' });
  const [kbUploadFile, setKbUploadFile] = useState(null);
  const [kbWebImport, setKbWebImport] = useState({ url: '', title: '', issuing_authority: 'Government of Karnataka', document_category: 'portal_guide', department: '', service_name: '' });
  const [kbDocDetail, setKbDocDetail] = useState(null);
  const [kbSearchQuery, setKbSearchQuery] = useState('');
  const [kbSearchMode, setKbSearchMode] = useState('hybrid');
  const [kbSearchResult, setKbSearchResult] = useState(null);
  const [kbBusy, setKbBusy] = useState(false);
  const [holidays, setHolidays] = useState([]);
  const [holidayRegion, setHolidayRegion] = useState('Karnataka');
  const [holidayNotifRef, setHolidayNotifRef] = useState('');
  const [holidayBulkText, setHolidayBulkText] = useState('2026-01-26 | Republic Day | NATIONAL | Karnataka\n2026-11-01 | Kannada Rajyotsava | STATE_GENERAL | Karnataka');
  const [translationSettings, setTranslationSettings] = useState([]);
  const [sysMonitoring, setSysMonitoring] = useState(null);
  const [notification, setNotification] = useState('');

  const [adminName, setAdminName] = useState(user?.name || '');
  const [adminLang, setAdminLang] = useState(user?.language_preference || lang || 'kn');

  const [newDept, setNewDept] = useState({ code: '', name: '', name_kn: '', head_designation: '', official_portal_url: 'https://sevasindhu.karnataka.gov.in/', description: '' });
  const [newSvc, setNewSvc] = useState({ service_name: '', department: 'Revenue Department', sakala_deadline_days: 15, description: '' });
  const [newSite, setNewSite] = useState({ slug: '', website_name: '', verified_url: '', department: '', description: '', verification_date: '2026-12-08', source: 'Admin Verified' });
  const [newRule, setNewRule] = useState({ service_code: '', service_name: '', department: '', sla_days: 15, procedure: '', official_portal_url: 'https://sevasindhu.karnataka.gov.in/' });

  const [overrideLang, setOverrideLang] = useState('kn');
  const [overrideKey, setOverrideKey] = useState('common.tagline');
  const [overrideValue, setOverrideValue] = useState('');

  // Admin User Provisioning & Secure Password Reset Modal State
  const [newUser, setNewUser] = useState({
    name: '',
    email: '',
    mobile_number: '',
    password: '',
    role: 'CITIZEN',
    file_analytics_authorized: false,
    require_password_change: true,
  });
  const [showNewUserPw, setShowNewUserPw] = useState(false);
  const [createUserError, setCreateUserError] = useState('');
  const [createUserBusy, setCreateUserBusy] = useState(false);

  const [resetTargetUser, setResetTargetUser] = useState(null);
  const [adminReauthPw, setAdminReauthPw] = useState('');
  const [showAdminReauthPw, setShowAdminReauthPw] = useState(false);
  const [resetMode, setResetMode] = useState('TEMP_CREDENTIAL');
  const [resetModalError, setResetModalError] = useState('');
  const [resetModalResult, setResetModalResult] = useState(null);
  const [resetModalBusy, setResetModalBusy] = useState(false);

  useEffect(() => {
    if (!resetTargetUser) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setResetTargetUser(null);
        setAdminReauthPw('');
        setResetModalError('');
        setResetModalResult(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [resetTargetUser]);

  const notify = useCallback((msg) => {
    setNotification(msg);
    setTimeout(() => setNotification(''), 3500);
  }, []);

  const loadSectionData = useCallback(async () => {
    try {
      if (['dashboard', 'users', 'roles'].includes(section)) {
        const uRes = await apiClient.get('/api/admin/users');
        setUsers(uRes.data || []);
      }
      if (['dashboard', 'departments'].includes(section)) {
        const dRes = await apiClient.get('/api/admin/departments');
        setDepartments(dRes.data || []);
      }
      if (['dashboard', 'services'].includes(section)) {
        const sRes = await apiClient.get('/api/admin/services');
        setServices(sRes.data || []);
      }
      if (['dashboard', 'audit-logs'].includes(section)) {
        const lRes = await apiClient.get('/api/admin/audit-logs');
        setLogs(lRes.data || []);
      }
      if (['dashboard', 'websites'].includes(section)) {
        const wRes = await apiClient.get('/api/websites?official_only=false');
        setWebsites(wRes.data || []);
      }
      if (['dashboard', 'knowledge-base'].includes(section)) {
        const [kRes, docsRes, holRes] = await Promise.all([
          apiClient.get('/api/admin/knowledge-base'),
          apiClient.get('/api/admin/knowledge-base/documents'),
          apiClient.get('/api/admin/holidays'),
        ]);
        setKbRules(kRes.data || []);
        setKbDocs(docsRes.data?.documents || []);
        setKbCoverage(docsRes.data?.coverage || []);
        setKbEmbStats(docsRes.data?.embedding_status || null);
        setHolidays(holRes.data || []);
      }
      if (['dashboard', 'ai-config', 'ai-settings'].includes(section)) {
        const aiRes = await apiClient.get('/api/admin/ai-config');
        setAiConfig(aiRes.data || null);
      }
      if (['dashboard', 'data-sources'].includes(section)) {
        const [dsRes, metaRes, impRes, statRes] = await Promise.all([
          apiClient.get('/api/admin/data-sources'),
          apiClient.get('/api/admin/datasets/meta'),
          apiClient.get('/api/admin/datasets/imports'),
          apiClient.get('/api/admin/datasets/statistics'),
        ]);
        setDataSources(dsRes.data || []);
        setDatasetMeta(metaRes.data || { categories: [], source_classifications: [] });
        setDatasetImports(impRes.data || []);
        setDatasetStats(statRes.data || null);
      }
      if (['dashboard', 'translations'].includes(section)) {
        const tRes = await apiClient.get('/api/admin/translations');
        setTranslationSettings(tRes.data || []);
      }
      if (['dashboard', 'data-sources'].includes(section)) {
        const monRes = await apiClient.get('/api/governance/admin-monitoring').catch(() => ({ data: null }));
        setSysMonitoring(monRes.data || null);
      }
    } catch (err) {
      console.error(err);
    }
  }, [section]);

  useEffect(() => {
    loadSectionData();
  }, [loadSectionData]);

  const handleDeleteUser = async (userId) => {
    if (!window.confirm('Delete this user?')) return;
    try {
      await apiClient.delete(`/api/admin/users/${userId}`);
      notify('User deleted successfully.');
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to delete user.');
    }
  };

  const handleToggleUserRole = async (targetUser, newRole, fileClearance = null) => {
    try {
      await apiClient.patch(`/api/admin/users/${targetUser.id}/role`, {
        role: newRole,
        file_analytics_authorized: fileClearance !== null ? fileClearance : targetUser.file_analytics_authorized,
      });
      notify(`Updated ${targetUser.email} -> ${newRole}`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Role update failed.');
    }
  };

  const handleAdminCreateUser = async (e) => {
    e.preventDefault();
    setCreateUserError('');
    const normEmail = newUser.email.trim().toLowerCase();
    const policy = evaluatePasswordPolicy(newUser.password, '', normEmail);
    if (!policy.allValid) {
      setCreateUserError(ti('auth.reqNotCommon'));
      return;
    }
    setCreateUserBusy(true);
    try {
      await apiClient.post('/api/admin/users', {
        name: newUser.name.trim(),
        email: normEmail,
        mobile_number: newUser.mobile_number.trim() || null,
        password: newUser.password,
        role: newUser.role,
        file_analytics_authorized:
          newUser.role === 'OFFICER' || newUser.role === 'OVERSIGHT_OFFICER'
            ? newUser.file_analytics_authorized
            : false,
        require_password_change: newUser.require_password_change,
        language_preference: newUser.role === 'CITIZEN' ? 'kn' : 'en',
      });
      notify(`Created ${newUser.role} account (${normEmail}).`);
      setNewUser({
        name: '',
        email: '',
        mobile_number: '',
        password: '',
        role: 'CITIZEN',
        file_analytics_authorized: false,
        require_password_change: true,
      });
      loadSectionData();
    } catch (err) {
      setCreateUserError(mapAuthErrorMessage(err, ti, 'errors.registrationFailed'));
    } finally {
      setCreateUserBusy(false);
    }
  };

  const handleOpenResetModal = (targetUser) => {
    setResetTargetUser(targetUser);
    setAdminReauthPw('');
    setShowAdminReauthPw(false);
    setResetMode('TEMP_CREDENTIAL');
    setResetModalError('');
    setResetModalResult(null);
  };

  const handleConfirmAdminReset = async (e) => {
    e.preventDefault();
    if (!resetTargetUser) return;
    setResetModalError('');
    setResetModalBusy(true);
    try {
      const res = await apiClient.post(`/api/admin/users/${resetTargetUser.id}/reset-password`, {
        admin_password: adminReauthPw,
        mode: resetMode,
      });
      setResetModalResult(res.data);
      setAdminReauthPw('');
      loadSectionData();
    } catch (err) {
      setResetModalError(mapAuthErrorMessage(err, ti, 'errors.networkError'));
    } finally {
      setResetModalBusy(false);
    }
  };

  const handleAddDepartment = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/api/admin/departments', newDept);
      notify('Department created.');
      setNewDept({ code: '', name: '', name_kn: '', head_designation: '', official_portal_url: 'https://sevasindhu.karnataka.gov.in/', description: '' });
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to add department.');
    }
  };

  const handleDeleteDepartment = async (deptId) => {
    try {
      await apiClient.delete(`/api/admin/departments/${deptId}`);
      notify('Department deleted.');
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Delete failed.');
    }
  };

  const handleAddService = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/api/admin/services', {
        ...newSvc,
        sakala_deadline_days: Number(newSvc.sakala_deadline_days) || 15,
      });
      notify('Government service added.');
      setNewSvc({ service_name: '', department: 'Revenue Department', sakala_deadline_days: 15, description: '' });
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to add service.');
    }
  };

  const handleDeleteService = async (serviceId) => {
    try {
      await apiClient.delete(`/api/admin/services/${serviceId}`);
      notify('Service deleted.');
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Delete failed.');
    }
  };

  const handleToggleTranslationPack = async (code, nextEnabled) => {
    try {
      await apiClient.patch(`/api/admin/translations/${code}`, { enabled: nextEnabled });
      notify(`Updated language pack '${code}' -> ${nextEnabled ? 'Enabled' : 'Disabled'}`);
      await loadSectionData();
      await refreshLanguageCatalog();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to update language pack.');
    }
  };

  const handleSaveTranslationOverride = async (e) => {
    e.preventDefault();
    if (!overrideKey.trim() || !overrideValue.trim()) return;
    try {
      const existingRow = translationSettings.find((r) => r.lang_code === overrideLang);
      const currentOverrides = { ...(existingRow?.custom_overrides || {}) };
      const parts = overrideKey.trim().split('.');
      let cursor = currentOverrides;
      for (let i = 0; i < parts.length - 1; i++) {
        if (!cursor[parts[i]] || typeof cursor[parts[i]] !== 'object') {
          cursor[parts[i]] = {};
        }
        cursor = cursor[parts[i]];
      }
      cursor[parts[parts.length - 1]] = overrideValue.trim();

      await apiClient.patch(`/api/admin/translations/${overrideLang}`, {
        custom_overrides: currentOverrides,
      });
      notify(`Saved translation override for '${overrideLang}'.`);
      setOverrideValue('');
      await loadSectionData();
      await refreshLanguageCatalog();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to save override.');
    }
  };

  const handleExportTranslationJson = async (code) => {
    try {
      const modules = import.meta.glob('../i18n/locales/*/translation.json');
      const loader = modules[`../i18n/locales/${code}/translation.json`];
      if (!loader) return;
      const mod = await loader();
      const data = mod.default || mod;
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `janadrishti_${code}_translation.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      notify('Failed to export JSON bundle.');
    }
  };

  const handleToggleDataSource = async (src) => {
    try {
      await apiClient.patch(`/api/admin/data-sources/${src.source_id}`, {
        is_active: !src.is_active,
      });
      notify(`Data source '${src.name}' updated.`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Update failed.');
    }
  };

  const handleDownloadDatasetTemplate = async (fmt) => {
    try {
      const res = await apiClient.get(`/api/admin/datasets/templates/${datasetCategory}?fmt=${fmt}`, {
        responseType: 'blob',
      });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${datasetCategory}_template.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
      notify(`Downloaded ${datasetCategory} (${fmt.toUpperCase()}) template.`);
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to download template.');
    }
  };

  const handlePreviewDataset = async (e) => {
    e.preventDefault();
    if (!datasetFile) {
      notify('Select a CSV, XLSX, or JSON file first.');
      return;
    }
    setDatasetBusy(true);
    try {
      const form = new FormData();
      form.append('file', datasetFile);
      form.append('category', datasetCategory);
      form.append('source_classification', datasetSourceClass);
      form.append('dataset_name', datasetName || datasetFile.name);
      form.append('source_reference', datasetSourceRef);
      form.append('authorization_note', datasetAuthNote);
      form.append('dataset_version', datasetVersion || 'v1.0');
      const res = await apiClient.post('/api/admin/datasets/preview', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setStagedPreview(res.data);
      notify(`Validated preview ready (${res.data.accepted_count} accepted, ${res.data.rejected_count} rejected).`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Dataset preview/validation failed.');
    } finally {
      setDatasetBusy(false);
    }
  };

  const handleConfirmDatasetImport = async (importId) => {
    setDatasetBusy(true);
    try {
      const res = await apiClient.post(`/api/admin/datasets/imports/${importId}/confirm`);
      setStagedPreview((prev) => (prev && prev.import_id === importId ? { ...prev, import_status: res.data.import_status, committed_at: res.data.committed_at } : prev));
      notify(`Committed import ${res.data.import_uuid} (${res.data.accepted_count} rows saved).`);
      setDatasetFile(null);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Dataset commit failed.');
    } finally {
      setDatasetBusy(false);
    }
  };

  const handleViewImportDetail = async (importId) => {
    try {
      const res = await apiClient.get(`/api/admin/datasets/imports/${importId}`);
      setStagedPreview(res.data);
    } catch (err) {
      notify(err.response?.data?.detail || 'Could not load import details.');
    }
  };

  const handleDownloadValidationReport = async (importId, importUuid) => {
    try {
      const res = await apiClient.get(`/api/admin/datasets/imports/${importId}/report`, { responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${importUuid}_validation_report.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      notify('Failed to download validation report.');
    }
  };

  const handleAddWebsite = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/api/websites', {
        ...newSite,
        alternative_names: [],
        kannada_names: [],
        search_keywords: [newSite.website_name.toLowerCase()],
        available_services: [],
        verification_status: 'VERIFIED_ACTIVE',
        is_official: true,
      });
      notify('Verified portal added to registry!');
      setNewSite({ slug: '', website_name: '', verified_url: '', department: '', description: '', verification_date: '2026-12-08', source: 'Admin Verified' });
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to add portal.');
    }
  };

  const handleDeleteWebsite = async (id) => {
    try {
      await apiClient.delete(`/api/websites/${id}`);
      notify('Portal deleted.');
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to delete portal.');
    }
  };

  const handleAddRule = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/api/admin/knowledge-base', {
        ...newRule,
        sla_days: Number(newRule.sla_days) || 15,
      });
      notify('Knowledge base Sakala rule saved!');
      setNewRule({ service_code: '', service_name: '', department: '', sla_days: 15, procedure: '', official_portal_url: 'https://sevasindhu.karnataka.gov.in/' });
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to save rule.');
    }
  };

  const handleUploadKbDocument = async (e) => {
    e.preventDefault();
    if (!kbUploadFile) {
      notify('Please select a PDF, DOCX, TXT, HTML, or JSON file.');
      return;
    }
    setKbBusy(true);
    try {
      const form = new FormData();
      form.append('file', kbUploadFile);
      Object.entries(kbUpload).forEach(([k, v]) => form.append(k, v || ''));
      const res = await apiClient.post('/api/admin/knowledge-base/documents/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      notify(`Staged document '${res.data.doc_code}' in PENDING_VERIFICATION.`);
      setKbUploadFile(null);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Document ingestion failed.');
    } finally {
      setKbBusy(false);
    }
  };

  const handleImportKbWebpage = async (e) => {
    e.preventDefault();
    setKbBusy(true);
    try {
      const res = await apiClient.post('/api/admin/knowledge-base/documents/import-url', kbWebImport);
      notify(`Imported official webpage '${res.data.doc_code}' (PENDING_VERIFICATION).`);
      setKbWebImport({ url: '', title: '', issuing_authority: 'Government of Karnataka', document_category: 'portal_guide', department: '', service_name: '' });
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Webpage import failed.');
    } finally {
      setKbBusy(false);
    }
  };

  const handleUpdateKbStatus = async (docId, newStatus) => {
    try {
      const res = await apiClient.patch(`/api/admin/knowledge-base/documents/${docId}/status`, {
        verification_status: newStatus,
      });
      notify(`Updated ${res.data.doc_code} -> ${res.data.verification_status}`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to update status.');
    }
  };

  const handlePreviewKbDoc = async (docId) => {
    try {
      const res = await apiClient.get(`/api/admin/knowledge-base/documents/${docId}`);
      setKbDocDetail(res.data);
    } catch (err) {
      notify(err.response?.data?.detail || 'Could not load extracted chunks.');
    }
  };

  const handleRebuildKbEmbeddings = async (force = false) => {
    setKbBusy(true);
    try {
      const res = await apiClient.post(`/api/admin/knowledge-base/embeddings/rebuild?force=${force}`);
      notify(`Embeddings synced (${res.data.updated_chunks} updated, ${res.data.skipped_unchanged} unchanged) via ${res.data.embedding_model}`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Embedding sync failed.');
    } finally {
      setKbBusy(false);
    }
  };

  const handleTestKbSearch = async (e) => {
    e.preventDefault();
    if (!kbSearchQuery.trim()) return;
    setKbBusy(true);
    try {
      const res = await apiClient.post('/api/admin/knowledge-base/search-test', {
        query: kbSearchQuery,
        mode: kbSearchMode,
        top_k: 5,
      });
      setKbSearchResult(res.data);
    } catch (err) {
      notify(err.response?.data?.detail || 'Retrieval test failed.');
    } finally {
      setKbBusy(false);
    }
  };

  const handleImportHolidays = async (e) => {
    e.preventDefault();
    const lines = holidayBulkText
      .split('\n')
      .map((l) => l.trim())
      .filter(Boolean);
    const items = lines.map((line) => {
      const [holiday_date, holiday_name, holiday_classification, state_or_region] = line.split('|').map((p) => (p || '').trim());
      return {
        holiday_date,
        holiday_name: holiday_name || 'Gazetted Public Holiday',
        holiday_classification: holiday_classification || 'PUBLIC_GAZETTED',
        state_or_region: state_or_region || holidayRegion || 'Karnataka',
        official_notification_ref: holidayNotifRef || null,
      };
    }).filter((item) => item.holiday_date);
    if (items.length === 0) {
      notify('Enter at least one holiday line in YYYY-MM-DD | Name format.');
      return;
    }
    setKbBusy(true);
    try {
      const res = await apiClient.post('/api/admin/holidays/import', {
        items,
      });
      notify(`Imported ${Array.isArray(res.data) ? res.data.length : 0} holiday entries as PENDING_VERIFICATION.`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Holiday import failed.');
    } finally {
      setKbBusy(false);
    }
  };

  const handleHolidayStatus = async (holidayId, status) => {
    setKbBusy(true);
    try {
      await apiClient.patch(`/api/admin/holidays/${holidayId}/status`, {
        verification_status: status,
      });
      notify(`Holiday #${holidayId} marked ${status}.`);
      loadSectionData();
    } catch (err) {
      notify(err.response?.data?.detail || 'Holiday status update failed.');
    } finally {
      setKbBusy(false);
    }
  };

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    try {
      await apiClient.put('/api/auth/profile', {
        name: adminName,
        language_preference: adminLang,
      });
      await refreshProfile();
      notify(ti('auth.profileSaved'));
    } catch (err) {
      notify(err.response?.data?.detail || 'Failed to save settings.');
    }
  };

  return (
    <div className="space-y-6">
      {notification && (
        <div className="p-3.5 bg-amber-500 text-slate-950 font-bold rounded-2xl shadow-md text-center text-sm">
          {notification}
        </div>
      )}

      {section === 'dashboard' && (
        <div className="space-y-8">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-widest text-rose-500">
                {ti('nav.adminPortal')}
              </span>
              <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
                <Shield className="text-amber-500" />
                <span>{ti('admin.systemDashboardTitle')}</span>
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400">
                {ti('admin.systemDashboardSubtitle')}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <Link to="/admin/users" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 transition-colors">
              <span className="text-[10px] font-bold uppercase text-slate-400">{ti('nav.userManagement')}</span>
              <p className="text-3xl font-extrabold mt-1">{users.length || '—'}</p>
            </Link>
            <Link to="/admin/departments" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 transition-colors">
              <span className="text-[10px] font-bold uppercase text-slate-400">{ti('nav.departmentManagement')}</span>
              <p className="text-3xl font-extrabold mt-1">{departments.length || '—'}</p>
            </Link>
            <Link to="/admin/translations" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 transition-colors">
              <span className="text-[10px] font-bold uppercase text-slate-400">{ti('nav.translationManagement')}</span>
              <p className="text-3xl font-extrabold mt-1">25</p>
            </Link>
            <Link to="/admin/ai-settings" className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 hover:border-amber-500 rounded-2xl p-5 transition-colors">
              <span className="text-[10px] font-bold uppercase text-slate-400">Configured AI Model</span>
              <p className="text-sm font-bold mt-2 text-amber-500 rtl-keep-ltr">{aiConfig?.active_model || 'gemini-2.5-flash'}</p>
            </Link>
          </div>

          {sysMonitoring && (
            <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                    Phase 8 Cross-Module System Monitoring &amp; Data Freshness
                  </h3>
                  <p className="text-xs text-slate-500">{sysMonitoring.privacy_notice}</p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      const res = await apiClient.post('/api/governance/cache/invalidate?reason=Admin%20manual%20refresh');
                      notify(`Invalidated ${res.data.invalidated_assessments} cached cross-module assessment(s).`);
                      loadSectionData();
                    } catch (err) {
                      notify(err.response?.data?.detail || 'Cache refresh failed.');
                    }
                  }}
                  className="px-3 py-1.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-bold"
                >
                  Invalidate Stale Cache
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Verified RAG Documents</span>
                  <p className="text-lg font-extrabold mt-0.5">
                    {sysMonitoring.knowledge_base?.verified_documents ?? 0} / {sysMonitoring.knowledge_base?.total_documents ?? 0}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Dataset Imports</span>
                  <p className="text-lg font-extrabold mt-0.5">{sysMonitoring.datasets?.total_imports ?? 0}</p>
                  <p className="text-[11px] text-slate-500 truncate">{sysMonitoring.datasets?.last_import_status || 'None'}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Pipelines &amp; Active ML</span>
                  <p className="text-sm font-bold mt-1">
                    Index: {sysMonitoring.calculation_pipelines?.module_b_index_status} · WF: {sysMonitoring.calculation_pipelines?.module_c_workflow_status}
                  </p>
                  <p className="text-[11px] text-slate-500">Active ML Models: {sysMonitoring.calculation_pipelines?.active_ml_models ?? 0}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-[10px] font-bold uppercase text-slate-400">Governance Reports Exported</span>
                  <p className="text-lg font-extrabold mt-0.5">{sysMonitoring.reports?.total_exported_reports ?? 0}</p>
                  <p className="text-[11px] text-slate-500">Cache Coverage: {sysMonitoring.cross_module_cache?.latest_evidence_coverage_pct ?? '—'}%</p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {(section === 'users' || section === 'roles') && (
        <div className="space-y-6">
          {section === 'roles' && (
            <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <KeyRound size={17} className="text-amber-500" />
                <span>{ti('admin.rolesTitle')}</span>
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                <div className="p-4 rounded-2xl bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800/40 space-y-1">
                  <p className="font-bold text-blue-700 dark:text-blue-300 rtl-keep-ltr">CITIZEN</p>
                  <p className="text-slate-600 dark:text-slate-300">AI Assistant, Sakala Checker, Multilingual Complaint &amp; RTI Generators, Application Tracker, My Grievances, My RTI Applications.</p>
                </div>
                <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/40 space-y-1">
                  <p className="font-bold text-emerald-700 dark:text-emerald-300 rtl-keep-ltr">OFFICER / OVERSIGHT_OFFICER</p>
                  <p className="text-slate-600 dark:text-slate-300">Transparency Diagnostic, Numerical Index, Dept/Office/Service/RTI/Digitization Analytics, Module C File-Movement (if cleared).</p>
                </div>
                <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/40 space-y-1">
                  <p className="font-bold text-amber-700 dark:text-amber-300 rtl-keep-ltr">ADMIN</p>
                  <p className="text-slate-600 dark:text-slate-300">Users, Roles, Departments, Services, KB, Websites, 25-Language Translations, AI Settings, Data Sources, Audit Logs.</p>
                </div>
              </div>
            </div>
          )}

          {section === 'users' && (
            <form
              onSubmit={handleAdminCreateUser}
              data-testid="admin-create-user-form"
              className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 space-y-4 shadow-sm"
            >
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <Plus size={17} className="text-amber-500" />
                <span>{ti('admin.createUserTitle')}</span>
              </h3>
              {createUserError && (
                <div role="alert" className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-bold">
                  {createUserError}
                </div>
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <input
                  type="text"
                  required
                  value={newUser.name}
                  onChange={(e) => setNewUser((p) => ({ ...p, name: e.target.value }))}
                  placeholder={ti('auth.fullNamePlaceholder')}
                  className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900"
                />
                <input
                  type="email"
                  required
                  value={newUser.email}
                  onChange={(e) => setNewUser((p) => ({ ...p, email: e.target.value }))}
                  placeholder="user@sakala.gov.in"
                  className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr"
                />
                <input
                  type="tel"
                  value={newUser.mobile_number}
                  onChange={(e) => setNewUser((p) => ({ ...p, mobile_number: e.target.value }))}
                  placeholder={ti('auth.mobilePlaceholder')}
                  className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr"
                />
                <select
                  value={newUser.role}
                  onChange={(e) => setNewUser((p) => ({ ...p, role: e.target.value }))}
                  className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 font-bold"
                >
                  <option value="CITIZEN">CITIZEN</option>
                  <option value="OFFICER">OFFICER</option>
                  <option value="OVERSIGHT_OFFICER">OVERSIGHT_OFFICER</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
                <div className="space-y-2">
                  <div className="relative">
                    <input
                      type={showNewUserPw ? 'text' : 'password'}
                      required
                      value={newUser.password}
                      onChange={(e) => setNewUser((p) => ({ ...p, password: e.target.value }))}
                      placeholder={ti('auth.newPassword')}
                      className="w-full px-3 pe-10 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs rtl-keep-ltr"
                    />
                    <button
                      type="button"
                      onClick={() => setShowNewUserPw((p) => !p)}
                      aria-label={showNewUserPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                      className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 p-1"
                    >
                      {showNewUserPw ? <EyeOff size={15} /> : <Eye size={15} />}
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-300">
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={newUser.require_password_change}
                        onChange={(e) => setNewUser((p) => ({ ...p, require_password_change: e.target.checked }))}
                      />
                      <span>{ti('admin.resetModeTemp')}</span>
                    </label>
                    {(newUser.role === 'OFFICER' || newUser.role === 'OVERSIGHT_OFFICER') && (
                      <label className="inline-flex items-center gap-1.5 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={newUser.file_analytics_authorized}
                          onChange={(e) => setNewUser((p) => ({ ...p, file_analytics_authorized: e.target.checked }))}
                        />
                        <span>Module C Clearance</span>
                      </label>
                    )}
                  </div>
                  <button
                    type="submit"
                    disabled={createUserBusy}
                    className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs inline-flex items-center gap-1.5"
                  >
                    <Plus size={14} />
                    <span>{ti('admin.createUserBtn')}</span>
                  </button>
                </div>
                <PasswordStrengthChecklist password={newUser.password} email={newUser.email} ti={ti} />
              </div>
            </form>
          )}

          <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl overflow-hidden shadow-sm">
            <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <Users size={18} className="text-amber-500" />
                <span>{section === 'roles' ? ti('admin.rolesTitle') : ti('admin.usersTitle')}</span>
              </h3>
              <button onClick={loadSectionData} className="p-2 rounded-xl text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-900">
                <RefreshCw size={14} />
              </button>
            </div>
            <div className="p-6 overflow-x-auto">
              <table className="w-full text-xs text-left rtl:text-right">
                <thead className="text-slate-500 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-3">{ti('auth.fullName')}</th>
                    <th className="py-3">{ti('auth.email')}</th>
                    <th className="py-3">Role</th>
                    <th className="py-3">Module C Clearance</th>
                    <th className="py-3 text-center">{ti('common.actions')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {users.map((u) => {
                    const isSelf = u.id === user?.id;
                    return (
                      <tr key={u.id}>
                        <td className="py-3 font-semibold">{u.name} {isSelf && <span className="text-[10px] text-amber-500">(You)</span>}</td>
                        <td className="py-3 font-mono rtl-keep-ltr">{u.email}</td>
                        <td className="py-3">
                          <select
                            disabled={isSelf}
                            value={u.role}
                            onChange={(e) => handleToggleUserRole(u, e.target.value)}
                            className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs font-bold disabled:opacity-50"
                          >
                            <option value="CITIZEN">CITIZEN</option>
                            <option value="OFFICER">OFFICER</option>
                            <option value="OVERSIGHT_OFFICER">OVERSIGHT_OFFICER</option>
                            <option value="ADMIN">ADMIN</option>
                          </select>
                        </td>
                        <td className="py-3">
                          <button
                            type="button"
                            disabled={isSelf}
                            onClick={() => handleToggleUserRole(u, u.role, !u.file_analytics_authorized)}
                            className={`px-2.5 py-1 rounded-full text-[10px] font-bold disabled:opacity-50 ${
                              u.file_analytics_authorized
                                ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                                : 'bg-slate-200 dark:bg-slate-800 text-slate-500'
                            }`}
                          >
                            {u.file_analytics_authorized ? 'Authorized (Module C)' : 'Restricted'}
                          </button>
                        </td>
                        <td className="py-3 text-center">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={isSelf}
                              data-testid={`admin-reset-pw-${u.id}`}
                              onClick={() => handleOpenResetModal(u)}
                              className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-800 text-amber-600 dark:text-amber-400 hover:bg-amber-500 hover:text-slate-950 font-bold text-[11px] disabled:opacity-30 inline-flex items-center gap-1"
                              title={ti('admin.resetPasswordBtn')}
                            >
                              <KeyRound size={12} />
                              <span>{ti('admin.resetPasswordBtn')}</span>
                            </button>
                            <button
                              disabled={isSelf}
                              onClick={() => handleDeleteUser(u.id)}
                              className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-800 text-rose-500 hover:bg-rose-500 hover:text-white disabled:opacity-30"
                              title={ti('common.delete')}
                            >
                              <Trash2 size={13} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {resetTargetUser && (
            <div
              role="dialog"
              aria-modal="true"
              aria-label={ti('admin.resetPasswordModalTitle')}
              className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4"
            >
              <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
                      <KeyRound size={16} className="text-amber-500" />
                      <span>{ti('admin.resetPasswordModalTitle')}</span>
                    </h4>
                    <p className="text-xs text-slate-500 mt-0.5 font-mono rtl-keep-ltr">
                      {resetTargetUser.email} ({resetTargetUser.role})
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setResetTargetUser(null)}
                    aria-label={ti('common.close')}
                    className="p-1 text-slate-400 hover:text-slate-700 dark:hover:text-white"
                  >
                    <X size={16} />
                  </button>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-300">
                  {ti('admin.resetWarningNote')}
                </div>

                {resetModalError && (
                  <div role="alert" className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-bold">
                    {resetModalError}
                  </div>
                )}

                {resetModalResult ? (
                  <div className="space-y-3" data-testid="admin-reset-result">
                    <p className="text-xs font-bold text-emerald-600 dark:text-emerald-400">
                      {resetModalResult.mode === 'SINGLE_USE_TOKEN'
                        ? ti('admin.resetTokenIssued')
                        : ti('admin.tempCredentialIssued')}
                    </p>
                    <div className="p-3 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-mono text-xs break-all select-all rtl-keep-ltr">
                      {resetModalResult.temporary_password || resetModalResult.single_use_reset_token}
                    </div>
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          const secretVal =
                            resetModalResult.temporary_password || resetModalResult.single_use_reset_token || '';
                          navigator.clipboard?.writeText(secretVal);
                        }}
                        className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-bold inline-flex items-center gap-1"
                      >
                        <Copy size={13} />
                        <span>{ti('common.copy')}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setResetTargetUser(null)}
                        className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-bold"
                      >
                        {ti('common.close')}
                      </button>
                    </div>
                  </div>
                ) : (
                  <form onSubmit={handleConfirmAdminReset} className="space-y-3">
                    <div className="space-y-1">
                      <label className="text-[10px] font-bold uppercase text-slate-400 block">
                        {ti('admin.resetModeLabel')}
                      </label>
                      <select
                        value={resetMode}
                        onChange={(e) => setResetMode(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                      >
                        <option value="TEMP_CREDENTIAL">{ti('admin.resetModeTemp')}</option>
                        <option value="SINGLE_USE_TOKEN">{ti('admin.resetModeToken')}</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <label className="text-[10px] font-bold uppercase text-slate-400 block">
                        {ti('admin.adminReauthLabel')}
                      </label>
                      <div className="relative">
                        <input
                          type={showAdminReauthPw ? 'text' : 'password'}
                          required
                          data-testid="admin-reauth-password"
                          value={adminReauthPw}
                          onChange={(e) => setAdminReauthPw(e.target.value)}
                          className="w-full px-3 pe-10 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs rtl-keep-ltr"
                        />
                        <button
                          type="button"
                          onClick={() => setShowAdminReauthPw((p) => !p)}
                          aria-label={showAdminReauthPw ? ti('auth.hidePassword') : ti('auth.showPassword')}
                          className="absolute end-3 top-1/2 -translate-y-1/2 text-slate-400 p-1"
                        >
                          {showAdminReauthPw ? <EyeOff size={15} /> : <Eye size={15} />}
                        </button>
                      </div>
                    </div>
                    <div className="flex justify-end gap-2 pt-2">
                      <button
                        type="button"
                        onClick={() => setResetTargetUser(null)}
                        className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-bold"
                      >
                        {ti('common.cancel')}
                      </button>
                      <button
                        type="submit"
                        disabled={resetModalBusy || !adminReauthPw}
                        data-testid="confirm-admin-reset-btn"
                        className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-slate-950 text-xs font-bold"
                      >
                        {resetModalBusy ? ti('common.loading') : ti('admin.confirmResetBtn')}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {section === 'departments' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={handleAddDepartment} className="lg:col-span-4 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Plus size={16} className="text-amber-500" />
              <span>{ti('common.add')} {ti('admin.departmentsTitle')}</span>
            </h3>
            <input type="text" required placeholder="Code (e.g. EDU)" value={newDept.code} onChange={(e) => setNewDept({ ...newDept, code: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="text" required placeholder="Department Name (English)" value={newDept.name} onChange={(e) => setNewDept({ ...newDept, name: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="text" placeholder="Department Name (Kannada)" value={newDept.name_kn} onChange={(e) => setNewDept({ ...newDept, name_kn: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="text" placeholder="Head Designation" value={newDept.head_designation} onChange={(e) => setNewDept({ ...newDept, head_designation: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="url" placeholder="Official Portal URL" value={newDept.official_portal_url} onChange={(e) => setNewDept({ ...newDept, official_portal_url: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr" />
            <textarea placeholder="Description" value={newDept.description} onChange={(e) => setNewDept({ ...newDept, description: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <button type="submit" className="w-full py-2.5 bg-amber-500 text-slate-950 font-bold text-xs rounded-xl">{ti('common.save')}</button>
          </form>

          <section className="lg:col-span-8 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Building2 size={16} className="text-amber-500" />
              <span>{ti('admin.departmentsTitle')} ({departments.length})</span>
            </h3>
            <div className="space-y-2.5 max-h-[460px] overflow-y-auto">
              {departments.map((d) => (
                <div key={d.dept_id} className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs flex justify-between items-start gap-3">
                  <div>
                    <div className="font-bold text-slate-900 dark:text-white">{d.code} — {d.name} {d.name_kn ? `(${d.name_kn})` : ''}</div>
                    <p className="text-slate-500 mt-0.5">{d.head_designation} • {d.description}</p>
                  </div>
                  <button type="button" onClick={() => handleDeleteDepartment(d.dept_id)} className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500 hover:text-white">
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {section === 'services' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={handleAddService} className="lg:col-span-4 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Plus size={16} className="text-amber-500" />
              <span>{ti('common.add')} {ti('admin.servicesTitle')}</span>
            </h3>
            <input type="text" required placeholder="Service Name" value={newSvc.service_name} onChange={(e) => setNewSvc({ ...newSvc, service_name: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="text" required placeholder="Department" value={newSvc.department} onChange={(e) => setNewSvc({ ...newSvc, department: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="number" required min="1" placeholder="Sakala SLA Days" value={newSvc.sakala_deadline_days} onChange={(e) => setNewSvc({ ...newSvc, sakala_deadline_days: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <textarea placeholder="Description" value={newSvc.description} onChange={(e) => setNewSvc({ ...newSvc, description: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <button type="submit" className="w-full py-2.5 bg-amber-500 text-slate-950 font-bold text-xs rounded-xl">{ti('common.save')}</button>
          </form>

          <section className="lg:col-span-8 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Layers size={16} className="text-amber-500" />
              <span>{ti('admin.servicesTitle')} ({services.length})</span>
            </h3>
            <div className="space-y-2.5 max-h-[460px] overflow-y-auto">
              {services.map((s) => (
                <div key={s.service_id} className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs flex justify-between items-start gap-3">
                  <div>
                    <div className="font-bold text-slate-900 dark:text-white">{s.service_name} <span className="text-amber-500">({s.sakala_deadline_days}d SLA)</span></div>
                    <p className="text-slate-500 mt-0.5">{s.department} • {s.description}</p>
                  </div>
                  <button type="button" onClick={() => handleDeleteService(s.service_id)} className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500 hover:text-white">
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {section === 'translations' && (
        <AdminTranslationsPanel onStatusMessage={notify} />
      )}

      {section === 'data-sources' && (
        <div className="space-y-6">
          {/* Dataset Infrastructure Statistics */}
          {datasetStats && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {[
                { label: 'Total Imports', val: datasetStats.total_imports },
                { label: 'Committed Batches', val: datasetStats.committed_imports },
                { label: 'Offices Registry', val: datasetStats.offices_count },
                { label: 'Service Transactions', val: datasetStats.service_transactions_count },
                { label: 'Workflow Definitions', val: datasetStats.workflow_definitions_count },
                { label: 'Workflow Events', val: datasetStats.workflow_events_count },
                { label: 'Active Consents', val: datasetStats.active_consents_count },
                { label: 'Withdrawn Consents', val: datasetStats.withdrawn_consents_count },
              ].map((stat) => (
                <div key={stat.label} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                  <div className="text-[11px] font-bold uppercase text-slate-400">{stat.label}</div>
                  <div className="text-xl font-black text-slate-900 dark:text-white mt-1">{stat.val}</div>
                </div>
              ))}
            </div>
          )}

          {/* Upload, Template Download & Validation Staging */}
          <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <FileSpreadsheet size={17} className="text-amber-500" />
                <span>Authorized Dataset Ingestion & Validation</span>
              </h3>
              <div className="flex flex-wrap items-center gap-2">
                {['csv', 'xlsx', 'json'].map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    onClick={() => handleDownloadDatasetTemplate(fmt)}
                    className="px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-900 hover:bg-slate-200 dark:hover:bg-slate-800 text-xs font-bold flex items-center gap-1.5"
                  >
                    <Download size={13} />
                    <span>Template ({fmt.toUpperCase()})</span>
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handlePreviewDataset} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              <div>
                <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.datasetCategory')}</label>
                <select
                  value={datasetCategory}
                  onChange={(e) => setDatasetCategory(e.target.value)}
                  className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                >
                  {(datasetMeta.categories || []).map((c) => (
                    <option key={c.key} value={c.key}>{c.label}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.sourceClassification')}</label>
                <select
                  value={datasetSourceClass}
                  onChange={(e) => setDatasetSourceClass(e.target.value)}
                  className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                >
                  {(datasetMeta.source_classifications || []).map((s) => (
                    <option key={s.key} value={s.key}>{s.label}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.datasetName')}</label>
                <input
                  type="text"
                  placeholder="e.g., Q4 Sakala Bengaluru Sample"
                  value={datasetName}
                  onChange={(e) => setDatasetName(e.target.value)}
                  className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                />
              </div>

              <div>
                <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.sourceProvenance')}</label>
                <input
                  type="text"
                  placeholder="Portal URL, Gazette Ref, or Synthetic Label"
                  value={datasetSourceRef}
                  onChange={(e) => setDatasetSourceRef(e.target.value)}
                  className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                />
              </div>

              <div>
                <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.authNote')}</label>
                <input
                  type="text"
                  placeholder="Required for internal government data"
                  value={datasetAuthNote}
                  onChange={(e) => setDatasetAuthNote(e.target.value)}
                  className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.versionLabel')}</label>
                  <input
                    type="text"
                    value={datasetVersion}
                    onChange={(e) => setDatasetVersion(e.target.value)}
                    className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs"
                  />
                </div>
                <div>
                  <label className="text-[10px] font-bold uppercase text-slate-400">{ti('admin.fileInputLabel')}</label>
                  <input
                    type="file"
                    accept=".csv,.xlsx,.json"
                    onChange={(e) => setDatasetFile(e.target.files?.[0] || null)}
                    className="w-full mt-1 text-[11px]"
                  />
                </div>
              </div>

              <div className="md:col-span-2 lg:col-span-3 flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="submit"
                  disabled={datasetBusy}
                  className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs flex items-center gap-1.5"
                >
                  <Upload size={14} />
                  <span>{datasetBusy ? 'Validating...' : 'Upload, Validate & Preview Dataset'}</span>
                </button>
                <span className="text-[11px] text-slate-500">
                  Records are staged for verification first and never committed until explicit Administrator confirmation.
                </span>
              </div>
            </form>

            {/* Staged Preview & Rejected Records Panel */}
            {stagedPreview && (
              <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="font-black text-slate-900 dark:text-white">{stagedPreview.import_uuid}</span>
                    <span className="mx-2 text-slate-400">•</span>
                    <span className="font-semibold">{stagedPreview.dataset_name} ({stagedPreview.dataset_version})</span>
                    <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-600">
                      {stagedPreview.source_classification}
                    </span>
                    <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-500/15 text-blue-600">
                      {stagedPreview.import_status}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => handleDownloadValidationReport(stagedPreview.import_id, stagedPreview.import_uuid)}
                      className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 font-bold flex items-center gap-1"
                    >
                      <Download size={13} />
                      <span>Validation Report CSV</span>
                    </button>
                    {stagedPreview.import_status === 'PREVIEW_READY' && stagedPreview.accepted_count > 0 && (
                      <button
                        type="button"
                        disabled={datasetBusy}
                        onClick={() => handleConfirmDatasetImport(stagedPreview.import_id)}
                        className="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold flex items-center gap-1.5"
                      >
                        <CheckCircle2 size={14} />
                        <span>Confirm & Import {stagedPreview.accepted_count} Records</span>
                      </button>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap gap-4 text-[11px] font-semibold">
                  <span>Total: {stagedPreview.total_rows}</span>
                  <span className="text-emerald-600">Accepted: {stagedPreview.accepted_count}</span>
                  <span className="text-rose-600">Rejected: {stagedPreview.rejected_count}</span>
                  <span>Duplicates: {stagedPreview.duplicate_count}</span>
                  <span>PII Redacted: {stagedPreview.pii_redacted_count}</span>
                </div>

                {(stagedPreview.schema_warnings || []).length > 0 && (
                  <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300 space-y-1">
                    {stagedPreview.schema_warnings.map((w, i) => (
                      <div key={i} className="flex items-center gap-1.5"><AlertTriangle size={13} /><span>{w}</span></div>
                    ))}
                  </div>
                )}

                {(stagedPreview.preview_rows || []).length > 0 && (
                  <div className="overflow-x-auto">
                    <div className="text-[11px] font-bold uppercase text-slate-400 mb-1">Accepted Sample Preview</div>
                    <pre className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[11px] max-h-44 overflow-auto">
                      {JSON.stringify(stagedPreview.preview_rows.slice(0, 5), null, 2)}
                    </pre>
                  </div>
                )}

                {(stagedPreview.rejected_rows || []).length > 0 && (
                  <div className="overflow-x-auto">
                    <div className="text-[11px] font-bold uppercase text-rose-500 mb-1">Rejected Records ({stagedPreview.rejected_count})</div>
                    <div className="space-y-1.5 max-h-48 overflow-y-auto">
                      {stagedPreview.rejected_rows.map((r, idx) => (
                        <div key={idx} className="p-2 rounded-xl bg-rose-500/10 border border-rose-500/20 text-[11px]">
                          <strong>Row #{r.row_number}:</strong> {(r.reasons || []).join('; ')}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>

          {/* Import History, Provenance & Versions */}
          <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Database size={17} className="text-amber-500" />
              <span>Import History, Provenance & Dataset Versions ({datasetImports.length})</span>
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2 pr-3">Batch ID</th>
                    <th className="py-2 pr-3">Dataset</th>
                    <th className="py-2 pr-3">Category</th>
                    <th className="py-2 pr-3">Source Class</th>
                    <th className="py-2 pr-3">Accepted / Rejected</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-900">
                  {datasetImports.map((imp) => (
                    <tr key={imp.import_id}>
                      <td className="py-2.5 pr-3 font-mono font-bold">{imp.import_uuid}</td>
                      <td className="py-2.5 pr-3">
                        <div className="font-bold">{imp.dataset_name} ({imp.dataset_version})</div>
                        <div className="text-[10px] text-slate-400">{imp.source_reference || imp.file_name}</div>
                      </td>
                      <td className="py-2.5 pr-3">{imp.dataset_category}</td>
                      <td className="py-2.5 pr-3">{imp.source_classification}</td>
                      <td className="py-2.5 pr-3">
                        <span className="text-emerald-600 font-bold">{imp.accepted_count}</span> / <span className="text-rose-500 font-bold">{imp.rejected_count}</span>
                      </td>
                      <td className="py-2.5 pr-3 font-bold">{imp.import_status}</td>
                      <td className="py-2.5 text-right space-x-2">
                        <button
                          type="button"
                          onClick={() => handleViewImportDetail(imp.import_id)}
                          className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-900 font-bold"
                        >
                          Preview
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDownloadValidationReport(imp.import_id, imp.import_uuid)}
                          className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-900 font-bold"
                        >
                          Report
                        </button>
                      </td>
                    </tr>
                  ))}
                  {datasetImports.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-4 text-center text-slate-400">
                        No dataset imports staged yet. Upload a CSV, XLSX, or JSON dataset above.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* Existing Governance Data Sources Registry */}
          <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Database size={17} className="text-amber-500" />
              <span>{ti('admin.dataSourcesTitle')} ({dataSources.length})</span>
            </h3>
            <div className="space-y-3">
              {dataSources.map((src) => (
                <div key={src.source_id} className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs flex flex-wrap justify-between items-center gap-3">
                  <div>
                    <div className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                      <span>{src.name}</span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        src.verification_status === 'VERIFIED' ? 'bg-emerald-500/15 text-emerald-600' : 'bg-amber-500/15 text-amber-600'
                      }`}>{src.verification_status}</span>
                    </div>
                    <p className="text-slate-500 mt-0.5">{src.department} • {src.url_or_path} • Records: {src.record_count}</p>
                    <p className="text-slate-400 mt-0.5">{src.description}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleToggleDataSource(src)}
                    className={`px-3 py-1.5 rounded-xl font-bold text-xs ${
                      src.is_active ? 'bg-emerald-600 text-white' : 'bg-slate-300 dark:bg-slate-700 text-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {src.is_active ? 'Active' : 'Inactive'}
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {section === 'knowledge-base' && (
        <div className="space-y-6">
          {/* Embedding & Indexing Summary Cards */}
          {kbEmbStats && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                <div className="text-[10px] font-bold uppercase text-slate-400">Knowledge Documents</div>
                <div className="text-xl font-black mt-1">{kbDocs.length}</div>
              </div>
              <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                <div className="text-[10px] font-bold uppercase text-slate-400">Searchable Chunks</div>
                <div className="text-xl font-black mt-1">{kbEmbStats.total_chunks}</div>
              </div>
              <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                <div className="text-[10px] font-bold uppercase text-slate-400">Active Target Model</div>
                <div className="text-xs font-mono font-bold mt-2 text-amber-500">{kbEmbStats.target_model}</div>
              </div>
              <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 flex flex-col justify-between">
                <div className="text-[10px] font-bold uppercase text-slate-400">Outdated / Missing</div>
                <div className="flex items-center justify-between mt-1">
                  <span className="text-sm font-black">{kbEmbStats.outdated_embeddings + kbEmbStats.missing_embeddings}</span>
                  <button type="button" disabled={kbBusy} onClick={() => handleRebuildKbEmbeddings(false)} className="px-2.5 py-1 rounded-lg bg-amber-500 text-slate-950 text-[10px] font-bold">
                    Sync Index
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Upload Government Document & Import Official Webpage */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <form onSubmit={handleUploadKbDocument} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <Upload size={16} className="text-amber-500" />
                <span>Ingest Government Document (PDF/DOCX/TXT/HTML/JSON)</span>
              </h3>
              <input type="text" required placeholder="Document Title" value={kbUpload.title} onChange={(e) => setKbUpload({ ...kbUpload, title: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              <div className="grid grid-cols-2 gap-2">
                <input type="text" required placeholder="Issuing Authority" value={kbUpload.issuing_authority} onChange={(e) => setKbUpload({ ...kbUpload, issuing_authority: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
                <select value={kbUpload.document_category} onChange={(e) => setKbUpload({ ...kbUpload, document_category: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900">
                  <option value="circular">Circular / Notification</option>
                  <option value="sakala_rule">Sakala Service Rule</option>
                  <option value="legislation">Legislation / Act</option>
                  <option value="sop">Department SOP</option>
                  <option value="rti_guide">RTI Guidance</option>
                  <option value="lokayukta_guide">Lokayukta Procedure</option>
                  <option value="holiday_calendar">Holiday Calendar</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input type="text" placeholder="Department" value={kbUpload.department} onChange={(e) => setKbUpload({ ...kbUpload, department: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
                <input type="text" placeholder="Applicable Service" value={kbUpload.service_name} onChange={(e) => setKbUpload({ ...kbUpload, service_name: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input type="url" placeholder="Official Source URL" value={kbUpload.official_source_url} onChange={(e) => setKbUpload({ ...kbUpload, official_source_url: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr" />
                <input type="date" title="Effective Date" value={kbUpload.effective_date} onChange={(e) => setKbUpload({ ...kbUpload, effective_date: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              </div>
              <input type="file" accept=".pdf,.docx,.txt,.html,.htm,.json" onChange={(e) => setKbUploadFile(e.target.files?.[0] || null)} className="w-full text-xs" />
              <button type="submit" disabled={kbBusy} className="w-full py-2.5 bg-amber-500 text-slate-950 font-bold text-xs rounded-xl">
                Upload & Stage for Verification
              </button>
            </form>

            <div className="space-y-4">
              <form onSubmit={handleImportKbWebpage} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
                <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                  <Globe size={16} className="text-amber-500" />
                  <span>Import Verified Official Webpage</span>
                </h3>
                <input type="url" required placeholder="https://sakala.kar.nic.in/..." value={kbWebImport.url} onChange={(e) => setKbWebImport({ ...kbWebImport, url: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr" />
                <div className="grid grid-cols-2 gap-2">
                  <input type="text" placeholder="Optional Title Override" value={kbWebImport.title} onChange={(e) => setKbWebImport({ ...kbWebImport, title: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
                  <input type="text" placeholder="Department" value={kbWebImport.department} onChange={(e) => setKbWebImport({ ...kbWebImport, department: e.target.value })} className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
                </div>
                <button type="submit" disabled={kbBusy} className="w-full py-2 bg-slate-900 dark:bg-slate-800 text-white font-bold text-xs rounded-xl">
                  Fetch Safely & Stage Document
                </button>
              </form>

              {/* Live Hybrid Retrieval Test Bench */}
              <form onSubmit={handleTestKbSearch} className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
                <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                  <BookOpen size={16} className="text-amber-500" />
                  <span>Test Hybrid Retrieval & Citations</span>
                </h3>
                <div className="flex gap-2">
                  <input type="text" placeholder="Ask a test query (Kannada or English)..." value={kbSearchQuery} onChange={(e) => setKbSearchQuery(e.target.value)} className="flex-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
                  <select value={kbSearchMode} onChange={(e) => setKbSearchMode(e.target.value)} className="px-2.5 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900">
                    <option value="hybrid">Hybrid (RRF)</option>
                    <option value="keyword">BM25 Only</option>
                    <option value="semantic">Semantic Only</option>
                  </select>
                  <button type="submit" disabled={kbBusy} className="px-4 py-2 bg-amber-500 text-slate-950 font-bold text-xs rounded-xl">Test</button>
                </div>
                {kbSearchResult && (
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs space-y-2 max-h-48 overflow-y-auto">
                    <div className="font-bold">Status: {kbSearchResult.evidence_status} ({(kbSearchResult.results || []).length} hit(s))</div>
                    {(kbSearchResult.results || []).map((r, i) => (
                      <div key={i} className="p-2 rounded-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                        <div className="font-bold">[{r.cite_label}] {r.document_title} ({r.section_or_clause})</div>
                        <div className="text-[10px] text-slate-400">BM25: {r.bm25_score} • Sem: {r.semantic_score} • RRF: {r.hybrid_score}</div>
                        <p className="text-slate-600 dark:text-slate-300 mt-1">{r.excerpt}</p>
                      </div>
                    ))}
                  </div>
                )}
              </form>
            </div>
          </div>

          {/* Knowledge Document Registry & Lifecycle Governance */}
          <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
            <h3 className="font-extrabold text-sm uppercase tracking-wider">Verified & Staged Knowledge Documents ({kbDocs.length})</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2 pr-3">Code</th>
                    <th className="py-2 pr-3">Title & Department</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Chunks / OCR</th>
                    <th className="py-2 pr-3">Effective</th>
                    <th className="py-2 text-right">Governance Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-900">
                  {kbDocs.map((doc) => (
                    <tr key={doc.doc_id}>
                      <td className="py-2 pr-3 font-mono font-bold">{doc.doc_code}</td>
                      <td className="py-2 pr-3">
                        <div className="font-bold">{doc.title}</div>
                        <div className="text-[10px] text-slate-400">{doc.issuing_authority} • {doc.department || 'General'}</div>
                      </td>
                      <td className="py-2 pr-3 font-bold">{doc.verification_status}</td>
                      <td className="py-2 pr-3">{doc.chunk_count} ({doc.ocr_quality_status})</td>
                      <td className="py-2 pr-3">{doc.effective_date || 'N/A'}</td>
                      <td className="py-2 text-right space-x-1">
                        <button type="button" onClick={() => handlePreviewKbDoc(doc.doc_id)} className="px-2 py-1 rounded bg-slate-100 dark:bg-slate-900 font-bold">Preview</button>
                        {doc.verification_status !== 'VERIFIED' && (
                          <button type="button" onClick={() => handleUpdateKbStatus(doc.doc_id, 'VERIFIED')} className="px-2 py-1 rounded bg-emerald-600 text-white font-bold">Verify</button>
                        )}
                        {doc.verification_status === 'VERIFIED' && (
                          <button type="button" onClick={() => handleUpdateKbStatus(doc.doc_id, 'SUPERSEDED')} className="px-2 py-1 rounded bg-amber-600 text-white font-bold">Supersede</button>
                        )}
                        {doc.verification_status !== 'ARCHIVED' && (
                          <button type="button" onClick={() => handleUpdateKbStatus(doc.doc_id, 'ARCHIVED')} className="px-2 py-1 rounded bg-slate-600 text-white font-bold">Archive</button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {kbDocDetail && (
              <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
                <div className="flex justify-between items-center">
                  <strong>Extracted Chunks Preview — {kbDocDetail.document.doc_code}</strong>
                  <button type="button" onClick={() => setKbDocDetail(null)} className="text-slate-400 font-bold">Close</button>
                </div>
                <div className="space-y-2 max-h-56 overflow-y-auto">
                  {kbDocDetail.chunks.map((c) => (
                    <div key={c.chunk_index} className="p-2.5 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                      <div className="text-[10px] font-bold text-amber-500">Chunk #{c.chunk_index + 1} • {c.section_identifier} • Page {c.page_reference} • {c.token_count} tokens</div>
                      <p className="mt-1 whitespace-pre-wrap">{c.chunk_text.slice(0, 450)}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {kbCoverage.length > 0 && (
              <div className="pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
                <span className="text-[10px] font-bold uppercase text-slate-400 block mb-1.5">Knowledge Coverage by Department</span>
                <div className="flex flex-wrap gap-2">
                  {kbCoverage.map((cov, idx) => (
                    <span key={idx} className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                      {cov.department}: <strong>{cov.document_count}</strong> ({cov.verification_status}, {cov.chunk_count} chunks)
                    </span>
                  ))}
                </div>
              </div>
            )}
          </section>

          {/* Structured Sakala Rules Catalog Manager */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <form onSubmit={handleAddRule} className="lg:col-span-4 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <Plus size={16} className="text-amber-500" />
                <span>{ti('admin.kbTitle')}</span>
              </h3>
              <input type="text" required placeholder="Code (e.g. REV-DOMICILE)" value={newRule.service_code} onChange={(e) => setNewRule({ ...newRule, service_code: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              <input type="text" required placeholder="Service Name" value={newRule.service_name} onChange={(e) => setNewRule({ ...newRule, service_name: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              <input type="text" required placeholder="Department" value={newRule.department} onChange={(e) => setNewRule({ ...newRule, department: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              <input type="number" required min="1" placeholder="Sakala SLA Days" value={newRule.sla_days} onChange={(e) => setNewRule({ ...newRule, sla_days: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              <input type="url" required placeholder="Official Portal URL" value={newRule.official_portal_url} onChange={(e) => setNewRule({ ...newRule, official_portal_url: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr" />
              <textarea required placeholder="Official Procedure" value={newRule.procedure} onChange={(e) => setNewRule({ ...newRule, procedure: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
              <button type="submit" className="w-full py-2.5 bg-amber-500 text-slate-950 font-bold text-xs rounded-xl">{ti('common.save')}</button>
            </form>

            <section className="lg:col-span-8 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <BookOpen size={16} className="text-amber-500" />
                <span>Knowledge Base Rules ({kbRules.length})</span>
              </h3>
              <div className="space-y-2 max-h-[460px] overflow-y-auto">
                {kbRules.map((r) => (
                  <div key={r.service_code} className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs">
                    <div className="flex justify-between font-bold">
                      <span>{r.service_code} — {r.service_name}</span>
                      <span className="text-amber-500">SLA: {r.sla_days}d</span>
                    </div>
                    <p className="text-slate-500 mt-1">{r.department} • {r.procedure}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>

          {/* Government Holiday Calendar Governance */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            <form onSubmit={handleImportHolidays} className="lg:col-span-5 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3 shadow-sm">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <Upload size={16} className="text-amber-500" />
                <span>Import Official Holiday Calendar</span>
              </h3>
              <p className="text-[11px] text-slate-500">
                Imported holidays start as <span className="font-semibold">PENDING_VERIFICATION</span> and are excluded from statutory Sakala deadline checks until verified against an official gazette notification.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <input
                  type="text"
                  value={holidayRegion}
                  onChange={(e) => setHolidayRegion(e.target.value)}
                  className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900"
                  placeholder="State / Region (e.g. Karnataka)"
                />
                <input
                  type="text"
                  value={holidayNotifRef}
                  onChange={(e) => setHolidayNotifRef(e.target.value)}
                  placeholder="Official Gazette Ref (e.g. DPAR 12 HHL 2025)"
                  className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900"
                />
              </div>
              <textarea
                rows={4}
                value={holidayBulkText}
                onChange={(e) => setHolidayBulkText(e.target.value)}
                placeholder="YYYY-MM-DD | Holiday Name | Type | Region"
                className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900"
              />
              <button
                type="submit"
                disabled={kbBusy}
                className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs rounded-xl"
              >
                Import Holidays (Pending Verification)
              </button>
            </form>

            <section className="lg:col-span-7 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3 shadow-sm">
              <div className="flex items-center justify-between">
                <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                  <CheckCircle2 size={16} className="text-emerald-500" />
                  <span>Holiday Calendar Verification Registry ({holidays.length})</span>
                </h3>
              </div>
              {holidays.length === 0 ? (
                <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
                  <AlertTriangle size={15} />
                  <span>No verified holiday calendars registered yet. Sakala deadline checks display an explicit calendar uncertainty warning until verified records exist.</span>
                </div>
              ) : (
                <div className="space-y-2 max-h-[360px] overflow-y-auto">
                  {holidays.map((h) => (
                    <div key={h.holiday_id} className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                          <span className="font-mono">{h.holiday_date}</span>
                          <span>{h.holiday_name}</span>
                          <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                            h.verification_status === 'VERIFIED'
                              ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                              : h.verification_status === 'REJECTED'
                                ? 'bg-rose-500/10 text-rose-500'
                                : 'bg-amber-500/10 text-amber-600 dark:text-amber-400'
                          }`}>
                            {h.verification_status}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-500">
                          {h.holiday_classification} • Region: {h.state_or_region}{h.official_notification_ref ? ` • Ref: ${h.official_notification_ref}` : ''}
                        </p>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {h.verification_status !== 'VERIFIED' && (
                          <button
                            type="button"
                            disabled={kbBusy}
                            onClick={() => handleHolidayStatus(h.holiday_id, 'VERIFIED')}
                            className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-[11px] font-semibold"
                          >
                            Verify
                          </button>
                        )}
                        {h.verification_status !== 'REJECTED' && (
                          <button
                            type="button"
                            disabled={kbBusy}
                            onClick={() => handleHolidayStatus(h.holiday_id, 'REJECTED')}
                            className="px-2.5 py-1 rounded-lg border border-rose-300 text-rose-600 text-[11px] font-semibold"
                          >
                            Reject
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      )}

      {section === 'websites' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <form onSubmit={handleAddWebsite} className="lg:col-span-4 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-3 shadow-sm">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Plus size={16} className="text-amber-500" />
              <span>{ti('admin.websitesTitle')}</span>
            </h3>
            <input type="text" required placeholder="Slug (e.g., ahara-karnataka)" value={newSite.slug} onChange={(e) => setNewSite({ ...newSite, slug: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="text" required placeholder="Website Name" value={newSite.website_name} onChange={(e) => setNewSite({ ...newSite, website_name: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <input type="url" required placeholder="https://example.gov.in/" value={newSite.verified_url} onChange={(e) => setNewSite({ ...newSite, verified_url: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 rtl-keep-ltr" />
            <input type="text" required placeholder="Department" value={newSite.department} onChange={(e) => setNewSite({ ...newSite, department: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <textarea required placeholder="Description" value={newSite.description} onChange={(e) => setNewSite({ ...newSite, description: e.target.value })} className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900" />
            <button type="submit" className="w-full py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs rounded-xl">{ti('common.save')}</button>
          </form>

          <section className="lg:col-span-8 bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4 shadow-sm">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Globe size={16} className="text-amber-500" />
              <span>{ti('admin.websitesTitle')} ({websites.length})</span>
            </h3>
            <div className="space-y-2.5 max-h-[480px] overflow-y-auto">
              {websites.map((site) => (
                <div key={site.id} className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                      <span>{site.website_name}</span>
                      <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-500">{site.verification_status}</span>
                    </div>
                    <p className="text-slate-500 dark:text-slate-400">{site.department}</p>
                    {isSafeExternalUrl(site.verified_url) && (
                      <a href={site.verified_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400 hover:underline font-mono rtl-keep-ltr">
                        <span>{site.verified_url}</span>
                        <ExternalLink size={11} />
                      </a>
                    )}
                  </div>
                  {site.id < 1000 && (
                    <button type="button" onClick={() => handleDeleteWebsite(site.id)} className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-800 text-rose-500 hover:bg-rose-500 hover:text-white" title={ti('common.delete')}>
                      <Trash2 size={13} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {(section === 'ai-config' || section === 'ai-settings') && (
        <div className="space-y-6">
          <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
                <Cpu size={17} className="text-amber-500" />
                <span>{ti('admin.aiConfigTitle')}</span>
              </h3>
              <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                {aiConfig?.gemini_api_configured ? 'Gemini API Connected' : 'API Key Not Set (Safe Offline Mode)'}
              </span>
            </div>
            {aiConfig ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-400 uppercase font-bold">Primary Model ({aiConfig.sdk || 'google-genai'})</span>
                  <p className="text-sm font-mono font-bold mt-1 rtl-keep-ltr">{aiConfig.active_model || 'N/A'}</p>
                </div>
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-400 uppercase font-bold">Fallback Models</span>
                  <p className="text-sm font-mono font-bold mt-1 rtl-keep-ltr">{(aiConfig.fallback_models || []).join(', ') || 'None'}</p>
                </div>
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-400 uppercase font-bold">Live Search Grounding</span>
                  <p className="text-sm font-bold mt-1">{aiConfig.web_search_enabled ? 'Enabled' : 'Disabled'}</p>
                </div>
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-400 uppercase font-bold">Timeout / Retries</span>
                  <p className="text-sm font-bold mt-1">{aiConfig.timeout_seconds}s / {aiConfig.max_retries} retries</p>
                </div>
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-400 uppercase font-bold">Rate Limit</span>
                  <p className="text-sm font-bold mt-1">{aiConfig.rate_limit_rpm} req/min</p>
                </div>
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-400 uppercase font-bold">Language Policy</span>
                  <p className="text-xs font-medium mt-1 flex items-center gap-1">
                    <Lock size={12} className="text-emerald-500" /> Strict error transparency
                  </p>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">{ti('common.loading')}</p>
            )}
          </section>

          <AdminMLPanel onNotify={notify} />
        </div>
      )}

      {section === 'audit-logs' && (
        <section className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
              <Terminal size={17} className="text-amber-500" />
              <span>{ti('admin.auditLogsTitle')}</span>
            </h3>
            <button onClick={loadSectionData} className="p-2 rounded-xl text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-900">
              <RefreshCw size={14} />
            </button>
          </div>
          <div className="space-y-2 max-h-[500px] overflow-y-auto">
            {logs.map((log) => (
              <div key={log.log_id} className="p-3 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl text-xs flex justify-between items-center">
                <div>
                  <span className="font-bold text-amber-600 dark:text-amber-400 uppercase rtl-keep-ltr">{log.action}</span>
                  <p className="text-slate-500">User: <strong>{log.user_name}</strong></p>
                </div>
                <span className="text-[10px] text-slate-400">{formatLocaleDate(log.timestamp, lang)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {section === 'settings' && (
        <form onSubmit={handleSaveSettings} className="max-w-lg bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 space-y-4">
          <h3 className="font-extrabold text-sm uppercase tracking-wider flex items-center gap-2">
            <Settings size={17} className="text-amber-500" />
            <span>{ti('admin.settingsTitle')}</span>
          </h3>
          <div className="space-y-1">
            <label className="text-[10px] font-bold uppercase text-slate-400">{ti('auth.fullName')}</label>
            <input type="text" value={adminName} onChange={(e) => setAdminName(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm" />
          </div>
          <div className="space-y-1">
            <label className="text-[10px] font-bold uppercase text-slate-400">{ti('auth.preferredLanguage')}</label>
            <select value={adminLang} onChange={(e) => setAdminLang(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-sm">
              {UI_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>{l.nativeName} ({l.name})</option>
              ))}
            </select>
          </div>
          <button type="submit" className="px-4 py-2 bg-amber-500 text-slate-950 font-bold text-xs rounded-xl inline-flex items-center gap-1.5">
            <Save size={14} />
            <span>{ti('common.save')}</span>
          </button>
        </form>
      )}
    </div>
  );
};

export default AdminDashboard;
