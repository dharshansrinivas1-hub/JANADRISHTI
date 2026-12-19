import React, { useState, useEffect, useCallback, useContext, useRef } from 'react';
import apiClient from '../api/client';
import { AuthContext } from './authStore';
import { ThemeContext } from '../components/themeStore';

export const AuthProvider = ({ children }) => {
  const { setLang } = useContext(ThemeContext);
  const [token, setToken] = useState(() => localStorage.getItem('token'));
  const [user, setUser] = useState(null);
  const userRef = useRef(null);
  userRef.current = user;
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem('token')));

  const clearSession = useCallback(() => {
    localStorage.removeItem('token');
    localStorage.removeItem('role');
    localStorage.removeItem('userName');
    setToken(null);
    setUser(null);
  }, []);

  const refreshProfile = useCallback(
    async (explicitToken = null, { silent = false } = {}) => {
      const activeToken = explicitToken || localStorage.getItem('token');
      if (!activeToken) {
        setUser(null);
        setLoading(false);
        return null;
      }

      if (!silent && !userRef.current) {
        setLoading(true);
      }
      try {
        const res = await apiClient.get('/api/auth/profile', {
          headers: { Authorization: `Bearer ${activeToken}` },
        });
        const profile = res.data;
        // Authoritative backend user state (never trust client-modified role in localStorage)
        setUser(profile);
        localStorage.setItem('role', profile.role);
        localStorage.setItem('userName', profile.name);
        if (profile.language_preference) {
          localStorage.setItem('lang', profile.language_preference);
          setLang(profile.language_preference);
        }
        return profile;
      } catch {
        clearSession();
        return null;
      } finally {
        setLoading(false);
      }
    },
    [clearSession, setLang]
  );

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const login = useCallback(
    async (accessToken) => {
      localStorage.setItem('token', accessToken);
      setToken(accessToken);
      return await refreshProfile(accessToken);
    },
    [refreshProfile]
  );

  const logout = useCallback(async () => {
    const activeToken = localStorage.getItem('token');
    clearSession();
    if (activeToken) {
      try {
        await apiClient.post(
          '/api/auth/logout',
          {},
          { headers: { Authorization: `Bearer ${activeToken}` } }
        );
      } catch {
        // Session state is already cleared locally
      }
    }
  }, [clearSession]);

  return (
    <AuthContext.Provider value={{ user, token, loading, login, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
};
