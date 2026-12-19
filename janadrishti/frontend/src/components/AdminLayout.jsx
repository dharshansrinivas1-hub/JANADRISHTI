import React from 'react';
import {
  Shield,
  Users,
  KeyRound,
  Building2,
  Layers,
  BookOpen,
  Globe2,
  Languages,
  Cpu,
  Database,
  Terminal,
  Settings,
  User,
} from 'lucide-react';
import PortalSidebarLayout from './PortalSidebarLayout';

const ADMIN_NAV_ITEMS = [
  { path: '/admin/dashboard', key: 'nav.systemDashboard', icon: Shield },
  { path: '/admin/users', key: 'nav.userManagement', icon: Users },
  { path: '/admin/roles', key: 'nav.roleManagement', icon: KeyRound },
  { path: '/admin/departments', key: 'nav.departmentManagement', icon: Building2 },
  { path: '/admin/services', key: 'nav.serviceManagement', icon: Layers },
  { path: '/admin/knowledge-base', key: 'nav.knowledgeBase', icon: BookOpen },
  { path: '/admin/websites', key: 'nav.websiteManagement', icon: Globe2 },
  { path: '/admin/translations', key: 'nav.translationManagement', icon: Languages },
  { path: '/admin/ai-settings', key: 'nav.aiSettings', aliases: ['/admin/ai-config'], icon: Cpu },
  { path: '/admin/data-sources', key: 'nav.dataSources', icon: Database },
  { path: '/admin/audit-logs', key: 'nav.auditLogs', icon: Terminal },
  { path: '/admin/settings', key: 'nav.systemSettings', icon: Settings },
  { path: '/admin/profile', key: 'nav.profile', icon: User },
];

const AdminLayout = ({ children }) => (
  <PortalSidebarLayout
    homePath="/admin/dashboard"
    portalBadgeKey="nav.adminPortal"
    portalTheme="rose"
    navItems={ADMIN_NAV_ITEMS}
    userInitialFallback="A"
  >
    {children}
  </PortalSidebarLayout>
);

export default AdminLayout;
