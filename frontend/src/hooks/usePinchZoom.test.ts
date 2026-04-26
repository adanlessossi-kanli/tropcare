import { describe, it, expect } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { usePinchZoom } from './usePinchZoom';

function createTwoFingerEvent(x1: number, y1: number, x2: number, y2: number) {
  return {
    touches: [
      { clientX: x1, clientY: y1 },
      { clientX: x2, clientY: y2 },
    ],
    changedTouches: [
      { clientX: x1, clientY: y1 },
      { clientX: x2, clientY: y2 },
    ],
  } as unknown as React.TouchEvent;
}

function createSingleTouchEvent(x: number, y: number) {
  return {
    touches: [{ clientX: x, clientY: y }],
    changedTouches: [{ clientX: x, clientY: y }],
  } as unknown as React.TouchEvent;
}

describe('usePinchZoom', () => {
  it('starts with scale 1', () => {
    const { result } = renderHook(() => usePinchZoom());
    expect(result.current.state.scale).toBe(1);
  });

  it('increases scale on pinch-out gesture', () => {
    const { result } = renderHook(() => usePinchZoom({ minScale: 1, maxScale: 4 }));

    act(() => {
      // Start with fingers 100px apart
      result.current.handlers.onTouchStart(createTwoFingerEvent(200, 300, 300, 300));
      // Move fingers 200px apart (double the distance)
      result.current.handlers.onTouchMove(createTwoFingerEvent(150, 300, 350, 300));
    });

    expect(result.current.state.scale).toBeGreaterThan(1);
  });

  it('does not exceed maxScale', () => {
    const { result } = renderHook(() => usePinchZoom({ minScale: 1, maxScale: 2 }));

    act(() => {
      result.current.handlers.onTouchStart(createTwoFingerEvent(200, 300, 300, 300));
      // Extreme pinch-out
      result.current.handlers.onTouchMove(createTwoFingerEvent(0, 300, 500, 300));
    });

    expect(result.current.state.scale).toBeLessThanOrEqual(2);
  });

  it('does not go below minScale', () => {
    const { result } = renderHook(() => usePinchZoom({ minScale: 1, maxScale: 4 }));

    act(() => {
      result.current.handlers.onTouchStart(createTwoFingerEvent(200, 300, 300, 300));
      // Pinch-in (fingers closer)
      result.current.handlers.onTouchMove(createTwoFingerEvent(245, 300, 255, 300));
    });

    expect(result.current.state.scale).toBeGreaterThanOrEqual(1);
  });

  it('resets zoom to scale 1', () => {
    const { result } = renderHook(() => usePinchZoom());

    act(() => {
      result.current.handlers.onTouchStart(createTwoFingerEvent(200, 300, 300, 300));
      result.current.handlers.onTouchMove(createTwoFingerEvent(150, 300, 350, 300));
    });

    expect(result.current.state.scale).toBeGreaterThan(1);

    act(() => {
      result.current.resetZoom();
    });

    expect(result.current.state.scale).toBe(1);
  });

  it('ignores single-finger touches', () => {
    const { result } = renderHook(() => usePinchZoom());

    act(() => {
      result.current.handlers.onTouchStart(createSingleTouchEvent(200, 300));
      result.current.handlers.onTouchMove(createSingleTouchEvent(300, 300));
    });

    expect(result.current.state.scale).toBe(1);
  });

  it('provides transform style', () => {
    const { result } = renderHook(() => usePinchZoom());
    expect(result.current.style.transform).toContain('scale(1)');
  });
});
