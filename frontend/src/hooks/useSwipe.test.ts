import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useSwipe } from './useSwipe';

function createTouchEvent(clientX: number, clientY: number = 0) {
  return {
    touches: [{ clientX, clientY }],
    changedTouches: [{ clientX, clientY }],
  } as unknown as React.TouchEvent;
}

describe('useSwipe', () => {
  beforeEach(() => {
    Object.defineProperty(window, 'innerWidth', { value: 1024, writable: true });
  });

  it('triggers onSwipeLeft when swiping left beyond threshold', () => {
    const onSwipeLeft = vi.fn();
    const { result } = renderHook(() => useSwipe({ onSwipeLeft, threshold: 50 }));

    act(() => {
      result.current.onTouchStart(createTouchEvent(500));
      result.current.onTouchEnd(createTouchEvent(400));
    });

    expect(onSwipeLeft).toHaveBeenCalledTimes(1);
  });

  it('triggers onSwipeRight when swiping right beyond threshold', () => {
    const onSwipeRight = vi.fn();
    const { result } = renderHook(() => useSwipe({ onSwipeRight, threshold: 50 }));

    act(() => {
      result.current.onTouchStart(createTouchEvent(400));
      result.current.onTouchEnd(createTouchEvent(500));
    });

    expect(onSwipeRight).toHaveBeenCalledTimes(1);
  });

  it('does not trigger swipe when movement is below threshold', () => {
    const onSwipeLeft = vi.fn();
    const onSwipeRight = vi.fn();
    const { result } = renderHook(() => useSwipe({ onSwipeLeft, onSwipeRight, threshold: 50 }));

    act(() => {
      result.current.onTouchStart(createTouchEvent(500));
      result.current.onTouchEnd(createTouchEvent(480));
    });

    expect(onSwipeLeft).not.toHaveBeenCalled();
    expect(onSwipeRight).not.toHaveBeenCalled();
  });

  it('ignores touches near left screen edge (Req 6.9)', () => {
    const onSwipeLeft = vi.fn();
    const { result } = renderHook(() => useSwipe({ onSwipeLeft, edgeExclusion: 30 }));

    act(() => {
      result.current.onTouchStart(createTouchEvent(10)); // Near left edge
      result.current.onTouchEnd(createTouchEvent(-50));
    });

    expect(onSwipeLeft).not.toHaveBeenCalled();
  });

  it('ignores touches near right screen edge (Req 6.9)', () => {
    const onSwipeRight = vi.fn();
    Object.defineProperty(window, 'innerWidth', { value: 1024, writable: true });
    const { result } = renderHook(() => useSwipe({ onSwipeRight, edgeExclusion: 30 }));

    act(() => {
      result.current.onTouchStart(createTouchEvent(1010)); // Near right edge
      result.current.onTouchEnd(createTouchEvent(1100));
    });

    expect(onSwipeRight).not.toHaveBeenCalled();
  });

  it('does not trigger swipe when vertical movement exceeds horizontal', () => {
    const onSwipeLeft = vi.fn();
    const { result } = renderHook(() => useSwipe({ onSwipeLeft, threshold: 50 }));

    act(() => {
      result.current.onTouchStart(createTouchEvent(500, 100));
      result.current.onTouchEnd(createTouchEvent(440, 300)); // More vertical than horizontal
    });

    expect(onSwipeLeft).not.toHaveBeenCalled();
  });
});
