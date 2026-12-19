import React from 'react';
import {
  LayoutDashboard,
  MessageSquare,
  Compass,
  Clock,
  FileWarning,
  Scale,
  SearchCheck,
  FolderHeart,
  FileCheck2,
  History,
  User,
} from 'lucide-react';
import PortalSidebarLayout from './PortalSidebarLayout';

const CITIZEN_NAV_ITEMS = [
  { path: '/citizen/dashboard', key: 'nav.citizenDashboard', icon: LayoutDashboard },
  { path: '/citizen/assistant', key: 'nav.aiAssistant', icon: MessageSquare },
  { path: '/citizen/services', key: 'nav.govtServices', icon: Compass },
  { path: '/citizen/sakala', key: 'nav.sakalaChecker', aliases: ['/citizen/sakala-checker'], icon: Clock },
  { path: '/citizen/complaint-draft', key: 'nav.complaintGenerator', aliases: ['/citizen/complaint-generator'], icon: FileWarning },
  { path: '/citizen/rti-draft', key: 'nav.rtiGenerator', aliases: ['/citizen/rti-generator'], icon: Scale },
  { path: '/citizen/applications', key: 'nav.applicationTracker', aliases: ['/citizen/tracking'], icon: SearchCheck },
  { path: '/citizen/grievances', key: 'nav.myGrievances', icon: FolderHeart },
  { path: '/citizen/rti-history', key: 'nav.myRtiApplications', icon: FileCheck2 },
  { path: '/citizen/chat-history', key: 'nav.chatHistory', aliases: ['/citizen/history'], icon: History },
  { path: '/citizen/profile', key: 'nav.profile', icon: User },
];

const CitizenLayout = ({ children }) => (
  <PortalSidebarLayout
    homePath="/citizen/dashboard"
    portalBadgeKey="nav.citizenPortal"
    portalTheme="amber"
    navItems={CITIZEN_NAV_ITEMS}
    userInitialFallback="C"
  >
    {children}
  </PortalSidebarLayout>
);

export default CitizenLayout;
