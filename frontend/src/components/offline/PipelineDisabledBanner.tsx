'use client';

import React from 'react';
import { useOfflineMode } from '@/hooks/useOfflineMode';

/**
 * Banner shown when Pipeline_Multi_Agents functions are unavailable in offline mode.
 * Requirement 10.6: disable pipeline functions and display appropriate message.
 */
export function PipelineDisabledBanner() {
  const { isOfflineMode } = useOfflineMode();

  if (!isOfflineMode) return null;

  return (
    <div
      role="alert"
      style={{
        backgroundColor: '#fef3c7',
        border: '1px solid #f59e0b',
        borderRadius: '8px',
        padding: '16px',
        margin: '16px 0',
        display: 'flex',
        alignItems: 'flex-start',
        gap: '12px',
      }}
    >
      <span aria-hidden="true" style={{ fontSize: '20px', flexShrink: 0 }}>
        ⚠️
      </span>
      <div>
        <div style={{ fontWeight: 600, marginBottom: '4px', color: '#92400e' }}>
          Aide à la décision clinique indisponible
        </div>
        <div style={{ fontSize: '14px', color: '#78350f' }}>
          Le pipeline d&apos;aide à la décision clinique est temporairement indisponible en mode
          hors ligne. Vous pouvez continuer à créer des observations cliniques et saisir des
          résultats d&apos;analyses. La fonctionnalité sera rétablie dès le retour de la connexion.
        </div>
      </div>
    </div>
  );
}
