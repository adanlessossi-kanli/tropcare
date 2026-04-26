'use client';

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { login as apiLogin, logout as apiLogout, refreshToken as apiRefresh, type Utilisateur } from './api';

interface AuthState {
  accessToken: string | null;
  utilisateur: Utilisateur | null;
  isLoading: boolean;
}

interface AuthContextValue extends AuthState {
  login: (email: string, motDePasse: string) => Promise<Utilisateur>;
  logout: () => Promise<void>;
  getAccessToken: () => Promise<string | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const ACCESS_TOKEN_REFRESH_MARGIN_MS = 60_000; // refresh 1 min before expiry

function decodeTokenExp(token: string): number | null {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]));
    return typeof payload.exp === 'number' ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    accessToken: null,
    utilisateur: null,
    isLoading: true,
  });

  const refreshTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const accessTokenRef = useRef<string | null>(null);
  const isRefreshingRef = useRef<Promise<string | null> | null>(null);

  const clearRefreshTimer = useCallback(() => {
    if (refreshTimerRef.current) {
      clearTimeout(refreshTimerRef.current);
      refreshTimerRef.current = null;
    }
  }, []);

  const scheduleRefresh = useCallback(
    (token: string) => {
      clearRefreshTimer();
      const exp = decodeTokenExp(token);
      if (!exp) return;
      const delay = Math.max(exp - Date.now() - ACCESS_TOKEN_REFRESH_MARGIN_MS, 0);
      refreshTimerRef.current = setTimeout(async () => {
        try {
          const { accessToken: newToken } = await apiRefresh();
          accessTokenRef.current = newToken;
          setState((prev) => ({ ...prev, accessToken: newToken }));
          scheduleRefresh(newToken);
        } catch {
          // Both tokens expired — clear state, user will be redirected to login
          accessTokenRef.current = null;
          setState({ accessToken: null, utilisateur: null, isLoading: false });
        }
      }, delay);
    },
    [clearRefreshTimer],
  );

  // Try to restore session on mount via refresh token cookie
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { accessToken: newToken } = await apiRefresh();
        if (cancelled) return;
        // Decode user info from token payload
        const payload = JSON.parse(atob(newToken.split('.')[1]));
        const utilisateur: Utilisateur = {
          id: payload.sub,
          nom: payload.nom ?? '',
          prenom: payload.prenom ?? '',
          email: payload.email ?? '',
          role: payload.role ?? 'medecin',
          actif: true,
          changement_mdp_requis: payload.changement_mdp_requis ?? false,
        };
        accessTokenRef.current = newToken;
        setState({ accessToken: newToken, utilisateur, isLoading: false });
        scheduleRefresh(newToken);
      } catch {
        if (!cancelled) {
          setState({ accessToken: null, utilisateur: null, isLoading: false });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [scheduleRefresh]);

  const login = useCallback(
    async (email: string, motDePasse: string): Promise<Utilisateur> => {
      const { accessToken, utilisateur } = await apiLogin(email, motDePasse);
      accessTokenRef.current = accessToken;
      setState({ accessToken, utilisateur, isLoading: false });
      scheduleRefresh(accessToken);
      return utilisateur;
    },
    [scheduleRefresh],
  );

  const logout = useCallback(async () => {
    clearRefreshTimer();
    const token = accessTokenRef.current;
    accessTokenRef.current = null;
    setState({ accessToken: null, utilisateur: null, isLoading: false });
    if (token) {
      try {
        await apiLogout(token);
      } catch {
        // Ignore logout errors
      }
    }
  }, [clearRefreshTimer]);

  const getAccessToken = useCallback(async (): Promise<string | null> => {
    const current = accessTokenRef.current;
    if (current) {
      const exp = decodeTokenExp(current);
      if (exp && exp - Date.now() > 30_000) {
        return current;
      }
    }
    // Token expired or about to expire — refresh
    if (!isRefreshingRef.current) {
      isRefreshingRef.current = (async () => {
        try {
          const { accessToken: newToken } = await apiRefresh();
          accessTokenRef.current = newToken;
          setState((prev) => ({ ...prev, accessToken: newToken }));
          scheduleRefresh(newToken);
          return newToken;
        } catch {
          accessTokenRef.current = null;
          setState({ accessToken: null, utilisateur: null, isLoading: false });
          return null;
        } finally {
          isRefreshingRef.current = null;
        }
      })();
    }
    return isRefreshingRef.current;
  }, [scheduleRefresh]);

  return (
    <AuthContext.Provider value={{ ...state, login, logout, getAccessToken }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth doit être utilisé dans un AuthProvider');
  }
  return ctx;
}
