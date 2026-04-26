/**
 * useResponsive — Hook for responsive breakpoint detection.
 * Breakpoints: tablet ≥768px, desktop ≥1024px
 * Requirements: 6.5, 6.8, 6.12
 */
import { useCallback, useEffect, useState } from 'react';

export type Breakpoint = 'mobile' | 'tablet' | 'desktop';
export type Orientation = 'portrait' | 'landscape';

export interface ResponsiveState {
  breakpoint: Breakpoint;
  orientation: Orientation;
  isTablet: boolean;
  isDesktop: boolean;
  isMobile: boolean;
  width: number;
  height: number;
}

/** Breakpoint thresholds in CSS pixels */
export const BREAKPOINTS = {
  tablet: 768,
  desktop: 1024,
} as const;

function getBreakpoint(width: number): Breakpoint {
  if (width >= BREAKPOINTS.desktop) return 'desktop';
  if (width >= BREAKPOINTS.tablet) return 'tablet';
  return 'mobile';
}

function getOrientation(width: number, height: number): Orientation {
  return width >= height ? 'landscape' : 'portrait';
}

function getState(): ResponsiveState {
  const width = typeof window !== 'undefined' ? window.innerWidth : 1024;
  const height = typeof window !== 'undefined' ? window.innerHeight : 768;
  const breakpoint = getBreakpoint(width);
  return {
    breakpoint,
    orientation: getOrientation(width, height),
    isTablet: breakpoint === 'tablet',
    isDesktop: breakpoint === 'desktop',
    isMobile: breakpoint === 'mobile',
    width,
    height,
  };
}

export function useResponsive(): ResponsiveState {
  const [state, setState] = useState<ResponsiveState>(getState);

  const handleResize = useCallback(() => {
    setState(getState());
  }, []);

  useEffect(() => {
    window.addEventListener('resize', handleResize);
    window.addEventListener('orientationchange', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
      window.removeEventListener('orientationchange', handleResize);
    };
  }, [handleResize]);

  return state;
}
