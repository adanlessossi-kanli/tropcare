'use client';

import React from 'react';
import { useResponsive } from '@/hooks/useResponsive';

interface ResponsiveContainerProps {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}

/**
 * ResponsiveContainer — Fluid layout wrapper that adapts to breakpoints.
 * Prevents horizontal scrolling and adapts padding per breakpoint.
 * Requirements: 6.5, 6.8, 6.12
 */
export default function ResponsiveContainer({ children, className, style }: ResponsiveContainerProps) {
  const { breakpoint } = useResponsive();

  const containerStyle: React.CSSProperties = {
    width: '100%',
    maxWidth: breakpoint === 'desktop' ? '1280px' : '100%',
    margin: breakpoint === 'desktop' ? '0 auto' : '0',
    padding: breakpoint === 'desktop' ? '32px' : breakpoint === 'tablet' ? '24px' : '16px',
    overflowX: 'hidden',
    boxSizing: 'border-box',
    ...style,
  };

  return (
    <div className={`tc-layout ${className ?? ''}`} style={containerStyle}>
      {children}
    </div>
  );
}
