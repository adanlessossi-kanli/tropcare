/**
 * usePullToRefresh — Pull-to-refresh gesture hook.
 * Requirement: 6.9
 */
import { useCallback, useRef, useState } from 'react';

export interface PullToRefreshState {
  isPulling: boolean;
  isRefreshing: boolean;
  pullDistance: number;
}

export interface PullToRefreshHandlers {
  onTouchStart: (e: React.TouchEvent) => void;
  onTouchMove: (e: React.TouchEvent) => void;
  onTouchEnd: (e: React.TouchEvent) => void;
}

export interface UsePullToRefreshOptions {
  onRefresh: () => Promise<void>;
  /** Pull distance in px to trigger refresh (default: 80) */
  pullThreshold?: number;
  /** Whether pull-to-refresh is enabled (default: true) */
  enabled?: boolean;
}

export function usePullToRefresh(options: UsePullToRefreshOptions): {
  handlers: PullToRefreshHandlers;
  state: PullToRefreshState;
  indicatorStyle: React.CSSProperties;
} {
  const { onRefresh, pullThreshold = 80, enabled = true } = options;

  const [state, setState] = useState<PullToRefreshState>({
    isPulling: false,
    isRefreshing: false,
    pullDistance: 0,
  });

  const startY = useRef<number | null>(null);

  const onTouchStart = useCallback(
    (e: React.TouchEvent) => {
      if (!enabled || state.isRefreshing) return;
      // Only activate when scrolled to top
      const scrollTop = document.documentElement.scrollTop || document.body.scrollTop;
      if (scrollTop <= 0) {
        startY.current = e.touches[0].clientY;
      }
    },
    [enabled, state.isRefreshing]
  );

  const onTouchMove = useCallback(
    (e: React.TouchEvent) => {
      if (!enabled || state.isRefreshing || startY.current === null) return;
      const currentY = e.touches[0].clientY;
      const diff = currentY - startY.current;

      if (diff > 0) {
        setState((prev) => ({
          ...prev,
          isPulling: true,
          pullDistance: Math.min(diff * 0.5, pullThreshold * 1.5),
        }));
      }
    },
    [enabled, state.isRefreshing, pullThreshold]
  );

  const onTouchEnd = useCallback(async () => {
    if (!enabled || startY.current === null) return;

    if (state.pullDistance >= pullThreshold) {
      setState((prev) => ({ ...prev, isPulling: false, isRefreshing: true, pullDistance: pullThreshold }));
      try {
        await onRefresh();
      } finally {
        setState({ isPulling: false, isRefreshing: false, pullDistance: 0 });
      }
    } else {
      setState({ isPulling: false, isRefreshing: false, pullDistance: 0 });
    }

    startY.current = null;
  }, [enabled, state.pullDistance, pullThreshold, onRefresh]);

  const indicatorStyle: React.CSSProperties = {
    textAlign: 'center',
    padding: '12px',
    color: '#6b7280',
    fontSize: '14px',
    opacity: state.isPulling || state.isRefreshing ? 1 : 0,
    transform: `translateY(${state.isPulling || state.isRefreshing ? 0 : -40}px)`,
    transition: state.isPulling ? 'none' : 'opacity 0.2s, transform 0.2s',
    height: state.isPulling || state.isRefreshing ? 'auto' : 0,
    overflow: 'hidden',
  };

  return {
    handlers: { onTouchStart, onTouchMove, onTouchEnd },
    state,
    indicatorStyle,
  };
}
