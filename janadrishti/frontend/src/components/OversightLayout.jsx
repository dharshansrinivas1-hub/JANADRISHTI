import React from 'react';
import {
  LayoutDashboard,
  Stethoscope,
  Gauge,
  Building2,
  MapPin,
  Layers,
  TrendingUp,
  FileSearch,
  Cpu,
  Lock,
  Activity,
  Bot,
  FileSpreadsheet,
  User,
  ShieldAlert,
} from 'lucide-react';
import PortalSidebarLayout from './PortalSidebarLayout';

const OVERSIGHT_NAV_ITEMS = [
  { path: '/oversight/dashboard', key: 'nav.oversightDashboard', icon: LayoutDashboard },
  { path: '/oversight/transparency-diagnostic', key: 'nav.transparencyDiagnostic', icon: Stethoscope },
  { path: '/oversight/transparency-index', key: 'nav.transparencyIndex', icon: Gauge },
  { path: '/oversight/department-analytics', key: 'nav.departmentAnalytics', icon: Building2 },
  { path: '/oversight/office-analytics', key: 'nav.officeAnalytics', icon: MapPin },
  { path: '/oversight/service-performance', key: 'nav.serviceAnalytics', icon: Layers },
  { path: '/oversight/complaint-patterns', key: 'nav.complaintPatterns', icon: TrendingUp },
  { path: '/oversight/anomaly-intelligence', key: 'nav.anomalyIntelligence', icon: ShieldAlert },
  { path: '/oversight/rti-patterns', key: 'nav.rtiPatterns', icon: FileSearch },
  { path: '/oversight/digitization-gaps', key: 'nav.digitizationGaps', icon: Cpu },
  { path: '/oversight/file-analytics', key: 'nav.fileAnalytics', icon: Lock },
  { path: '/oversight/bottlenecks', key: 'nav.bottlenecks', icon: Activity },
  { path: '/oversight/analytics-assistant', key: 'nav.governanceAssistant', icon: Bot },
  { path: '/oversight/reports', key: 'nav.reports', icon: FileSpreadsheet },
  { path: '/oversight/profile', key: 'nav.profile', icon: User },
];

const OversightLayout = ({ children }) => (
  <PortalSidebarLayout
    homePath="/oversight/dashboard"
    portalBadgeKey="nav.oversightPortal"
    portalTheme="indigo"
    navItems={OVERSIGHT_NAV_ITEMS}
    userInitialFallback="O"
    showModuleCBadge
  >
    {children}
  </PortalSidebarLayout>
);

export default OversightLayout;
