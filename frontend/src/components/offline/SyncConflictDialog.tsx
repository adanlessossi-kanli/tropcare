'use client';

import React from 'react';
import { useOfflineMode } from '@/hooks/useOfflineMode';
import type { SyncConflict } from '@/lib/offline/types';

/**
 * Dialog for manual conflict resolution after sync.
 * Displays when conflicts are detected during synchronization.
 */
export function SyncConflictDialog() {
  const { conflicts, clearConflicts } = useOfflineMode();

  if (conflicts.length === 0) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Conflits de synchronisation"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 10000,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'rgba(0, 0, 0, 0.5)',
      }}
    >
      <div
        style={{
          backgroundColor: '#ffffff',
          borderRadius: '8px',
          padding: '24px',
          maxWidth: '600px',
          width: '90%',
          maxHeight: '80vh',
          overflow: 'auto',
        }}
      >
        <h2 style={{ margin: '0 0 16px', fontSize: '18px', fontWeight: 600 }}>
          Conflits de synchronisation
        </h2>
        <p style={{ margin: '0 0 16px', color: '#6b7280', fontSize: '14px' }}>
          Des modifications concurrentes ont été détectées sur les dossiers suivants.
          Les deux versions ont été conservées pour résolution manuelle.
        </p>

        <ul style={{ listStyle: 'none', padding: 0, margin: '0 0 16px' }}>
          {conflicts.map((conflict, index) => (
            <ConflictItem key={`${conflict.patientId}-${index}`} conflict={conflict} />
          ))}
        </ul>

        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button
            onClick={clearConflicts}
            style={{
              padding: '10px 20px',
              backgroundColor: '#3b82f6',
              color: '#ffffff',
              border: 'none',
              borderRadius: '6px',
              cursor: 'pointer',
              fontSize: '14px',
              fontWeight: 500,
              minWidth: '48px',
              minHeight: '48px',
            }}
          >
            Compris
          </button>
        </div>
      </div>
    </div>
  );
}

function ConflictItem({ conflict }: { conflict: SyncConflict }) {
  return (
    <li
      style={{
        padding: '12px',
        marginBottom: '8px',
        backgroundColor: '#fef3c7',
        borderRadius: '6px',
        border: '1px solid #f59e0b',
      }}
    >
      <div style={{ fontWeight: 500, marginBottom: '4px' }}>
        Patient : {conflict.patientId}
      </div>
      <div style={{ fontSize: '12px', color: '#92400e' }}>
        Conflit détecté le {new Date(conflict.horodatage).toLocaleString('fr-FR')}
      </div>
    </li>
  );
}
