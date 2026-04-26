/**
 * useSwipe — Horizontal swipe gesture hook for dedicated content zones.
 * Implements swipe exclusively in content zones (not at screen edges)
 * to avoid conflicts with browser navigation gestures.
 * Requirement: 6.9
 */
import { useCallback, useRef } from 'react';

export interface SwipeHandlers {
  onTouchStart: (e: React.TouchEvent) => void;
  onTouchMove: (e: React.TouchEvent) => void;
  onTouchEnd: (e: React.TouchEvent) => void;
}

export interface UseSwipeOptions {
  onSwipeLeft?: () => void;
  onSwipeRight?: () => void;
  /** Minimum horizontal distance in px to trigger a swipe (default: 50) */
  threshold?: number;
  /** Edge exclusion zone in px from screen edges (default: 30) */
  edgeExclusion?: number;
}

export function useSwipe(options: UseSwipeOptions): SwipeHandlers {
  const { onSwipeLeft, onSwipeRight, threshold = 50, edgeExclusion = 30 } = options;
  const startX = useRef<number | null>(null);
  const startY = useRef<number | null>(null);
  const isTracking = useRef(false);

  const onTouchStart = useCallback(
    (e: React.TouchEvent) => {
      const touch = e.touches[0];
      const screenWidth = window.innerWidth;

      // Exclude touches near screen edges to avoid browser gesture conflicts (Req 6.9)
      if (touch.clientX < edgeExclusion || touch.clientX > screenWidth - edgeExclusion) {
        isTracking.current = false;
        return;
      }

      startX.current = touch.clientX;
      startY.current = touch.clientY;
      isTracking.current = true;
    },
    [edgeExclusion]
  );

  const onTouchMove = useCallback((_e: React.TouchEvent) => {
    // Allow default vertical scrolling — we only intercept on touchEnd
  }, []);

  const onTouchEnd = useCallback(
    (e: React.TouchEvent) => {
      if (!isTracking.current || startX.current === null || startY.current === null) return;

      const endX = e.changedTouches[0].clientX;
      const endY = e.changedTouches[0].clientY;
      const diffX = endX - startX.current;
      const diffY = endY - startY.current;

      // Only trigger if horizontal movement exceeds vertical (intentional swipe)
      if (Math.abs(diffX) > Math.abs(diffY) && Math.abs(diffX) >= threshold) {
        if (diffX < 0) {
          onSwipeLeft?.();
        } else {
          onSwipeRight?.();
        }
      }

      startX.current = null;
      startY.current = null;
      isTracking.current = false;
    },
    [onSwipeLeft, onSwipeRight, threshold]
  );

  return { onTouchStart, onTouchMove, onTouchEnd };
}
