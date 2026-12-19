import React, { useContext } from 'react';
import { Navigate, Link } from 'react-router-dom';
import { AuthContext } from '../context/authStore';
import { ThemeContext } from './themeStore';
import { ShieldAlert, ArrowLeft } from 'lucide-react';

const normalizeAllowed = (allowedRoles = []) => {
  const expanded = new Set(allowedRoles);
  if (expanded.has('OFFICER') || expanded.has('OVERSIGHT_OFFICER')) {
    expanded.add('OFFICER');
    expanded.add('OVERSIGHT_OFFICER');
  }
  return expanded;
};

const ProtectedRoute = ({ children, allowedRoles }) => {
  const { user, token, loading } = useContext(AuthContext);
  const { ti } = useContext(ThemeContext);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-900 text-slate-500 text-sm gap-2">
        <span className="w-5 h-5 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
        <span>{ti('common.loading')}</span>
      </div>
    );
  }

  if (!token || !user) {
    return <Navigate to="/login" replace />;
  }

  const allowedSet = normalizeAllowed(allowedRoles);
  if (allowedRoles && !allowedSet.has(user.role)) {
    const homeRoute =
      user.role === 'CITIZEN'
        ? '/citizen/dashboard'
        : user.role === 'OFFICER' || user.role === 'OVERSIGHT_OFFICER'
          ? '/oversight/dashboard'
          : '/admin/dashboard';
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-900 p-6">
        <div className="max-w-md w-full bg-white dark:bg-slate-950 border border-rose-500/30 rounded-3xl p-8 text-center space-y-4 shadow-xl">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-rose-500/10 text-rose-500 flex items-center justify-center">
            <ShieldAlert size={30} />
          </div>
          <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
            {ti('errors.unauthorizedTitle')}
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {ti('errors.unauthorizedBody')} (<strong className="rtl-keep-ltr">{user.role}</strong>)
          </p>
          <Link
            to={homeRoute}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-sm"
          >
            <ArrowLeft size={16} className="rtl:rotate-180" />
            <span>{ti('errors.returnToPortal')}</span>
          </Link>
        </div>
      </div>
    );
  }

  return children;
};

export default ProtectedRoute;
