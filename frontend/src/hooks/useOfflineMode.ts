/**
 * Hook combining network status + cache + sync for offline mode management.
 * Provides the OfflineContext for the entire application.
 */

'use client';

import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { useNetworkStatus } from './useNetworkStatus';
import { useAuth } from '@/lib/auth-context';
import type { OfflineState, SyncConflict } from '@/lib/offline/types';
import { synchronize, getPendingCount, purgeExpiredCache } from '@/lib/offline';

export interface OfflineContextValue extends OfflineState {
  /** Manually trigger sync */
  triggerSync: () => Promise<void>;
  /** Dismiss resolved conflicts */
  clearConflicts: () => void;
}

const OfflineContext = createContext<OfflineContextValue | null>(null);

const PURGE_INTERVAL_MS = 60 * 60 * 1000; // Purge expired cache every hour

export function OfflineProvider({ children }: { children: React.ReactNode }) {
  const { isOnline } = useNetworkStatus();
  const { getAccessToken } = useAuth();
  const [isSyncing, setIsSyncing] = useState(false);
  const [lastSyncAt, setLastSyncAt] = useState<number | null>(null);
  const [conflicts, setConflicts] = useState<SyncConflict[]>([]);
  const [pendingOperationsCount, setPendingOperationsCount] = useState(0);
  const wasOfflineRef = useRef(false);

  // Track pending operations count
  const refreshPendingCount = useCallback(async () => {
    try {
      const count = await getPendingCount();
      setPendingOperationsCount(count);
    } catch {
      // IndexedDB may not be available in SSR
    }
  }, []);

  // Periodic cache purge
  useEffect(() => {
    const interval = setInterval(() => {
      purgeExpiredCache().catch(() => {});
    }, PURGE_INTERVAL_MS);
    return () => clearInterval(interval);
  }, []);

  const triggerSync = useCallback(async () => {
    if (isSyncing || !isOnline) return;
    setIsSyncing(true);
    try {
      const result = await synchronize({
        getAccessToken,
        onConflicts: (c) => setConflicts((prev) => [...prev, ...c]),
      });
      if (result.success) {
        setLastSyncAt(Date.now());
      }
    } finally {
      setIsSyncing(false);
      await refreshPendingCount();
    }
  }, [isSyncing, isOnline, getAccessToken, refreshPendingCount]);

  // Auto-sync when coming back online
  useEffect(() => {
    if (!isOnline) {
      wasOfflineRef.current = true;
    } else if (wasOfflineRef.current) {
      wasOfflineRef.current = false;
      triggerSync();
    }
  }, [isOnline, triggerSync]);

  // Refresh pending count on mount and when online status changes
  useEffect(() => {
    refreshPendingCount();
  }, [isOnline, refreshPendingCount]);

  const clearConflicts = useCallback(() => {
    setConflicts([]);
  }, []);

  const isOfflineMode = !isOnline;

  const value: OfflineContextValue = {
    isOnline,
    isOfflineMode,
    pendingOperationsCount,
    isSyncing,
    lastSyncAt,
    conflicts,
    triggerSync,
    clearConflicts,
  };

  return React.createElement(OfflineContext.Provider, { value }, children);
}

export function useOfflineMode(): OfflineContextValue {
  const ctx = useContext(OfflineContext);
  if (!ctx) {
    throw new Error('useOfflineMode doit être utilisé dans un OfflineProvider');
  }
  return ctx;
}
