'use client';

import React from 'react';
import { useOfflineMode } from '@/hooks/useOfflineMode';

/**
 * Permanent visual indicator displayed when the application is in offline/degraded mode.
 * Fixed-position banner visible at all times when offline.
 */
export function OfflineIndicator() {
  const { isOfflineMode, pendingOperationsCount, isSyncing } = useOfflineMode();

  if (!isOfflineMode && !isSyncing) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        zIndex: 9999,
        backgroundColor: isSyncing ? '#f59e0b' : '#ef4444',
        color: '#ffffff',
        padding: '8px 16px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: '8px',
        fontSize: '14px',
        fontWeight: 500,
        minHeight: '44px',
      }}
    >
      <span aria-hidden="true" style={{ fontSize: '16px' }}>
        {isSyncing ? '🔄' : '📡'}
      </span>
      {isSyncing ? (
        <span>Synchronisation en cours…</span>
      ) : (
        <span>
          Mode hors ligne — Les données sont sauvegardées localement
          {pendingOperationsCount > 0 && (
            <> ({pendingOperationsCount} opération{pendingOperationsCount > 1 ? 's' : ''} en attente)</>
          )}
        </span>
      )}
    </div>
  );
}
