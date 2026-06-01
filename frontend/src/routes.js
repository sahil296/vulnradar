import React from 'react';
import Dashboard from 'views/dashboard/default/index.jsx';
import ScanLauncher from 'views/scan/index.jsx';
import Findings from 'views/findings/index.jsx';
import ReportViewer from 'views/reports/index.jsx';
import AgentLab from 'views/agent/index.jsx';
import FileIntelligence from 'views/files/index.jsx';
import Settings from 'views/settings/index.jsx';

const routes = [
  {
    name: 'Dashboard',
    layout: '/admin',
    path: '/default',
    component: <Dashboard />,
  },
  {
    name: 'Launch Scan',
    layout: '/admin',
    path: '/scan',
    component: <ScanLauncher />,
  },
  {
    name: 'Agent Lab',
    layout: '/admin',
    path: '/agent',
    component: <AgentLab />,
  },
  {
    name: 'File Intelligence',
    layout: '/admin',
    path: '/files',
    component: <FileIntelligence />,
  },
  {
    name: 'Findings',
    layout: '/admin',
    path: '/findings',
    component: <Findings />,
  },
  {
    name: 'Reports',
    layout: '/admin',
    path: '/reports/:scanId?',
    navPath: '/reports',
    component: <ReportViewer />,
  },
  {
    name: 'Settings',
    layout: '/admin',
    path: '/settings',
    component: <Settings />,
  },
];

export default routes;
