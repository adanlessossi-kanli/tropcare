'use client';

import React from 'react';
import { usePullToRefresh } from '@/hooks/usePullToRefresh';

interface PullToRefreshWrapperProps {
  children: React.ReactNode;
  onRefresh: () => Promise<void>;
  enabled?: boolean;
}

/**
 * PullToRefreshWrapper — Wraps content with pull-to-refresh gesture support.
 * Requirement: 6.9
 */
export default function PullToRefreshWrapper({
  children,
  onRefresh,
  enabled = true,
}: PullToRefreshWrapperProps) {
  const { handlers, state, indicatorStyle } = usePullToRefresh({
    onRefresh,
    enabled,
  });

  return (
    <div {...handlers}>
      <div style={indicatorStyle} aria-live="polite">
        {state.isRefreshing ? 'Actualisation…' : state.isPulling ? '↓ Relâcher pour actualiser' : ''}
      </div>
      {children}
    </div>
  );
}
