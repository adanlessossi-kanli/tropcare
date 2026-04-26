/**
 * usePinchZoom — Pinch-to-zoom gesture hook for medical images and documents.
 * Requirement: 6.9
 */
import { useCallback, useRef, useState } from 'react';

export interface PinchZoomHandlers {
  onTouchStart: (e: React.TouchEvent) => void;
  onTouchMove: (e: React.TouchEvent) => void;
  onTouchEnd: (e: React.TouchEvent) => void;
}

export interface PinchZoomState {
  scale: number;
  translateX: number;
  translateY: number;
}

export interface UsePinchZoomOptions {
  minScale?: number;
  maxScale?: number;
}

function getDistance(t1: React.Touch, t2: React.Touch): number {
  const dx = t1.clientX - t2.clientX;
  const dy = t1.clientY - t2.clientY;
  return Math.sqrt(dx * dx + dy * dy);
}

export function usePinchZoom(options: UsePinchZoomOptions = {}): {
  handlers: PinchZoomHandlers;
  state: PinchZoomState;
  resetZoom: () => void;
  style: React.CSSProperties;
} {
  const { minScale = 1, maxScale = 4 } = options;

  const [state, setState] = useState<PinchZoomState>({
    scale: 1,
    translateX: 0,
    translateY: 0,
  });

  const initialDistance = useRef<number | null>(null);
  const initialScale = useRef(1);

  const onTouchStart = useCallback(
    (e: React.TouchEvent) => {
      if (e.touches.length === 2) {
        initialDistance.current = getDistance(e.touches[0], e.touches[1]);
        initialScale.current = state.scale;
      }
    },
    [state.scale]
  );

  const onTouchMove = useCallback(
    (e: React.TouchEvent) => {
      if (e.touches.length === 2 && initialDistance.current !== null) {
        const currentDistance = getDistance(e.touches[0], e.touches[1]);
        const ratio = currentDistance / initialDistance.current;
        const newScale = Math.min(maxScale, Math.max(minScale, initialScale.current * ratio));

        setState((prev) => ({
          ...prev,
          scale: newScale,
        }));
      }
    },
    [minScale, maxScale]
  );

  const onTouchEnd = useCallback((_e: React.TouchEvent) => {
    initialDistance.current = null;
  }, []);

  const resetZoom = useCallback(() => {
    setState({ scale: 1, translateX: 0, translateY: 0 });
  }, []);

  const style: React.CSSProperties = {
    transform: `scale(${state.scale}) translate(${state.translateX}px, ${state.translateY}px)`,
    transformOrigin: 'center center',
    transition: initialDistance.current !== null ? 'none' : 'transform 0.2s ease-out',
  };

  return {
    handlers: { onTouchStart, onTouchMove, onTouchEnd },
    state,
    resetZoom,
    style,
  };
}
